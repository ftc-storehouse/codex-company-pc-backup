import { createHash } from 'node:crypto';
import { readFile, writeFile } from 'node:fs/promises';
import { parseArgs } from 'node:util';

const usage = [
  'node scripts/pcb-design.mjs discover [--port 49620] [--window ID]',
  'node scripts/pcb-design.mjs inspect --project UUID --board NAME --pcb UUID [--capture FILE]',
  'node scripts/pcb-design.mjs apply --plan FILE [--write]',
  'node scripts/pcb-design.mjs verify --project UUID --board NAME --pcb UUID [--layers N] [--schematic-netlist FILE]',
  'All commands accept --port and --window. PCB coordinates and dimensions are in mil.',
].join('\n');

function requireValue(ok, message) {
  if (!ok) throw new Error(message);
}

const isText = value => typeof value === 'string' && value.trim().length > 0;
const isLayer = value => Number.isInteger(value) && value > 0;
const equalLists = (a, b) => a.length === b.length && a.every((value, index) => value === b[index]);
const sortedNumbers = values => [...values].sort((a, b) => a - b);

function validateTarget(target) {
  requireValue(target && ['project', 'board', 'pcb'].every(key => isText(target[key])),
    'Expected project UUID, exact board name, and PCB UUID.');
  return { project: target.project, board: target.board, pcb: target.pcb };
}

function compilePlan(plan) {
  const target = validateTarget(plan?.target);
  requireValue(plan.units === 'mil', 'The route plan must declare units: "mil".');
  const { baseRevision } = plan;
  requireValue(baseRevision === undefined || typeof baseRevision === 'string' && /^[a-f0-9]{64}$/.test(baseRevision),
    'baseRevision must be the SHA-256 revision from an inspect capture.');
  const moves = plan.moves ?? [];
  const paths = plan.routes ?? [];
  const remove = plan.remove ?? [];
  requireValue([moves, paths, remove].every(Array.isArray), 'moves, routes, and remove must be arrays.');

  const moveIds = new Set();
  for (const move of moves) {
    requireValue(isText(move?.id) && isText(move.designator)
      && [move.x, move.y].every(Number.isFinite)
      && (move.rotation === undefined || Number.isFinite(move.rotation))
      && (move.layer === undefined || [1, 2].includes(move.layer)), 'Invalid footprint move.');
    requireValue(!moveIds.has(move.id), 'Duplicate footprint move: ' + move.id);
    moveIds.add(move.id);
  }
  requireValue(moves.length === 0 || paths.length === 0 && remove.length === 0,
    'Apply footprint moves separately, then capture new pad positions before routing.');

  const lines = new Map();
  const vias = new Map();
  const nets = new Set();
  for (const route of paths) {
    requireValue(isText(route?.net) && Number.isFinite(route.width) && route.width > 0
      && Array.isArray(route.path) && route.path.length >= 2, 'Invalid route net, width, or path.');
    nets.add(route.net);
    for (const p of route.path) {
      requireValue(Array.isArray(p) && p.length === 3 && p.slice(0, 2).every(Number.isFinite)
        && isLayer(p[2]), 'Invalid waypoint in ' + route.net + '.');
    }
    for (let i = 1; i < route.path.length; i++) {
      const a = route.path[i - 1], b = route.path[i];
      const samePoint = a[0] === b[0] && a[1] === b[1];
      if (a[2] !== b[2]) {
        const { drill, diameter } = route.via ?? {};
        requireValue(samePoint && [drill, diameter].every(Number.isFinite) && diameter > drill && drill > 0,
          'A layer change requires identical XY and valid through-via drill/diameter for ' + route.net + '.');
        const key = JSON.stringify(a.slice(0, 2));
        const via = { net: route.net, x: a[0], y: a[1], drill, diameter, layers: [a[2], b[2]] };
        const previous = vias.get(key);
        requireValue(!previous || previous.net === via.net && previous.drill === drill && previous.diameter === diameter,
          'Conflicting via definitions at ' + key + '.');
        if (previous) previous.layers.push(...via.layers);
        else vias.set(key, via);
      } else {
        requireValue(!samePoint, 'Zero-length track segment in ' + route.net + '.');
        const ends = [JSON.stringify(a.slice(0, 2)), JSON.stringify(b.slice(0, 2))].sort();
        const key = JSON.stringify([a[2], ...ends]);
        const previous = lines.get(key);
        requireValue(!previous || previous.net === route.net && previous.width === route.width,
          'Conflicting track definitions for ' + route.net + '.');
        if (!previous) lines.set(key, { net: route.net, a, b, width: route.width });
      }
    }
  }

  const removeIds = new Set();
  for (const item of remove) {
    requireValue(isText(item?.id) && nets.has(item.net) && ['line', 'via'].includes(item.type)
      && (item.type !== 'line' || isLayer(item.layer)), 'Removal must name a routed net and the old primitive ID and type.');
    requireValue(!removeIds.has(item.id), 'Duplicate primitive removal: ' + item.id);
    removeIds.add(item.id);
  }
  requireValue(lines.size + vias.size + moves.length > 0, 'The plan has no changes.');
  const placements = moves.map(({ id, designator, x, y, rotation, layer }) => ({ id, designator, x, y, rotation, layer }));
  return { target, baseRevision, moves: placements, lines: [...lines.values()], vias: [...vias.values()], remove };
}

