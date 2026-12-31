"""One ordinary import graph for already admitted native owner services.

This function is not an admission mechanism, CLI, network client, DB engine,
launcher or writer. Native admission still constructs and verifies the current
registration and exact domain ports using its protected inputs. Config and
service identity are bound before the unchanged owner HTTP handler is exposed.
"""
import json
from pathlib import Path
from tools.company_mc_owner_coverage_runtime import CurrentRegistration,need,exact_private
from tools.company_mc_owner_registry_bridge import OwnerRegistryBridge,LocalTenderPort,LocalContractPort
from tools.company_mc_owner_analysis_bridge import LocalAnalysisPort
from tools.company_mc_owner_tender_approval_ipc import UnixTenderApprovalPort
from tools.company_mc_owner_tender_batch_service import OwnerBatchApprovalService
from tools.company_mc_owner_tender_batch_review import WonReviewScope
from tools.company_mc_owner_server import config_from,handler_for,_unique,_bad
from tools.company_mc_admitted_search_port import CatalogChannelBinding,AdmittedSearchPort


def admitted_won_scope(registration, scope_artifact):
    """Derive the exact four request/preimage pairs from admitted V4 scope bytes."""
    pins=dict(registration.approved.artifacts)
    need(isinstance(scope_artifact,Path) and scope_artifact.is_absolute() and scope_artifact in pins)
    raw=exact_private(scope_artifact,pins[scope_artifact],registration.approved.uid)
    need(0<len(raw)<=131072)
    try:
        value=json.loads(raw.decode('utf-8'),object_pairs_hook=_unique,parse_constant=_bad)
    except (ValueError,TypeError,UnicodeError,RecursionError):
        need(False)
    need(type(value) is dict and set(value)=={'schema','source_packet_sha256','request_preimage_pairs'}
         and value['schema']=='amc.exact-won-scope/1')
    packet=value['source_packet_sha256'];pairs=value['request_preimage_pairs']
    need(type(packet) is str and packet!=pins[scope_artifact] and packet in pins.values()
         and type(pairs) is list and len(pairs)==4 and all(type(row) is list and len(row)==2 for row in pairs))
    try:
        return WonReviewScope(packet,tuple(tuple(row) for row in pairs))
    except (ValueError,TypeError,KeyError):
        need(False)


def compose_admitted_handler(config_directory, registration, *, registry, analysis, approval, batch, won_scope_artifact,
                             procurement_search_transport=None, procurement_search_binding_artifact=None):
    """Only called by an already admitted native startup; no default ports."""
    need(type(registration) is CurrentRegistration and registration.verify() is True)
    directory=Path(config_directory)
    path=directory/'owner-amc-config.json'
    # Exact config bytes belong to the independent native manifest closure,
    # not an opportunistic hash of whatever is currently installed.
    pins=dict(registration.approved.artifacts)
    need(path in pins)
    config=config_from(directory,pins[path])
    need(type(registry) is OwnerRegistryBridge and type(registry.tenders) is LocalTenderPort
         and type(registry.contracts) is LocalContractPort and type(analysis) is LocalAnalysisPort
         and type(approval) is UnixTenderApprovalPort and type(batch) is OwnerBatchApprovalService)
    need(registry.binding.organization_id=='arvectum' and registry.binding==analysis.binding
         and registry.binding.owner_identity_sha256==config['owner_login_sha256']
         and registry.binding.actor_id==approval.binding.actor_id
         and registry.binding.owner_identity_sha256==approval.binding.owner_identity_sha256
         and registry.protected_mutations_required is analysis.protected_mutations_required is True
         and analysis.coverage_enabled is True and callable(analysis.coverage_reader_factory)
         and analysis.coverage_reader is None and type(batch.won_scope) is WonReviewScope)
    # The scope artifact binds the packet digest AND each ordered pair. A
    # caller-supplied scope with only the same packet hash is insufficient.
    need(won_scope_artifact!=path and batch.won_scope==admitted_won_scope(registration,won_scope_artifact))
    # Optional catalog channel: a distinct, exactly admitted identity/scope
    # mapping. Neither owner login nor an ordinary registry binding grants TA
    # SaaS/source access. Native admission provides the transport, never CLI.
    search=None
    need((procurement_search_transport is None)==(procurement_search_binding_artifact is None))
    if procurement_search_transport is not None:
        artifact=procurement_search_binding_artifact
        need(isinstance(artifact,Path) and artifact in pins and artifact not in (path,won_scope_artifact)
             and callable(procurement_search_transport))
        raw=exact_private(artifact,pins[artifact],registration.approved.uid)
        need(0<len(raw)<=1024*1024)
        try:
            value=json.loads(raw.decode('utf-8'),object_pairs_hook=_unique,parse_constant=_bad)
            channel=CatalogChannelBinding.from_admitted_mapping(value)
        except (ValueError,TypeError,UnicodeError,RecursionError):
            need(False)
        need(channel.owner==registry.binding)
        search=AdmittedSearchPort(channel,procurement_search_transport,registration.verify)
    # No replacement of native review/approval records or authorization. The
    # existing handler still enforces exact owner, Origin, nonce and bindings.
    need(registration.verify() is True)
    return handler_for(config,registry_service=registry,analysis_service=analysis,
                       tender_approval_service=approval,tender_batch_approval_service=batch,
                       procurement_search_service=search)
