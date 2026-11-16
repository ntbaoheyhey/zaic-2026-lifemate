        if getattr(args, "recipe_detail_guard", False) and not banks["recipes"].get("recipe_detail_guard"):
            raise ValueError("Recipe detail guards require authored wording banks")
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
                and not row["meta"].get("recipe_detail_guard")
                    and not row["meta"].get("recipe_detail_guard")
    p.add_argument(
        "--recipe-detail-guard", action="store_true",
        help="Inspect recipe steps and saved status before an equipment-excluding save",
    )
