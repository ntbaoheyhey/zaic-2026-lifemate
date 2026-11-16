        if (getattr(args, "portfolio_quantity", False)
                and not banks["stocks"].get("portfolio_quantity")):
            raise ValueError("Portfolio quantities require authored wording banks")
            if (
                getattr(args, "portfolio_quantity", False)
                and app == "stocks"
                and family in ("lookup_act", "history_correction", "conditions")
                and pair is None
            ):
                from c_synth_portfolio_quantity import CASES, make_row

                count = sum(r["meta"].get("portfolio_quantity") is not None
                            and r["meta"]["family"] == family for r in rows)
                row = make_row(
                    CATALOG, banks, app, sid, seed, templates, family=family,
                    case=CASES[(count // 2) % 4] if family == "conditions" else CASES[count % 2],
                    known=bool(count % 2) if family == "conditions" else family == "history_correction",
                )
                and not row["meta"].get("portfolio_quantity")
    p.add_argument(
        "--portfolio-quantity", action="store_true",
        help="Derive a whole-position sell quantity from current or historical portfolio results",
    )

        portfolio = bank.get("portfolio_quantity")
        if portfolio and (
            any(len(set(portfolio.get(mode, []))) < 20 for mode in
                ("known", "unknown", "conditional_known", "conditional_unknown", "history"))
            or not portfolio.get("logic_words")
        ):
            raise ValueError("Portfolio quantities require twenty authored forms per mode")
