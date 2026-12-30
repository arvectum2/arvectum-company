"""Pure scoped progress of an independently admitted archival attempt.

This is not a signer, source discovery mechanism, provider call, or publication
admission. Only a trusted native reader may supply an independently verified
exact receipt pin; projections keep all old archive/status inputs separate.
"""
from datetime import datetime, timedelta, timezone
import hashlib
import json
import re
from tools.company_mc_dtr_active_shortlist import validate_projection, slice_law

RECEIPT_SCHEMA = 'tender.dtr-soap-scoped-archive-progress/1'
PROJECTION_SCHEMA = 'company.mc.dtr-scoped-archive-progress/1'
FRESH_AGE = timedelta(minutes=30)
CAP = 128 * 1024
HEX = re.compile(r'[a-f0-9]{64}')
DOCS = {'epNotificationEF2020': ('44fz', 'PRIZ', ''),
        'epNotificationEOK2020': ('44fz', 'PRIZ', '-epNotificationEOK2020'),
        'epNotificationEZK2020': ('44fz', 'PRIZ', '-epNotificationEZK2020'),
        'purchaseNotice': ('223fz', 'RI223', '')}
CELL_STATES = {'MISSING', 'READY', 'PENDING', 'VERIFIED', 'REVIEW', 'NOT_DUE'}
FLAGS = ('current_market_complete', 'eligibility_verified', 'live_status_verified',
         'cancellation_scope_verified', 'scheduler_activation')
PINS = ('source_terminal_sha256', 'source_report_sha256', 'source_shortlist_sha256',
        'listing_receipt_sha256', 'archive_receipt_chain_sha256', 'authority_sha256',
        'prior_archive_report_sha256', 'prior_archive_shortlist_sha256')

def need(v):
    if not v:
        raise ValueError('unverified scoped archive progress')

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def canonical(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'),
                       allow_nan=False) + '\n').encode('utf-8')

def _unique(pairs):
    d = {}
    for k, v in pairs:
        need(k not in d)
        d[k] = v
    return d

def _bad(_):
    raise ValueError('nonfinite progress receipt')

def _pin(value):
    return type(value) is str and HEX.fullmatch(value) is not None

def _int(value, cap=1_000_000):
    need(type(value) is int and 0 <= value <= cap)
    return value

def _utc(value, now):
    need(type(now) is datetime and now.utcoffset() is not None and type(value) is str
         and re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|\+00:00)', value))
    t = datetime.fromisoformat(value)
    need(t.utcoffset() == timedelta(0) and t <= now.astimezone(timezone.utc))
    return t

def _scope(s):
    need(type(s) is dict and set(s) == {'slice', 'day', 'region', 'law', 'document_type'})
    need(type(s['day']) is str and re.fullmatch(r'\d{4}-\d{2}-\d{2}', s['day'])
         and type(s['region']) is str and re.fullmatch(r'\d{2}', s['region']))
    datetime.strptime(s['day'], '%Y-%m-%d')
    need(type(s['document_type']) is str and s['document_type'] in DOCS)
    law, kind, suffix = DOCS[s['document_type']]
    need(s['law'] == law and s['slice'] == kind+'-'+s['day']+'-'+s['region']+suffix)
    return s

