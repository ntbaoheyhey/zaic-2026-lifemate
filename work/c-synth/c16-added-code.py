                row = make_row(CATALOG, banks, app, sid, seed, templates)
            if (
                getattr(args, "list_exclusions", False)
                and family == "conditions"
                and banks[app].get("list_exclusions")
            ):
                from c_synth_exclusions import make_row

        "banks_sha256": {p.name: sha(p) for p in (out / "banks").glob("*.yaml")},
    p.add_argument(
        "--list-exclusions",
        action="store_true",
        help="Act on all eligible pantry/habit results except an explicitly named item",
    )
        exclusions = bank.get("list_exclusions")
        if exclusions and (
            len(set(exclusions.get("phrases", []))) < 20
            or not exclusions.get("logic_words")
        ):
            raise ValueError("List exclusions require twenty phrases and protected logic")
