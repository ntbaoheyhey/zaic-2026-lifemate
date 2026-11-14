"""CPU-only C13 generation, train-confusion views and ten-minute rate receipts."""

from __future__ import annotations

import argparse
import importlib
import json
import os
import random
import re
import shutil
import time
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from c_synth_delivery_guard import iter_sources
from c_synth_intake import PACK, SYNTH, canonical, load_rows, normalize, now, save, sha
from c_synth_scenarios import APPS, DATE_APPS, FAMILIES, banks_at, enrich_context
from c_synth_text_index import NearTextIndex
from synthlib import CATALOG, write_rows
from v19_program_tasks import blueprints, spoken_task
from validate_synth import batch, worker

apply_confusions = importlib.import_module("apply_confusions")


def bit_distance(a, b):
    """Exact Levenshtein distance using integer bit vectors (no model/dependency)."""
    if not a:
        return len(b)
    masks = {}
    for i, c in enumerate(a):
        masks[c] = masks.get(c, 0) | (1 << i)
    vp = (1 << len(a)) - 1
    vn = 0
    score = len(a)
    top = 1 << (len(a) - 1)
    for c in b:
        x = masks.get(c, 0) | vn
        d = (((x & vp) + vp) ^ vp) | x
        hp = vn | ~(d | vp)
        hn = vp & d
        score += bool(hp & top) - bool(hn & top)
        hp = (hp << 1) | 1
        hn <<= 1
        vp = hn | ~(d | hp)
        vn = d & hp
    return score


class TextIndex(NearTextIndex):
    def add(self, text):
        super().add(normalize(text))

    def duplicate(self, text):
        return super().duplicate(normalize(text))


def safe_noise(row, confusions, seed):
    """Use observed train patterns while locking entities, numbers and logic words."""
    # Lock all meaningful arguments and condition operands, including spoken dates.
    locked = set(re.findall(r"\w+", canonical(row["label"]["tool_calls"]).casefold()))
    for slot in row["meta"].get("locked_spoken_slots", []):
        locked.update(re.findall(r"\w+", slot.casefold()))
    # A different speaker can change an antecedent even when numeric slots survive.
    # Person-count units also carry the meaning of serving/capacity conditions.
    locked.update(
        (
            "mình", "tôi", "tui", "tớ", "nói", "chứ", "người",
            "chị", "em", "bạn", "cô", "chú", "bác", "ông", "bà",
            "nó", "họ", "ta", "tao", "tụi", "nhắn",
        )
    )
    locked.update(
        (
            "anh",
            "pháp",
            "nhật",
            "hàn",
            "việt",
            "trung",
            "đức",
            "ngữ",
            "tiếng",
            "đã",
            "xong",
            "hoàn",
            "thành",
            "giao",
            "sai",
            "hàng",
            "hỏng",
            "vỡ",
            "đổi",
            "ý",
            "báo",
            "nhắc",
            "cảnh",
            "thông",
            "lại",
            "công",
            "thức",
            "liệu",
        )
    )
    for use in row["meta"].get("read_uses", []):
        locked.update(re.findall(r"\w+", str(use.get("value", "")).casefold()))
    if row["meta"].get("app") == "public_transit" or any(
        call["name"].startswith("public_transit.")
        for call in row["label"]["tool_calls"]
    ):
        # Riding and leaving a vehicle imply different apps and card balances.
        locked.update(("đi", "để", "thẻ", "buýt", "tuyến", "cộng", "xuất", "phát"))
    locked.update(
        [
            "không",
            "phải",
            "có",
            "và",
            "hoặc",
            "hay",
            "mà",
            "khi",
            "vẫn",
            "mới",
            "nào",
            "hổng",
            "chưa",
            "chẳng",
            "chỉ",
            "nếu",
            "trừ",
            "đủ",
            "còn",
            "ít",
            "nhất",
            "nhiều",
            "hơn",
            "dưới",
            "trên",
            "trước",
            "sau",
            "ngày",
            "hôm",
            "mai",
            "mốt",
            "qua",
            "một",
            "số",
            "lượng",
            "bao",
            "nhiêu",
            "vài",
            "mấy",
            "hai",
            "ba",
            "bốn",
            "năm",
            "sáu",
            "bảy",
            "tám",
            "chín",
            "mười",
            "mươi",
            "trăm",
            "nghìn",
            "triệu",
            "mua",
            "bán",
            "hủy",
            "trả",
            "thêm",
            "ghi",
            "lưu",
            "dịch",
            "nạp",
            "dừng",
            "đặt",
            "xem",
            "tìm",
            "tháng",
            "giờ",
            "tuần",
            "nữa",
            "tới",
            "đến",
            "từ",
            "sang",
            "qua",
            "hễ",
            "thì",
            "dù",
            "đừng",
            "giao",
            "chốt",
            "giữ",
            "cần",
            "muốn",
            "lấy",
            "mở",
            "tra",
            "chuyển",
            "cất",
            "vé",
            "ghế",
            "phút",
            "đồng",
            "hết",
            "dùng",
            "nấu",
            "cập",
            "nhật",
            "gói",
            "hộp",
            "cái",
            "suất",
            "lượt",
            "nguyên",
            "thiếu",
            "chưa",
            "nhóm",
            "đôi",
            "nửa",
            "mỗi",
            "loại",
            "khẩu",
            "phần",
            "bếp",
            "đều",
            "tất",
            "cả",
            "thêm",
            "riêng",
            "lượt",
            "chỗ",
            "xe",
            "gửi",
            "vào",
            "vô",
            "ra",
            "khỏi",
            "chả",
            "chớ",
            "hông",
            "hong",
            "chừa",
            "thôi",
            "bỏ",
            "bớt",
            "đóng",
            "ngừng",
            "trống",
            "đầy",
            "đúng",
            "thỏa",
            "trở",
            "lên",
            "xuống",
            "bắt",
            "đầu",
            "kết",
            "thúc",
            "đăng",
            "ký",
            "thanh",
            "toán",
            "giá",
            "phí",
            "chạm",
            "quá",
            "vượt",
            "bằng",
            "tối",
            "đa",
            "hạn",
            "mức",
            "thấp",
            "cao",
            "giảm",
            "tăng",
        ]
    )

    # Exact environment entities are also required in read-stop/missing-slot views.
    def values(value):
        if isinstance(value, dict):
            for k, v in value.items():
                if k in (
                    "name",
                    "text",
                    "origin",
                    "destination",
                    "area",
                    "symbol",
                ) and isinstance(v, str):
                    yield v
                else:
                    yield from values(v)
        elif isinstance(value, list):
            for v in value:
                yield from values(v)

    for value in values(row["environment"]):
        locked.update(re.findall(r"\w+", value.casefold()))
    locked.update(
        t
        for t in re.findall(r"\w+", row["audio_text"].casefold())
        if any(c.isdigit() for c in t)
    )
    patterns = []
    for p in confusions["patterns"]:
        before = set(re.findall(r"\w+", p["from"].casefold()))
        after = set(re.findall(r"\w+", p["to"].casefold()))
        # Never introduce an extra number or negate/reverse the requested action.
        context = set(re.findall(r"\w+", p.get("left_context", "").casefold()))
        if (before | after | context) & locked or any(
            c.isdigit() for c in p["from"] + p["to"]
        ):
            continue
        patterns.append(p)
    old = apply_confusions.distance
    apply_confusions.distance = bit_distance
    try:
        result = apply_confusions.apply(
            row["audio_text"], {"patterns": patterns}, seed=seed
        )
    finally:
        apply_confusions.distance = old
    # Inserting a filler inside a quoted note/translation also changes its label.
    protected = re.findall(r"[“\"]([^”\"]+)[”\"]", row["audio_text"])
    protected += row["meta"].get("locked_spoken_slots", [])
    clean_text = normalize(row["audio_text"])
    noisy_text = normalize(result["audio_text_asr"])
    if any(
        normalize(s) in clean_text and normalize(s) not in noisy_text for s in protected
    ):
        return False
    if result["changed"] and normalize(result["audio_text_asr"]) != normalize(
        row["audio_text"]
    ):
        row["audio_text_asr"] = result["audio_text_asr"]
        row["meta"]["noise"] = {
            k: result[k]
            for k in ("target_cer", "achieved_cer", "seed", "applicable_patterns")
        }
        row["meta"]["noise"]["source"] = (
            "C9 W-PM train-only syllable confusions; semantic slots locked"
        )
        return True
    return False


