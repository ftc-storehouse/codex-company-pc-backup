---
name: kicad-cli-verification
description: Verify KiCad schematics and PCBs with ERC, DRC, schematic–PCB parity, and netlist comparisons, including KiCad exports from Diode or 嘉立创EDA.
---

# Verify KiCad designs

Use KiCad's own reports against the requested working copy or exported project. Keep the matching `.kicad_pro` and project-local libraries with its schematic and board so that custom rule settings and library links resolve. For a native 嘉立创EDA project, use the 嘉立创EDA checks and treat results on a KiCad export as checks of that export.

## Resolve the executable

On Windows, find `kicad-cli.exe` with `Get-Command kicad-cli.exe -ErrorAction SilentlyContinue`. When KiCad is installed portably, look under `$env:LOCALAPPDATA\Programs\KiCad\<version>-portable\bin`. Check `version` and command help when switching KiCad versions.

## Run the checks requested by the change

Use distinct output paths outside the design files. With KiCad 10, PowerShell and the resolved executable path in `$kicad`:

```powershell
& $kicad sch erc --format json --exit-code-violations --output $ercReport $schematic
& $kicad pcb drc --format json --exit-code-violations --output $drcReport $board
& $kicad sch export netlist --format kicadxml --output $netlist $schematic
```

- Capture `$LASTEXITCODE` immediately after each command and parse the JSON. ERC or DRC can complete and still return a nonzero code for violations. Distinguish a generated report with findings from a failed or timed-out check.
- Add `--schematic-parity` to DRC when the matching schematic is available. Report unconnected items and schematic parity separately from other DRC findings. Call out missing project rules or incomplete conversion if they affect the result.
- For an intended layout-only or translation change, compare baseline and final net membership by component reference and pin number. Account for generated unnamed-net renaming and explicitly justified reference remapping.
- A normal check need not write the design. `pcb drc --save-board` saves the PCB when used with `--refill-zones`. Use a working copy if refilling and saving are part of the task.

Record the scope, KiCad version, findings, and report paths. When there is a baseline, identify new findings separately from existing ones.
