"""Native admission boundary fixture; no real database, approval or provider."""
from datetime import datetime,timezone
from email.message import Message
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import hashlib,io,tempfile,unittest
from dataclasses import replace
from tests.test_company_mc_owner_sources_view import fixture,build,wire,pin
from tools import company_mc_owner_coverage_runtime as runtime
from tools import company_mc_owner_analysis_bridge as ab
from tools.company_mc_owner_registry import RegistryConflict
from tools.company_mc_owner_analysis import FieldSpec
from tools.company_mc_owner_registry_bridge import OwnerBinding,OwnerRegistryBridge,LocalTenderPort,LocalContractPort
from tools.company_mc_owner_tender_approvals import OwnerReviewBinding
from tools.company_mc_owner_tender_approval_ipc import UnixTenderApprovalPort
from tools.company_mc_owner_tender_batch_service import OwnerBatchApprovalService,BatchLedger
from tools.company_mc_owner_tender_batch_review import WonReviewScope
from tools.company_mc_owner_service_composition import compose_admitted_handler

class CanonicalComposition(unittest.TestCase):
    def test_native_only_config_scope_and_normal_owner_handler(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t).resolve();root.chmod(0o700);data=root/'data';data.mkdir(mode=0o700);ledger=root/'ledger';ledger.mkdir(mode=0o700)
            def put(path,raw):path.write_bytes(raw);path.chmod(0o600);return (path,pin(raw))
            login='owner@test.invalid';digest=hashlib.sha256(login.encode()).hexdigest();actor='amc-owner:'+digest[:24];clock=lambda:datetime(2026,12,31,12,tzinfo=timezone.utc)
            binding=OwnerBinding('arvectum',actor,digest,'Fixture');principal=SimpleNamespace(organization_id='arvectum',actor_id=actor,role='owner')
            cfg={'schema':'company.mc.owner-server-config/1','host':'owner.test.ts.net:9446','owner_login_sha256':digest,'listen_port':18882,'data_directory':str(data),'project_sha256':put(data/'owner-amc-projects.json',wire(build(*fixture())))[1],'awm_child_url':'https://owner.test.ts.net:9445/'}
            cfg_art=put(data/'owner-amc-config.json',wire(cfg));packet_art=put(root/'fixture-packet',b'synthetic review packet')
            pairs=tuple((f'{n+1:064x}',f'{n+20:064x}') for n in range(4));scope_value={'schema':'amc.exact-won-scope/1','source_packet_sha256':packet_art[1],'request_preimage_pairs':[list(pair) for pair in pairs]}
            scope_art=put(root/'WON-SCOPE-R2.json',wire(scope_value))
            artifacts=tuple(put(root/n,n.encode()) for n in ('manifest','independent','approval','base','final','positive'))
            argv=('/native/python','-I','-B','/native/launch.py','--serve-active',artifacts[0][1],artifacts[2][1],artifacts[1][1]);
            e=runtime.ApprovedRegistration(501,root/(runtime.LABEL+'.plist'),'6'*64,argv,root,*[q[1] for q in artifacts],artifacts+(cfg_art,packet_art,scope_art))
            reg=runtime.CurrentRegistration(e,321,'synthetic',clock())
            def forbidden(*a,**kw):raise RuntimeError('no native domain access in this fixture')
            tender=LocalTenderPort(binding,principal,forbidden,object(),object(),clock,protected_mutations_required=True)
            contracts=LocalContractPort(binding,forbidden,object(),clock);registry=OwnerRegistryBridge(binding,tender,contracts)
            with patch.object(ab,'catalog_specs',return_value=(FieldSpec('economics.nmc','НМЦ','Экономика','MONEY'),)):
                analysis=ab.LocalAnalysisPort(binding=binding,principal=principal,session_factory=forbidden,registry_service=SimpleNamespace(RegisterConflict=RegistryConflict),analysis_service=object(),analysis_schemas=object(),catalog=SimpleNamespace(sha256='c'*64,version='1.1.0'),catalog_raw=b'{"catalog_version":"1.1.0"}',catalog_sha='c'*64,clock=clock,protected_mutations_required=True,coverage_enabled=True,coverage_read_factory=forbidden)
            native_binding=OwnerReviewBinding(digest,actor);approval=UnixTenderApprovalPort(binding=native_binding,socket_path=root/'absent.sock',key_path=root/'absent.key',clock=clock)
            scope=WonReviewScope(packet_art[1],pairs)
            batch=OwnerBatchApprovalService(binding=native_binding,port=approval,registry_port=tender,host=cfg['host'],ledger=BatchLedger(ledger),clock=clock,won_scope=scope)
            kw=dict(registry=registry,analysis=analysis,approval=approval,batch=batch,won_scope_artifact=scope_art[0])
            with patch.object(runtime.CurrentRegistration,'verify',return_value=True) as verify:
                handler=compose_admitted_handler(data,reg,**kw);self.assertEqual(verify.call_count,2)
                def req(path,auth=True,method='GET'):
                    h=object.__new__(handler);h.path=path;h.command=method;h.headers=Message();h.headers['Host']=cfg['host'];h.wfile=io.BytesIO()
                    if auth:h.headers['Tailscale-User-Login']=login
                    st={};h.send_response=lambda code:st.update(code=code);h.send_header=lambda k,v:None;h.end_headers=lambda:None
                    getattr(h,'do_'+method)();return st['code'],h.wfile.getvalue()
                self.assertEqual(req('/',False)[0],403);self.assertEqual(req('/registry',False)[0],403)
                code,body=req('/');self.assertEqual(code,200);self.assertIn(b'amc-project-review-index',body)
                self.assertEqual(req('/registry',True,'HEAD')[0],200);self.assertEqual(req('/registry/analysis',True,'HEAD')[0],200)
                self.assertEqual(req('/tender-approvals/batch')[0],400)
                self.assertEqual(req('/procurement-search')[0],503)
                # Exact native mapping optional; never inferred from owner.
                from dataclasses import asdict
                from tests.test_company_mc_admitted_search_port import wire as page_wire
                from tests.test_company_mc_procurement_search import ROW,page
                from tools.company_mc_admitted_search_port import CatalogChannelBinding,AuthorizedCatalogRead
                from tools.company_mc_procurement_search import CatalogQuery
                mapping={'schema':'amc.catalog-channel-binding/1','owner':asdict(binding),
                         'principal_sha256':'a'*64,'admission_sha256':'b'*64,'admitted_ids':[ROW.id]}
                mapping_art=put(root/'CATALOG-BINDING.json',wire(mapping))
                channel=CatalogChannelBinding.from_admitted_mapping(mapping)
                calls=[]
                def transport(request_id,query):
                    calls.append(query)
                    q=CatalogQuery()
                    return AuthorizedCatalogRead(channel,request_id,query,page_wire(page(q,missing=0,binding=binding)))
                extra=dict(procurement_search_transport=transport,procurement_search_binding_artifact=mapping_art[0])
                with self.assertRaises(runtime.RegistrationRejected):compose_admitted_handler(data,reg,**kw,**extra)
                with self.assertRaises(runtime.RegistrationRejected):compose_admitted_handler(data,reg,**kw,procurement_search_transport=transport)
                cat_reg=replace(reg,approved=replace(e,artifacts=e.artifacts+(mapping_art,)))
                handler=compose_admitted_handler(data,cat_reg,**kw,**extra)
                self.assertEqual(req('/procurement-search',False)[0],403)
                self.assertEqual(calls,[])
                self.assertEqual(req('/procurement-search')[0],200)
                self.assertEqual(len(calls),2)
                bad=put(root/'FOREIGN-CATALOG.json',wire(dict(mapping,owner=asdict(replace(binding,organization_id='sionika')))))
                with self.assertRaises(runtime.RegistrationRejected):compose_admitted_handler(data,replace(reg,approved=replace(e,artifacts=e.artifacts+(bad,))),**kw,**{**extra,'procurement_search_binding_artifact':bad[0]})
                put(mapping_art[0],wire(dict(mapping,admitted_ids=[])))
                with self.assertRaises(runtime.RegistrationRejected):compose_admitted_handler(data,cat_reg,**kw,**extra)
                with self.assertRaises(runtime.RegistrationRejected):compose_admitted_handler(data,replace(reg,approved=replace(e,artifacts=artifacts+(packet_art,scope_art,))),**kw)
                with self.assertRaises(runtime.RegistrationRejected):compose_admitted_handler(data,replace(reg,approved=replace(e,artifacts=artifacts+(cfg_art,scope_art,))),**kw)
                # Same source packet, alternate valid-shaped request/preimage pairs: HOLD.
                batch.won_scope=WonReviewScope(packet_art[1],tuple((f'{n+100:064x}',f'{n+200:064x}') for n in range(4)))
                with self.assertRaises(runtime.RegistrationRejected):compose_admitted_handler(data,reg,**kw)
                batch.won_scope=WonReviewScope(packet_art[1],tuple(reversed(pairs)))
                with self.assertRaises(runtime.RegistrationRejected):compose_admitted_handler(data,reg,**kw)
                batch.won_scope=scope
                with self.assertRaises(runtime.RegistrationRejected):compose_admitted_handler(data,replace(reg,approved=replace(e,artifacts=artifacts+(cfg_art,packet_art))),**kw)
                with self.assertRaises(runtime.RegistrationRejected):compose_admitted_handler(data,reg,**{**kw,'won_scope_artifact':packet_art[0]})
                put(scope_art[0],wire(scope_value)+b' ')
                with self.assertRaises(runtime.RegistrationRejected):compose_admitted_handler(data,reg,**kw)
                put(scope_art[0],wire(scope_value))
                # Independently pinned but foreign packet or malformed/duplicate pairs still cannot authorize.
                for bad in ({**scope_value,'source_packet_sha256':'e'*64},
                            {**scope_value,'request_preimage_pairs':[scope_value['request_preimage_pairs'][0]]*4},
                            {**scope_value,'schema':'wrong'},
                            {**scope_value,'extra':True}):
                    wrong=put(root/'foreign-scope',wire(bad));other=replace(reg,approved=replace(e,artifacts=e.artifacts+(wrong,)))
                    with self.assertRaises(runtime.RegistrationRejected):compose_admitted_handler(data,other,**{**kw,'won_scope_artifact':wrong[0]})
                duplicate=put(root/'duplicate-scope',b'{"schema":"amc.exact-won-scope/1",'+wire(scope_value)[1:]);other=replace(reg,approved=replace(e,artifacts=e.artifacts+(duplicate,)))
                with self.assertRaises(runtime.RegistrationRejected):compose_admitted_handler(data,other,**{**kw,'won_scope_artifact':duplicate[0]})
                put(cfg_art[0],wire(dict(cfg,listen_port=18883)))
                with self.assertRaises(ValueError):compose_admitted_handler(data,reg,**kw)
            with patch.object(runtime.CurrentRegistration,'verify',return_value=False):
                with self.assertRaises(runtime.RegistrationRejected):compose_admitted_handler(data,reg,**kw)
            self.assertEqual(list(ledger.iterdir()),[])

if __name__=='__main__':unittest.main()
