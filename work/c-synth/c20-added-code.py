            "lại",
            "công",
            "thức",
            "liệu",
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
                and not row["meta"].get("progressive_clarification")
            if not row["meta"].get("progressive_clarification") and (
                family == "ask"
                or (
                    family == "history_correction"
                    and not row["meta"].get("date_correction")
                    and not row["meta"].get("executed_history")
                    and not row["meta"].get("resolved_candidate_choice")
                    and app not in ("public_transit", "stocks", "translator")
                )
    p.add_argument(
        "--progressive-clarification",
        action="store_true",
        help="Ask only the unresolved required slot and retain earlier supplied values",
    )
        progressive = bank.get("progressive_clarification")
        if progressive and (
            progressive.get("tool") not in bank["tools"]
            or not progressive.get("supplied_slot")
            or not progressive.get("remaining_slot")
            or progressive["supplied_slot"] == progressive["remaining_slot"]
            or not progressive.get("question_both")
            or not progressive.get("question_remaining")
            or not progressive.get("logic_words")
            or any(
                len(set(progressive.get(key, []))) < 20
                for key in ("requests", "partial", "answers")
            )
        ):
            raise ValueError(
                "Progressive clarification requires two slots and twenty forms"
            )
