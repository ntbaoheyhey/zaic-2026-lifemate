def restore_checkpoint(path, args, plan):
    """Retain replayed source rows and rebuild only the unfinished quotas."""
    rows = load_rows(path)
    if not rows or len(rows) >= len(plan):
        raise ValueError("Checkpoint must contain an unfinished batch")
    seen = set()
    groups = defaultdict(list)
    attempt = 0
    for row, family in zip(rows, plan, strict=False):
        match = re.fullmatch(rf"syn-c-{re.escape(args.batch)}-(\d{{6,}})", row["id"])
        if (
            not match
            or row["id"] in seen
            or row.get("meta", {}).get("source") != "C"
            or row["meta"].get("family") != family
            or row["meta"].get("seed", 0) < args.seed
            or "audio_text_asr" in row
        ):
            raise ValueError("Checkpoint namespace, family, seed or view mismatch")
        result = worker((row, "teammate"))
        if not result["pass"]:
            raise ValueError(("Invalid checkpoint row", row["id"], result))
        seen.add(row["id"])
        attempt = max(attempt, int(match[1]) - args.offset + 1)
        if group := row["meta"].get("contrast_group"):
            groups[group].append(row)
    pending = []
    for group, members in groups.items():
        if len(members) == 1:
            row = members[0]
            if row["meta"]["family"] in ("ask", "history_correction"):
                pending.append(
                    {
                        "app": row["meta"]["app"],
                        "seed": row["meta"]["seed"],
                        "group": group,
                    }
                )
    return rows, attempt, pending


def checkpoint(path, rows):
    temporary = path.with_suffix(".tmp")
    write_rows(temporary, rows)
    os.replace(temporary, path)


    resume = getattr(args, "resume_from", None)
    if resume:
        rows, attempt, pending = restore_checkpoint(resume, args, plan)
        for row in rows:
            index.add(row["audio_text"])
            tool_counts.update(c["name"] for c in row["label"]["tool_calls"])
            counts[row["meta"]["app"]] += 1
            family_apps[row["meta"]["family"]][row["meta"]["app"]] += 1
        save(
            out / "resume.json",
            {
                "checkpoint_sha256": sha(resume),
                "retained_sources": len(rows),
                "next_attempt": attempt,
            },
        )
        checkpoint(out / "checkpoint.jsonl", rows)
    resumed_sources = len(rows)
    for family in plan[resumed_sources:]:
                row = make_row(CATALOG, banks, app, sid, seed, templates)
            if (
                getattr(args, "executed_history", False)
                and family == "history_correction"
                and banks[app].get("executed_history")
                and seed % 2 == 1
            ):
                from c_synth_executed_history import make_row

            if (
                args.clarifications
                and family == "history_correction"
                and seed % 2 == 0
                and not row["meta"].get("executed_history")
            ):
                and not row["meta"].get("executed_history")
            checkpoint(out / "checkpoint.jsonl", rows)
                    "validated_sources": len(rows) - resumed_sources,
                    "retained_sources": resumed_sources,
                    "accepted_per_hour": (len(rows) - resumed_sources) * 3600 / elapsed,
                    "projected_seconds_for_1000": 1000
                    * elapsed
                    / max(1, len(rows) - resumed_sources),
                    "scope_cut_needed": 1000
                    * elapsed
                    / max(1, len(rows) - resumed_sources)
                    > 6 * 3600,
            checkpoint(out / "checkpoint.jsonl", rows)
                "validated_sources": len(accepted) - resumed_sources,
                "retained_sources": resumed_sources,
                "accepted_per_hour": (len(accepted) - resumed_sources) * 3600 / elapsed,
                "projected_seconds_for_1000": 1000
                * elapsed
                / max(1, len(accepted) - resumed_sources),
        "resumed_sources": resumed_sources,
    p.add_argument(
        "--resume-from",
        type=Path,
        help="Retain validated checkpoint rows and fill remaining family quotas",
    )
    p.add_argument(
        "--executed-history",
        action="store_true",
        help="Cancel a historical checkout or cancel and rebook a revised trip date",
    )
        executed = bank.get("executed_history")
        if executed and (
            len(set(executed.get("answers", []))) < 20
            or not executed.get("completed_reply")
            or not executed.get("logic_words")
        ):
            raise ValueError("Executed history requires twenty answers and protected logic")
