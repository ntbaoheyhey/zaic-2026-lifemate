import unittest

from research_postprocess import closest_name, insert_reads, numeric_words, repair_call


class ResearchPostprocessTests(unittest.TestCase):
    def test_names_require_unique_margin_and_never_force_a_match(self):
        options = {"max_distance": 1, "min_ratio": 0.9, "min_margin": 0.1}
        self.assertEqual(
            closest_name("phong khach", ["Phòng khách"], **options), "Phòng khách"
        )
        self.assertEqual(closest_name("Mai", ["Mái", "Mãi"], **options), "Mai")
        self.assertEqual(
            closest_name("nội dung mới", ["Phòng khách"], **options), "nội dung mới"
        )

    def test_numeric_conversion_is_schema_bound_and_complete(self):
        value = "năm trăm nghìn"
        self.assertEqual(numeric_words(value, {"type": "integer"}), 500000)
        self.assertEqual(numeric_words(value, {"type": "string"}), value)
        self.assertEqual(numeric_words(value, {"type": ["string", "integer"]}), value)
        self.assertEqual(numeric_words(value, {"type": "integer", "enum": [5]}), value)
        self.assertEqual(
            numeric_words(value, {"type": "integer", "maximum": 100}), value
        )
        for text in ("hai triệu hoặc ba triệu", "năm trăm đồng", "12A", "- một"):
            self.assertEqual(numeric_words(text, {"type": "integer"}), text)

    def test_defaults_do_not_change_calls_and_identifier_paths_are_rejected(self):
        call = {"name": "app.lookup", "arguments": {"query": "Mai"}}
        catalog = {
            "app.lookup": {
                "app": "app",
                "parameters": {"properties": {"query": {"type": "string"}}},
            }
        }
        rule = {
            "entity_arguments": [
                {"tool": "app.lookup", "argument": "query", "path": "items/[]/id"}
            ]
        }
        self.assertEqual(repair_call(call, catalog, {}, rule), call)
        with self.assertRaises(ValueError):
            repair_call(call, catalog, {}, rule, enabled=True)

    def test_read_insertion_respects_schema_availability_duplicates_and_budget(self):
        catalog = {"app.list": {"kind": "read", "parameters": {"required": []}}}
        rules = {"reads_before_write": [{"write": "app.set", "read": "app.list"}]}
        calls = [{"name": "app.set", "arguments": {}}]
        self.assertEqual(insert_reads(calls, catalog, {"app.list"}, rules), calls)
        self.assertEqual(
            insert_reads(calls, catalog, set(), rules, enabled=True), calls
        )
        self.assertEqual(
            insert_reads(
                calls, catalog, {"app.list"}, rules, enabled=True, max_calls=1
            ),
            calls,
        )
        result = insert_reads(calls * 2, catalog, {"app.list"}, rules, enabled=True)
        self.assertEqual(
            [c["name"] for c in result], ["app.list", "app.set", "app.set"]
        )
        catalog["app.list"]["parameters"]["required"] = ["query"]
        with self.assertRaises(ValueError):
            insert_reads(calls, catalog, {"app.list"}, rules, enabled=True)