def _receipt(r, now):
    keys = {'schema', 'source', 'observed_at_utc', 'source_publication_utc', 'scope',
            'predecessor_progress_sha256', 'plan_cells', 'archives', 'screening', *PINS, *FLAGS}
    need(type(r) is dict and set(r) == keys and r['schema'] == RECEIPT_SCHEMA)
    need(r['source'] in ('R5_ONE_LISTING_PARTIAL', 'R5_ARCHIVE_ONLY_CONTINUATION')
         and all(r[k] is False for k in FLAGS) and all(_pin(r[k]) for k in PINS))
    classified = r['source'] == 'R5_ARCHIVE_ONLY_CONTINUATION'
    need(_pin(r['predecessor_progress_sha256']) if classified else r['predecessor_progress_sha256'] is None)
    if classified:need(r['predecessor_progress_sha256'] not in {r[k] for k in PINS})
    observed = _utc(r['observed_at_utc'], now)
    # Continuation terminal has a report observation but no global publication
    # clock; retain unknown instead of manufacturing a publication timestamp.
    if r['source_publication_utc'] is None:need(classified)
    else:need(_utc(r['source_publication_utc'], now) >= observed)
    s = _scope(r['scope'])
    cells = r['plan_cells'];need(type(cells) is list and 1 <= len(cells) <= 1000)
    states = {}; days = set()
    for c in cells:
        need(type(c) is dict and set(c) == {'slice', 'status'} and type(c['slice']) is str
             and c['slice'] not in states and type(c['status']) is str and c['status'] in CELL_STATES)
        slice_law(c['slice'])
        m=re.fullmatch(r'(PRIZ|RI223)-(\d{4}-\d{2}-\d{2})-(77|78)(?:-(epNotificationEZK2020|epNotificationEOK2020))?',c['slice'])
        need(m is not None);day=datetime.strptime(m[2],'%Y-%m-%d').date();days.add(day)
        need((c['status'] in ('NOT_DUE','REVIEW')) if day>=observed.date() else c['status']!='NOT_DUE')
        states[c['slice']] = c['status']
    # All four document families, both regions, one or two contiguous days.
    # An omitted missing cell must not shrink the denominator.
    need(1<=len(days)<=2 and (max(days)-min(days)).days==len(days)-1)
    expected={kind+'-'+day.isoformat()+'-'+region+suffix for day in days for region in ('77','78')
              for kind,suffix in (('PRIZ',''),('PRIZ','-epNotificationEOK2020'),('PRIZ','-epNotificationEZK2020'),('RI223',''))}
    need(set(states)==expected and datetime.strptime(s['day'],'%Y-%m-%d').date()<observed.date())
    need(s['slice'] in states and states[s['slice']] in ('PENDING', 'REVIEW', 'VERIFIED'))
    # A single exact listing/continuation cannot prove any other cell.
    for cell,status in states.items():
        if cell != s['slice']:
            day=datetime.strptime(cell.split('-')[1]+'-'+cell.split('-')[2]+'-'+cell.split('-')[3],'%Y-%m-%d').date()
            need(status == ('NOT_DUE' if day>=observed.date() else 'MISSING'))
    a = r['archives'];counts = ('listed', 'verified', 'pending', 'review', 'expired', 'partial', 'documents', 'rejected_members')
    need(type(a) is dict and set(a) == {*counts, 'listing_complete'} and type(a['listing_complete']) is bool)
    for k in counts:_int(a[k])
    need(a['listed'] > 0 and a['verified'] + a['pending'] + a['review'] + a['expired'] + a['partial'] == a['listed'])
    need(a['verified'] > 0 or a['documents'] == 0)
    complete = a['listing_complete'] and a['verified'] == a['listed'] and a['rejected_members'] == 0
    need((states[s['slice']] == 'VERIFIED') == complete)
    if not classified:need(not complete and a['verified']<=2)
    screening = r['screening']
    if screening is not None:
        need(type(screening) is dict and set(screening) == {'independent_screen_sha256', 'unique_latest', 'in', 'out', 'screened_subset_only'}
             and _pin(screening['independent_screen_sha256']) and screening['screened_subset_only'] is True)
        need(_int(screening['unique_latest']) <= a['documents'] and _int(screening['in']) + _int(screening['out']) == screening['unique_latest'])
        need(screening['independent_screen_sha256'] not in {r[k] for k in PINS})
    return r

def validate_progress(v, now):
    core = {'schema', 'receipt_sha256', 'read_state', 'receipt'}
    need(type(v) is dict and set(v) in (core,core|{'historical_predecessor'})
         and v['schema'] == PROJECTION_SCHEMA and _pin(v['receipt_sha256'])
         and v['read_state'] in ('OBSERVED', 'RETAINED_UNAVAILABLE'))
    raw = canonical(v['receipt']);need(0 < len(raw) <= CAP and sha(raw) == v['receipt_sha256'])
    _receipt(v['receipt'], now)
    if 'historical_predecessor' in v:
        old=v['historical_predecessor'];_receipt(old,now)
        need(old['source']=='R5_ONE_LISTING_PARTIAL' and old['predecessor_progress_sha256'] is None)
        raw=canonical(old);need(0<len(raw)<=CAP and sha(raw)==v['receipt']['predecessor_progress_sha256'])
        _continuity(old,v['receipt'],sha(raw),now)
    return v

