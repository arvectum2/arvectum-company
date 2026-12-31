"""Read an immutable independently admitted historical progress pair.

The native owner configuration pins the policy; the policy pins two fixed
private leaves. A cache entry or receipt's self-hash never grants authority.
The normal caller is the existing owner GET, not a publication process.
"""
from tools.company_mc_dtr_partial_attempt import (
    parse_admitted_progress_chain, validate_against_archive, _pin, need)

SCHEMA = 'company.mc.owner-dtr-scoped-history/1'
POLICY = 'owner-amc-dtr-scoped-policy.json'
ORIGINAL = 'owner-amc-dtr-scoped-original.json'
CONTINUATION = 'owner-amc-dtr-scoped-continuation.json'


def read_scoped_policy(policy, read_leaf, archive, now):
    """read_leaf is the same protected fixed-file reader as the owner server."""
    need(type(policy) is dict and set(policy) == {'schema','original_sha256','continuation_sha256'}
         and policy['schema'] == SCHEMA and _pin(policy['original_sha256'])
         and _pin(policy['continuation_sha256']) and policy['original_sha256'] != policy['continuation_sha256'])
    a,b = policy['original_sha256'],policy['continuation_sha256']
    v = parse_admitted_progress_chain(read_leaf(ORIGINAL,a),a,read_leaf(CONTINUATION,b),b,now)
    return validate_against_archive(v,archive,now)
