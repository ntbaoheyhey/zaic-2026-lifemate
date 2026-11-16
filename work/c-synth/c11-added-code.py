        if any(len(set(v)) < 20 for v in bank.get("mixed_actions", {}).values()):
            raise ValueError("Every mixed follow-up needs 20 phrasings")
    mixed_slots = []
    if family == "mixed" and bank.get("mixed_actions") and rng.random() < 0.8:
        from c_synth_mixed import followup

        action, wrapper["second"], mixed_slots = followup(state, ctx, bank, v, rng)
        calls.append(action)
        row["meta"]["mixed_old_tool"] = action["name"]
    elif (family == "lookup_act" and app == "translator") or family == "mixed":
    ] + mixed_slots
