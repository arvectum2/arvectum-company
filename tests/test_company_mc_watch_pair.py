"""One expanded collection, legacy exact compatibility, newest-pair custody."""
from copy import deepcopy
from datetime import timedelta
from pathlib import Path
import tempfile,unittest
from tests.test_company_mc_expanded_watch_review import BASE,ADD,WHEN
from tools.owner_status_watch import collect_evidence,load_baseline_bytes,handled_by_collector,safe_save
from tools.source_watch_scope_r2 import expanded_baseline
from tools.company_mc_watch_pair import collect_pair,legacy_from_expanded,pair_record,publish_pair,wire,sha
from tools.company_mc_owner_watch43 import read_snapshot,select_display,display_state,publish_display,FILENAME
from tools.company_mc_owner_project_watch import projection


def fixture(when=WHEN):
    b=expanded_baseline(BASE,ADD);refs=[r for e in b['project_details'].values() for r in e['source_refs'] if r['scope']=='canonical_commit' and not handled_by_collector(r)]
    heads={r['repo']:r['ref'] for r in refs};heads['arvectum-tools']='f'*40
    calls=[];path='core/docs/specs/001-portfolio-roadmap-traceability/tasks.md'
    def fetch(route):
        calls.append(route);repo=route.split('/')[3]
        if route.endswith('/branches/main'):return {'commit':{'sha':heads[repo]}}
        return {'status':'ahead','ahead_by':1,'files':[{'filename':path,'status':'modified'}] if repo=='arvectum-tools' else []}
    legacy,expanded=collect_pair(BASE,ADD,fetch,now=when)
    first=list(calls);direct=collect_evidence(load_baseline_bytes(BASE),fetch,now=when)
    return legacy,expanded,direct,first