function enabledCopper(layers) {
  return layers.filter(layer => (layer.type === 'SIGNAL' || layer.type === 'PLANE') && layer.layerStatus !== 0);
}

function runInPcb(eda, target, operation, args) {
  return (async () => {
    async function checkDocument() {
      const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
      if (doc?.uuid !== target.pcb || doc?.parentProjectUuid !== target.project || doc?.documentType !== 3) {
        throw new Error('Open and activate the expected PCB before continuing: ' + target.pcb);
      }
      return doc;
    }
    const project = await eda.dmt_Project.getCurrentProjectInfo();
    const boards = project?.data?.filter(b => b.name === target.board && b.pcb?.uuid === target.pcb) ?? [];
    if (project?.uuid !== target.project || boards.length !== 1) {
      throw new Error('The connected project does not contain the expected board and PCB UUID.');
    }
    await checkDocument();
    const result = await operation(eda, args, checkDocument, boards[0]);
    await checkDocument();
    return result;
  })();
}

async function inspectPcb(eda, _args, _check, board) {
  const stack = await eda.pcb_Layer.getStackup();
  const layers = await eda.pcb_Layer.getAllLayers();
  const ratlines = await eda.pcb_Document.getRatlines({ limit: 30 });
  return { pcb: board.pcb, schematic: board.schematic, stack, layers, ratlines };
}

async function captureComponents(eda, args) {
  const api = eda.pcb_PrimitiveComponent;
  if (!args.ids) {
    const components = await api.getAll();
    return components.map(item => ({
      id: item.getState_PrimitiveId(), designator: item.getState_Designator(),
      x: item.getState_X(), y: item.getState_Y(), rotation: item.getState_Rotation(),
      layer: item.getState_Layer(), locked: item.getState_PrimitiveLock(),
    }));
  }
  const result = [];
  for (const id of args.ids) {
    const pins = await api.getAllPinsByPrimitiveId(id);
    if (!Array.isArray(pins)) throw new Error('Cannot read footprint pads for ' + id);
    result.push({
      id,
      pads: pins.map(pad => ({
        id: pad.getState_PrimitiveId(), pin: pad.getState_PadNumber(), net: pad.getState_Net(),
        x: pad.getState_X(), y: pad.getState_Y(), layer: pad.getState_Layer(),
        rotation: pad.getState_Rotation(), shape: pad.getState_Pad(),
        specialShapes: pad.getState_SpecialPad(), hole: pad.getState_Hole(),
        metallized: pad.getState_Metallization(), holeX: pad.getState_HoleOffsetX(),
        holeY: pad.getState_HoleOffsetY(), holeRotation: pad.getState_HoleRotation(),
      })),
    });
  }
  return result;
}

