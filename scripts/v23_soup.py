"""Uniform averaging of two pinned, merged LoRA models for public measurement."""

from __future__ import annotations


def second_spec(spec):
    soup = spec.get("soup")
    if (
        not isinstance(soup, dict)
        or set(soup) != {"method", "coefficients", "second"}
        or soup["method"] != "uniform-merged-weights"
        or soup["coefficients"] != [0.5, 0.5]
        or spec.get("alpha") != 1.0
        or spec.get("inference_transform") != "untied-merge-cache-i10"
    ):
        raise ValueError("Require the fixed uniform two-checkpoint I10 soup")
    second = soup["second"]
    if not isinstance(second, dict) or "soup" in second:
        raise ValueError("Require one independent second checkpoint")
    for key in ("base_sha256", "controller", "alpha", "inference_transform"):
        if key not in spec or second.get(key) != spec[key]:
            raise ValueError("Soup parents differ in base or inference settings")
    return second


def merge_soup(model, adapter, *, chunk_elements=4 * 1024 * 1024):
    """Average rounded full weights using the existing bounded soup arithmetic."""
    import torch
    from peft.tuners.lora.layer import LoraLayer
    from wiseft_audio import copy_soup

    if type(chunk_elements) is not int or chunk_elements < 1:
        raise ValueError("Require a positive soup chunk bound")
    model.load_adapter(adapter, adapter_name="soup_second", is_trainable=False)
    names = ("default", "soup_second")
    for name in names:
        config = model.peft_config[name]
        if (
            config.bias != "none"
            or config.modules_to_save
            or config.use_dora
            or config.use_rslora
        ):
            raise ValueError("Soup requires the registered plain LoRA recipe")
    embedding, head = model.get_input_embeddings(), model.get_output_embeddings()
    layers = [layer for layer in model.modules() if isinstance(layer, LoraLayer)]
    if not layers or hasattr(embedding, "lora_A") or head not in layers:
        raise ValueError("Require the original embedding and a LoRA output head")
    for layer in layers:
        weight = layer.get_base_layer().weight
        if (
            not isinstance(layer.get_base_layer(), torch.nn.Linear)
            or layer.fan_in_fan_out
            or weight.dtype != torch.float16
            or set(layer.lora_A) != set(names)
            or set(layer.lora_B) != set(names)
            or any(layer.lora_B[name].bias is not None for name in names)
        ):
            raise ValueError("Soup parents require matching FP16 linear modules")
        for name in names:
            layer.set_scale(name, 1.0)
    head = head.get_base_layer()
    if head.weight.data_ptr() == embedding.weight.data_ptr():
        head.weight = torch.nn.Parameter(
            head.weight.detach().clone(), requires_grad=False
        )
    model.config.tie_word_embeddings = False
    with torch.no_grad():
        for layer in layers:
            weight = layer.get_base_layer().weight
            # Split both axes, so even an unusually wide matrix respects the cap.
            columns = min(weight.shape[1], chunk_elements)
            rows = max(1, chunk_elements // columns)
            for start in range(0, weight.shape[0], rows):
                row = slice(start, start + rows)
                for offset in range(0, weight.shape[1], columns):
                    col = slice(offset, offset + columns)
                    merged = []
                    for name in names:
                        a, b = layer.lora_A[name].weight, layer.lora_B[name].weight
                        delta = (b[row].float() @ a[:, col].float()) * layer.scaling[
                            name
                        ]
                        value = weight[row, col].clone()
                        # Match PEFT safe_merge: round the delta to the base
                        # dtype before adding, then average the merged parents.
                        value.add_(delta.to(value.dtype))
                        if not torch.isfinite(value).all():
                            raise ValueError("Nonfinite merged soup parent")
                        merged.append(value)
                    copy_soup(weight[row, col], *merged, chunk_elements=chunk_elements)
    merged_model = model.unload()
    if (
        merged_model.get_input_embeddings().weight.data_ptr()
        == merged_model.get_output_embeddings().weight.data_ptr()
    ):
        raise ValueError("Soup head remains tied to the input embedding")
    return merged_model
