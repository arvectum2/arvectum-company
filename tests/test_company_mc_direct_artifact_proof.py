import copy
import json
import unittest
from unittest.mock import patch

from tools.company_mc_direct_artifact_proof import project_direct_artifact_proof as project
from tools.company_mc_pilot_runner import _bytes, _sha


AS_OF = "2031-04-07T12:00:00.000000Z"
PREPARED = "2031-04-07T08:15:00.000000Z"
SCAN = "2031-04-07T06:15:00Z"
PINS = {"inventory": "a"*64, "base_report": "b"*64, "config": "c"*64}


def fixture():
    # Synthetic output bytes only; production artifact verification is outside
    # the adapter and must be performed by an independently authorized caller.
    output_bytes = {"report-input.json": b"synthetic",
                    "report.html": b"<!doctype html>synthetic"}
    outputs = {k: {"sha256": _sha(v), "bytes": len(v)} for k, v in output_bytes.items()}
    receipt = {"schema": "company.mc.pilot-run-receipt/1", "status": "complete",
               "run_name": "amc-pilot-20310407T081500000000Z", "assessed_at": PREPARED,
               "prepared_at": PREPARED, "watch_report_sha256": "d"*64,
               "watch_scanned_at": SCAN, "input_sha256": dict(PINS),
               "outputs": copy.deepcopy(outputs),
               "local_revision_observations": [{"repository": "SYNTHETIC_PRIVATE_MARKER"}],
               "remote_current_verified": False, "actual_acceptance_verified": False,
               "execution_authorized": False}
    verified = {"schema": "company.mc.verified-pilot-artifacts/1", "origin": "direct",
                "run_name": receipt["run_name"], "receipt_sha256": _sha(_bytes(receipt)),
                "outputs": copy.deepcopy(outputs)}
    return receipt, verified


def resign(receipt, verified):
    """Synthetic changed receipt and independent fixture metadata only."""
    verified["receipt_sha256"] = _sha(_bytes(receipt))
    verified["run_name"] = receipt["run_name"]


class ProducerTests(unittest.TestCase):
    def build(self, receipt, verified, *, as_of=AS_OF, pins=PINS):
        return project(receipt, verified, expected_input_sha256=pins, as_of=as_of)

    def test_exact_consumer_proof_no_raw_data(self):
        receipt, verified = fixture()
        before = copy.deepcopy((receipt, verified))
        expected = {"schema": "awm.amc-validated-direct-artifacts/1", "origin": "direct",
                    "receipt_sha256": verified["receipt_sha256"],
                    "report_input": verified["outputs"]["report-input.json"],
                    "report_html": verified["outputs"]["report.html"]}
        actual = self.build(receipt, verified)
        self.assertEqual(actual, expected)
        self.assertEqual((receipt, verified), before)
        self.assertNotIn("SYNTHETIC_PRIVATE_MARKER", json.dumps(actual))
        self.assertNotIn("projects", actual)
        actual["report_input"]["bytes"] = 1
        self.assertEqual((receipt, verified), before)

    def test_stale_source_remains_historical_not_current(self):
        receipt, verified = fixture()
        self.assertEqual(self.build(receipt, verified),
                         self.build(receipt, verified, as_of="2031-05-15T00:00:00.000000Z"))
        self.assertIsNone(self.build(receipt, verified, as_of="2031-04-07T08:14:59.999999Z"))
        self.assertIsNone(self.build(receipt, verified, as_of="2031-04-07"))

    def test_receipt_and_verified_metadata_are_both_required(self):
        receipt, verified = fixture()
        for left,right in ((receipt,None),(None,verified),({},verified),(receipt,{})):
            self.assertIsNone(self.build(left,right))
        for key,value in (("origin","automatic"),("origin",None),("schema","not-admitted"),
                          ("run_name","amc-pilot-20310407T081501000000Z"),
                          ("receipt_sha256","a"*64),("receipt_sha256","A"*64),
                          ("raw_report","secret")):
            r,v = fixture()
            v[key] = value
            with self.subTest(key=key,value=value):
                self.assertIsNone(self.build(r,v))

    def test_output_pin_and_size_are_exact(self):
        for leaf in ("report-input.json","report.html"):
            for key, value in (("sha256","0"*64),("sha256","A"*64),("bytes",True),
                               ("bytes",0),("bytes",-1),("bytes",10**100)):
                r,v = fixture()
                v["outputs"][leaf][key] = value
                with self.subTest(leaf=leaf,key=key,value=value):
                    self.assertIsNone(self.build(r,v))
            r,v = fixture()
            v["outputs"][leaf]["bytes"] += 1
            self.assertIsNone(self.build(r,v))
        r,v = fixture()
        v["outputs"]["extra"] = {"sha256":"a"*64,"bytes":1}
        self.assertIsNone(self.build(r,v))
        r,v = fixture()
        r["outputs"]["report.html"]["bytes"] = 32*1024*1024+1
        v["outputs"] = copy.deepcopy(r["outputs"])
        resign(r,v)
        self.assertIsNone(self.build(r,v))

    def test_receipt_canonical_pin_and_existing_selector_contract(self):
        r,v=fixture()
        r["local_revision_observations"][0]["repository"]="ALTERED"
        self.assertIsNone(self.build(r,v))  # canonical digest mismatch
        for key, value in (("status","failed"),("remote_current_verified",True),
                          ("actual_acceptance_verified",True),("execution_authorized",True),
                          ("run_name","amc-pilot-20310407T081501000000Z"),
                          ("prepared_at","2031-04-07T08:15:00Z"),
                          ("watch_scanned_at","2031-04-05T00:00:00Z"),
                          ("watch_scanned_at","2031-04-07T09:15:00Z"),
                          ("assessed_at","2031-04-07T09:15:00.000000Z"),
                          ("watch_report_sha256","broken"),
                          ("local_revision_observations","raw"),
                          ("raw","not allowed")):
            r,v=fixture()
            r[key]=value
            resign(r,v)
            with self.subTest(key=key):
                self.assertIsNone(self.build(r,v))
        r,v=fixture()
        self.assertIsNone(self.build(r,v,pins={**PINS,"config":"f"*64}))

    def test_no_io_and_no_scheduled_inference(self):
        r,v=fixture()
        def forbidden(*_, **__):
            raise AssertionError("unexpected I/O")
        with patch("builtins.open", forbidden), patch("os.open", forbidden), \
             patch("subprocess.run", forbidden), patch("socket.socket", forbidden):
            proof=self.build(r,v)
        self.assertEqual(proof["origin"],"direct")
        self.assertNotIn("automatic",proof)
        self.assertNotIn("fresh",proof)


if __name__ == "__main__":
    unittest.main()
