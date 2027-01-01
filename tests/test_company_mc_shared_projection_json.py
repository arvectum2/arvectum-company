"""Byte-level compatibility of the offline report serialization helper."""
import unittest

from tools import company_mc_brief_projection as brief
from tools import company_mc_linked_board_expand as linked
from tools import company_mc_pilot_report as pilot
from tools import company_mc_pilot_runner as runner


class SharedProjectionJsonTests(unittest.TestCase):
    def test_established_wire_bytes_and_nonfinite_rejection(self):
        self.assertIs(linked._json_bytes, brief.projection_json_bytes)
        self.assertIs(pilot._bytes, brief.projection_json_bytes)
        value = {"z": [None, 0, False], "a": {"я": "данные", "b": 1}}
        expected = '{"a":{"b":1,"я":"данные"},"z":[null,0,false]}\n'.encode("utf-8")
        for serializer in (brief.projection_json_bytes, linked._json_bytes, pilot._bytes, runner._bytes):
            self.assertEqual(serializer(value), expected)
            for nonfinite in (float("nan"), float("inf"), float("-inf")):
                with self.assertRaises(ValueError):
                    serializer({"bad": nonfinite})
        self.assertEqual(runner._bytes(value=value), expected)


if __name__ == "__main__":
    unittest.main()
