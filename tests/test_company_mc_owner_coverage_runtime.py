import hashlib
from pathlib import Path
import os
import plistlib
import tempfile
import unittest
from unittest.mock import patch
from dataclasses import replace
from tools import company_mc_owner_coverage_runtime as r

H=lambda x:hashlib.sha256(x).hexdigest()

class CurrentRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        base=Path(self.temp.name).resolve()
        self.uid=os.geteuid() or 501
        self.pid=63535;self.started='Wed Dec 30 21:47:12 2026'
        paths=[]
        for key in ('manifest','independent','authorization','base','historical','positive'):
            p=base/key;b=key.encode();p.write_bytes(b);p.chmod(0o600);paths.append((p,H(b)))
        self.argv=('/native/python','-I','-B','/approved/launcher.py','--serve-active',paths[0][1],paths[2][1],paths[1][1])
        self.plist=base/(r.LABEL+'.plist');self.dir=base/'base-dir'
        self.plist.write_bytes(plistlib.dumps({'Label':r.LABEL,'ProgramArguments':self.argv,'WorkingDirectory':str(self.dir)}));self.plist.chmod(0o600)
        self.expected=r.ApprovedRegistration(self.uid,self.plist,H(self.plist.read_bytes()),self.argv,self.dir,*[x[1] for x in paths],tuple(paths))
    def text(self,pid=None):
        pid=pid or self.pid;e=self.expected
        return '\n'.join([f'gui/{e.uid}/{r.LABEL} = {{','\tactive count = 1','\tpath = '+str(e.plist_path),'\ttype = LaunchAgent','\tstate = running','\tprogram = '+e.argv[0],'\targuments = {',*[f'\t\t{a}' for a in e.argv],'\t}','\tworking directory = '+str(e.working_directory),f'\tpid = {pid}','\tresource = {','\t\tstate = active','\t\tactive count = 2','\t}','}'])
    def read(self,path,pin,uid):
        raw=path.read_bytes();r.need(uid==self.uid and H(raw)==pin);return raw
    def native(self,**kwargs):
        inputs=dict(read=self.read,launchctl=lambda uid:self.text(),process=lambda pid:(self.started,self.uid),own_pid=self.pid,own_uid=self.uid);inputs.update(kwargs)
        return r._observe(self.expected,**inputs)
    def stub(self,pid=None,started=None):
        return patch.multiple(r,exact_private=self.read,_launchctl=lambda _:self.text(pid),_process=lambda _:(started or self.started,self.uid))
    def capture(self):
        with self.stub(),patch.object(r.os,'getpid',return_value=self.pid),patch.object(r.os,'geteuid',return_value=self.uid):
            return r.capture_current_registration(self.expected)
    def test_valid_nested_state(self):
        self.assertEqual(self.native(),(self.pid,self.started))
    def test_restart_new_process_auto_observes(self):
        old=self.capture();self.pid+=1;self.started='Wed Dec 30 21:50:30 2026';new=self.capture()
        self.assertNotEqual(old.pid,new.pid);self.assertEqual(old.approved,new.approved)
        with self.stub(),patch.object(r.os,'getpid',return_value=self.pid),patch.object(r.os,'geteuid',return_value=self.uid):
            self.assertTrue(new.verify())
            with self.assertRaises(r.RegistrationRejected):old.verify()
    def test_historical_pin_mismatch(self):
        cur=self.capture()
        with self.assertRaises(r.RegistrationRejected):cur.verify_for_positive19(base_admission_sha256='f'*64,historical_final_sha256=self.expected.historical_final_sha256,historical_positive19_sha256=self.expected.historical_positive19_sha256)
    def test_wrong_pid(self):
        with self.assertRaises(r.RegistrationRejected):self.native(own_pid=self.pid+1)
    def test_wrong_uid(self):
        with self.assertRaises(r.RegistrationRejected):self.native(own_uid=self.uid+1)
    def test_pid_race(self):
        texts=iter((self.text(),self.text(self.pid+1)))
        with self.assertRaises(r.RegistrationRejected):self.native(launchctl=lambda _:next(texts))
    def test_start_race(self):
        states=iter(((self.started,self.uid),('different',self.uid)))
        with self.assertRaises(r.RegistrationRejected):self.native(process=lambda _:next(states))
    def test_bad_registration(self):
        for old,new in [('state = running','state = waiting'),('type = LaunchAgent','type = LaunchDaemon'),('\tpid = ','\t\tpid = '),('\t-I','\t-X'),('\tactive count = 1','\tactive count = 2'),('gui/','user/'),('working directory = ','working directory = /wrong/'),('program = ','program = /wrong/'),('\targuments = {','\targuments = {\n\targuments = {'),('\tstate = running','\tstate = running\n\tstate = running')]:
            with self.subTest(new=new),self.assertRaises(r.RegistrationRejected):r.parse_registration(self.text().replace(old,new,1),self.expected)
    def test_modified_plist(self):
        self.plist.write_bytes(self.plist.read_bytes()+b' ')
        with self.assertRaises(r.RegistrationRejected):self.native()
    def test_modified_authority(self):
        self.expected.artifacts[2][0].write_text('changed')
        with self.assertRaises(r.RegistrationRejected):self.native()
    def test_missing_historical_authority(self):
        with self.assertRaises(r.RegistrationRejected):replace(self.expected,artifacts=self.expected.artifacts[:-1])
    def test_wrong_manifest_argv(self):
        with self.assertRaises(r.RegistrationRejected):replace(self.expected,manifest_sha256='f'*64)
    def test_symlink_and_hardlink_rejected(self):
        f=self.expected.artifacts[0][0];pin=H(f.read_bytes());uid=os.geteuid()
        self.assertEqual(r.exact_private(f,pin,uid),f.read_bytes())
        l=f.with_name('link');l.symlink_to(f)
        with self.assertRaises(r.RegistrationRejected):r.exact_private(l,pin,uid)
        l.unlink();os.link(f,l)
        with self.assertRaises(r.RegistrationRejected):r.exact_private(f,pin,uid)
    def test_permissive_mode_rejected(self):
        f,pin=self.expected.artifacts[0];f.chmod(0o644)
        with self.assertRaises(r.RegistrationRejected):r.exact_private(f,pin,os.geteuid())
    def test_native_command_error_safe(self):
        import subprocess
        with patch.object(r,'_observe',side_effect=subprocess.CalledProcessError(113,['launchctl'])):
            with self.assertRaises(r.RegistrationRejected):r.capture_current_registration(self.expected)

    def test_repeated_callback_requires_same_own_identity_and_exact_artifacts(self):
        cur=self.capture();e=self.expected
        scope=dict(base_admission_sha256=e.base_admission_sha256,historical_final_sha256=e.historical_final_sha256,historical_positive19_sha256=e.historical_positive19_sha256,full=False)
        with self.stub(),patch.object(r.os,'getpid',return_value=self.pid),patch.object(r.os,'geteuid',return_value=self.uid):
            self.assertTrue(cur.verify_for_positive19(**scope))
            e.artifacts[2][0].write_text('changed')
            with self.assertRaises(r.RegistrationRejected):cur.verify_for_positive19(**scope)
        with self.stub(),patch.object(r.os,'getpid',return_value=self.pid+1),patch.object(r.os,'geteuid',return_value=self.uid):
            with self.assertRaises(r.RegistrationRejected):cur.verify_for_positive19(**scope)
