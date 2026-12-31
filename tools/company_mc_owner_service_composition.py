"""One ordinary import graph for already admitted native owner services.

This function is not an admission mechanism, CLI, network client, DB engine,
launcher or writer. Native admission still constructs and verifies the current
registration and exact domain ports using its protected inputs. Config and
service identity are bound before the unchanged owner HTTP handler is exposed.
"""
from pathlib import Path
from tools.company_mc_owner_coverage_runtime import CurrentRegistration,need
from tools.company_mc_owner_registry_bridge import OwnerRegistryBridge,LocalTenderPort,LocalContractPort
from tools.company_mc_owner_analysis_bridge import LocalAnalysisPort
from tools.company_mc_owner_tender_approval_ipc import UnixTenderApprovalPort
from tools.company_mc_owner_tender_batch_service import OwnerBatchApprovalService
from tools.company_mc_owner_tender_batch_review import WonReviewScope
from tools.company_mc_owner_server import config_from,handler_for


def compose_admitted_handler(config_directory, registration, *, registry, analysis, approval, batch):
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
         and analysis.coverage_reader is None and type(batch.won_scope) is WonReviewScope
         and batch.won_scope.source_packet_sha256 in pins.values())
    # No replacement of native review/approval records or authorization. The
    # existing handler still enforces exact owner, Origin, nonce and bindings.
    need(registration.verify() is True)
    return handler_for(config,registry_service=registry,analysis_service=analysis,
                       tender_approval_service=approval,tender_batch_approval_service=batch)
