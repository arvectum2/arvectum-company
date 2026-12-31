"""Offline typed progress fixtures only; no admission, provider, or live write."""
from copy import deepcopy
from datetime import datetime,timedelta,timezone
from pathlib import Path
import json,tempfile,unittest
from tools import company_mc_dtr_partial_attempt as p
from tools.company_mc_owner_tenders_view import render_tender_sections
from tools.company_mc_owner_tender_snapshot import write_tender_inputs
from test_company_mc_dtr_active_shortlist import wire,parse,row

T=datetime(2026,12,30,19,40,tzinfo=timezone.utc)
OBS=T-timedelta(minutes=2)

def archive():return parse(*wire(rows=[row(deadline_utc=(T+timedelta(days=3)).isoformat())]),at=T)

def receipt(a,screen=True):
    cells=[{'slice':kind+'-2026-12-29-'+region+suffix,'status':'PENDING' if kind=='PRIZ' and region=='77' and not suffix else 'MISSING'}
           for region in ('77','78') for kind,suffix in (('PRIZ',''),('PRIZ','-epNotificationEOK2020'),('PRIZ','-epNotificationEZK2020'),('RI223',''))]
    return dict(schema=p.RECEIPT_SCHEMA,source='R5_ONE_LISTING_PARTIAL',observed_at_utc=OBS.isoformat(),source_publication_utc=(OBS+timedelta(seconds=10)).isoformat(),scope=dict(slice='PRIZ-2026-12-29-77',day='2026-12-29',region='77',law='44fz',document_type='epNotificationEF2020'),predecessor_progress_sha256=None,plan_cells=cells,archives=dict(listed=8,verified=2,pending=6,review=0,expired=0,partial=0,documents=200,rejected_members=0,listing_complete=True),screening=dict(independent_screen_sha256='9'*64,unique_latest=199,**{'in':0,'out':199},screened_subset_only=True) if screen else None,source_terminal_sha256='1'*64,source_report_sha256='2'*64,source_shortlist_sha256='3'*64,listing_receipt_sha256='4'*64,archive_receipt_chain_sha256='5'*64,authority_sha256='6'*64,prior_archive_report_sha256=a['source_report_sha256'],prior_archive_shortlist_sha256=a['source_shortlist_sha256'],**{k:False for k in p.FLAGS})

def admitted(r,now=T):
    raw=p.canonical(r);return p.parse_admitted_progress(raw,p.sha(raw),now)

def completed(v):
    r=deepcopy(v['receipt']);r.update(source='R5_ARCHIVE_ONLY_CONTINUATION',predecessor_progress_sha256=v['receipt_sha256'],observed_at_utc=(T+timedelta(minutes=5)).isoformat(),source_publication_utc=(T+timedelta(minutes=5,seconds=10)).isoformat(),source_terminal_sha256='a'*64,source_report_sha256='b'*64,archive_receipt_chain_sha256='c'*64,authority_sha256='d'*64)
    r['archives'].update(verified=8,pending=0,documents=800);r['plan_cells'][0]['status']='VERIFIED';r['screening']=dict(independent_screen_sha256='e'*64,unique_latest=750,**{'in':2,'out':748},screened_subset_only=True);return r

