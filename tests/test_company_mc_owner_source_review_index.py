"""Compact project source-review index, not a task/acceptance projection."""
from copy import deepcopy
from datetime import timedelta
from html.parser import HTMLParser
import re
import unittest

from tools.company_mc_owner_home import render_amc_home
from tools.company_mc_owner_sources_view import render_section,_source_anchor
from tools.company_mc_owner_project_watch import projection,watcher_labels
from tests.test_company_mc_owner_sources_view import fixture,build
from tests.test_company_mc_owner_project_watch import f,raw,BASE,filename,T

class Groups(HTMLParser):
    def __init__(self,doc):
        super().__init__(convert_charrefs=True);self.counts={};self.links=[];self.ids=set();self.in_index=False;self.depth=0
        self.feed(doc);self.close()
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if 'id' in a:
            if a['id'] in self.ids:raise AssertionError('duplicate HTML id')
            self.ids.add(a['id'])
        if a.get('id')=='amc-project-review-index':self.in_index=True;self.depth=1
        elif self.in_index and tag=='div':self.depth+=1
        if 'data-source-review-group' in a:
            g=a['data-source-review-group']
            if g in self.counts:raise AssertionError('duplicate group')
            self.counts[g]=int(a['data-source-review-count'])
        if self.in_index and tag=='a' and a.get('href','').startswith('#amc-project-source-'):
            self.links.append(a['href'][1:])
    def handle_endtag(self,tag):
        if self.in_index and tag=='div':
            self.depth-=1
            if self.depth==0:self.in_index=False

class OwnerProjectSummary(unittest.TestCase):
    def make(self):
        r,labels=f();v=projection(raw(r),BASE,filename(r),labels,T)
        p=build(*fixture())
        for row,label in zip(p['rows'],sorted(labels)):row['label']=label
        for n,x in enumerate(v['projects']):
            x['signal']=['changed_source_review_required','unscoped_repo_activity_review','incomplete_source_evidence','existing_os_collector_review_required','observed_source_unchanged'][n%5]
        return p,v
    def assert_unique(self,doc,p):
        g=Groups(doc)
        self.assertEqual(sum(g.counts.values()),23)
        self.assertEqual(len(g.links),len(set(g.links)),23)
        self.assertEqual(set(g.links),{_source_anchor(r['label']) for r in p['rows']})
        self.assertLessEqual(set(g.links),g.ids)
        return g
    def test_current_groups_only_source_review(self):
        p,v=self.make();before=deepcopy((p,v));doc=render_amc_home(p,project_watch=v,now=T)
        g=self.assert_unique(doc,p)
        self.assertEqual(g.counts,{'review':14,'delegated':4,'unchanged':4,'awm':1})
        self.assertIn('Сверить новую версию дорожной карты или доски',doc)
        self.assertIn('Это состояние источников, а не выполнение проектов',doc)
        self.assertIn('AWM — отдельная панель',doc)
        self.assertIn('id="amc-project-sources"',doc)
        self.assertIn('<details><summary>AMC · Источники',doc)
        self.assertEqual((p,v),before)
    def test_old_signals_historical_only(self):
        p,v=self.make();doc=render_amc_home(p,project_watch=v,now=T+timedelta(hours=31));g=self.assert_unique(doc,p)
        self.assertEqual(g.counts,{'unknown':22,'awm':1})
        self.assertIn('Последнее наблюдение: Изменение источника: нужна сверка',doc)
        self.assertNotIn('data-source-review-group="unchanged"',doc)
        self.assertIn('Требуется актуализация',doc)
    def test_unavailable_never_infers_zero_or_completed(self):
        p,v=self.make();v.update(state='UNAVAILABLE',projects=[],scope=None)
        doc=render_amc_home(p,project_watch=v,now=T);g=self.assert_unique(doc,p)
        self.assertEqual(g.counts,{'unknown':22,'awm':1})
        self.assertNotIn('data-source-review-group="review"',doc)
        self.assertNotIn('data-source-review-group="unchanged"',doc)
    def test_no_watch_archive_and_html_escape(self):
        p,_=self.make();r=next(x for x in p['rows'] if x['context'] is not None and x['label']!='AWM')
        r['context']='HELD_ARCHIVE_NOT_CURRENT_PUBLIC_MAIN';r['label']='<img src=x onerror=alert(1)>'
        doc=render_section(p);g=self.assert_unique(doc,p)
        self.assertEqual(g.counts,{'unknown':21,'archive':1,'awm':1})
        self.assertIn('Автоматическая сверка не подключена',doc)
        self.assertNotIn('<img src=x',doc)
        self.assertIn('&lt;img src=x',doc)
    def test_unsupported_source_is_fail_closed(self):
        p,v=self.make();v['projects'][0]['signal']='approved_done'
        with self.assertRaises(ValueError):render_amc_home(p,project_watch=v,now=T)
if __name__=='__main__':unittest.main()
