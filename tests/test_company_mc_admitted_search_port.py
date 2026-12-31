"""Source-only transport boundary tests; no real TA, database or provider."""
from dataclasses import asdict, replace
from email.message import Message
import io
import unittest

from tools import company_mc_procurement_search as s
from tools import company_mc_owner_server as server
from tools.company_mc_admitted_search_port import (
    CatalogChannelBinding, AuthorizedCatalogRead, AdmittedSearchPort,
)
from tests.test_company_mc_procurement_search import BIND, CFG, HOST, LOGIN, ROW, page
from tests.test_company_mc_owner_registry import FixtureService

CHANNEL = CatalogChannelBinding(BIND, "a"*64, "b"*64, (ROW.id,))


def wire(value):
    raw = asdict(value)
    raw.pop("binding")
    raw.pop("query")
    raw["rows"] = [dict(asdict(r), price=str(r.price), deadline=r.deadline.isoformat(),
                        unknown_fields=list(r.unknown_fields)) for r in value.rows]
    return raw


class Transport:
    def __init__(self):
        self.calls = []
        self.change = lambda result: result

    def __call__(self, request_id, query):
        self.calls.append((request_id, query))
        q = s.CatalogQuery(text=query["text"])
        return self.change(AuthorizedCatalogRead(CHANNEL, request_id, query, wire(page(q, missing=0))))


class Cases(unittest.TestCase):
    def setUp(self):
        self.transport = Transport()
        self.verifications = []
        def verify():
            self.verifications.append(True)
            return True
        self.port = AdmittedSearchPort(CHANNEL, self.transport, verify)

    def test_same_finite_source_options_and_query(self):
        self.assertEqual(self.port.catalog(), s.SearchCatalog(("44fz",), ("Аукцион",), ("Регион А",), ("fixture",), ("RUB",)))
        q = s.CatalogQuery(text="needle")
        self.assertEqual(self.port.search(q), page(q, missing=0))
        self.assertEqual(len(self.verifications), 4)
        self.assertNotEqual(self.transport.calls[0][0], self.transport.calls[1][0])
        self.assertEqual(self.transport.calls[1][1], s.query_payload(q))
        self.assertNotIn("tenant_id", self.transport.calls[1][1])
        self.assertNotIn("admitted_ids", self.transport.calls[1][1])

    def test_changed_principal_scope_count_or_foreign_rows_rejected(self):
        foreign = replace(ROW, id="00000000-0000-0000-0000-000000000002")
        for modify in (
            lambda r: replace(r, channel=replace(CHANNEL, principal_sha256="c"*64)),
            lambda r: replace(r, channel=replace(CHANNEL, admission_sha256="c"*64)),
            lambda r: replace(r, channel=replace(CHANNEL, owner=replace(BIND, organization_id="sionika"))),
            lambda r: replace(r, channel=replace(CHANNEL, admitted_ids=(foreign.id,))),
            lambda r: replace(r, page=wire(page(s.CatalogQuery(), missing=1))),
            lambda r: replace(r, page=wire(page(s.CatalogQuery(), (foreign,), missing=0))),
            lambda r: replace(r, request_id="old"),
            lambda r: replace(r, query={**r.query, "offset": False}),
        ):
            with self.subTest(modify=modify):
                self.transport.change = modify
                with self.assertRaises(ValueError):
                    self.port.catalog()

    def test_no_stale_catalog_cache_and_current_admission_checked(self):
        self.port.catalog()
        self.transport.change = lambda r: replace(r, channel=replace(CHANNEL, admission_sha256="c"*64))
        with self.assertRaises(ValueError):
            self.port.search(s.CatalogQuery())
        deny = replace(self.port, verify_current=lambda: False)
        calls = len(self.transport.calls)
        with self.assertRaises(ValueError):
            deny.catalog()
        self.assertEqual(len(self.transport.calls), calls)
        self.transport.change = lambda r: r
        checks = iter((True, False))
        with self.assertRaises(ValueError):
            replace(self.port, verify_current=lambda: next(checks)).catalog()

    def test_owner_http_denial_and_fail_closed_current_transport(self):
        registry = FixtureService()
        registry.binding = BIND
        handler = server.handler_for(CFG, registry, procurement_search_service=self.port)
        def request(auth=True):
            h = object.__new__(handler)
            h.path=s.PATH
            h.command="GET"
            h.headers=Message()
            h.headers["Host"]=HOST
            if auth:
                h.headers["Tailscale-User-Login"]=LOGIN
            h.wfile=io.BytesIO()
            status={}
            h.send_response=lambda code:status.update(code=code)
            h.send_header=lambda *a:None
            h.end_headers=lambda:None
            h.do_GET()
            return status["code"], h.wfile.getvalue().decode()
        self.assertEqual(request(False)[0],403)
        self.assertEqual(self.transport.calls,[])
        status,body=request()
        self.assertEqual(status,200)
        self.assertIn("Охват рынка неизвестен",body)
        self.assertIn("Заказчик А",body)
        self.assertEqual(len(self.transport.calls),2)
        def unavailable(_):
            raise PermissionError("fixture secret must not leak")
        self.transport.change=unavailable
        status,body=request()
        self.assertEqual(status,503)
        self.assertNotIn("Заказчик А",body)
        self.assertNotIn("fixture secret",body)
        self.assertEqual(registry.calls,[])

    def test_mapping_requires_exact_scope_and_schema(self):
        raw={"schema":"amc.catalog-channel-binding/1","owner":asdict(BIND),
             "principal_sha256":"a"*64,"admission_sha256":"b"*64,"admitted_ids":[ROW.id]}
        self.assertEqual(CatalogChannelBinding.from_admitted_mapping(raw),CHANNEL)
        for bad in ({**raw,"admitted_ids":[ROW.id,ROW.id]},
                    {**raw,"admission_sha256":"bad"}, {**raw,"extra":True},
                    {**raw,"schema":"wrong"}, {**raw,"admitted_ids":[None]}):
            with self.assertRaises(ValueError):
                CatalogChannelBinding.from_admitted_mapping(bad)


if __name__=="__main__":
    unittest.main()
