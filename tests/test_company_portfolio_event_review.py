import unittest

from tools.company_portfolio_event_review import (
    MATERIAL_DOMAINS, ROUTINE_DOMAINS, prepare_event_review,
)


class EventReviewTests(unittest.TestCase):
    def setUp(self):
        self.args = dict(
            allowed_portfolio_refs=["PORT-004", "PORT-009"],
            portfolio_refs=["PORT-009"],
            domain="product_release_blocker", material=True,
            source_refs=["synthetic:one"], description="synthetic material event",
        )

    def prepare(self, **overrides):
        return prepare_event_review(**(self.args | overrides))

    def test_material_proposal_exact_fields_no_authority(self):
        for domain in MATERIAL_DOMAINS:
            with self.subTest(domain=domain):
                self.assertEqual(self.prepare(domain=domain), {
                    "portfolio_refs": ["PORT-009"], "domain": domain,
                    "material_review_candidate": True,
                    "source_refs": ["synthetic:one"],
                    "description": "synthetic material event",
                    "review_mode": "event_triggered", "recommendation": None,
                    "decision_ready": False, "authority_provided": False,
                })

    def test_nonmaterial_events_do_not_trigger(self):
        for domain in MATERIAL_DOMAINS | ROUTINE_DOMAINS:
            with self.subTest(domain=domain):
                result = self.prepare(domain=domain, material=False)
                self.assertIsNone(result["review_mode"])
                self.assertFalse(result["material_review_candidate"])
                self.assertFalse(result["decision_ready"])
                self.assertFalse(result["authority_provided"])

    def test_routine_event_cannot_become_material(self):
        for domain in ROUTINE_DOMAINS:
            with self.subTest(domain=domain):
                with self.assertRaises(ValueError):
                    self.prepare(domain=domain, material=True)

    def test_no_implicit_or_unknown_node(self):
        for values in (["PORT-001"], ["PORT-009", "PORT-001"]):
            with self.subTest(values=values):
                with self.assertRaises(ValueError):
                    self.prepare(portfolio_refs=values)
        with self.assertRaises(TypeError):
            prepare_event_review(**{
                k: v for k, v in self.args.items()
                if k != "allowed_portfolio_refs"
            })

    def test_malformed_or_duplicate_scope_nodes(self):
        for values in ([], (), None, "PORT-009", [{}], [["PORT-009"]],
                       [True], ["PORT-000"], ["PORT-09"],
                       ["PORT-009", "PORT-009"]):
            with self.subTest(values=values):
                with self.assertRaises(ValueError):
                    self.prepare(allowed_portfolio_refs=values)

    def test_malformed_duplicate_or_excess_selected_nodes(self):
        too_many = [f"PORT-{i:03d}" for i in range(1, 10)]
        with self.assertRaises(ValueError):
            self.prepare(allowed_portfolio_refs=too_many, portfolio_refs=too_many)
        for values in ([], (), None, "PORT-009", [{}], [["PORT-009"]],
                       [True], ["PORT-000"], ["PORT-09"],
                       ["PORT-009", "PORT-009"]):
            with self.subTest(values=values):
                with self.assertRaises(ValueError):
                    self.prepare(portfolio_refs=values)

    def test_invalid_domain_type_and_material_flag(self):
        for domain in (None, [], {}, True, "unknown"):
            with self.subTest(domain=domain):
                with self.assertRaises(ValueError):
                    self.prepare(domain=domain)
        for material in (None, "true", 1, 0, [], {}):
            with self.subTest(material=material):
                with self.assertRaises(ValueError):
                    self.prepare(material=material)

    def test_invalid_evidence_and_description(self):
        for values in ([], "synthetic", None, [{}], [["synthetic"]],
                       [True], [""], [" "], ["synthetic", None]):
            with self.subTest(values=values):
                with self.assertRaises(ValueError):
                    self.prepare(source_refs=values)
        for description in (None, [], {}, 1, "", " ", "x" * 4001):
            with self.subTest(description=description):
                with self.assertRaises(ValueError):
                    self.prepare(description=description)

    def test_input_and_result_lists_cannot_mutually_mutate(self):
        result = self.prepare()
        self.args["allowed_portfolio_refs"].append("PORT-111")
        self.args["portfolio_refs"].append("PORT-111")
        self.args["source_refs"].append("synthetic:two")
        self.assertEqual(result["portfolio_refs"], ["PORT-009"])
        self.assertEqual(result["source_refs"], ["synthetic:one"])
        result["portfolio_refs"].append("PORT-222")
        result["source_refs"].append("synthetic:three")
        self.assertNotIn("PORT-222", self.args["portfolio_refs"])
        self.assertNotIn("synthetic:three", self.args["source_refs"])

    def test_references_preserve_order_and_original_text(self):
        result = self.prepare(
            portfolio_refs=["PORT-009", "PORT-004"],
            source_refs=[" synthetic:first ", "synthetic:second", "synthetic:second"],
            description=" review ",
        )
        self.assertEqual(result["portfolio_refs"], ["PORT-009", "PORT-004"])
        self.assertEqual(result["source_refs"],
                         [" synthetic:first ", "synthetic:second", "synthetic:second"])
        self.assertEqual(result["description"], " review ")


if __name__ == "__main__":
    unittest.main()
