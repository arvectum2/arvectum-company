"""AMC read-only port over an explicitly admitted, server-side TA transport.

This module does not establish identity, issue credentials, confer source access
or implement a network route. The injected native transport must check current
TA authentication/admission before AND after the call. Its trusted typed return
is internal metadata; the existing TA query/page JSON shapes do not change.
"""
from dataclasses import dataclass
import json
import re
from typing import Callable, Protocol
from uuid import UUID, uuid4

from tools.company_mc_owner_registry_bridge import OwnerBinding
from tools.company_mc_procurement_search import (
    CatalogPage, CatalogQuery, SearchCatalog, need, page_from_wire,
    query_payload, verify_page,
)

HEX = re.compile(r"[0-9a-f]{64}")


@dataclass(frozen=True)
class CatalogChannelBinding:
    owner: OwnerBinding
    principal_sha256: str
    admission_sha256: str
    admitted_ids: tuple[str, ...]

    def __post_init__(self):
        need(type(self.owner) is OwnerBinding)
        need(all(type(v) is str and HEX.fullmatch(v)
                 for v in (self.principal_sha256, self.admission_sha256)))
        need(type(self.admitted_ids) is tuple and len(self.admitted_ids) <= 5000)
        need(all(type(v) is str and str(UUID(v)) == v for v in self.admitted_ids))
        need(tuple(sorted(set(self.admitted_ids))) == self.admitted_ids)

    @classmethod
    def from_admitted_mapping(cls, raw):
        """Read exact pinned, non-secret native identity/scope mapping."""
        keys = {"schema", "owner", "principal_sha256", "admission_sha256", "admitted_ids"}
        need(type(raw) is dict and set(raw) == keys and raw["schema"] == "amc.catalog-channel-binding/1")
        need(type(raw["owner"]) is dict and set(raw["owner"]) == set(OwnerBinding.__dataclass_fields__))
        need(type(raw["admitted_ids"]) is list)
        return cls(OwnerBinding(**raw["owner"]), raw["principal_sha256"],
                   raw["admission_sha256"], tuple(raw["admitted_ids"]))


@dataclass(frozen=True)
class AuthorizedCatalogRead:
    # The native transport gets these assertions from verified current TA
    # authority, never from a browser or unchecked echo of a proposed binding.
    channel: CatalogChannelBinding
    request_id: str
    query: dict
    page: dict


class AuthorizedCatalogTransport(Protocol):
    def __call__(self, request_id: str, query: dict) -> AuthorizedCatalogRead: ...


@dataclass(frozen=True)
class AdmittedSearchPort:
    channel: CatalogChannelBinding
    transport: AuthorizedCatalogTransport
    verify_current: Callable[[], bool]

    def __post_init__(self):
        need(type(self.channel) is CatalogChannelBinding)
        need(callable(self.transport) and callable(self.verify_current))

    @property
    def binding(self):
        return self.channel.owner

    def search(self, query: CatalogQuery) -> CatalogPage:
        # No browser tenant/IDs/credentials. The per-call nonce is only an
        # anti-mix-up correlation; it is not authentication or source authority.
        need(self.verify_current() is True)
        request_id = uuid4().hex
        result = self.transport(request_id, query_payload(query))
        need(type(result) is AuthorizedCatalogRead and result.channel == self.channel
             and result.request_id == request_id and type(result.query) is dict)
        def encoded(value):
            return json.dumps(value, sort_keys=True, ensure_ascii=False,
                              allow_nan=False, separators=(",", ":"))
        need(encoded(result.query) == encoded(query_payload(query)))
        page = verify_page(page_from_wire(result.page, self.binding, query), self.binding, query)
        need(page.scope_count == len(self.channel.admitted_ids))
        need(all(row.id in self.channel.admitted_ids for row in page.rows))
        need(self.verify_current() is True)
        return page

    def catalog(self) -> SearchCatalog:
        # The same unfiltered admitted projection supplies available controls;
        # unavailable / changed scope raises rather than a global/static fallback.
        page = self.search(CatalogQuery())
        return SearchCatalog(laws=tuple(sorted(page.facets["law"])),
                             purchase_methods=tuple(sorted(page.facets["purchase_method"])),
                             regions=tuple(sorted(page.facets["region"])),
                             sources=tuple(sorted(page.facets["source"])),
                             currencies=tuple(sorted(page.facets["currency"])))
