import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import sys
import unittest
from unittest.mock import patch

spec=importlib.util.spec_from_file_location('workflow',Path(__file__).parents[1]/'scripts/workflow.py')
w=importlib.util.module_from_spec(spec)
spec.loader.exec_module(w)

class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)

    def test_initialization_preserves_evidence_and_never_reuses_lab_identity(self):
        source=self.root/'report.txt'; source.write_text('STM32F407, UART logs',encoding='utf-8')
        p=w.initialize(self.root,'STM32F407VGT6',[str(source)],True)
        self.assertEqual(p['mcu'],'STM32F407VGT6')
        self.assertEqual(p['sources'][0]['sha256'],hashlib.sha256(source.read_bytes()).hexdigest())
        self.assertFalse(p['hardware']['confirmed'])
        self.assertIsNone(p['hardware']['connection_id'])
        self.assertEqual(p['stages'],[])
        self.assertIsNone(p['eda']['project_path'])

    def test_reinitialization_does_not_overwrite_project(self):
        w.initialize(self.root,'STM32F407VGT6',[],False)
        with self.assertRaises(FileExistsError): w.initialize(self.root,'STM32F103C8T6',[],False)

    def test_hardware_requires_project_identity_and_runtime_flag(self):
        p={'mcu':'STM32F407VGT6','hardware':{'confirmed':False,'connection_id':None},
           'stages':[{'name':'verify','phase':'verify','argv':['python','test.py'],
                      'touches_hardware':True,'result':'result.json'}]}
        with self.assertRaises(ValueError): w.select_stages(p,'verify',True,False)
        p['hardware']={'confirmed':True,'connection_id':'new-probe'}
        with self.assertRaises(ValueError): w.select_stages(p,'verify',False,False)

    def test_deploy_requires_explicit_flag_and_backup_phase(self):
        p={'mcu':'STM32F407VGT6','hardware':{'confirmed':True,'connection_id':'new-probe'},
           'stages':[{'name':x,'phase':x,'argv':['tool'], 'touches_hardware':True,'result':x+'.json'} for x in ('flash','verify')]}
        with self.assertRaises(ValueError): w.select_stages(p,'deploy',True,False)
        with self.assertRaises(ValueError): w.select_stages(p,'deploy',True,True)

    def test_old_passed_report_cannot_pass_new_stage(self):
        (self.root/'result.json').write_text('{"status":"passed"}')
        stage={'name':'verify','phase':'verify','argv':['tool'],'result':'result.json'}
        with patch.object(w.subprocess,'run',return_value=subprocess.CompletedProcess([],0,b'')):
            r=w.execute_stage(self.root,stage,self.root/'run')
        self.assertEqual(r['status'],'failed')

    def test_flash_after_verification_is_rejected(self):
        p={'mcu':'STM32F407VGT6','hardware':{'confirmed':True,'connection_id':'new-probe'},
           'stages':[{'name':str(i),'phase':phase,'argv':['tool'],'touches_hardware':True,
                      'result':str(i)+'.json'} for i,phase in enumerate(('build','backup','flash','verify','flash'))]}
        with self.assertRaises(ValueError): w.select_stages(p,'deploy',True,True)

    def test_deploy_without_build_is_rejected(self):
        p={'mcu':'STM32F407VGT6','hardware':{'confirmed':True,'connection_id':'new-probe'},
           'stages':[{'name':phase,'phase':phase,'argv':['tool'],'result':phase+'.json'} for phase in ('backup','flash','verify')]}
        with self.assertRaises(ValueError): w.select_stages(p,'deploy',True,True)

    def test_non_object_result_becomes_failed_report(self):
        stage={'name':'verify','phase':'verify','argv':['tool'],'result':'result.json'}
        def child(*args,**kwargs):
            (self.root/'result.json').write_text('[]')
            return subprocess.CompletedProcess([],0,b'')
        with patch.object(w.subprocess,'run',side_effect=child):
            r=w.execute_stage(self.root,stage,self.root/'run')
        self.assertEqual(r['status'],'failed')

    def test_valid_deploy_order_is_accepted(self):
        p={'mcu':'STM32F407VGT6','hardware':{'confirmed':True,'connection_id':'new-probe'},
           'stages':[{'name':phase,'phase':phase,'argv':['tool'],'result':phase+'.json'} for phase in ('build','backup','flash','verify')]}
        self.assertEqual(len(w.select_stages(p,'deploy',True,True)),4)

    def test_backup_hash_mismatch_is_rejected(self):
        f=self.root/'backup.bin'; f.write_bytes(b'actual')
        with self.assertRaises(ValueError):
            w.validate_backup(self.root,{'backup_path':str(f),'backup_sha256':'0'*64})

    def test_backup_from_another_connection_is_rejected(self):
        f=self.root/'backup.bin'; f.write_bytes(b'actual')
        payload={'backup_path':str(f),'backup_sha256':hashlib.sha256(f.read_bytes()).hexdigest(),
                 'mcu':'STM32F407VGT6','connection_id':'old-probe'}
        profile={'mcu':'STM32F407VGT6','hardware':{'connection_id':'new-probe'}}
        with self.assertRaises(ValueError): w.validate_backup(self.root,payload,profile)

    def test_nonzero_exit_cannot_be_hidden_by_passed_json(self):
        stage={'name':'verify','phase':'verify','argv':['tool'],'result':'result.json'}
        def child(*args,**kwargs):
            (self.root/'result.json').write_text('{"status":"passed"}')
            return subprocess.CompletedProcess([],7,b'failed')
        with patch.object(w.subprocess,'run',side_effect=child):
            r=w.execute_stage(self.root,stage,self.root/'run')
        self.assertEqual(r['status'],'failed')
        self.assertEqual(r['exit_code'],7)

