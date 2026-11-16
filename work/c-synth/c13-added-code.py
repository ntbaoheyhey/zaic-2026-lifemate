            if args.clarifications and family == "history_correction" and seed % 2 == 0:
                from c_synth_clarifications import clarify

                clarify(row, banks[app], seed)
    p.add_argument(
        "--clarifications",
        action="store_true",
        help="Include historical missing-slot questions followed by short answers",
    )
        clarification = bank.get("clarification")
        if clarification and (
            clarification.get("tool") not in bank["tools"]
            or not clarification.get("slot")
            or not clarification.get("question")
            or any(
                len(set(clarification.get(key, []))) < 20
                for key in ("requests", "answers")
            )
        ):
            raise ValueError("Clarifications need a tool, slot and 20 request/answer forms")