def parse_admitted_progress(raw, admitted_pin, now):
    """Input pin must come from separately admitted authority, NOT receipt itself."""
    need(type(raw) is bytes and 0 < len(raw) <= CAP and _pin(admitted_pin) and sha(raw) == admitted_pin)
    r = _decode_exact(raw,admitted_pin)
    v = validate_progress({'schema': PROJECTION_SCHEMA, 'receipt_sha256': admitted_pin,
                           'read_state': 'OBSERVED', 'receipt': r}, now)
    require_fresh(v, now)
    return v

def _decode_exact(raw, pin):
    need(type(raw) is bytes and 0<len(raw)<=CAP and _pin(pin) and sha(raw)==pin)
    r=json.loads(raw,object_pairs_hook=_unique,parse_constant=_bad)
    need(canonical(r)==raw)
    return r

def parse_admitted_progress_chain(prior_raw, prior_pin, final_raw, final_pin, now):
    """Bootstrap only independently admitted exact original and continuation bytes.

    The first observation may already be historical. If even the final one is
    stale, only dated retained evidence is returned, never a current observation.
    Pins MUST be provided by a separately authorized trusted admission.
    """
    a=_decode_exact(prior_raw,prior_pin);b=_decode_exact(final_raw,final_pin)
    _receipt(a,now);_receipt(b,now)
    need(a['source']=='R5_ONE_LISTING_PARTIAL' and b['predecessor_progress_sha256']==prior_pin)
    state='OBSERVED' if now.astimezone(timezone.utc)-_utc(b['observed_at_utc'],now)<=FRESH_AGE else 'RETAINED_UNAVAILABLE'
    v={'schema':PROJECTION_SCHEMA,'receipt_sha256':final_pin,'read_state':state,'receipt':b,'historical_predecessor':a}
    return validate_progress(v,now)

def require_ingress(v,now):
    validate_progress(v,now)
    if 'historical_predecessor' in v and v['read_state']=='RETAINED_UNAVAILABLE':
        need(now.astimezone(timezone.utc)-_utc(v['receipt']['observed_at_utc'],now)>FRESH_AGE)
    else:
        require_fresh(v,now)

def require_fresh(v, now):
    validate_progress(v, now)
    need(v['read_state'] == 'OBSERVED' and now.astimezone(timezone.utc) - _utc(v['receipt']['observed_at_utc'], now) <= FRESH_AGE)

def validate_against_archive(v, archive, now):
    validate_progress(v, now)
    a = validate_projection(archive, now);r=v['receipt']
    need((r['prior_archive_report_sha256'], r['prior_archive_shortlist_sha256']) ==
         (a['source_report_sha256'], a['source_shortlist_sha256']))
    return v

def retain_unavailable(v, archive, now):
    validate_against_archive(v, archive, now)
    return dict(v, read_state='RETAINED_UNAVAILABLE')

def validate_progress_transition(old, new, old_archive, new_archive, now):
    """No partial receipt replacement, source rollback or archive substitution."""
    validate_against_archive(new, new_archive, now)
    if old is None:
        need(new['receipt']['predecessor_progress_sha256'] is None or 'historical_predecessor' in new)
        require_ingress(new, now)
        return
    validate_against_archive(old, old_archive, now)
    need(old_archive == new_archive)
    a,b=old['receipt'],new['receipt']
    at,bt=_utc(a['observed_at_utc'], now),_utc(b['observed_at_utc'], now)
    need(bt >= at)
    if bt == at:
        need(old['receipt_sha256']==new['receipt_sha256'] and a==b and old.get('historical_predecessor')==new.get('historical_predecessor'))
        need(not (old['read_state']=='RETAINED_UNAVAILABLE' and new['read_state']=='OBSERVED'))
        return
    require_fresh(new, now)
    _continuity(a,b,old['receipt_sha256'],now)

