        temporal = bank.get("spoken_time")
        if temporal and (
            set(temporal["clock"]) != {"exact", "half", "quarter_to"}
            or sum(len(set(v)) for v in temporal["clock"].values()) < 20
            or len(temporal["weekdays"]) != 7
        ):
            raise ValueError("Spoken time requires twenty clock forms and seven weekdays")
                "from_time": v["day"].isoformat()
                + f"T{v['hour']:02d}:{v.get('minute', 0):02d}:00+07:00",
    daytext = v.get("spoken_day", daytext)
    clock = v.get("spoken_clock", f"{v['hour']} giờ")
        "when": f"{clock} {daytext}",
    if family == "date_time" and bank.get("spoken_time"):
        from c_synth_time import configure

        v = configure(v, bank, seed)
            v["day"].isoformat()
            + f"T{v['hour']:02d}:{v.get('minute', 0):02d}:00+07:00"
    if "temporal_variant" in v:
        row["meta"]["temporal_variant"] = v["temporal_variant"]