class PairTests(unittest.TestCase):
    def test_same_transport_one_scan_and_exact_legacy_with_extra_path_change(self):
        legacy,new,direct,calls=fixture();self.assertEqual(wire(legacy),wire(direct));self.assertEqual(len([x for x in calls if x.endswith('/branches/main')]),14)
        self.assertEqual(len(calls),len(set(calls)))
        a={x['project']:x for x in legacy['projects']};b={x['project']:x for x in new['projects']}
        self.assertNotEqual(a['Arvectum Tools']['review_signal'],b['Arvectum Tools']['review_signal'])
        self.assertEqual(b['Arvectum Tools']['review_signal'],'changed_source_review_required')
        self.assertFalse(b['Arvectum Tools']['business_stage_updated'])
        self.assertEqual(pair_record(legacy,new,BASE,ADD,WHEN)['scope']['expanded_refs'],43)

    def test_private_publication_and_legacy_consumer_compatibility(self):
        legacy,new,_,_=fixture()
        with tempfile.TemporaryDirectory() as root:
            root=Path(root).resolve();dirs=tuple(root/x for x in ('legacy','expanded','pairs'))
            for x in dirs:x.mkdir(mode=0o700)
            q=publish_pair(*dirs,legacy,new,BASE,ADD,WHEN);snapshot=read_snapshot(*dirs,BASE,ADD,WHEN)
            self.assertEqual(snapshot['pair_sha256'],sha(wire(q)));self.assertEqual(snapshot['scope']['legacy_refs'],35)
            self.assertEqual(sum(x['added_refs'] for x in snapshot['projects']),8)
            self.assertEqual(sum(x['added_refs']>0 for x in snapshot['projects']),7)
            self.assertFalse(q['actual_acceptance_verified']);self.assertFalse(q['execution_authorized'])
            labels={p['label'] for p in snapshot['projects']}|{'AWM'}
            old=projection((dirs[0]/q['filename']).read_bytes(),BASE,q['filename'],labels,WHEN);self.assertEqual(old['scope']['source_refs'],35)
            with self.assertRaises((ValueError,FileExistsError)):publish_pair(*dirs,legacy,new,BASE,ADD,WHEN)

    def test_missing_latest_pair_no_backtrack_and_prior_dated_fallback(self):
        legacy,new,_,_=fixture();later=WHEN+timedelta(days=1)
        with tempfile.TemporaryDirectory() as root:
            dirs=tuple(Path(root).resolve()/x for x in ('legacy','expanded','pairs'))
            for x in dirs:x.mkdir(mode=0o700)
            publish_pair(*dirs,legacy,new,BASE,ADD,WHEN);v=select_display(*dirs,BASE,ADD,None,WHEN)
            self.assertEqual(display_state(v,WHEN+timedelta(hours=31)),'STALE')
            latest,_,_,_=fixture(later);safe_save(dirs[0],latest)
            with self.assertRaises(ValueError):read_snapshot(*dirs,BASE,ADD,later)
            unavailable=select_display(*dirs,BASE,ADD,v,later);self.assertEqual(unavailable['state'],'UNAVAILABLE');self.assertEqual(unavailable['last_snapshot'],v['last_snapshot']);self.assertEqual(display_state(unavailable,later),'UNAVAILABLE')
            raw=(dirs[0]/v['last_snapshot']['filename']).read_bytes();self.assertEqual(sha(raw),v['last_snapshot']['legacy_sha256'])

    def test_forged_pair_and_legacy_signal_cannot_admit_new_scope(self):
        legacy,new,_,_=fixture();bad=deepcopy(legacy)
        source=bad['projects'][0]['observations'][0];source['reason']='different but well-formed reason'
        with self.assertRaises(ValueError):pair_record(bad,new,BASE,ADD,WHEN)
        with tempfile.TemporaryDirectory() as root:
            dirs=tuple(Path(root).resolve()/x for x in ('legacy','expanded','pairs'))
            for x in dirs:x.mkdir(mode=0o700)
            q=publish_pair(*dirs,legacy,new,BASE,ADD,WHEN);leaf=dirs[2]/q['filename'];q['expanded_sha256']='0'*64;leaf.write_bytes(wire(q))
            with self.assertRaises(ValueError):read_snapshot(*dirs,BASE,ADD,WHEN)

    def test_scope_reject_before_transport_and_same_time_conflict(self):
        with self.assertRaises(ValueError):collect_pair(BASE,ADD+b' ',self.fail,now=WHEN)
        legacy,new,_,_=fixture()
        with tempfile.TemporaryDirectory() as root:
            dirs=tuple(Path(root).resolve()/x for x in ('legacy','expanded','pairs'))
            for x in dirs:x.mkdir(mode=0o700)
            publish_pair(*dirs,legacy,new,BASE,ADD,WHEN);v=select_display(*dirs,BASE,ADD,None,WHEN)
            bad=deepcopy(v);bad['last_snapshot']['pair_sha256']='a'*64
            z=select_display(*dirs,BASE,ADD,bad,WHEN);self.assertEqual(z['state'],'UNAVAILABLE');self.assertEqual(z['last_snapshot'],bad['last_snapshot'])

    def test_private_sidecar_atomic_watermark_and_legacy_remains_separate(self):
        import json
        legacy,new,_,_=fixture();later=WHEN+timedelta(days=1)
        with tempfile.TemporaryDirectory() as root:
            dirs=tuple(Path(root).resolve()/x for x in ('legacy','expanded','pairs'));dst=Path(root).resolve()/'display'
            for x in (*dirs,dst):x.mkdir(mode=0o700)
            self.assertEqual(publish_display(dst,*dirs,BASE,ADD,WHEN),'WRITTEN')
            self.assertEqual(json.loads((dst/FILENAME).read_bytes())['state'],'UNAVAILABLE')
            publish_pair(*dirs,legacy,new,BASE,ADD,WHEN)
            self.assertEqual(publish_display(dst,*dirs,BASE,ADD,WHEN),'WRITTEN')
            old=json.loads((dst/FILENAME).read_bytes());self.assertEqual(old['state'],'OBSERVED')
            self.assertEqual(publish_display(dst,*dirs,BASE,ADD,WHEN),'UNCHANGED')
            # Producer attempt without new pair must retain source only as unavailable.
            self.assertEqual(publish_display(dst,*dirs,BASE,ADD,WHEN+timedelta(minutes=1),minimum_observed_at=WHEN+timedelta(seconds=1)),'WRITTEN')
            failed=json.loads((dst/FILENAME).read_bytes());self.assertEqual(failed['state'],'UNAVAILABLE');self.assertEqual(failed['last_snapshot'],old['last_snapshot'])
            newer,_,_,_=fixture(later);safe_save(dirs[0],newer)
            self.assertEqual(publish_display(dst,*dirs,BASE,ADD,later),'UNCHANGED')
            current=json.loads((dst/FILENAME).read_bytes());self.assertEqual(current['state'],'UNAVAILABLE');self.assertEqual(current['last_snapshot'],old['last_snapshot'])
            self.assertEqual(publish_display(dst,*dirs,BASE,ADD,later),'UNCHANGED')
            self.assertEqual(list(dst.iterdir()),[dst/FILENAME])

if __name__=='__main__':unittest.main()