class RunnerIntegrationTests(unittest.TestCase):
    setUp=WorkflowTests.setUp
    def stage(self,name='build',code='print("built")',**kw):
        return dict(name=name,phase='build',argv=[sys.executable,'-c',code],**kw)

    def test_real_process_and_report(self):
        r=w.run_pipeline(self.root,{'stages':[self.stage()]},'build',False,False)
        self.assertEqual(r['status'],'passed')
        self.assertIn('built',Path(r['stages'][0]['log']).read_text())
        self.assertTrue((self.root/'.mcu-agent/latest.json').is_file())
        self.assertFalse((self.root/'.mcu-agent/run.lock').exists())

    def test_bad_later_path_prevents_all_commands(self):
        p={'stages':[self.stage(),self.stage('later',cwd='../outside')]}
        with patch.object(w.subprocess,'run') as process:
            with self.assertRaises(ValueError): w.run_pipeline(self.root,p,'build',False,False)
            process.assert_not_called()

    def test_active_project_lock_blocks_commands(self):
        lock=self.root/'.stm32-agent/run.lock'; lock.parent.mkdir(); lock.write_text('active')
        with patch.object(w.subprocess,'run') as process:
            with self.assertRaises(ValueError): w.run_pipeline(self.root,{'stages':[self.stage()]},'build',False,False)
            process.assert_not_called()
        self.assertEqual(lock.read_text(),'active')

    def test_real_failure_stops_following_stage(self):
        p={'stages':[self.stage(code='raise SystemExit(7)'),self.stage('later')]}
        r=w.run_pipeline(self.root,p,'build',False,False)
        self.assertEqual(r['status'],'failed'); self.assertEqual(len(r['stages']),1)
        self.assertFalse((self.root/'.mcu-agent/run.lock').exists())

    def test_result_recreated_with_identical_metadata_is_fresh(self):
        f=self.root/'result.json'; f.write_text('{"status":"passed"}')
        stamp=f.stat().st_mtime_ns
        code="import pathlib,os; p=pathlib.Path('result.json'); p.write_text("+repr(json.dumps({"status":"passed"}))+ "); os.utime(p,ns=("+str(stamp)+","+str(stamp)+"))"
        r=w.execute_stage(self.root,self.stage(code=code,result='result.json'),self.root/'run')
        self.assertEqual(r['status'],'passed')
        self.assertTrue((self.root/'run/build-previous-result.json').exists())

    def test_invalid_timeout_rejected_before_execution(self):
        for value in (True,0,1.2,'60',None):
            with self.subTest(value=value),self.assertRaises(ValueError):
                w.select_stages({'stages':[self.stage(timeout_s=value)]},'build',False,False)

    def test_verify_cannot_build_after_acceptance(self):
        p={'stages':[dict(name='verify',phase='verify',argv=['tool'],result='verify.json'),self.stage()]}
        with self.assertRaises(ValueError): w.select_stages(p,'verify',False,False)

    def test_shared_result_paths_are_rejected(self):
        with self.assertRaises(ValueError):
            w.preflight(self.root,[self.stage(result='result.json'),self.stage('other',result='result.json')])

    def test_multifamily_cli_build_uses_project_adapter(self):
        script = Path(w.__file__)
        for chip in ('ESP32-S3', 'RP2040', 'ATmega328P'):
            with self.subTest(chip=chip):
                root = self.root / chip
                base = [sys.executable, str(script)]
                subprocess.run(base + ['init', '--project', str(root), '--mcu', chip], check=True, capture_output=True)
                profile = root / '.mcu-agent' / 'project.json'
                data = json.loads(profile.read_text())
                self.assertEqual(data['mcu'], chip)
                self.assertEqual(data['stages'], [])
                data['stages'] = [self.stage()]
                w.write_json(profile, data)
                for action in ('check', 'run'):
                    subprocess.run(base + [action, '--project', str(root)], check=True, capture_output=True)
                summary = json.loads((profile.parent / 'latest.json').read_text())
                self.assertEqual((summary['mcu'], summary['status']), (chip, 'passed'))

    def test_eda_only_profile_needs_no_mcu_or_firmware_target(self):
        result = subprocess.run([sys.executable, str(Path(w.__file__)), 'init', '--project',
                                 str(self.root), '--eda-only'], capture_output=True, check=True)
        profile = json.loads(result.stdout)
        self.assertEqual(profile['requested_deliverables'], ['schematic', 'pcb'])
        self.assertIsNone(profile['mcu'])
        self.assertEqual(profile['stages'], [])

    def test_legacy_run_keeps_lock_and_reports_in_same_directory(self):
        legacy = self.root / '.stm32-agent'
        legacy.mkdir()
        profile = w.initialize(self.root, 'STM32F407VGT6', [], False)
        profile['stages'] = [self.stage()]
        w.write_json(legacy / 'project.json', profile)
        subprocess.run([sys.executable, str(Path(w.__file__)), 'run', '--project', str(self.root)],
                       check=True, capture_output=True)
        self.assertTrue((legacy / 'latest.json').is_file())
        self.assertFalse((self.root / '.mcu-agent').exists())
        with self.assertRaises(FileExistsError):
            w.initialize(self.root, 'ESP32-S3', [], False)

    def test_conflicting_profiles_stop_before_running(self):
        for name in ('.stm32-agent', '.mcu-agent'):
            w.write_json(self.root / name / 'project.json', {})
        with patch.object(w.subprocess, 'run') as process, self.assertRaises(ValueError):
            w.run_pipeline(self.root, {'stages': [self.stage()]}, 'build', False, False)
        process.assert_not_called()

    def test_result_cannot_overwrite_state_or_remove_active_lock(self):
        for name in ('.stm32-agent', '.mcu-agent'):
            for filename in ('project.json', 'latest.json', 'run.lock'):
                with self.subTest(name=name, filename=filename), self.assertRaises(ValueError):
                    w.preflight(self.root, [self.stage(result=f'{name}/{filename}')])

if __name__=='__main__': unittest.main()