async function applyPlan(eda, { plan, write }, checkDocument) {
  const pcb = eda.pcb_Document;
  const tracks = eda.pcb_PrimitiveLine;
  const vias = eda.pcb_PrimitiveVia;
  const parts = eda.pcb_PrimitiveComponent;
  const layerData = await eda.pcb_Layer.getAllLayers();
  const stack = await eda.pcb_Layer.getStackup();
  const physical = new Set(stack?.layers?.filter(layer => layer.kind === 'copper').map(layer => layer.layerId));
  const signal = new Set(layerData.filter(layer => layer.type === 'SIGNAL' && layer.layerStatus !== 0).map(layer => layer.id));
  const knownNets = new Set(await eda.pcb_Net.getAllNetName());
  const netNames = new Set([...plan.lines, ...plan.vias].map(item => item.net));
  for (const net of netNames) if (!knownNets.has(net)) throw new Error('Unknown PCB net: ' + net);
  for (const id of [...plan.lines.map(line => line.a[2]), ...plan.vias.flatMap(via => via.layers)]) {
    if (!signal.has(id) || !physical.has(id)) throw new Error('Layer is not enabled and present as a physical signal layer: ' + id);
  }
  for (const move of plan.moves) {
    const current = await parts.get(move.id);
    if (current?.getState_Designator() !== move.designator || current.getState_PrimitiveLock()) {
      throw new Error('Footprint missing, renamed, or locked: ' + move.designator);
    }
    if (move.layer !== undefined && (!signal.has(move.layer) || !physical.has(move.layer))) {
      throw new Error('Footprint destination layer is unavailable: ' + move.layer);
    }
  }
  const removals = new Set(plan.remove.map(item => item.id));
  for (const item of plan.remove) {
    const current = await (item.type === 'line' ? tracks : vias).get(item.id);
    if (!current || current.getState_PrimitiveLock() || current.getState_Net() !== item.net
        || item.type === 'line' && current.getState_Layer() !== item.layer) {
      throw new Error('Stale or locked primitive in remove list: ' + item.id);
    }
  }

  function samePoint(a, b) {
    return Math.abs(a[0] - b[0]) < 0.0001 && Math.abs(a[1] - b[1]) < 0.0001;
  }
  const pendingLines = [];
  if (plan.lines.length) {
    const existingTracks = (await tracks.getAll()).filter(track => !removals.has(track.getState_PrimitiveId()));
    for (const line of plan.lines) {
      const current = existingTracks.find(track => {
        if (track.getState_Layer() !== line.a[2]) return false;
        const a = [track.getState_StartX(), track.getState_StartY()], b = [track.getState_EndX(), track.getState_EndY()];
        return samePoint(a, line.a) && samePoint(b, line.b) || samePoint(a, line.b) && samePoint(b, line.a);
      });
      if (!current) pendingLines.push(line);
      else if (current.getState_Net() !== line.net || Math.abs(current.getState_LineWidth() - line.width) >= 0.0001) {
        throw new Error('An existing track at this geometry has a different net or width: ' + line.net);
      }
    }
  }
  const pendingVias = [];
  if (plan.vias.length) {
    const existingVias = (await vias.getAll()).filter(via => !removals.has(via.getState_PrimitiveId()));
    for (const via of plan.vias) {
      const current = existingVias.find(old => samePoint([old.getState_X(), old.getState_Y()], [via.x, via.y]));
      if (!current) pendingVias.push(via);
      else if (current.getState_Net() !== via.net || current.getState_DesignRuleBlindViaName()
        || Math.abs(current.getState_HoleDiameter() - via.drill) >= 0.0001
        || Math.abs(current.getState_Diameter() - via.diameter) >= 0.0001) {
        throw new Error('An incompatible via occupies (' + via.x + ', ' + via.y + ').');
      }
    }
  }

  const summary = {
    applied: false, moves: plan.moves.length, addedLines: pendingLines.length, addedVias: pendingVias.length,
    removed: plan.remove.length, reusedLines: plan.lines.length - pendingLines.length,
    reusedVias: plan.vias.length - pendingVias.length,
  };
  if (!write || !(summary.moves + summary.addedLines + summary.addedVias + summary.removed)) return summary;

  await checkDocument();
  const group = await pcb.beginCommandGroup('PCB layout or route batch');
  if (!group?.groupId) throw new Error('Cannot start a PCB command group.');
  const ids = [];
  try {
    for (const item of plan.remove) {
      await checkDocument();
      if (!await (item.type === 'line' ? tracks : vias).delete(item.id)) throw new Error('Could not remove ' + item.id);
    }
    for (const { id, designator, ...properties } of plan.moves) {
      await checkDocument();
      const moved = await parts.modify(id, properties);
      await checkDocument();
      const actual = moved && await parts.get(id);
      const angleMatches = properties.rotation === undefined || (
        Number.isFinite(actual?.getState_Rotation()) &&
        Math.abs((((actual.getState_Rotation() - properties.rotation) % 360 + 540) % 360) - 180) < 0.001
      );
      if (actual?.getState_Designator() !== designator || !angleMatches ||
          !samePoint([actual.getState_X(), actual.getState_Y()], [properties.x, properties.y]) ||
          properties.layer !== undefined && actual.getState_Layer() !== properties.layer) {
        throw new Error('Footprint move did not read back at the intended position: ' + designator);
      }
      ids.push(id);
    }
    for (const { net, a, b, width } of pendingLines) {
      await checkDocument();
      const track = await tracks.create(net, a[2], a[0], a[1], b[0], b[1], width);
      if (track?.getState_Net() !== net || !track.getState_PrimitiveId()) throw new Error('Track creation failed: ' + net);
      ids.push(track.getState_PrimitiveId());
    }
    for (const via of pendingVias) {
      await checkDocument();
      const made = await vias.create(via.net, via.x, via.y, via.drill, via.diameter);
      if (made?.getState_Net() !== via.net || !made.getState_PrimitiveId()) throw new Error('Via creation failed: ' + via.net);
      ids.push(made.getState_PrimitiveId());
    }
    await checkDocument();
    if (!await pcb.commitCommandGroup(group.groupId)) throw new Error('PCB command group commit failed.');
    return { ...summary, applied: true, ids };
  } catch (error) {
    let rolledBack = false;
    try {
      await checkDocument();
      rolledBack = await pcb.rollbackCommandGroup(group.groupId);
    } catch {}
    throw new Error(error.message + ' Rollback confirmed: ' + (rolledBack === true) + '.');
  }
}

