        if bank.get("quantity_corrections") and (
            len(set(bank["quantity_corrections"])) < 20
            or not bank.get("quantity_unit")
        ):
            raise ValueError("Quantity corrections need 20 phrasings and a unit")
    correction_slots = []
        quantity_key = next(
            (key for key in ("quantity", "seats", "hours") if key in g["args"]),
            None,
        )
        if quantity_key is not None and bank.get("quantity_corrections"):
            current = g["args"][quantity_key]
            row["meta"]["quantity_correction"] = {
                "field": quantity_key,
                "previous": oldq,
                "current": current,
            }
            wrapper["request"] = rng.choice(bank["quantity_corrections"]).format(
                old_q=oldq,
                new_q=fields["q"],
                unit=bank["quantity_unit"],
                request=wrapper["request"],
            )
            correction_slots = [
                str(oldq),
                str(current),
                fields["q"],
                bank["quantity_unit"],
                *bank["correction_logic_words"],
            ]
    ] + mixed_slots + correction_slots
