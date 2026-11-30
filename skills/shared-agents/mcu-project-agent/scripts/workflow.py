"""Project-scoped MCU workflow records and argv execution; stdlib only."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time

def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def write_json(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def inside(root,value):
    if not isinstance(value,(str,Path)) or not str(value): raise ValueError('Expected a nonempty project path')
    path=Path(value)
    path=(root/path).resolve() if not path.is_absolute() else path.resolve()
    if not path.is_relative_to(root): raise ValueError('Path must stay inside project: '+str(path))
    return path

def state_directory(root):
    current = root / '.mcu-agent'
    legacy = root / '.stm32-agent'
    candidates = [directory for directory in (current, legacy)
                  if any((directory / name).exists() for name in ('project.json', 'run.lock'))]
    if len(candidates) > 1:
        raise ValueError('Conflicting MCU state: inspect both project profiles and locks before running')
    if candidates:
        return candidates[0]
    return legacy if legacy.is_dir() and not current.is_dir() else current

def initialize(root,mcu,inputs,include_eda,*,eda_only=False):
    root=Path(root).resolve(); dest=state_directory(root)/'project.json'
    if dest.exists(): raise FileExistsError('Project profile already exists; inspect and update it instead')
    sources=[]
    for value in inputs:
        path=Path(value).resolve()
        if not path.is_file(): raise ValueError('Input file missing: '+str(path))
        sources.append({'path':str(path),'sha256':digest(path)})
    deliverables = [] if eda_only else ['firmware']
    if include_eda or eda_only:
        deliverables.extend(['schematic', 'pcb'])
    profile={'schema_version':1,'project_root':str(root),'mcu':mcu,
      'requested_deliverables':deliverables,
      'sources':sources,'hardware':{'confirmed':False,'connection_id':None,
                                  'probe':None,'serial_port':None,'baud_rate':None},
      'eda':{'cli_path':'C:/path/to/lceda-pro.exe','project_path':None,
             'session_id':None,'policy':'official_cli_only'},'stages':[]}
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open('x', encoding='utf-8') as stream:
        stream.write(json.dumps(profile, ensure_ascii=False, indent=2) + '\n')
    return profile

def select_stages(profile,mode,hardware,allow_flash):
    phases={'build':('build',),'verify':('build','verify'),
            'deploy':('build','backup','flash','verify')}[mode]
    definitions=profile.get('stages',[])
    if not isinstance(definitions,list) or not all(isinstance(x,dict) for x in definitions):
        raise ValueError('stages must be a list of stage objects')
    if any(x.get('phase') not in ('build','backup','flash','verify') for x in definitions):
        raise ValueError('Unknown stage phase')
    stages=[x for x in definitions if x.get('phase') in phases]
    if not stages: raise ValueError('No configured stages for '+mode)
    if mode=='verify' and not any(x['phase']=='verify' for x in stages):
        raise ValueError('Verify mode needs an actual verification stage')
    if mode=='deploy':
        if not allow_flash: raise ValueError('Deploy requires --allow-flash')
        order=[x['phase'] for x in stages]
        if not all(x in order for x in ('build','backup','flash','verify')):
            raise ValueError('Deploy needs build, backup, flash and verify stages')
        ranks=[('build','backup','flash','verify').index(x) for x in order]
        if ranks!=sorted(ranks):
            raise ValueError('Every deploy stage must follow build -> backup -> flash -> verify order')
    for stage in stages:
        name=stage.get('name','')
        if not isinstance(name,str) or not name or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_' for c in name):
            raise ValueError('Invalid stage name')
        if type(stage.get('touches_hardware',False)) is not bool:
            raise ValueError('touches_hardware must be boolean')
        timeout=stage.get('timeout_s',180)
        if type(timeout) is not int or not 1<=timeout<=3600:
            raise ValueError('timeout_s must be an integer in 1..3600')
        argv=stage.get('argv')
        if not isinstance(argv,list) or not argv or not all(isinstance(a,str) and a for a in argv):
            raise ValueError('Stage argv must be a nonempty string list')
        if stage['phase']!='build' and not stage.get('result'):
            raise ValueError('Hardware/verification stages require a result JSON')
        touches=stage.get('touches_hardware',False) or stage['phase'] in ('backup','flash')
        if touches:
            h=profile.get('hardware',{})
            if not isinstance(h,dict): raise ValueError('hardware must be an object')
            if not hardware: raise ValueError('Hardware stage requires --hardware')
            if not profile.get('mcu') or h.get('confirmed') is not True or not h.get('connection_id'):
                raise ValueError('Confirm current project MCU and connection identity first')
    if mode=='verify':
        order=[x['phase'] for x in stages]
        if order!=sorted(order,key=('build','verify').index):
            raise ValueError('Verify stages must follow build stages')
    if len({s['name'] for s in stages})!=len(stages): raise ValueError('Duplicate stage names')
    return stages

def signature(path):
    if not path.exists(): return None
    stat=path.stat(); return stat.st_mtime_ns,stat.st_size

def execute_stage(root,stage,run_dir):
    root=Path(root).resolve(); run_dir=Path(run_dir); run_dir.mkdir(parents=True,exist_ok=True)
    cwd=inside(root,stage.get('cwd','.'))
    artifact=inside(root,stage['result']) if stage.get('result') else None
    result={'name':stage['name'],'phase':stage['phase'],'status':'failed'}
    start=time.monotonic(); output=b''
    try:
        timeout=int(stage.get('timeout_s',180))
        if not 1<=timeout<=3600: raise ValueError('timeout_s must be 1..3600')
        if artifact and artifact.exists():
            shutil.copyfile(artifact,run_dir/(stage['name']+'-previous-result.json'))
            artifact.unlink()
        child=subprocess.run(stage['argv'],cwd=cwd,stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT,timeout=timeout)
        output=child.stdout; result['exit_code']=child.returncode
        if artifact:
            if signature(artifact) is None:
                raise ValueError('No fresh stage result; old success is not evidence')
            target=run_dir/(stage['name']+'-result.json'); shutil.copyfile(artifact,target)
            result['artifact']=str(target)
            payload=json.loads(target.read_text(encoding='utf-8'))
            if not isinstance(payload,dict): raise ValueError('Stage result JSON must be an object')
            result['payload']=payload
            if payload.get('status')!='passed': raise ValueError(payload.get('error','Business verification failed'))
        if child.returncode!=0: raise ValueError('Child process returned failure')
        result['status']='passed'
    except subprocess.TimeoutExpired as exc:
        output=exc.output or b''; result.update(exit_code=124,error='Stage timed out')
    except (OSError,ValueError) as exc:
        result.setdefault('exit_code',1); result['error']=str(exc)
    finally:
        log=run_dir/(stage['name']+'.log'); log.write_bytes(output)
        result.update(log=str(log),duration_s=round(time.monotonic()-start,3))
    return result

def validate_backup(root,payload,profile=None):
    path=inside(Path(root).resolve(),payload.get('backup_path',''))
    if not path.is_file() or path.stat().st_size==0: raise ValueError('Backup file missing or empty')
    if digest(path)!=payload.get('backup_sha256'): raise ValueError('Backup SHA256 mismatch')
    if profile is not None:
        if payload.get('mcu')!=profile['mcu'] or payload.get('connection_id')!=profile['hardware']['connection_id']:
            raise ValueError('Backup target identity does not match current project')

def preflight(root,stages):
    root=Path(root).resolve()
    outputs=set()
    reserved = {root / directory / name for directory in ('.mcu-agent', '.stm32-agent')
                for name in ('project.json', 'run.lock', 'latest.json')}
    for stage in stages:
        cwd=inside(root,stage.get('cwd','.'))
        if not cwd.is_dir(): raise ValueError('Stage cwd is not a directory: '+str(cwd))
        if stage.get('result'):
            target=inside(root,stage['result'])
            if target == root or target in reserved or (target.exists() and not target.is_file()):
                raise ValueError('Invalid result file: '+str(target))
            if target in outputs: raise ValueError('Stages must have distinct result paths')
            outputs.add(target)


def run_pipeline(root,profile,mode,hardware,allow_flash):
    root=Path(root).resolve()
    stages=select_stages(profile,mode,hardware,allow_flash)
    preflight(root,stages)
    state=state_directory(root)
    lock=state/'run.lock'
    lock.parent.mkdir(parents=True,exist_ok=True)
    try:
        handle=lock.open('x',encoding='utf-8')
    except FileExistsError:
        raise ValueError('Project workflow is locked; inspect the active run before removing a stale lock')
    try:
        with handle:
            handle.write(datetime.now(timezone.utc).isoformat())
        return _run_pipeline(root,profile,mode,hardware,allow_flash,state)
    finally:
        lock.unlink()


def _run_pipeline(root,profile,mode,hardware,allow_flash,state):
    stages=select_stages(profile,mode,hardware,allow_flash)
    run_dir=state/'runs'/datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    report={'status':'started','mode':mode,'mcu':profile.get('mcu'),'stages':[],
            'started_utc':datetime.now(timezone.utc).isoformat(),'report_path':str(run_dir/'REPORT.md')}
    backup=None
    write_json(run_dir/'profile.json',profile)
    try:
        for stage in stages:
            if stage['phase']=='flash':
                if backup is None: raise ValueError('No successful backup before flash')
                validate_backup(root,backup,profile)
            result=execute_stage(root,stage,run_dir); report['stages'].append(result)
            if result['status']!='passed': raise ValueError('Stage failed: '+stage['name'])
            if stage['phase']=='backup':
                validate_backup(root,result['payload'],profile); backup=result['payload']
        report['status']='passed'
    except (OSError,ValueError) as exc: report.update(status='failed',error=str(exc))
    finally:
        write_json(run_dir/'summary.json',report)
        write_json(state/'latest.json',report)
        lines=['# MCU project workflow report','',f"Status: **{report['status']}**",'',
               '| Stage | Phase | Result | Seconds |','|---|---|---|---:|']
        for s in report['stages']: lines.append(f"| {s['name']} | {s['phase']} | {s['status']} | {s['duration_s']} |")
        if report.get('error'): lines+=['',report['error']]
        lines+=['','Results cover configured checks only; do not imply unmeasured functions or ERC/DRC passed.']
        (run_dir/'REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=('init','check','run')); p.add_argument('--project',required=True)
    p.add_argument('--mcu'); p.add_argument('--input',action='append',default=[])
    scope=p.add_mutually_exclusive_group()
    scope.add_argument('--include-eda',action='store_true',help='Initialize firmware and EDA deliverables')
    scope.add_argument('--eda-only',action='store_true',help='Initialize schematic and PCB deliverables only')
    p.add_argument('--mode',choices=('build','verify','deploy'),default='build')
    p.add_argument('--hardware',action='store_true'); p.add_argument('--allow-flash',action='store_true')
    a=p.parse_args(); root=Path(a.project).resolve()
    try:
        if a.action=='init': report=initialize(root,a.mcu,a.input,a.include_eda,eda_only=a.eda_only)
        else:
            profile=json.loads((state_directory(root)/'project.json').read_text(encoding='utf-8-sig'))
            if not isinstance(profile,dict): raise ValueError('Project profile must be an object')
            if profile.get('schema_version')!=1: raise ValueError('Unsupported project profile schema')
            if Path(profile['project_root']).resolve()!=root: raise ValueError('Profile belongs to another project path')
            if a.action=='check':
                stages=select_stages(profile,a.mode,a.hardware,a.allow_flash)
                preflight(root,stages)
                report={'status':'configured','stage_names':[x['name'] for x in stages],
                        'note':'Static configuration check; no hardware/EDA acceptance claimed'}
            else: report=run_pipeline(root,profile,a.mode,a.hardware,a.allow_flash)
        print(json.dumps(report,ensure_ascii=True,indent=2))
        return 1 if report.get('status')=='failed' else 0
    except (OSError,ValueError,KeyError) as exc:
        print(json.dumps({'status':'blocked','error':str(exc)},ensure_ascii=True)); return 2

if __name__=='__main__': sys.exit(main())
