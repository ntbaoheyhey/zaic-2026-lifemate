    if row["meta"].get("app") == "public_transit" or any(
        call["name"].startswith("public_transit.")
        for call in row["label"]["tool_calls"]
    ):
        # Riding and leaving a vehicle imply different apps and card balances.
        locked.update(("đi", "để", "thẻ", "buýt", "tuyến", "cộng", "xuất", "phát"))
            if (
                getattr(args, "total_budget", False)
                and family == "conditions"
                and banks[app].get("total_budget")
                and seed % 2 == 0
            ):
                from c_synth_total_budget import make_row

                row = make_row(CATALOG, banks, app, sid, seed, templates)
    p.add_argument(
        "--total-budget",
        action="store_true",
        help="Compare the complete requested quantity against an inclusive total budget",
    )
        budget = bank.get("total_budget")
        if budget and (
            len(set(budget.get("phrases", []))) < 20
            or not budget.get("unit")
            or not budget.get("logic_words")
        ):
            raise ValueError("Total-budget conditions require twenty forms and a unit")
