                if row["meta"].get("candidate_choice"):
                    pending[-1].update(
                        kind="candidate_choice",
                        fixture_id=row["meta"]["fixture_source_id"],
                    )
            choice_pair = pair and pair.get("kind") == "candidate_choice"
            if getattr(args, "candidate_choice", False) and (
                (family == "ask" and banks[app].get("candidate_choice")) or choice_pair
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
                enrich_context(row, CATALOG, banks, row["meta"]["seed"])
            if pair and (retry == 0 or choice_pair):
                if row["meta"].get("candidate_choice"):
                    pending[-1].update(
                        kind="candidate_choice",
                        fixture_id=row["meta"]["fixture_source_id"],
                    )
    p.add_argument(
        "--candidate-choice",
        action="store_true",
        help="Pair ambiguous search results with a fully specified grounded action",
    )
        choice = bank.get("candidate_choice")
        if choice and (
            len(set(choice.get("phrases", []))) < 20 or not choice.get("logic_words")
        ):
            raise ValueError(
                "Candidate choices require twenty phrases and protected logic"
            )
            raise ValueError(
                "Executed history requires twenty answers and protected logic"
            )
            raise ValueError(
                "List exclusions require twenty phrases and protected logic"
            )
            raise ValueError(
                "Spoken time requires twenty clock forms and seven weekdays"
            )
            raise ValueError(
                "Clarifications need a tool, slot and 20 request/answer forms"
            )
            len(set(bank["quantity_corrections"])) < 20 or not bank.get("quantity_unit")
            v["day"].isoformat() + f"T{v['hour']:02d}:{v.get('minute', 0):02d}:00+07:00"
    row["meta"]["locked_spoken_slots"] = (
        [str(value) for key, value in fields.items() if key not in {"today", "day"}]
        + mixed_slots
        + correction_slots
    )
