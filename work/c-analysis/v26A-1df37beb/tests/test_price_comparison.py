import copy
import unittest

from submission_entrypoint import runtime_config
from test_baseline import CATALOG, FakeEnv, item
from test_native_agent import NativeBackend, xml

from lifemate.native_agent import run_agent
from lifemate.pipeline import run_sample
from lifemate.price_comparison import price_comparison, threshold_value


class PriceComparisonTests(unittest.TestCase):
    def setUp(self):
        self.item = {
            "request": "Vàng SJC bán ra trên 140 triệu thì nhắc tôi, chưa tới thì thôi."
        }
        self.call = {"name": "gold_price.get_price", "arguments": {"type": "sjc"}}
        self.result = {
            "ok": True,
            "prices": [
                {
                    "type": "sjc",
                    "sell": 140500000,
                    "buy": 138000000,
                    "unit": "VND/lượng",
                }
            ],
        }

    def test_strict_comparison_and_field_binding(self):
        before = copy.deepcopy((self.item, self.call, self.result))
        fact = price_comparison(self.item, self.call, self.result)
        self.assertTrue(fact["satisfied"])
        self.assertEqual(fact["observed"], "140500000")
        self.assertEqual((self.item, self.call, self.result), before)
        self.result["prices"][0]["sell"] = 140000000
        self.assertFalse(
            price_comparison(self.item, self.call, self.result)["satisfied"]
        )
        self.item["request"] = "Nếu vàng SJC mua vào dưới 140 triệu thì nhắc tôi."
        self.assertTrue(
            price_comparison(self.item, self.call, self.result)["satisfied"]
        )
        self.result["prices"][0]["buy"] = 140000000
        self.assertFalse(
            price_comparison(self.item, self.call, self.result)["satisfied"]
        )

    def test_explicit_number_units(self):
        for text, value in [
            ("140,5 triệu", 140500000),
            ("140500000 đồng", 140500000),
            ("một trăm bốn mươi triệu", 140000000),
            ("trăm ba mốt triệu", 131000000),
            ("hai lăm triệu", 25000000),
        ]:
            self.assertEqual(threshold_value(text), value)
        for text in (
            "140",
            "140.500 triệu",
            "140,5,0 triệu",
            "vài triệu",
            "140 triệu và 2 triệu",
            "một hai triệu",
        ):
            self.assertIsNone(threshold_value(text))

    def test_unclear_conditions_abstain(self):
        for request in (
            None,
            "Vàng SJC bao nhiêu",
            'Gửi tin "Vàng SJC bán ra trên 140 triệu thì nhắc tôi"',
            "Vàng SJC bán ra không dưới 140 triệu thì nhắc tôi",
            "Vàng SJC và vàng nhẫn bán ra trên 140 triệu thì nhắc tôi",
            "Vàng SJC mua vào hay bán ra trên 140 triệu thì nhắc tôi",
            "Vàng SJC bán ra trên 140 triệu thì nhắc tôi, à không khỏi",
            "Vàng SJC bán ra trên 140 triệu hoặc dưới 130 triệu thì nhắc tôi",
        ):
            self.item["request"] = request
            self.assertIsNone(price_comparison(self.item, self.call, self.result))

    def test_observation_provenance_and_invalid_values(self):
        for changes in (
            {"unit": "USD/oz"},
            {"sell": True},
            {"sell": "140500000"},
            {"sell": float("nan")},
            {"sell": float("inf")},
            {"sell": -1},
            {"type": "ring"},
        ):
            result = copy.deepcopy(self.result)
            result["prices"][0].update(changes)
            self.assertIsNone(price_comparison(self.item, self.call, result))
        for result in (
            {"ok": False, "prices": self.result["prices"]},
            {"ok": True, "prices": self.result["prices"] * 2},
            {},
            None,
        ):
            self.assertIsNone(price_comparison(self.item, self.call, result))
        for call in (
            {"name": "banking.get_balance", "arguments": {}},
            {"name": "gold_price.get_price", "arguments": {"type": "ring"}},
        ):
            self.assertIsNone(price_comparison(self.item, call, self.result))

    def test_no_labels_history_or_action_selection(self):
        expected = price_comparison(self.item, self.call, self.result)
        self.item.update(
            label={"price": 999},
            history=[{"result": {"sell": 0}}],
            hidden_state={"price": 0},
        )
        self.assertEqual(price_comparison(self.item, self.call, self.result), expected)
        self.item["request"] = "Xem giá vàng"
        self.assertIsNone(price_comparison(self.item, self.call, self.result))

    def test_native_actual_call_parity_and_feedback_order(self):
        result = self.result

        class Env(FakeEnv):
            def call(self, name, args):
                super().call(name, args)
                return copy.deepcopy(result)

        sample = item()
        sample["request"] = self.item["request"]
        sample["context"]["installed_apps"]["gold_price"] = {
            "tools": ["gold_price.get_price"]
        }
        catalog = {
            **CATALOG,
            "gold_price.get_price": {
                "name": "gold_price.get_price",
                "kind": "read",
                "parameters": {"properties": {"type": {"type": "string"}}},
            },
        }
        outputs = []
        for enabled in (False, True):
            backend = NativeBackend([xml("gold_price.get_price", type="sjc"), ""])
            env = Env()
            prediction, trace = run_agent(
                sample, catalog, env, backend, price_comparison_feedback=enabled
            )
            outputs.append(prediction)
            self.assertEqual(prediction["tool_calls"], env.get_tool_calls())
            self.assertEqual(len(backend.messages), 2)
            messages = backend.messages[-1]
            if enabled:
                self.assertEqual(messages[-2]["role"], "tool")
                self.assertEqual(messages[-1]["role"], "user")
                self.assertIn("140500000 > 140000000", messages[-1]["content"])
                self.assertTrue(trace["trace"][0]["price_comparison"]["satisfied"])
            else:
                self.assertEqual(messages[-1]["role"], "tool")
        self.assertEqual(*outputs)

    def test_step_budget_is_unchanged(self):
        backend = NativeBackend([""])
        _, trace = run_agent(
            item(),
            CATALOG,
            FakeEnv(),
            backend,
            price_comparison_feedback=True,
            max_steps=1,
        )
        self.assertEqual(len(backend.messages), 1)
        self.assertEqual(trace["stop_reason"], "final_text")

    def test_runtime_opt_in_and_controller_scope(self):
        self.assertTrue(
            runtime_config({"price_comparison_feedback": True})[
                "price_comparison_feedback"
            ]
        )
        self.assertFalse(runtime_config({})["price_comparison_feedback"])
        with self.assertRaises(ValueError):
            runtime_config({"price_comparison_feedback": "true"})
        with self.assertRaisesRegex(ValueError, "native only"):
            run_sample(
                {},
                "train",
                ".",
                CATALOG,
                FakeEnv(),
                NativeBackend([]),
                controller="baseline",
                price_comparison_feedback=True,
            )
