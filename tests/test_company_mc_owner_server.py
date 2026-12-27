import hashlib,io,json,os,tempfile,unittest
from email.message import Message
from pathlib import Path
from unittest.mock import patch
from datetime import datetime,timezone,timedelta
from tools import company_mc_owner_server as S
from tools.company_mc_owner_tender_snapshot import write_tender_inputs
from tests.test_company_mc_owner_tenders_view import dtr,T

class PrivateAMC(unittest.TestCase):
 def setUp(self):
    self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
    self.d=Path(self.tmp.name).resolve();self.d.chmod(0o700)
    self.host='owner.test.ts.net:9446';self.login='owner@test.invalid'
    self.config={'schema':'company.mc.owner-server-config/1','host':self.host,
       'owner_login_sha256':hashlib.sha256(self.login.encode()).hexdigest(),'listen_port':18882,
       'data_directory':str(self.d),'project_sha256':'a'*64,'awm_child_url':'https://owner.test.ts.net:9445/'}
 def invoke(self,path='/',method='GET',auth=None,host=None):
    if auth is None:auth=[self.login]
    h=object.__new__(S.handler_for(self.config));h.path=path;h.command=method;h.wfile=io.BytesIO()
    h.headers=Message();h.headers['Host']=self.host if host is None else host
    for v in auth:h.headers['Tailscale-User-Login']=v
    q={};h.send_response=lambda c:q.update(code=c);h.send_header=lambda k,v:q.update({k:v});h.end_headers=lambda:None
    getattr(h,'do_'+method)()
    return q,h.wfile.getvalue()
 def test_auth_before_data_and_only_root(self):
    with patch.object(S,'read_owner_body',return_value=b'private') as reader:
      for kw in (dict(auth=[]),dict(auth=['wrong']),dict(auth=[self.login,self.login]),dict(host='wrong')):
          h,b=self.invoke(**kw);self.assertEqual(h['code'],403);reader.assert_not_called()
      h,b=self.invoke('/report');self.assertEqual(h['code'],404);reader.assert_not_called()
      h,b=self.invoke(method='HEAD');self.assertEqual((h['code'],b),(200,b''));reader.assert_not_called()
      h,b=self.invoke(method='POST');self.assertEqual(h['code'],405);reader.assert_not_called()
      h,b=self.invoke();self.assertEqual((h['code'],b),(200,b'private'))
      self.assertEqual(h['Cache-Control'],'no-store');self.assertIn("script-src 'none'",h['Content-Security-Policy'])
      reader.assert_called_once()
 def test_config_custody_and_no_external_child(self):
    p=self.d/'owner-amc-config.json';p.write_text(json.dumps(self.config));p.chmod(0o600)
    self.assertEqual(S.config_from(self.d),self.config)
    p.chmod(0o644)
    with self.assertRaises(ValueError):S.config_from(self.d)
    p.chmod(0o600);os.link(p,self.d/'alias')
    with self.assertRaises(ValueError):S.config_from(self.d)
 def test_atomic_tender_publication_and_unknown_preservation(self):
    target=self.d/'owner-amc-tenders.json'
    self.assertEqual(write_tender_inputs(self.d,{'dtr_receipt':dtr()},T),'WRITTEN')
    old=target.read_bytes();self.assertEqual(write_tender_inputs(self.d,{'dtr_receipt':dtr()},T+timedelta(minutes=1)),'UNCHANGED')
    self.assertEqual(old,target.read_bytes())
    bad=dtr();bad['reader_sha256']='b'*64
    with self.assertRaises(ValueError):write_tender_inputs(self.d,{'dtr_receipt':bad},T+timedelta(minutes=2))
    self.assertEqual(old,target.read_bytes())
    self.assertEqual(write_tender_inputs(self.d,{},T+timedelta(minutes=2)),'WRITTEN')
    self.assertEqual(S.read_fixed(self.d,'owner-amc-tenders.json')['inputs'],{})

 def test_source_clock_regression_and_same_generation_conflict(self):
    from tests.test_company_mc_owner_tenders_view import z
    old=dtr();new=dtr();new["observed_at_utc"]=z(T+timedelta(minutes=5))
    for row in new["snapshots"].values():row["minutes_since_last_record_change"]+=5
    self.assertEqual(write_tender_inputs(self.d,{"dtr_receipt":new},T+timedelta(minutes=5)),"WRITTEN")
    before=(self.d/"owner-amc-tenders.json").read_bytes()
    with self.assertRaises(ValueError):write_tender_inputs(self.d,{"dtr_receipt":old},T+timedelta(minutes=6))
    self.assertEqual(before,(self.d/"owner-amc-tenders.json").read_bytes())
    with self.assertRaises(ValueError):write_tender_inputs(self.d,{},T+timedelta(minutes=5))
    self.assertEqual(before,(self.d/"owner-amc-tenders.json").read_bytes())
