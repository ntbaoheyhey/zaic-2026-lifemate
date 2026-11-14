"""C26 schema, provenance and independent invented-state checks; CPU only."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
import tempfile
from pathlib import Path


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def dump(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def canonical(data):
    return hashlib.sha256(
        json.dumps(
            data,
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        ).encode()
    ).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--data-root", type=Path, required=True)
    p.add_argument("--directory", type=Path, required=True)
    args = p.parse_args()
    c, d, kit, out = (
        Path.cwd(),
        args.source.resolve(),
        args.data_root.resolve(),
        args.directory,
    )
    sys.dont_write_bytecode = True
    sys.path[:0] = [str(d / "src"), str(d / "scripts"), str(c / "scripts")]
    from v19_program_tasks import blueprints
    from v19_synthetic import load_runtime
    from v25_build_cards import build
    from v25_card_evidence import fixture_evidence, train_evidence

    allowed = {
        kit / "train/train.jsonl",
        kit / "train/train_tools_catalog.json",
        kit / "public_test/public_test_tools_catalog.json",
    }
    observed = set()

    def audit(event, arguments):
        if event != "open" or not isinstance(arguments[0], (str, bytes)):
            return
        path = Path(arguments[0]).resolve()
        if path.is_relative_to(kit):
            if path not in allowed and not (
                path.suffix in {".py", ".pyc"} and "zaic_tools" in path.parts
            ):
                raise PermissionError("Disallowed kit input for C26")
            observed.add(str(path.relative_to(kit)))
        for forbidden in ("outputs/handoff/v22/C/analysis-public", "outputs/public"):
            if path.is_relative_to((c / forbidden).resolve()):
                raise PermissionError("Analysis quarantine is not a card source")

    sys.addaudithook(audit)
    handoff = c / "outputs/handoff/v22"
    train = train_evidence(kit, handoff / "datasets.json")
    fixtures = fixture_evidence(kit, c / "scripts")
    for name, data, reference in (
        ("train-recomputed.json", train, "v25D-card-train-evidence-v2.json"),
        ("fixtures-recomputed.json", fixtures, "v25D-card-fixture-evidence.json"),
    ):
        dump(out / name, data)
        assert canonical(data) == canonical(
            json.loads((handoff / reference).read_text())
        ), name
    card_path = d / "data/tool_cards/cards-v1.json"
    cards = json.loads(card_path.read_text())
    rebuilt = build(kit, train, fixtures, "full")
    assert (
        json.dumps(rebuilt, ensure_ascii=False, indent=2) + "\n"
    ).encode() == card_path.read_bytes()
    catalogs = {
        split: json.loads((kit / split / (split + "_tools_catalog.json")).read_text())
        for split in ("train", "public_test")
    }
    schemas = {
        (tool["name"], canonical(tool["parameters"])): tool
        for catalog in catalogs.values()
        for app in catalog["apps"]
        for tool in app["tools"]
    }
    runtime = load_runtime(kit / "public_test/zaic_tools")
    examples = 0
    for card in cards:
        tool = schemas[card["tool"], card["schema_sha256"]]
        assert set(card["params"]) <= tool["parameters"]["properties"].keys()
        for example in card.get("examples", []):
            assert example["name"] == card["tool"]
            assert (
                runtime.schema_error(
                    example["name"],
                    example["arguments"],
                    {example["name"]: tool},
                    {example["name"]},
                )
                is None
            )
            examples += 1
    new = [
        "grocery.checkout",
        "recipes.save",
        "parking.end_session",
        "public_transit.find_routes",
        "pantry.consume",
        "train_bus_tickets.cancel",
        "ecommerce.checkout",
        "event_tickets.book",
        "stocks.place_order",
        "translator.translate",
        "habit_tracker.log",
    ]
    records = []
    with tempfile.TemporaryDirectory(prefix="c26-independent-") as temporary:
        root = Path(temporary)
        split = root / "private_test"
        split.mkdir()
        dump(split / "private_test_tools_catalog.json", catalogs["public_test"])

        def environment(state, label):
            path = split / "private_test_environment" / label / "state.json"
            path.parent.mkdir(parents=True)
            dump(path, state)
            return runtime.ToolEnv("private_test", label, root=root)

        def execute(env, name, arguments, fixture):
            before = copy.deepcopy(env.get_state())
            valid = env.validate(name, arguments)
            result = env.call(name, arguments)
            assert valid["ok"] and result["ok"], (name, valid, result)
            record = {
                "tool": name,
                "fixture": fixture,
                "arguments": arguments,
                "validation": valid,
                "result": copy.deepcopy(result),
                "before": before,
                "after": copy.deepcopy(env.get_state()),
            }
            return record

        tasks = blueprints(catalogs["public_test"])
        for index, name in enumerate(new):
            task = next(
                t for t in tasks if any(x["name"] == name for x in t["reference_calls"])
            )
            env = environment(task["initial_state"], f"new-{index}")
            for call in task["reference_calls"]:
                record = execute(
                    env, call["name"], call["arguments"], task["template_id"]
                )
                if call["name"] == name:
                    records.append(record)
                    break
        all_tools = [
            t["name"] for a in catalogs["public_test"]["apps"] for t in a["tools"]
        ]
        state = {
            "_meta": {"tools": all_tools, "current_time": "2026-02-03T08:00:00+07:00"},
            "smart_home": {
                "devices": [
                    {
                        "id": "audit-ac",
                        "type": "climate",
                        "room": "studio",
                        "floor": 2,
                        "state": {"mode": "off", "temperature": 26},
                    }
                ],
                "scenes": [{"id": "audit-scene", "name": "audit scene", "actions": []}],
            },
            "banking": {
                "accounts": [{"id": "audit-account", "balance": 10000}],
                "beneficiaries": [{"id": "audit-beneficiary", "name": "audit payee"}],
                "transactions": [],
            },
            "bill_payment": {
                "bills": [
                    {
                        "id": "audit-bill",
                        "amount": 700,
                        "paid": False,
                        "type": "electricity",
                    }
                ],
                "autopays": [],
            },
            "contacts": {
                "contacts": [
                    {
                        "id": "audit-contact",
                        "name": "audit recipient",
                        "phone": "0123456789",
                        "email": "original@example.invalid",
                    }
                ]
            },
            "calendar": {"events": []},
            "sms": {"messages": []},
            "food_delivery": {
                "restaurants": [
                    {
                        "id": "audit-restaurant",
                        "merchant_id": "audit-merchant",
                        "name": "audit restaurant",
                        "menu": [],
                    }
                ]
            },
            "ewallet": {"balance": 10000, "transactions": []},
        }
        old = [
            ("smart_home.get_status", {}),
            ("smart_home.climate_set", {"device_id": "audit-ac", "mode": "cool"}),
            (
                "banking.transfer",
                {
                    "from_account_id": "audit-account",
                    "beneficiary_id": "audit-beneficiary",
                    "amount": 500,
                },
            ),
            ("bill_payment.pay", {"bill_id": "audit-bill", "source": "ewallet"}),
            ("contacts.update", {"contact_id": "audit-contact", "phone": "0987654321"}),
            (
                "calendar.create_event",
                {"title": "audit event", "start": "2026-02-04T09:00:00+07:00"},
            ),
            ("sms.send", {"phone_number": "0123456789", "content": "audit message"}),
            ("food_delivery.list_restaurants", {}),
            ("ewallet.pay_qr", {"merchant_id": "audit-merchant", "amount": 300}),
        ]
        for index, (name, arguments) in enumerate(old):
            env = environment(copy.deepcopy(state), f"old-{index}")
            record = execute(env, name, arguments, "independent-program-invented")
            records.append(record)
            after, result = record["after"], record["result"]
            if name == "smart_home.get_status":
                assert "scenes" in result and "scenes" not in env.call(
                    name, {"room": "studio"}
                )
                assert record["before"] == after
            if name == "smart_home.climate_set":
                assert after["smart_home"]["devices"][0]["state"] == {
                    "mode": "cool",
                    "temperature": 26,
                }
            if name == "banking.transfer":
                assert after["banking"]["accounts"][0]["balance"] == 9500
                assert (
                    after["banking"]["transactions"][0]["beneficiary_id"]
                    == "audit-beneficiary"
                )
            if name == "bill_payment.pay":
                assert (
                    after["bill_payment"]["bills"][0]["paid"]
                    and after["ewallet"]["balance"] == 9300
                )
                assert after["bill_payment"]["autopays"] == []
            if name == "contacts.update":
                assert (
                    after["contacts"]["contacts"][0]["email"]
                    == "original@example.invalid"
                )
                assert not env.validate(name, {"contact_id": "audit-contact"})["ok"]
            if name == "calendar.create_event":
                assert (
                    after["calendar"]["events"][0]["end"] == "2026-02-04T10:00:00+07:00"
                )
            if name == "sms.send":
                assert len(after["sms"]["messages"]) == 1
                assert not env.validate(name, {"content": "audit"})["ok"]
            if name == "food_delivery.list_restaurants":
                assert (
                    result["restaurants"][0]["id"]
                    != result["restaurants"][0]["merchant_id"]
                )
                assert record["before"] == after
            if name == "ewallet.pay_qr":
                assert after["ewallet"]["balance"] == 9700
                assert (
                    after["ewallet"]["transactions"][0]["merchant_id"]
                    == "audit-merchant"
                )
    dump(out / "independent-behavior.json", records)
    receipt = {
        "cards_sha256": sha(card_path),
        "cards": len(cards),
        "schemas_checked": len(cards),
        "examples_checked": examples,
        "train_evidence_recomputed_identical": True,
        "fixture_evidence_recomputed_identical": True,
        "cards_byte_identical_rebuild": True,
        "train_sources": train["included_sources"],
        "excluded_dev": train["excluded_dev_sources"],
        "fixtures": fixtures["fixture_count"],
        "fixture_records": len(fixtures["records"]),
        "audit_cards": len(records),
        "observed_kit_inputs": sorted(observed),
        "forbidden_reads": 0,
        "source_sha256": {
            path: sha(d / path)
            for path in [
                "scripts/v25_build_cards.py",
                "scripts/v25_card_evidence.py",
                "src/lifemate/tool_cards.py",
            ]
        },
        "source_scope": "Read-traced rebuild of declarative author text; manual authorship is assessed separately, not proven by the read trace.",
    }
    dump(out / "verification.json", receipt)
    print(
        json.dumps(
            {
                k: v
                for k, v in receipt.items()
                if k not in {"observed_kit_inputs", "source_sha256"}
            }
        )
    )


if __name__ == "__main__":
    main()
