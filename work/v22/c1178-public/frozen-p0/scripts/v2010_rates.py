"""I25 keeps the retained I24 B rate and reduces only the LoRA A rate."""


def recipe(config, rows):
    from v2010_dose import recipe as dose_recipe
    from v2010_stable import fingerprint

    if config.get("initiative") != "I25" or config.get("lora_b_to_a_ratio") != 4:
        raise ValueError("I25 requires the registered B/A ratio of four")
    control = dict(config, fit_arm="I24", initiative="I24")
    for key in ("lora_b_to_a_ratio", "rates_control_fingerprint"):
        control.pop(key)
    if fingerprint(control) != config["rates_control_fingerprint"]:
        raise ValueError("I25 changed the retained I24 recipe or source coverage")
    return dose_recipe(control, rows)


def parameter_groups(trained, ratio=4):
    if ratio != 4:
        raise ValueError("Only the registered I25 factor ratio is supported")
    groups = []
    prefixes = []
    for factor, multiplier in (("A", 1 / ratio), ("B", 1.0)):
        marker = f".lora_{factor}."
        names = [name for name in trained if marker in name]
        prefixes.append({name.replace(marker, ".lora_FACTOR.") for name in names})
        groups.append(
            {
                "params": [trained[name] for name in names],
                "param_names": names,
                "lora_factor": factor,
                "lr_multiplier": multiplier,
            }
        )
    params = [p for group in groups for p in group["params"]]
    if (
        not prefixes[0]
        or prefixes[0] != prefixes[1]
        or len(params) != len(trained)
        or len({id(p) for p in params}) != len(params)
    ):
        raise ValueError("I25 requires complete, distinct LoRA A/B pairs only")
    return groups


def validate_optimizer(optimizer, trained, config):
    expected = parameter_groups(trained, config["lora_b_to_a_ratio"])
    if len(optimizer.param_groups) != len(expected):
        raise ValueError("I25 optimizer lost its factor groups")
    for actual, wanted in zip(optimizer.param_groups, expected, strict=True):
        if any(
            actual.get(key) != wanted[key]
            for key in ("param_names", "lora_factor", "lr_multiplier")
        ) or [id(p) for p in actual["params"]] != [id(p) for p in wanted["params"]]:
            raise ValueError("I25 optimizer factor membership or multiplier changed")


def set_learning_rate(optimizer, rate):
    for group in optimizer.param_groups:
        group["lr"] = rate * group["lr_multiplier"]
    return {
        f"lr_{group['lora_factor']}": group["lr"] for group in optimizer.param_groups
    }
