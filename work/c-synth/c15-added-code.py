            if (
                getattr(args, "date_corrections", False)
                and family == "history_correction"
                and banks[app].get("date_corrections")
                and seed % 2 == 1
            ):
                from c_synth_date_corrections import make_row

                row = make_row(CATALOG, banks, app, sid, seed, templates)
                and not row["meta"].get("date_correction")
    p.add_argument(
        "--date-corrections",
        action="store_true",
        help="Include revised dates and fresh trip lookup after a historical date changes",
    )
        date_corrections = bank.get("date_corrections")
        if date_corrections and any(
            len(set(date_corrections[key])) < 20 for key in ("pending", "answers")
        ):
            raise ValueError("Date corrections require twenty pending and answer forms")
