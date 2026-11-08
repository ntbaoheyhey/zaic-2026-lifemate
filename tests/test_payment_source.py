import copy
import unittest

from test_baseline import FakeEnv
from test_native_agent import NativeBackend, xml

from lifemate.native_agent import run_agent
from lifemate.payment_source import repair_payment_source
from lifemate.pipeline import run_sample


class PaymentSourceTests(unittest.TestCase):
    def setUp(self):
        self.action = {
            "name": "bill_payment.pay",
            "arguments": {"bill_id": "test-bill", "source": "ewallet"},
        }
        self.item = {
            "request": "Trả tiền mạng bằng ví, ví không đủ thì trừ vào tài khoản ngân hàng nhé."
        }
        self.observations = [
            (
                {"name": "bill_payment.list_bills", "arguments": {}},
                {
                    "ok": True,
                    "bills": [{"id": "test-bill", "amount": 600, "paid": False}],
                },
            ),
            (
                {"name": "ewallet.get_balance", "arguments": {}},
                {"ok": True, "balance": 400},
            ),
        ]

    def test_observed_insufficient_wallet_uses_explicit_bank_fallback(self):
        for verb in [
            "trừ vào tài khoản",
            "trả bằng",
            "thanh toán qua",
            "lấy tiền",
            "dùng",
        ]:
            item = {
                "request": f"Trả tiền điện bằng ví, ví không đủ thì {verb} ngân hàng nhé."
            }
            before = copy.deepcopy((self.action, item, self.observations))
            call, evidence = repair_payment_source(self.action, item, self.observations)
            self.assertEqual(
                call["arguments"], {"bill_id": "test-bill", "source": "bank"}
            )
            self.assertEqual((evidence["balance"], evidence["amount"]), (400, 600))
            self.assertEqual((self.action, item, self.observations), before)

    def test_equal_sufficient_or_invalid_balances_are_not_repaired(self):
        for balance in [600, 601, -1, None, True, "400", float("nan"), float("inf")]:
            observations = copy.deepcopy(self.observations)
            observations[-1][1]["balance"] = balance
            self.assertEqual(
                repair_payment_source(self.action, self.item, observations),
                (self.action, None),
            )

    def test_requires_current_explicit_authorization_and_respects_negation(self):
        for text in [
            "Trả tiền mạng bằng ví đi.",
            "Ví không đủ, xem ngân hàng còn bao nhiêu.",
            "Trả tiền điện bằng ví, ví không đủ thì không làm gì, xem ngân hàng sau.",
            "Trả tiền điện bằng ví, ví không đủ thì đừng dùng ngân hàng.",
            "Trả tiền điện bằng ví, ví không đủ thì dùng ngân hàng khi tôi đồng ý.",
            "Trả tiền điện bằng ví, ví không đủ thì hỏi trước rồi lấy ngân hàng.",
            "Đừng trả tiền điện bằng ví, ví không đủ thì trả bằng ngân hàng.",
            'Đọc lại câu "ví không đủ thì trả bằng ngân hàng".',
        ]:
            with self.subTest(text=text):
                item = {
                    "request": text,
                    "history": [{"text": self.item["request"]}],
                    "label": self.item,
                }
                self.assertEqual(
                    repair_payment_source(self.action, item, self.observations),
                    (self.action, None),
                )

    def test_missing_duplicate_paid_failed_or_stale_evidence_abstains(self):
        cases = [[], self.observations[:1], self.observations[1:]]
        for kind in ["duplicate", "paid", "failed", "stale-wallet", "stale-payment"]:
            obs = copy.deepcopy(self.observations)
            if kind == "duplicate":
                obs[0][1]["bills"] *= 2
            elif kind == "paid":
                obs[0][1]["bills"][0]["paid"] = True
            elif kind == "failed":
                obs[-1][1]["ok"] = False
            else:
                name = (
                    "ewallet.transfer" if kind == "stale-wallet" else "bill_payment.pay"
                )
                obs.append(({"name": name, "arguments": {}}, {"ok": True}))
            cases.append(obs)
        for obs in cases:
            with self.subTest(obs=obs):
                self.assertEqual(
                    repair_payment_source(self.action, self.item, obs),
                    (self.action, None),
                )

    def test_never_selects_another_bill_or_creates_a_missing_call(self):
        for action in [
            {"name": "bill_payment.pay", "arguments": {"source": "ewallet"}},
            {
                "name": "bill_payment.pay",
                "arguments": {"source": "bank", "bill_id": "test-bill"},
            },
            {
                "name": "bill_payment.pay",
                "arguments": {"source": "ewallet", "bill_id": "other"},
            },
            {
                "name": "ewallet.transfer",
                "arguments": {"source": "ewallet", "bill_id": "test-bill"},
            },
        ]:
            self.assertEqual(
                repair_payment_source(action, self.item, self.observations),
                (action, None),
            )

    def test_no_hidden_state_and_repeat_guard_retains_only_actual_calls(self):
        observed = {call["name"]: result for call, result in self.observations}

        class PaymentEnv(FakeEnv):
            def call(self, name, args):
                super().call(name, args)
                return copy.deepcopy(observed.get(name, {"ok": True, "done": True}))

        names = ["bill_payment.list_bills", "ewallet.get_balance", "bill_payment.pay"]
        catalog = {
            name: {"name": name, "parameters": {"properties": {}}} for name in names
        }
        catalog["bill_payment.pay"]["parameters"]["properties"] = {
            "bill_id": {"type": "string"},
            "source": {"type": "string"},
        }
        sample = {
            **self.item,
            "history": [],
            "context": {
                "installed_apps": {
                    "bill_payment": {"tools": names[:1] + names[2:]},
                    "ewallet": {"tools": names[1:2]},
                }
            },
        }
        for enabled in [False, True]:
            env = PaymentEnv()
            backend = NativeBackend(
                [
                    xml("bill_payment.list_bills"),
                    xml("ewallet.get_balance"),
                    xml("bill_payment.pay", bill_id="test-bill", source="ewallet"),
                    xml("bill_payment.pay", bill_id="test-bill", source="bank"),
                    "",
                ]
            )
            pred, trace = run_agent(
                sample,
                catalog,
                env,
                backend,
                payment_source_grounding=enabled,
                block_repeated_calls=True,
            )
            self.assertEqual(pred["tool_calls"], env.get_tool_calls())
            self.assertEqual(len(pred["tool_calls"]), 3 if enabled else 4)
            self.assertEqual(
                pred["tool_calls"][2]["arguments"]["source"],
                "bank" if enabled else "ewallet",
            )
            self.assertEqual(
                sum("payment_source_grounding" in event for event in trace["trace"]),
                int(enabled),
            )
            if enabled:
                self.assertTrue(
                    any(event.get("repeated_call_blocked") for event in trace["trace"])
                )
        with self.assertRaisesRegex(ValueError, "native"):
            run_sample(
                {},
                "train",
                ".",
                catalog,
                PaymentEnv(),
                backend,
                payment_source_grounding=True,
            )