async function exportSource(eda) {
  return await eda.sys_FileManager.getDocumentSource();
}

async function checkDrc(eda) {
  return await eda.pcb_Drc.checkDetailed();
}

async function readNetlist(eda) {
  return await eda.pcb_Net.getNetlist();
}

function readSource(source, pcb) {
  requireValue(typeof source === 'string', 'EDA did not return a PCB document source.');
  const records = source.split('\n').filter(line => line.trim()).map(line => {
    const split = line.indexOf('||');
    requireValue(split > 0, 'Unexpected PCB document source format.');
    const header = JSON.parse(line.slice(0, split));
    const content = line.slice(split + 2).trim();
    return { header, value: JSON.parse(content.endsWith('|') ? content.slice(0, -1) : content) };
  });
  requireValue(records[0]?.header.type === 'DOCHEAD' && records[0]?.value?.uuid === pcb,
    'PCB document source UUID does not match the target.');
  return records;
}

function sourceRevision(source, pcb) {
  readSource(source, pcb);
  return createHash('sha256').update(source.slice(source.indexOf('\n') + 1)).digest('hex');
}

function parseNetlist(input) {
  const value = typeof input === 'string' ? JSON.parse(input) : input;
  requireValue(value?.components && typeof value.components === 'object' && !Array.isArray(value.components),
    'Expected a 嘉立创 EDA JSON netlist with a components map.');
  const index = new Map();
  for (const part of Object.values(value.components)) {
    const ref = part?.props?.Designator;
    requireValue(isText(ref) && !index.has(ref) && part.pinInfoMap, 'Invalid or repeated netlist designator.');
    const pins = new Map();
    for (const [pin, info] of Object.entries(part.pinInfoMap)) {
      requireValue(info && (info.net == null || typeof info.net === 'string'), 'Invalid net for ' + ref + '.' + pin);
      pins.set(pin, info.net ?? '');
    }
    index.set(ref, pins);
  }
  return index;
}