def _continuity(a,b,prior_pin,now):
    need(_utc(b['observed_at_utc'],now)>_utc(a['observed_at_utc'],now))
    need(b['source']=='R5_ARCHIVE_ONLY_CONTINUATION' and b['predecessor_progress_sha256']==prior_pin
         and a['scope']==b['scope'] and a['listing_receipt_sha256']==b['listing_receipt_sha256']
         and a['prior_archive_report_sha256']==b['prior_archive_report_sha256']
         and a['prior_archive_shortlist_sha256']==b['prior_archive_shortlist_sha256']
         and a['authority_sha256']!=b['authority_sha256'])
    aa,bb=a['archives'],b['archives']
    need(aa['listed']==bb['listed'] and bb['verified']>=aa['verified'] and bb['documents']>=aa['documents']
         and bb['rejected_members']>=aa['rejected_members'] and (not aa['listing_complete'] or bb['listing_complete']))
    need(a['source_terminal_sha256']!=b['source_terminal_sha256'] and a['source_report_sha256']!=b['source_report_sha256'])
    if bb['verified']>aa['verified']:need(a['archive_receipt_chain_sha256']!=b['archive_receipt_chain_sha256'])
    else:need(bb['documents']==aa['documents'])
    p={x['slice']:x['status'] for x in a['plan_cells']};q={x['slice']:x['status'] for x in b['plan_cells']}
    need(p.keys()==q.keys() and all(p[k]==q[k] for k in p if k!=a['scope']['slice']))
    need(all(q[k]=='VERIFIED' for k in p if p[k]=='VERIFIED'))
    # Screening is deliberately not required to be monotonic: new latest
    # revisions may change filter decisions, even within the same registry ID.

def progress_text(v, archive, now):
    """Plain operator wording, no data from unadmitted archive candidates."""
    validate_against_archive(v, archive, now);r=v['receipt'];s=r['scope'];a=r['archives']
    observed=_utc(r['observed_at_utc'], now)
    age=now.astimezone(timezone.utc)-observed
    date=observed.astimezone(timezone(timedelta(hours=3))).strftime('%d.%m.%Y %H:%M МСК')
    site={'77':'Москва','78':'Санкт-Петербург'}.get(s['region'],'Регион '+s['region'])
    day=datetime.strptime(s['day'],'%Y-%m-%d').strftime('%d.%m.%Y')
    law='44-ФЗ' if s['law']=='44fz' else '223-ФЗ'
    cells={x['slice']:x['status'] for x in r['plan_cells']}
    stale=v['read_state']=='RETAINED_UNAVAILABLE' or age>FRESH_AGE
    prefix=('Последняя подтверждённая проверка ('+date+'), текущий ход не подтверждён. ' if stale else 'Наблюдение '+date+'. ')
    details=site+', '+day+', '+law+': архивов проверено '+str(a['verified'])+'/'+str(a['listed'])+', ожидают '+str(a['pending'])+'. Документов '+str(a['documents'])+'. '
    for key, label in (('review','Требуют проверки'),('expired','Истекли'),('partial','Частичные архивы'),('rejected_members','Отклонённые документы')):
        if a[key]:details+=label+': '+str(a[key])+'. '
    details+=('Архивная ячейка завершена. ' if cells[s['slice']]=='VERIFIED' else 'Эта ячейка не завершена. ')
    details+='Ячеек полностью проверено '+str(sum(x=='VERIFIED' for x in cells.values()))+'/'+str(len(cells))+', не наблюдались '+str(sum(x=='MISSING' for x in cells.values()))+'. '
    z=r['screening']
    if z is None:details+='Число совпадений в проверенных архивах не подтверждено. '
    else:details+='В проверенной части: '+str(z['unique_latest'])+' уникальных последних извещений, совпадений по фильтру '+str(z['in'])+'. Допуск не подтверждён. '
    return prefix+details+'Охват рынка не подтверждён; это не означает отсутствие закупок.'
