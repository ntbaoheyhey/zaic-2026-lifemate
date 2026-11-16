import copy
import unittest

from v18_function_mask import augment


class FunctionMaskTest(unittest.TestCase):
    def setUp(self):
        self.spec = {
            "name": "travel.book",
            "description": "Book a trip with details",
            "parameters": {
                "type": "object",
                "properties": {
                    "destination": {
                        "type": "string",
                        "description": "Travel destination",
                    },
                    "people": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {"name": {"type": "string"}},
                            "required": ["name"],
                        },
                    },
                    "metadata": {"type": "object", "additionalProperties": True},
                },
                "required": ["destination", "people"],
            },
        }
        self.meta = {
            "name": "sys.ask_missing_info",
            "parameters": {
                "type": "object",
                "properties": {
                    "tool_name": {"type": "string"},
                    "params": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["tool_name", "params"],
            },
        }
        self.tools = [
            {"type": "function", "function": x} for x in (self.spec, self.meta)
        ]
        self.call = {
            "name": "travel.book",
            "arguments": {
                "destination": "destination",
                "people": [{"name": "travel.book"}],
                "metadata": {"name": "destination"},
            },
        }
        self.target = {
            "role": "assistant",
            "content": "",
            "tool_calls": [{"id": "call_0", "type": "function", "function": self.call}],
        }
        self.messages = [
            {"role": "system", "content": 'Apps: ["travel"]. Use travel.book.'},
            copy.deepcopy(self.target),
            {
                "role": "tool",
                "name": "travel.book",
                "content": '{"name":"destination"}',
            },
        ]

    def test_schema_calls_history_and_values_remain_consistent(self):
        before = copy.deepcopy((self.messages, self.target, self.tools))
        result = augment(*before, seed=17, mask_ratio=1)
        mapping = result["mapping"]
        name = mapping["tools"]["travel.book"]
        keys = mapping["parameters"]["travel.book"]
        args = result["target"]["tool_calls"][0]["function"]["arguments"]
        self.assertEqual(args[keys["destination"]], "destination")
        self.assertEqual(args[keys["people"]], [{keys["name"]: "travel.book"}])
        self.assertEqual(args[keys["metadata"]], {"name": "destination"})
        spec = next(
            x["function"] for x in result["tools"] if x["function"]["name"] == name
        )
        self.assertEqual(
            spec["parameters"]["required"], [keys["destination"], keys["people"]]
        )
        self.assertEqual(result["messages"][1], result["target"])
        self.assertEqual(result["messages"][2]["name"], name)
        self.assertEqual(result["messages"][2]["content"], self.messages[2]["content"])
        self.assertEqual(before, (self.messages, self.target, self.tools))
        self.assertEqual(result, augment(*before, seed=17, mask_ratio=1))
        self.assertNotEqual(
            result["mapping"], augment(*before, seed=18, mask_ratio=1)["mapping"]
        )

    def test_meta_references_follow_referred_tool_schema(self):
        target = copy.deepcopy(self.target)
        target["tool_calls"][0]["function"] = {
            "name": "sys.ask_missing_info",
            "arguments": {"tool_name": "travel.book", "params": ["destination"]},
        }
        result = augment(self.messages, target, self.tools, seed=18, mask_ratio=1)
        call = result["target"]["tool_calls"][0]["function"]
        self.assertEqual(call["name"], "sys.ask_missing_info")
        self.assertEqual(
            call["arguments"]["tool_name"], result["mapping"]["tools"]["travel.book"]
        )
        self.assertEqual(
            call["arguments"]["params"],
            [result["mapping"]["parameters"]["travel.book"]["destination"]],
        )

    def test_unmasked_retains_calls_and_schema(self):
        result = augment(self.messages, self.target, self.tools, seed=17, mask_ratio=0)
        self.assertFalse(result["masked"])
        self.assertEqual(result["target"], self.target)
        self.assertEqual(result["messages"], self.messages)
        self.assertCountEqual(result["tools"], self.tools)

    def test_duplicate_and_unsupported_schema_fail_closed(self):
        with self.assertRaises(ValueError):
            augment([], self.target, self.tools * 2, seed=1)
        tools = copy.deepcopy(self.tools)
        tools[0]["function"]["parameters"]["$ref"] = "#/definitions/params"
        with self.assertRaises(ValueError):
            augment([], self.target, tools, seed=1)


if __name__ == "__main__":
    unittest.main()
