                row = make_row(CATALOG, banks, app, sid, seed, templates)
            if (
                getattr(args, "resolved_choice", False)
                and family == "history_correction"
                and banks[app].get("resolved_choice")
            ):
                from c_synth_resolved_choice import make_row

                and not row["meta"].get("resolved_candidate_choice")
                and not row["meta"].get("resolved_candidate_choice")
    p.add_argument(
        "--resolved-choice",
        action="store_true",
        help="Resolve a historical multi-match question using the final explicit choice",
    )
        resolved = bank.get("resolved_choice")
        if resolved and (
            any(
                len(set(resolved.get(k, []))) < 20
                for k in ("answers", "pending", "corrections")
            )
            or not resolved.get("question")
            or not resolved.get("waiting_reply")
            or not resolved.get("logic_words")
        ):
            raise ValueError(
                "Resolved choices require twenty forms and protected logic"
            )