class DtrPartial(unittest.TestCase):
    def setUp(self):self.a=archive();self.r=receipt(self.a);self.v=admitted(self.r)
    def test_optional_absent_no_surface_change(self):
        a=render_tender_sections(dtr_active_export=self.a,now=T)
        b=render_tender_sections(dtr_active_export=self.a,dtr_partial_attempt=None,now=T)
        self.assertEqual(a,b);self.assertNotIn('Проверка архивов:',a)
    def test_two_of_eight_and_old_archive_preserved(self):
        old=render_tender_sections(dtr_active_export=self.a,now=T);new=render_tender_sections(dtr_active_export=self.a,dtr_partial_attempt=self.v,now=T)
        for text in ('архивов проверено 2/8','ожидают 6','Документов 200','Ячеек полностью проверено 0/8','не наблюдались 7','199 уникальных последних','совпадений по фильтру 0','Эта ячейка не завершена','Допуск не подтверждён','это не означает отсутствие закупок'):
            self.assertIn(text,new)
        self.assertIn('Synthetic service',new);self.assertIn('Synthetic service',old)
        self.assertEqual(old.split('<section id="sionika-tenders">')[1],new.split('<section id="sionika-tenders">')[1])
    def test_unknown_screen_does_not_infer_zero(self):
        h=render_tender_sections(dtr_active_export=self.a,dtr_partial_attempt=admitted(receipt(self.a,False)),now=T)
        self.assertIn('Число совпадений в проверенных архивах не подтверждено',h);self.assertNotIn('совпадений по фильтру 0',h)
    def test_future_eight_only_one_complete_cell(self):
        v=admitted(completed(self.v),T+timedelta(minutes=6));p.validate_progress_transition(self.v,v,self.a,self.a,T+timedelta(minutes=6));h=render_tender_sections(dtr_active_export=self.a,dtr_partial_attempt=v,now=T+timedelta(minutes=6))
        for text in ('архивов проверено 8/8','ожидают 0','Архивная ячейка завершена','Ячеек полностью проверено 1/8','не наблюдались 7','Охват рынка не подтверждён','Допуск не подтверждён'):self.assertIn(text,h)
    def test_stale_ingress_reject_and_dated_history(self):
        with self.assertRaises(ValueError):admitted(self.r,T+timedelta(minutes=31))
        h=render_tender_sections(dtr_active_export=self.a,dtr_partial_attempt=self.v,now=T+timedelta(minutes=31));self.assertIn('текущий ход не подтверждён',h)
    def test_wrong_pin_noncanonical_corrupt(self):
        raw=p.canonical(self.r)
        for data,pin in [(raw,'0'*64),(raw+b' ',p.sha(raw+b' ')),(b'{"a":1,"a":2}',p.sha(b'{"a":1,"a":2}'))]:
            with self.assertRaises(ValueError):p.parse_admitted_progress(data,pin,T)
        bad=deepcopy(self.v);bad['receipt']['archives']['verified']=8
        h=render_tender_sections(dtr_active_export=self.a,dtr_partial_attempt=bad,now=T);self.assertIn('Частичная проверка архивов не подтверждена',h);self.assertIn('Synthetic service',h);self.assertNotIn('архивов проверено 8/8',h)
    def test_fail_closed_counts_scope_flags_and_denominator(self):
        for change in (lambda r:r.update(current_market_complete=True),lambda r:r['scope'].update(region='78'),lambda r:r['archives'].update(verified=3,pending=5),lambda r:r['plan_cells'].pop(),lambda r:r['plan_cells'].append(r['plan_cells'][0]),lambda r:r['plan_cells'][0].update(status='VERIFIED'),lambda r:r['screening'].update(unique_latest=201),lambda r:r.update(predecessor_progress_sha256='f'*64),lambda r:r['archives'].update(documents=True)):
            r=deepcopy(self.r);change(r)
            with self.assertRaises(ValueError):admitted(r)
    def test_wrong_bound_archive_and_predecessor(self):
        q=deepcopy(self.a);q['source_report_sha256']='f'*64
        with self.assertRaises(ValueError):p.validate_against_archive(self.v,q,T)
        r=completed(self.v);r['predecessor_progress_sha256']='f'*64;v=admitted(r,T+timedelta(minutes=6))
        with self.assertRaises(ValueError):p.validate_progress_transition(self.v,v,self.a,self.a,T+timedelta(minutes=6))
    def test_atomic_writer_retains_old_archive_and_optional_progress(self):
        with tempfile.TemporaryDirectory() as td:
            d=Path(td).resolve();d.chmod(0o700);f=d/'owner-amc-tenders.json';base={'dtr_active_export':self.a}
            self.assertEqual(write_tender_inputs(d,base,T-timedelta(seconds=1)),'WRITTEN')
            self.assertEqual(write_tender_inputs(d,dict(base,dtr_partial_attempt=self.v),T),'WRITTEN')
            self.assertEqual(json.loads(f.read_bytes())['inputs']['dtr_active_export'],self.a)
            self.assertEqual(write_tender_inputs(d,dict(base,dtr_partial_attempt=self.v),T+timedelta(seconds=1)),'UNCHANGED')
            self.assertEqual(write_tender_inputs(d,base,T+timedelta(seconds=2)),'WRITTEN')
            retained=json.loads(f.read_bytes())['inputs']['dtr_partial_attempt'];self.assertEqual(retained['read_state'],'RETAINED_UNAVAILABLE');preserved=f.read_bytes()
            with self.assertRaises(ValueError):write_tender_inputs(d,dict(base,dtr_partial_attempt=self.v),T+timedelta(seconds=3))
            self.assertEqual(f.read_bytes(),preserved)
            v=admitted(completed(self.v),T+timedelta(minutes=6));self.assertEqual(write_tender_inputs(d,dict(base,dtr_partial_attempt=v),T+timedelta(minutes=6)),'WRITTEN')
            self.assertEqual(json.loads(f.read_bytes())['inputs']['dtr_active_export'],self.a)

    def test_new_terminal_and_archive_chain_required(self):
        for key in ('source_terminal_sha256','source_report_sha256','archive_receipt_chain_sha256'):
            r=completed(self.v);r[key]=self.r[key];v=admitted(r,T+timedelta(minutes=6))
            with self.assertRaises(ValueError):p.validate_progress_transition(self.v,v,self.a,self.a,T+timedelta(minutes=6))
    def test_new_progress_cannot_replace_old_archive(self):
        with tempfile.TemporaryDirectory() as td:
            d=Path(td).resolve();d.chmod(0o700);f=d/'owner-amc-tenders.json';write_tender_inputs(d,{'dtr_active_export':self.a},T-timedelta(seconds=1));before=f.read_bytes()
            changed=deepcopy(self.a);changed['source_report_sha256']='f'*64;r=receipt(changed);v=admitted(r)
            with self.assertRaises(ValueError):write_tender_inputs(d,{'dtr_active_export':changed,'dtr_partial_attempt':v},T)
            self.assertEqual(f.read_bytes(),before)

    def test_other_cells_cannot_become_verified_or_review(self):
        for state in ('VERIFIED','PENDING','REVIEW','READY','NOT_DUE'):
            initial=deepcopy(self.r);initial['plan_cells'][1]['status']=state
            with self.assertRaises(ValueError):admitted(initial)
            outcome=completed(self.v);outcome['plan_cells'][1]['status']=state
            with self.assertRaises(ValueError):admitted(outcome,T+timedelta(minutes=6))

    def test_chain_bootstrap_exact_historical_predecessor(self):
        old=p.canonical(self.r);final=p.canonical(completed(self.v));now=T+timedelta(minutes=32)
        v=p.parse_admitted_progress_chain(old,p.sha(old),final,p.sha(final),now)
        self.assertEqual(v['read_state'],'OBSERVED')
        self.assertEqual(v['historical_predecessor'],self.r)
        p.validate_progress_transition(None,v,None,self.a,now)
        with self.assertRaises(ValueError):p.validate_progress_transition(None,admitted(completed(self.v),now),None,self.a,now)
        for first,firstpin,last,lastpin in ((old,'0'*64,final,p.sha(final)),(old,p.sha(old),final,'0'*64),(old+b' ',p.sha(old+b' '),final,p.sha(final))):
            with self.assertRaises(ValueError):p.parse_admitted_progress_chain(first,firstpin,last,lastpin,now)
        altered=deepcopy(self.r);altered['archives']['documents']=201;other=p.canonical(altered)
        with self.assertRaises(ValueError):p.parse_admitted_progress_chain(other,p.sha(other),final,p.sha(final),now)
        wrong=deepcopy(v);wrong['historical_predecessor']['archives']['documents']=201
        with self.assertRaises(ValueError):p.validate_progress(wrong,now)

    def test_stale_final_chain_only_dated_retained(self):
        old=p.canonical(self.r);final=p.canonical(completed(self.v));now=T+timedelta(minutes=40)
        v=p.parse_admitted_progress_chain(old,p.sha(old),final,p.sha(final),now)
        self.assertEqual(v['read_state'],'RETAINED_UNAVAILABLE')
        p.validate_progress_transition(None,v,None,self.a,now)
        with self.assertRaises(ValueError):p.require_ingress(dict(v,read_state='OBSERVED'),now)
        with self.assertRaises(ValueError):p.require_ingress(v,T+timedelta(minutes=6))
        with tempfile.TemporaryDirectory() as td:
            d=Path(td).resolve();d.chmod(0o700);base={'dtr_active_export':self.a}
            write_tender_inputs(d,base,now-timedelta(seconds=1))
            self.assertEqual(write_tender_inputs(d,dict(base,dtr_partial_attempt=v),now),'WRITTEN')
            actual=json.loads((d/'owner-amc-tenders.json').read_bytes())['inputs']
            self.assertEqual(actual['dtr_active_export'],self.a)
            self.assertEqual(actual['dtr_partial_attempt'],v)
            self.assertIn('текущий ход не подтверждён',render_tender_sections(dtr_active_export=self.a,dtr_partial_attempt=v,now=now))
            self.assertEqual(write_tender_inputs(d,base,now+timedelta(seconds=1)),'UNCHANGED')

    def test_continuation_without_publication_clock(self):
        first=deepcopy(self.r);first['source_publication_utc']=None
        with self.assertRaises(ValueError):admitted(first)
        second=completed(self.v);second['source_publication_utc']=None
        v=admitted(second,T+timedelta(minutes=6))
        p.validate_progress_transition(self.v,v,self.a,self.a,T+timedelta(minutes=6))
        self.assertIsNone(v['receipt']['source_publication_utc'])

    def test_chain_binds_same_historical_archive_and_distinct_authority(self):
        old=p.canonical(self.r)
        for key in ('prior_archive_report_sha256','prior_archive_shortlist_sha256','authority_sha256'):
            second=completed(self.v)
            second[key]=self.r[key] if key=='authority_sha256' else 'f'*64
            final=p.canonical(second)
            with self.assertRaises(ValueError):p.parse_admitted_progress_chain(old,p.sha(old),final,p.sha(final),T+timedelta(minutes=6))
            altered=admitted(second,T+timedelta(minutes=6))
            with self.assertRaises(ValueError):p.validate_progress_transition(self.v,altered,self.a,self.a,T+timedelta(minutes=6))
