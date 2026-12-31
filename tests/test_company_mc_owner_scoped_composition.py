"""Normal owner-config entry point; synthetic archive and receipts only."""
from datetime import timedelta
import json,subprocess,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from tests.test_company_mc_owner_sources_view import fixture,build,wire,pin
from tests import test_company_mc_dtr_partial_attempt as progress
from tools import company_mc_dtr_partial_attempt as p
from tools import company_mc_dtr_scoped_read as scoped
from tools.company_mc_owner_server import config_from,read_owner_body

class ScopedComposition(unittest.TestCase):
    def test_separate_pins_preserve_metadata_sionika_and_finite(self):
        a=progress.archive();r=progress.receipt(a);old=p.canonical(r);final=p.canonical(progress.completed(progress.admitted(r)))
        now=progress.T+timedelta(minutes=40)
        with tempfile.TemporaryDirectory() as t:
            root=Path(t).resolve();root.chmod(0o700)
            def put(name,body):
                q=root/name;q.write_bytes(body);q.chmod(0o600);return pin(body)
            ppin=put('owner-amc-projects.json',wire(build(*fixture())))
            pol=wire({'schema':scoped.SCHEMA,'original_sha256':put(scoped.ORIGINAL,old),'continuation_sha256':put(scoped.CONTINUATION,final)})
            cfg={'schema':'company.mc.owner-server-config/1','host':'owner.test.ts.net:9446','owner_login_sha256':'a'*64,'listen_port':18882,'data_directory':str(root),'project_sha256':ppin,'awm_child_url':'https://owner.test.ts.net:9445/','dtr_scoped_policy_sha256':put(scoped.POLICY,pol)}
            # A shape-valid but unattested projection in cached metadata is never authority.
            meta=wire({'schema':'company.mc.owner-tender-inputs/1','generated_at_utc':progress.T.isoformat(),'inputs':{'dtr_active_export':a,'dtr_partial_attempt':progress.admitted(r)}})
            put('owner-amc-tenders.json',meta);put('owner-amc-config.json',wire(cfg));self.assertEqual(config_from(root),cfg)
            h=read_owner_body(cfg,now).decode();self.assertIn('архивов проверено 8/8',h);self.assertIn('текущий ход не подтверждён',h);self.assertIn('Закупки · Сионика',h)
            self.assertNotIn('архивов проверено 2/8',h);sionika=h.split('<section id="sionika-tenders">')[1]
            off=dict(cfg);off.pop('dtr_scoped_policy_sha256');base=read_owner_body(off,now).decode();self.assertNotIn('архивов проверено 2/8',base);self.assertNotIn('архивов проверено 8/8',base);self.assertEqual(base.split('<section id="sionika-tenders">')[1],sionika)
            put(scoped.CONTINUATION,final+b' ');h=read_owner_body(cfg,now).decode();self.assertIn('Частичная проверка архивов не подтверждена',h);self.assertNotIn('архивов проверено 8/8',h);self.assertEqual(h.split('<section id="sionika-tenders">')[1],sionika)
            put(scoped.CONTINUATION,final);cfg['dtr_finite_policy_sha256']=put('owner-amc-dtr-finite-policy.json',wire({'fixture':True}))
            f={'state':'DATED_ONLY','observed_at_utc':a['observed_at_utc'],'coverage':{'verified':2,'pending':1,'missing':13,'documents':14},'archive':a}
            with patch('tools.company_mc_dtr_finite.read_finite',return_value=f):
                h=read_owner_body(cfg,now).decode();self.assertIn('data-amc-finite-observation="dated"',h);self.assertIn('архивов проверено 8/8',h);self.assertIn('2/16 групп',h);self.assertEqual(h.split('<section id="sionika-tenders">')[1],sionika)
            self.assertEqual((root/'owner-amc-tenders.json').read_bytes(),meta)
            # Ordinary canonical CLI preview with no native service injection.
            cfg.pop('dtr_finite_policy_sha256');put('owner-amc-config.json',wire(cfg))
            proc=subprocess.run([sys.executable,'-B','-m','tools.company_mc_owner_server','--config-dir',str(root)],capture_output=True,text=True,timeout=10,check=True)
            out=json.loads(proc.stdout);self.assertEqual(out['state'],'OWNER_AMC_PREVIEW_VALIDATED');self.assertGreater(out['bytes'],0)
            self.assertEqual((root/'owner-amc-tenders.json').read_bytes(),meta)

if __name__=='__main__':unittest.main()