def restore_checkpoint(path, args, plan):
    """Retain replayed source rows and rebuild only the unfinished quotas."""
    rows = load_rows(path)
    if not rows or len(rows) >= len(plan):
        raise ValueError("Checkpoint must contain an unfinished batch")
    seen = set()
    groups = defaultdict(list)
    attempt = 0
    for row, family in zip(rows, plan, strict=False):
        match = re.fullmatch(rf"syn-c-{re.escape(args.batch)}-(\d{{6,}})", row["id"])
        if (
            not match
            or row["id"] in seen
            or row.get("meta", {}).get("source") != "C"
            or row["meta"].get("family") != family
            or row["meta"].get("seed", 0) < args.seed
            or "audio_text_asr" in row
        ):
            raise ValueError("Checkpoint namespace, family, seed or view mismatch")
        result = worker((row, "teammate"))
        if not result["pass"]:
            raise ValueError(("Invalid checkpoint row", row["id"], result))
        seen.add(row["id"])
        attempt = max(attempt, int(match[1]) - args.offset + 1)
        if group := row["meta"].get("contrast_group"):
            groups[group].append(row)
    pending = []
    for group, members in groups.items():
        if len(members) == 1:
            row = members[0]
            if row["meta"].get("secondary_clarification", {}).get("resolved"):
                continue
            if row["meta"]["family"] in ("ask", "history_correction"):
                pending.append(
                    {
                        "app": row["meta"]["app"],
                        "seed": row["meta"]["seed"],
                        "group": group,
                    }
                )
                if row["meta"].get("candidate_choice"):
                    pending[-1].update(
                        kind="candidate_choice",
                        fixture_id=row["meta"]["fixture_source_id"],
                    )
                if row["meta"].get("secondary_clarification"):
                    pending[-1].update(
                        kind="secondary_clarification",
                        fixture_id=row["meta"]["secondary_clarification"]["fixture_id"],
                    )
    return rows, attempt, pending