function compareNetlists(expected, input, designators) {
  const references = designators.filter(isText).sort();
  const sources = (Array.isArray(input) ? input : [input]).map(parseNetlist);
  const candidates = sources.filter(item => equalLists([...item.keys()].sort(), references));
  if (!references.length || candidates.length !== 1) {
    return { status: 'unverified', candidateCount: candidates.length, reason: 'Cannot identify a unique PCB netlist for the active designators.' };
  }
  const actual = candidates[0];
  const differences = [];
  for (const ref of new Set([...expected.keys(), ...actual.keys()])) {
    if (!expected.has(ref) || !actual.has(ref)) {
      differences.push({ designator: ref, missingFrom: expected.has(ref) ? 'pcb' : 'schematic' });
      continue;
    }
    const a = expected.get(ref), b = actual.get(ref);
    for (const pin of new Set([...a.keys(), ...b.keys()])) {
      if (a.get(pin) !== b.get(pin)) {
        differences.push({ designator: ref, pin, schematic: a.get(pin) ?? null, pcb: b.get(pin) ?? null });
      }
    }
  }
  return { status: differences.length ? 'different' : 'matched', components: expected.size,
    pins: [...expected.values()].reduce((count, pins) => count + pins.size, 0), differences };
}

async function connect({ port, window }) {
  const ports = port === undefined
    ? Array.from({ length: 10 }, (_, index) => 49620 + index)
    : [Number(port)];
  requireValue(ports.every(value => Number.isInteger(value) && value >= 49620 && value <= 49629),
    'Bridge port must be 49620–49629.');
  const bridges = await Promise.all(ports.map(async value => {
    const url = 'http://127.0.0.1:' + value;
    try {
      const health = await fetch(url + '/health', { signal: AbortSignal.timeout(900) });
      if (!health.ok || (await health.json()).service !== 'easyeda-bridge') return [];
      const response = await fetch(url + '/eda-windows', { signal: AbortSignal.timeout(1500) });
      if (!response.ok) return [];
      const result = await response.json();
      return result.windows.filter(item => item.connected && (!window || item.windowId === window))
        .map(item => ({ url, windowId: item.windowId }));
    } catch {
      return [];
    }
  }));
  const choices = bridges.flat();
  requireValue(choices.length === 1, choices.length
    ? 'Several EDA windows are connected. Select one with --port and/or --window: ' + JSON.stringify(choices)
    : 'No matching connected EDA window was found. Check the bridge and gateway extension.');
  const { url, windowId } = choices[0];
  return async code => {
    const response = await fetch(url + '/execute', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ code, windowId }), signal: AbortSignal.timeout(35000),
    });
    const result = await response.json();
    requireValue(response.ok && result.success === true && result.windowId === windowId,
      'EDA bridge error: ' + (result.error ?? response.statusText));
    return result.result;
  };
}

