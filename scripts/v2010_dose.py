"""I24: a separately guarded, lower-rate batch-one fit on retained S3 data."""


def recipe(config, rows):
    from v2010_stable import fingerprint
    from v2010_stable import recipe as stable_recipe

    fixed = {
        "initiative": "I24",
        "learning_rate": 5e-5,
        "gradient_accumulation": 1,
        "attempt_cap_seconds": 43200,
    }
    if any(config.get(key) != value for key, value in fixed.items()):
        raise ValueError("I24 requires its registered batch-one recipe")
    if any(
        config.get(key)
        for key in ("warm_start_directory", "warm_start_spec", "freeze_output_head")
    ):
        raise ValueError("I24 starts from base with the original trainable head")
    if not config.get("resume_directory") and config["hard_wall_seconds"] > 14400:
        raise ValueError("The I24 pilot must fit within four hours")
    control = dict(
        config,
        fit_arm="S3",
        learning_rate=1e-4,
        gradient_accumulation=16,
        attempt_cap_seconds=28800,
    )
    for key in ("initiative", "dose_control_fingerprint"):
        control.pop(key)
    if fingerprint(control) != config["dose_control_fingerprint"]:
        raise ValueError("I24 changed the retained S3 data or fixed recipe")
    result = stable_recipe(control, rows)
    return {**result, "schedule_total_updates": 2 * len(rows)}


def pilot_pass(report):
    quality = report["h20"]
    return (
        report["sources_seen"] >= 800
        and report["guard_status"] == "CONTINUE"
        and quality.get("complete") is True
        and quality.get("score", -1) >= 40
        and quality.get("execution_errors") == 0
        and quality.get("timeouts", 21) <= 4
    )
