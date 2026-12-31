"""Reconciled fixed readers coexist with finite coverage; synthetic data only."""
import tempfile,unittest
from pathlib import Path
from datetime import timedelta
from unittest.mock import patch
from tests.test_company_mc_owner_repository_presence import project_fixture,presence_fixture,T,wire,pin
from tests.test_company_mc_owner_calculator_archive import archive,LABEL
from tests.test_company_mc_dtr_active_shortlist import wire as dtr_wire,parse,row
from tools.company_mc_owner_server import config_from,read_owner_body

class RepositoryFiniteIntegration(unittest.TestCase):
    def test_exact_pinned_optional_sources_and_finite_coexist(self):
        p=project_fixture();p['rows'][0]['label']=LABEL
        v=presence_fixture(p)
        next(x for x in v['rows'] if x['label']==LABEL).update(source_basis='HELD_REFERENCE',next_read_route='HELD_REFERENCE_ONLY')
        obs=T-timedelta(minutes=1)
        d,b=dtr_wire([row(published_utc=(obs-timedelta(days=2)).isoformat(),deadline_utc=(obs+timedelta(days=3)).isoformat())],at=obs)
        f={'state':'DATED_ONLY','observed_at_utc':obs.isoformat(),'coverage':{'verified':2,'pending':1,'missing':13,'documents':14},'archive':parse(d,b,T)}
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve();root.chmod(0o700)
            def put(name,raw):
                q=root/name;q.write_bytes(raw);q.chmod(0o600);return pin(raw)
            project_pin=put('owner-amc-projects.json',wire(p))
            repository_pin=put('owner-amc-repository-presence.json',wire(v))
            calculator_pin=put('owner-amc-calculator-archive-summary.json',wire(archive()))
            finite_pin=put('owner-amc-dtr-finite-policy.json',wire({'fixture':True}))
            config={'schema':'company.mc.owner-server-config/1','host':'owner.test.ts.net:9446','owner_login_sha256':'a'*64,
                    'listen_port':18882,'data_directory':str(root),'project_sha256':project_pin,'awm_child_url':'https://owner.test.ts.net:9445/',
                    'project_repository_presence_sha256':repository_pin,'project_calculator_archive_sha256':calculator_pin,'dtr_finite_policy_sha256':finite_pin}
            put('owner-amc-config.json',wire(config));self.assertEqual(config_from(root),config)
            with patch('tools.company_mc_dtr_finite.read_finite',return_value=f) as reader:
                h=read_owner_body(config,T).decode()
                self.assertIn('23/23 подтверждено',h);self.assertIn('Архив проекта сохранён',h)
                self.assertIn('Текущий канонический источник не установлен',h)
                self.assertIn('data-amc-finite-observation="dated"',h);self.assertIn('2/16 групп',h)
                self.assertIn('id="amc-project-review-index"',h);self.assertIn('Закупки · Сионика',h)
                put('owner-amc-calculator-archive-summary.json',wire(archive())+b' ')
                h=read_owner_body(config,T).decode();self.assertIn('23/23 подтверждено',h)
                self.assertNotIn('Архив проекта сохранён',h);self.assertIn('Дополнительная датированная проверка архива не подтверждена',h)
                put('owner-amc-repository-presence.json',wire(v)+b' ')
                h=read_owner_body(config,T).decode();self.assertIn('сверка связей с репозиториями не подтверждена',h)
                self.assertNotIn('23/23 подтверждено',h);self.assertIn('2/16 групп',h)
                self.assertEqual(reader.call_count,3)

if __name__=='__main__':unittest.main()