def checkpoint(path, rows):
    temporary = path.with_suffix(".tmp")
    write_rows(temporary, rows)
    os.replace(temporary, path)


def generate(args):
    if not re.fullmatch(r"c\d{2,}", args.batch) or args.seed < 1_000_000:
        raise ValueError("C namespace/seed required")
    if datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")) >= datetime(
        2026, 11, 15, 6, tzinfo=ZoneInfo("Asia/Ho_Chi_Minh")
    ):
        raise ValueError("C13 generation cutoff")
    if shutil.disk_usage(".").free < 60 * 1024**3:
        raise ValueError("Mac disk floor")
    if not 1 <= args.jobs <= 4:
        raise ValueError("At most four CPU workers")
    if sum(bool(getattr(args, name, False)) for name in (
        "stock_order_prices", "optional_checkout", "translation_languages", "departure_routes",
        "product_price_filters", "order_status_scope", "recipe_servings",
    )) > 1:
        raise ValueError("Choose one focused single-call scenario per batch")
    if getattr(args, "secondary_focus", False) and not getattr(
        args, "secondary_clarification", False
    ):
        raise ValueError("Secondary focus requires the secondary clarification solver")
    coverage_target = getattr(args, "coverage_target", 55)
    if coverage_target < 0:
        raise ValueError("Coverage target must be nonnegative")
    out = args.output
    out.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    save(
        out / "start.json",
        {
            "time": now(),
            "seed": args.seed,
            "sources_requested": args.count,
            "nice": os.getpriority(os.PRIO_PROCESS, 0),
        },
    )
    banks = banks_at(args.banks)
    (out / "banks").mkdir()
    for path in args.banks.glob("*.yaml"):
        shutil.copy2(path, out / "banks" / path.name)
    templates = blueprints(CATALOG)
    rng = random.Random(args.seed)
    previous = list(iter_sources(SYNTH))
    index = TextIndex(r["audio_text"] for r in previous)
    tool_counts = Counter()
    for path in (SYNTH / "accepted").glob("synth-*-accepted.jsonl"):
        for delivered in load_rows(path):
            if delivered.get("view") == "clean":
                tool_counts.update(
                    c["name"]
                    for c in delivered["validation_row"]["label"]["tool_calls"]
                )
    all_tools = [tool for bank in banks.values() for tool in bank["tools"]]
    quotas = {f: round(args.count * share / 100) for f, share in FAMILIES.items()}
    quotas["single"] += args.count - sum(quotas.values())
    plan = [f for f, n in quotas.items() for _ in range(n)]
    rng.shuffle(plan)
    # Seed-shared contrast pairs: no wording determines the label.
    plan.sort(key=lambda f: 0 if f == "ask" else 1 if f == "history_correction" else 2)
    pending = []
    family_apps = defaultdict(Counter)
    counts = Counter()
    rejects = Counter()
    rows = []
    attempt = 0
    resume = getattr(args, "resume_from", None)
    if resume:
        rows, attempt, pending = restore_checkpoint(resume, args, plan)
        for row in rows:
            index.add(row["audio_text"])
            tool_counts.update(c["name"] for c in row["label"]["tool_calls"])
            counts[row["meta"]["app"]] += 1
            family_apps[row["meta"]["family"]][row["meta"]["app"]] += 1
        save(
            out / "resume.json",
            {
                "checkpoint_sha256": sha(resume),
                "retained_sources": len(rows),
                "next_attempt": attempt,
            },
        )
        checkpoint(out / "checkpoint.jsonl", rows)
    resumed_sources = len(rows)
    rate_written = False
    for family in plan[resumed_sources:]:
        possible = DATE_APPS if family == "date_time" else APPS
        if getattr(args, "secondary_focus", False) and family in (
            "ask", "history_correction"
        ):
            possible = [app for app in APPS if banks[app].get("secondary_clarification")]
            if not possible:
                raise ValueError("Secondary focus requires authored slot banks")
        if getattr(args, "optional_checkout", False) and family == "single":
            possible = [app for app in APPS if banks[app].get("optional_checkout")]
            if not possible:
                raise ValueError("Optional checkout requires authored presence banks")
        if getattr(args, "stock_order_prices", False) and family == "single":
            possible = ["stocks"]
            if not banks["stocks"].get("stock_order_prices"):
                raise ValueError("Stock prices require authored mode banks")
        if getattr(args, "translation_languages", False) and family == "single":
            possible = ["translator"]
            if not banks["translator"].get("translation_languages"):
                raise ValueError("Translation languages require authored language banks")
        if getattr(args, "departure_routes", False) and family == "single":
            possible = ["public_transit"]
            if not banks["public_transit"].get("departure_routes"):
                raise ValueError("Departure filters require authored route banks")
        if getattr(args, "product_price_filters", False) and family == "single":
            possible = ["ecommerce"]
            if not banks["ecommerce"].get("product_price_filters"):
                raise ValueError("Product price filters require authored banks")
        if getattr(args, "order_status_scope", False) and family == "single":
            possible = ["ecommerce"]
            if not banks["ecommerce"].get("order_status_scope"):
                raise ValueError("Order-status scope requires authored banks")
        if getattr(args, "recipe_servings", False) and family == "single":
            possible = ["recipes"]
            if not banks["recipes"].get("recipe_servings"):
                raise ValueError("Recipe-serving mode requires authored banks")
        if getattr(args, "session_closure", False) and family in ("history_correction", "empty"):
            possible = ["parking"]
            if not banks["parking"].get("session_closure"):
                raise ValueError("Session closure requires authored wording banks")
        portfolio_mode = (
            "portfolio_reserve" if getattr(args, "portfolio_reserve", False)
            else "portfolio_quantity" if getattr(args, "portfolio_quantity", False) else None
        )
        if portfolio_mode and not banks["stocks"].get(portfolio_mode):
            raise ValueError("Portfolio quantities require authored wording banks")
        if getattr(args, "pantry_reserve", False) and not banks["pantry"].get("pantry_reserve"):
            raise ValueError("Pantry reserves require authored wording banks")
        if getattr(args, "recipe_detail_guard", False) and not banks["recipes"].get("recipe_detail_guard"):
            raise ValueError("Recipe detail guards require authored wording banks")
        if getattr(args, "habit_day_guard", False) and not banks["habit_tracker"].get("habit_day_guard"):
            raise ValueError("Habit day guards require authored wording banks")
        pair = None
        for position, candidate in enumerate(pending):
            paired_family = (
                "history_correction"
                if candidate.get("kind") == "secondary_clarification"
                else "lookup_act"
            )
            if family == paired_family:
                pair = pending.pop(position)
                break
        app = (
            pair["app"]
            if pair
            else min(
                possible,
                key=lambda a: (family_apps[family][a], counts[a], rng.random()),
            )
        )
        target_tool = None
        if args.coverage_first and family in ("single", "mixed") and not (
            family == "single" and (
                getattr(args, "optional_checkout", False)
                or getattr(args, "stock_order_prices", False)
                or getattr(args, "translation_languages", False)
                or getattr(args, "departure_routes", False)
                or getattr(args, "product_price_filters", False)
                or getattr(args, "order_status_scope", False)
                or getattr(args, "recipe_servings", False)
            )
        ):
            least = min(all_tools, key=lambda t: (tool_counts[t], rng.random()))
            # Select only the scenario; wording never determines its calls.
            if tool_counts[least] < coverage_target:
                app = least.split(".")[0]
                target_tool = least
        for retry in range(1000):
            seed = args.seed + attempt
            sid = f"syn-c-{args.batch}-{args.offset + attempt:06d}"
            attempt += 1
            if pair and retry == 0:
                seed = pair["seed"]
            row = spoken_task(
                CATALOG,
                banks,
                app,
                family,
                sid,
                seed,
                templates,
                paired=bool(pair) or family in ("ask", "history_correction"),
                target_tool=target_tool,
            )
            choice_pair = pair and pair.get("kind") == "candidate_choice"
            if choice_pair or (
                getattr(args, "candidate_choice", False)
                and family == "ask"
                and banks[app].get("candidate_choice")
            ):
                from c_synth_disambiguation import make_row

                row = make_row(
                    CATALOG,
                    banks,
                    app,
                    sid,
                    pair["seed"] if choice_pair else seed,
                    templates,
                    specified=bool(choice_pair),
                    fixture_sid=pair["fixture_id"] if choice_pair else sid,
                    wording_seed=seed,
                )
            if (
                getattr(args, "date_corrections", False)
                and family == "history_correction"
                and banks[app].get("date_corrections")
                and seed % 2 == 1
            ):
                from c_synth_date_corrections import make_row

                row = make_row(CATALOG, banks, app, sid, seed, templates)
            if (
                getattr(args, "executed_history", False)
                and family == "history_correction"
                and banks[app].get("executed_history")
                and seed % 2 == 1
            ):
                from c_synth_executed_history import make_row

                row = make_row(CATALOG, banks, app, sid, seed, templates)
            if (
                getattr(args, "list_exclusions", False)
                and family == "conditions"
                and banks[app].get("list_exclusions")
            ):
                from c_synth_exclusions import make_row

                row = make_row(CATALOG, banks, app, sid, seed, templates)
            if (
                getattr(args, "resolved_choice", False)
                and family == "history_correction"
                and banks[app].get("resolved_choice")
            ):
                from c_synth_resolved_choice import make_row

                row = make_row(CATALOG, banks, app, sid, seed, templates)
            if (
                getattr(args, "progressive_clarification", False)
                and family in ("ask", "history_correction")
                and banks[app].get("progressive_clarification")
            ):
                from c_synth_progressive_clarification import make_row

                row = make_row(
                    CATALOG,
                    banks,
                    app,
                    sid,
                    seed,
                    templates,
                    resolved=family == "history_correction",
                )
            secondary_pair = pair and pair.get("kind") == "secondary_clarification"
            if getattr(args, "secondary_clarification", False) and (
                secondary_pair
                or (
                    family in ("ask", "history_correction")
                    and banks[app].get("secondary_clarification")
                )
            ):
                from c_synth_secondary_clarification import make_row

                row = make_row(
                    CATALOG,
                    banks,
                    app,
                    sid,
                    pair["seed"] if secondary_pair else seed,
                    templates,
                    resolved=family == "history_correction",
                    fixture_sid=pair["fixture_id"] if secondary_pair else sid,
                    wording_seed=seed,
                )
            if (
                getattr(args, "total_budget", False)
                and family == "conditions"
                and banks[app].get("total_budget")
                and seed % 2 == 0
            ):
                from c_synth_total_budget import make_row

                row = make_row(CATALOG, banks, app, sid, seed, templates)
            if (
                getattr(args, "combined_budget", False)
                and family == "conditions"
                and banks[app].get("combined_budget")
                and seed % 2 == 0
            ):
                from c_synth_combined_budget import make_row

                row = make_row(CATALOG, banks, app, sid, seed, templates)
            if (
                getattr(args, "budget_availability", False)
                and family == "conditions"
                and banks[app].get("budget_availability")
                and seed % 2 == 0
            ):
                from c_synth_total_budget import make_row

                row = make_row(
                    CATALOG, banks, app, sid, seed, templates, with_availability=True
                )
            if (
                getattr(args, "status_guard", False)
                and family == "conditions"
                and banks[app].get("status_guard")
            ):
                from c_synth_status_guard import make_row

                row = make_row(CATALOG, banks, app, sid, seed, templates)
            if (
                getattr(args, "joined_booking", False)
                and family == "conditions"
                and banks[app].get("joined_booking")
            ):
                from c_synth_joined_booking import CASES, make_row

                joined_count = sum(
                    r["meta"].get("condition_kind") == "observed_trip_booking_join"
                    for r in rows
                )
                row = make_row(
                    CATALOG,
                    banks,
                    app,
                    sid,
                    seed,
                    templates,
                    case=CASES[(joined_count // 2) % len(CASES)],
                    known=bool(joined_count % 2),
                )
            if (
                getattr(args, "tied_choice", False)
                and family == "conditions"
                and banks[app].get("tied_choice")
            ):
                from c_synth_tied_choice import CASES, make_row

                ranked_count = sum(
                    r["meta"].get("condition_kind") == "observed_secondary_ranking"
                    and r["meta"]["app"] == app
                    for r in rows
                )
                row = make_row(
                    CATALOG,
                    banks,
                    app,
                    sid,
                    seed,
                    templates,
                    case=CASES[(ranked_count // 2) % len(CASES)],
                    known=bool(ranked_count % 2),
                )
            if getattr(args, "optional_checkout", False) and family == "single":
                from c_synth_optional_checkout import make_row

                previous_optional = [
                    r for r in rows
                    if r["meta"].get("optional_checkout") and r["meta"]["app"] == app
                ]
                explicit = bool(len(previous_optional) % 2)
                previous_default = previous_optional[-1] if explicit else None
                row = make_row(
                    CATALOG, banks, app, sid,
                    previous_default["meta"]["seed"] if explicit else seed,
                    templates, explicit=explicit,
                    fixture_sid=(
                        previous_default["meta"]["optional_checkout"]["fixture_id"]
                        if explicit else sid
                    ),
                    wording_seed=seed,
                )
            if getattr(args, "stock_order_prices", False) and family == "single":
                from c_synth_stock_order_prices import make_row

                previous_prices = [r for r in rows if r["meta"].get("stock_order_prices")]
                limited = bool(len(previous_prices) % 2)
                previous_market = previous_prices[-1] if limited else None
                row = make_row(
                    CATALOG, banks, app, sid,
                    previous_market["meta"]["seed"] if limited else seed,
                    templates, limited=limited,
                    fixture_sid=(
                        previous_market["meta"]["stock_order_prices"]["fixture_id"]
                        if limited else sid
                    ),
                    wording_seed=seed,
                )
            if getattr(args, "translation_languages", False) and family == "single":
                from c_synth_translation_languages import DIRECTIONS, make_row

                previous_languages = [r for r in rows if r["meta"].get("translation_languages")]
                explicit_source = bool(len(previous_languages) % 2)
                previous_auto = previous_languages[-1] if explicit_source else None
                row = make_row(
                    CATALOG, banks, app, sid,
                    previous_auto["meta"]["seed"] if explicit_source else seed,
                    templates, explicit_source=explicit_source,
                    direction_index=len(previous_languages) // 2 % len(DIRECTIONS),
                    fixture_sid=(
                        previous_auto["meta"]["translation_languages"]["fixture_id"]
                        if explicit_source else sid
                    ),
                    wording_seed=seed,
                )
            if getattr(args, "departure_routes", False) and family == "single":
                from c_synth_departure_routes import make_row

                previous_departures = [r for r in rows if r["meta"].get("departure_routes")]
                route_filter = bool(len(previous_departures) % 2)
                previous_all = previous_departures[-1] if route_filter else None
                row = make_row(
                    CATALOG, banks, app, sid,
                    previous_all["meta"]["seed"] if route_filter else seed,
                    templates, route_filter=route_filter,
                    match_count=len(previous_departures) // 2 % 3,
                    fixture_sid=(
                        previous_all["meta"]["departure_routes"]["fixture_id"]
                        if route_filter else sid
                    ),
                    wording_seed=seed,
                )
            if getattr(args, "product_price_filters", False) and family == "single":
                from c_synth_product_price_filters import make_row

                previous_prices = [r for r in rows if r["meta"].get("product_price_filters")]
                price_filter = bool(len(previous_prices) % 2)
                previous_all = previous_prices[-1] if price_filter else None
                row = make_row(
                    CATALOG, banks, app, sid,
                    previous_all["meta"]["seed"] if price_filter else seed,
                    templates, price_filter=price_filter,
                    price_case=len(previous_prices) // 2 % 3,
                    fixture_sid=(
                        previous_all["meta"]["product_price_filters"]["fixture_id"]
                        if price_filter else sid
                    ),
                    wording_seed=seed,
                )
            if getattr(args, "order_status_scope", False) and family == "single":
                from c_synth_order_status_scope import make_row

                previous_scope = [r for r in rows if r["meta"].get("order_status_scope")]
                selected_only = bool(len(previous_scope) % 2)
                previous_all = previous_scope[-1] if selected_only else None
                row = make_row(
                    CATALOG, banks, app, sid,
                    previous_all["meta"]["seed"] if selected_only else seed,
                    templates, selected_only=selected_only,
                    found=bool(len(previous_scope) // 2 % 2),
                    fixture_sid=(
                        previous_all["meta"]["order_status_scope"]["fixture_id"]
                        if selected_only else sid
                    ),
                    wording_seed=seed,
                )
            if getattr(args, "recipe_servings", False) and family == "single":
                from c_synth_recipe_servings import make_row

                previous_servings = [r for r in rows if r["meta"].get("recipe_servings")]
                scaled = bool(len(previous_servings) % 2)
                previous_original = previous_servings[-1] if scaled else None
                row = make_row(
                    CATALOG, banks, app, sid,
                    previous_original["meta"]["seed"] if scaled else seed,
                    templates, scaled=scaled,
                    fixture_sid=(
                        previous_original["meta"]["recipe_servings"]["fixture_id"]
                        if scaled else sid
                    ),
                    wording_seed=seed,
                )
            if (
                getattr(args, "session_closure", False)
                and app == "parking"
                and family in ("lookup_act", "history_correction", "empty")
                and pair is None
            ):
                from c_synth_session_closure import make_row

                row = make_row(
                    CATALOG, banks, app, sid, seed, templates,
                    mode={"lookup_act": "lookup", "history_correction": "known", "empty": "completed"}[family],
                )
            if (
                portfolio_mode
                and app == "stocks"
                and family in ("lookup_act", "history_correction", "conditions")
                and pair is None
            ):
                from c_synth_portfolio_quantity import CASES, RESERVE_MODES, make_row

                count = sum(r["meta"].get("portfolio_quantity") is not None
                            and r["meta"]["family"] == family for r in rows)
                row = make_row(
                    CATALOG, banks, app, sid, seed, templates, family=family,
                    case=CASES[(count // 2) % 4] if family == "conditions" or portfolio_mode == "portfolio_reserve" else CASES[count % 2],
                    known=bool(count % 2) if family == "conditions" else family == "history_correction",
                    reserve_mode=RESERVE_MODES[count % 3] if portfolio_mode == "portfolio_reserve" else None,
                )
            if (
                getattr(args, "pantry_reserve", False)
                and app == "pantry"
                and family in ("lookup_act", "history_correction", "conditions")
                and pair is None
            ):
                from c_synth_pantry_reserve import CASES, make_row

                count = sum(r["meta"].get("pantry_reserve") is not None
                            and r["meta"]["family"] == family for r in rows)
                row = make_row(
                    CATALOG, banks, app, sid, seed, templates, family=family,
                    case=CASES[(count // 2) % len(CASES)],
                    known=bool(count % 2) if family == "conditions" else family == "history_correction",
                )
            if (
                getattr(args, "recipe_detail_guard", False)
                and app == "recipes"
                and family in ("lookup_act", "history_correction", "conditions")
                and pair is None
            ):
                from c_synth_recipe_detail_guard import CASES, make_row

                count = sum(r["meta"].get("recipe_detail_guard") is not None
                            and r["meta"]["family"] == family for r in rows)
                row = make_row(
                    CATALOG, banks, app, sid, seed, templates, family=family,
                    case=CASES[(count // 2) % len(CASES)],
                    known=bool(count % 2) if family == "conditions" else family == "history_correction",
                )
            if (
                getattr(args, "habit_day_guard", False)
                and app == "habit_tracker"
                and family in ("lookup_act", "history_correction", "conditions")
                and pair is None
            ):
                from c_synth_habit_day_guard import CASES, make_row

                count = sum(r["meta"].get("habit_day_guard") is not None
                            and r["meta"]["family"] == family for r in rows)
                row = make_row(
                    CATALOG, banks, app, sid, seed, templates, family=family,
                    case=CASES[(count // 2) % len(CASES)],
                    known=bool(count % 2) if family == "conditions" else family == "history_correction",
                )
            if args.richer_context:
                enrich_context(row, CATALOG, banks, row["meta"]["seed"])
            if (
                args.clarifications
                and family == "history_correction"
                and seed % 2 == 0
                and not row["meta"].get("executed_history")
                and not row["meta"].get("session_closure")
                and not row["meta"].get("portfolio_quantity")
                and not row["meta"].get("pantry_reserve")
                and not row["meta"].get("recipe_detail_guard")
                and not row["meta"].get("habit_day_guard")
                and not row["meta"].get("resolved_candidate_choice")
                and not row["meta"].get("progressive_clarification")
                and not row["meta"].get("secondary_clarification")
            ):
                from c_synth_clarifications import clarify

                clarify(row, banks[app], seed)
            if pair and (retry == 0 or choice_pair or secondary_pair):
                row["meta"]["contrast_group"] = pair["group"]
            result = worker((row, "teammate"))
            if not result["pass"]:
                raise ValueError((sid, result))
            reason = index.duplicate(row["audio_text"])
            if reason:
                rejects[reason] += 1
                continue
            index.add(row["audio_text"])
            rows.append(row)
            tool_counts.update(c["name"] for c in row["label"]["tool_calls"])
            counts[app] += 1
            family_apps[family][app] += 1
            if row["meta"].get("secondary_clarification") and family == "ask":
                pending.append(
                    {
                        "app": app,
                        "seed": seed,
                        "group": row["meta"]["contrast_group"],
                        "kind": "secondary_clarification",
                        "fixture_id": row["meta"]["secondary_clarification"][
                            "fixture_id"
                        ],
                    }
                )
            if not (
                row["meta"].get("progressive_clarification")
                or row["meta"].get("secondary_clarification")
            ) and (
                family == "ask"
                or (
                    family == "history_correction"
                    and not row["meta"].get("date_correction")
                    and not row["meta"].get("executed_history")
                    and not row["meta"].get("session_closure")
                    and not row["meta"].get("pantry_reserve")
                    and not row["meta"].get("recipe_detail_guard")
                    and not row["meta"].get("habit_day_guard")
                    and not row["meta"].get("resolved_candidate_choice")
                    and app not in ("public_transit", "stocks", "translator")
                )
            ):
                group = "contrast-" + sid
                row["meta"]["contrast_group"] = group
                pending.append({"app": app, "seed": seed, "group": group})
                if row["meta"].get("candidate_choice"):
                    pending[-1].update(
                        kind="candidate_choice",
                        fixture_id=row["meta"]["fixture_source_id"],
                    )
            break
        else:
            checkpoint(out / "checkpoint.jsonl", rows)
            raise ValueError(("Exhausted wording diversity", app, family))
        elapsed = time.monotonic() - started
        if not rate_written and elapsed >= 600:
            save(
                out / "throughput-10min.json",
                {
                    "time": now(),
                    "elapsed_seconds": elapsed,
                    "validated_sources": len(rows) - resumed_sources,
                    "retained_sources": resumed_sources,
                    "accepted_per_hour": (len(rows) - resumed_sources) * 3600 / elapsed,
                    "projected_seconds_for_1000": 1000
                    * elapsed
                    / max(1, len(rows) - resumed_sources),
                    "scope_cut_needed": 1000
                    * elapsed
                    / max(1, len(rows) - resumed_sources)
                    > 6 * 3600,
                },
            )
            rate_written = True
        if len(rows) % 100 == 0:
            checkpoint(out / "checkpoint.jsonl", rows)
            print(
                json.dumps(
                    {
                        "sources": len(rows),
                        "seconds": round(elapsed, 2),
                        "attempts": attempt,
                    }
                ),
                flush=True,
            )
    confusions = json.loads((PACK / "asr_confusions.json").read_text())
    positions = list(range(len(rows)))
    rng.shuffle(positions)
    desired = round(0.4 * len(rows))
    noisy = 0
    for position in positions:
        if safe_noise(rows[position], confusions, rows[position]["meta"]["seed"]):
            noisy += 1
        if noisy == desired:
            break
    results, summary = batch(rows, jobs=args.jobs)
    accepted = [r for r, v in zip(rows, results, strict=True) if v["pass"]]
    write_rows(out / "sources.jsonl", accepted)
    elapsed = time.monotonic() - started
    if not rate_written:
        save(
            out / "throughput-early.json",
            {
                "time": now(),
                "elapsed_seconds": elapsed,
                "validated_sources": len(accepted) - resumed_sources,
                "retained_sources": resumed_sources,
                "accepted_per_hour": (len(accepted) - resumed_sources) * 3600 / elapsed,
                "projected_seconds_for_1000": 1000
                * elapsed
                / max(1, len(accepted) - resumed_sources),
                "note": "Generation completed before ten minutes; receipt is an early measurement, not a ten-minute observation.",
            },
        )
    info = {
        "time": now(),
        "batch": args.batch,
        "source": "C",
        "sources": len(accepted),
        "resumed_sources": resumed_sources,
        "noisy_sources": noisy,
        "sources_sha256": sha(out / "sources.jsonl"),
        "elapsed_seconds": elapsed,
        "validator": summary,
        "per_app": dict(Counter(r["meta"]["app"] for r in accepted)),
        "per_family": dict(Counter(r["meta"]["family"] for r in accepted)),
        "tools": dict(
            Counter(c["name"] for r in accepted for c in r["label"]["tool_calls"])
        ),
        "generation_rejects": dict(rejects),
        "seed_start": args.seed,
        "coverage_target": coverage_target if args.coverage_first else None,
        "next_seed": args.seed + attempt,
        "banks_sha256": {p.name: sha(p) for p in (out / "banks").glob("*.yaml")},
        "status": "AWAITING_INTAKE_AND_AUDIT",
    }
    save(out / "generation.json", info)
    print(json.dumps(info, ensure_ascii=False), flush=True)
    (out / "checkpoint.jsonl").unlink(missing_ok=True)
    if len(accepted) != args.count:
        raise ValueError("Validator rejected generated rows; inspect receipt")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--habit-day-guard", action="store_true",
        help="Use the observed last logged date before conditionally recording a named habit",
    )
    p.add_argument(
        "--recipe-detail-guard", action="store_true",
        help="Inspect recipe steps and saved status before an equipment-excluding save",
    )
    p.add_argument("--batch", required=True)
    p.add_argument(
        "--pantry-reserve", action="store_true",
        help="Record only the observed quantity above a requested pantry reserve",
    )
    p.add_argument(
        "--portfolio-reserve", action="store_true",
        help="Sell only the observed quantity above an explicit requested retention floor",
    )
    p.add_argument(
        "--portfolio-quantity", action="store_true",
        help="Derive a whole-position sell quantity from current or historical portfolio results",
    )
    p.add_argument(
        "--session-closure", action="store_true",
        help="Use parking history/empty rows for known-ID closure and completed-action no-repeat cases",
    )
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--count", type=int, required=True)
    p.add_argument("--offset", type=int, default=0)
    p.add_argument("--banks", type=Path, default=Path("work/c-synth/banks"))
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--jobs", type=int, default=4)
    p.add_argument(
        "--recipe-servings", action="store_true",
        help="Use the single quota for original/explicitly scaled recipe-serving pairs",
    )
    p.add_argument(
        "--order-status-scope", action="store_true",
        help="Use the single quota for all-orders/explicit-order status scope pairs",
    )
    p.add_argument(
        "--product-price-filters", action="store_true",
        help="Use the single quota for unbounded/inclusive-price product search pairs",
    )
    p.add_argument(
        "--departure-routes", action="store_true",
        help="Use the single quota for all-routes/explicit-route departure pairs",
    )
    p.add_argument(
        "--translation-languages", action="store_true",
        help="Use the single quota for explicit/automatic source-language contrasts",
    )
    p.add_argument(
        "--stock-order-prices", action="store_true",
        help="Use the single quota for paired market and explicit limit-price orders",
    )
    p.add_argument(
        "--optional-checkout", action="store_true",
        help="Use the single quota for paired omitted/explicit checkout fields",
    )
    p.add_argument(
        "--secondary-focus",
        action="store_true",
        help="Keep family quotas while focusing ask/history rows on secondary slots",
    )
    p.add_argument(
        "--secondary-clarification",
        action="store_true",
        help="Pair missing alert/return slots with grounded historical resolutions",
    )
    p.add_argument(
        "--tied-choice",
        action="store_true",
        help="Use an explicit secondary ranking after eligibility and primary price",
    )
    p.add_argument(
        "--joined-booking",
        action="store_true",
        help="Join observed trip search and booked tickets before selective cancellation",
    )
    p.add_argument(
        "--status-guard",
        action="store_true",
        help="Ground conditional cancellation, returns and session closure in observed status",
    )
    p.add_argument(
        "--budget-availability",
        action="store_true",
        help="Require both an affordable inclusive total and observed availability",
    )
    p.add_argument(
        "--combined-budget",
        action="store_true",
        help="Apply one observed total-price budget to two named items, with both writes or neither",
    )
    p.add_argument(
        "--total-budget",
        action="store_true",
        help="Compare the complete requested quantity against an inclusive total budget",
    )
    p.add_argument(
        "--progressive-clarification",
        action="store_true",
        help="Ask only the unresolved required slot and retain earlier supplied values",
    )
    p.add_argument(
        "--resolved-choice",
        action="store_true",
        help="Resolve a historical multi-match question using the final explicit choice",
    )
    p.add_argument(
        "--candidate-choice",
        action="store_true",
        help="Pair ambiguous search results with a fully specified grounded action",
    )
    p.add_argument(
        "--resume-from",
        type=Path,
        help="Retain validated checkpoint rows and fill remaining family quotas",
    )
    p.add_argument(
        "--executed-history",
        action="store_true",
        help="Cancel a historical checkout or cancel and rebook a revised trip date",
    )
    p.add_argument(
        "--list-exclusions",
        action="store_true",
        help="Act on all eligible pantry/habit results except an explicitly named item",
    )
    p.add_argument(
        "--date-corrections",
        action="store_true",
        help="Include revised dates and fresh trip lookup after a historical date changes",
    )
    p.add_argument(
        "--clarifications",
        action="store_true",
        help="Include historical missing-slot questions followed by short answers",
    )
    p.add_argument(
        "--richer-context",
        action="store_true",
        help="Add 8-14 catalog apps and optional authored deferred history",
    )
    p.add_argument(
        "--coverage-first",
        action="store_true",
        help="Prioritize less-covered tools within single/mixed families",
    )
    p.add_argument(
        "--coverage-target",
        type=int,
        default=55,
        help="Clean call-count target used by --coverage-first (default:55)",
    )
    generate(p.parse_args())


if __name__ == "__main__":
    main()