async function main() {
  const { positionals, values } = parseArgs({
    allowPositionals: true,
    options: {
      help: { type: 'boolean' }, write: { type: 'boolean' }, port: { type: 'string' },
      window: { type: 'string' }, project: { type: 'string' }, board: { type: 'string' },
      pcb: { type: 'string' }, plan: { type: 'string' }, capture: { type: 'string' },
      layers: { type: 'string' }, 'schematic-netlist': { type: 'string' },
    },
  });
  if (values.help || !positionals.length) {
    console.log(usage);
    return;
  }
  const [command] = positionals;
  const allowed = {
    discover: [], inspect: ['project', 'board', 'pcb', 'capture'],
    apply: ['plan', 'write'], verify: ['project', 'board', 'pcb', 'layers', 'schematic-netlist'],
  };
  requireValue(positionals.length === 1 && Object.hasOwn(allowed, command), usage);
  for (const key of Object.keys(values)) {
    requireValue(['port', 'window', ...allowed[command]].includes(key), 'Unsupported option --' + key + ' for ' + command + '.');
  }
  if (command === 'apply') requireValue(isText(values.plan), 'Expected --plan FILE.');
  const plan = command === 'apply' ? compilePlan(JSON.parse(await readFile(values.plan, 'utf8'))) : undefined;
  const target = command === 'discover' ? undefined : plan?.target ?? validateTarget(values);
  const layerCount = values.layers === undefined ? undefined : Number(values.layers);
  requireValue(layerCount === undefined || isLayer(layerCount), 'Expected a positive integer for --layers.');
  const expected = values['schematic-netlist'] && parseNetlist(await readFile(values['schematic-netlist'], 'utf8'));
  const execute = await connect(values);
  const pcbCall = (operation, args = {}) => execute('return (' + runInPcb + ')(eda,'
    + JSON.stringify(target) + ',(' + operation + '),' + JSON.stringify(args) + ');');
  let result;
  if (command === 'discover') {
    result = await execute('const p=await eda.dmt_Project.getCurrentProjectInfo();'
      + 'const doc=await eda.dmt_SelectControl.getCurrentDocumentInfo();'
      + 'return {project:p?.uuid,activeDocument:doc,boards:p?.data?.map(b=>({board:b.name,pcb:b.pcb,schematic:b.schematic}))};');
  } else if (command === 'apply') {
    if (plan.baseRevision !== undefined) {
      const current = sourceRevision(await pcbCall(exportSource), target.pcb);
      requireValue(current === plan.baseRevision, 'PCB changed since the plan capture. Recapture and update the plan.');
    }
    result = { target, ...await pcbCall(applyPlan, { plan, write: values.write === true }) };
  } else {
    const drc = command === 'verify' ? await pcbCall(checkDrc) : undefined;
    const inspected = await pcbCall(inspectPcb);
    const enabled = sortedNumbers(enabledCopper(inspected.layers).map(item => item.id));
    const physical = sortedNumbers(inspected.stack.layers.filter(item => item.kind === 'copper').map(item => item.layerId));
    const page = inspected.ratlines;
    const ratCount = Number.isInteger(page.total) ? page.total : page.hasMore === false ? page.items.length : null;
    result = { target, stackup: inspected.stack, enabledCopperLayers: enabled, physicalCopperLayers: physical,
      layersMatch: equalLists(enabled, physical) && physical.length > 0 && (layerCount === undefined || physical.length === layerCount),
      ratlines: { total: ratCount, hasMore: page.hasMore, items: page.items } };
    if (command === 'inspect' && values.capture) {
      const source = await pcbCall(exportSource);
      const revision = sourceRevision(source, target.pcb);
      const components = await pcbCall(captureComponents);
      const pads = new Map();
      const ids = components.map(c => c.id);
      for (let offset = 0; offset < ids.length; offset += 24) {
        for (const item of await pcbCall(captureComponents, { ids: ids.slice(offset, offset + 24) })) pads.set(item.id, item.pads);
      }
      for (const part of components) part.pads = pads.get(part.id);
      const after = sourceRevision(await pcbCall(exportSource), target.pcb);
      requireValue(revision === after, 'PCB source changed during capture. Recheck the target before recapturing.');
      await writeFile(values.capture, JSON.stringify({ ...result, revision, source, components }, null, 2) + '\n', { flag: 'wx' });
      result.captured = values.capture;
    }
    if (command === 'verify') {
      result.drc = drc;
      const records = readSource(await pcbCall(exportSource), target.pcb);
      const innerLayers = new Set(records.filter(({ header, value }) => header.type === 'LAYER'
        && ['SIGNAL', 'PLANE'].includes(value?.layerType) && value.layerId !== 1 && value.layerId !== 2).map(({ value }) => value.layerId));
      for (let id = 15; id <= 46; id++) innerLayers.add(id);
      const disabledInternal = new Set([...innerLayers].filter(id => !enabled.includes(id) || !physical.includes(id)));
      result.residualInnerPrimitives = records.filter(({ header, value }) => header.type !== 'LAYER'
        && disabledInternal.has(value?.layerId)).map(({ header, value }) => ({
        id: header.id, type: header.type, layer: value.layerId, net: value.netName,
      }));
      result.netlist = { status: 'not-requested' };
      if (expected) {
        const components = await pcbCall(captureComponents);
        result.netlist = compareNetlists(expected, await pcbCall(readNetlist), components.map(c => c.designator));
      }
      result.passed = result.layersMatch && result.residualInnerPrimitives.length === 0
        && ratCount === 0 && page.hasMore === false && page.items.length === 0
        && drc?.state === 'passed' && drc.totalCount === 0 && drc.failedItems === 0
        && (!expected || result.netlist.status === 'matched');
      if (!result.passed) process.exitCode = 2;
    }
  }
  console.log(JSON.stringify(result, null, 2));
}

main().catch(error => {
  console.error(error.message);
  process.exitCode = 1;
});

