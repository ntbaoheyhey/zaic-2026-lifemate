"""Uniform averaging of two pinned, merged LoRA models for public measurement."""

from __future__ import annotations


def legacy_second_spec(spec):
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


def parent_specs(spec):
    import json
    soup = spec.get("soup", {})
    if "additional" not in soup:
        return [{k:v for k,v in spec.items() if k != "soup"}, legacy_second_spec(spec)]
    if set(soup) != {"method", "coefficients", "second", "additional"}:
        raise ValueError("Unexpected v281 soup fields")
    parents = [{k:v for k,v in spec.items() if k != "soup"}, soup["second"], *soup["additional"]]
    count = len(parents)
    if (count not in (2,4,5) or soup["method"] != "uniform-merged-weights"
            or soup["coefficients"] != [1.0/count]*count or spec.get("alpha") != 1.0
            or spec.get("inference_transform") != "untied-merge-cache-i10"):
        raise ValueError("Require one registered uniform 2/4/5 checkpoint soup")
    identities=[]
    for parent in parents:
        if not isinstance(parent,dict) or "soup" in parent:
            raise ValueError("No nested soup")
        for key in ("base_sha256", "asr_sha256", "evaluation_manifest_sha256", "controller", "alpha", "inference_transform"):
            if key not in spec or parent.get(key) != spec[key]:
                raise ValueError("Mismatched base, ASR, panel or inference settings")
        if not parent.get("adapter_sha256") or not parent.get("checkpoint_record_sha256"):
            raise ValueError("Each retained parent must bind exact checkpoint bytes")
        identities.append(json.dumps([parent.get("job"),parent["adapter_sha256"],parent["checkpoint_record_sha256"]],sort_keys=True))
    if len(set(identities)) != count:
        raise ValueError("Duplicate checkpoint")
    return parents


def second_spec(spec):
    return parent_specs(spec)[1]


def copy_uniform(destination, values):
    import torch
    if len(values) not in (2,4,5) or any(v.shape != destination.shape or v.dtype != torch.float16 for v in values):
        raise ValueError("Mismatched uniform soup tensors")
    total=torch.zeros_like(destination,dtype=torch.float32)
    for value in values:
        if not torch.isfinite(value).all():
            raise ValueError("Nonfinite soup parent")
        total.add_(value.float())
    result=(total/len(values)).to(destination.dtype)
    if not torch.isfinite(result).all():
        raise ValueError("Nonfinite uniform result")
    destination.copy_(result)


def merge_soup(model, adapter, *, chunk_elements=4 * 1024 * 1024):
    """Average rounded full weights using the existing bounded soup arithmetic."""
    import torch
    from peft.tuners.lora.layer import LoraLayer

    if type(chunk_elements) is not int or chunk_elements < 1:
        raise ValueError("Require a positive soup chunk bound")
    adapters = list(adapter) if isinstance(adapter,(list,tuple)) else [adapter]
    if len(adapters) not in (1,3,4):
        raise ValueError("Require exactly2/4/5 parents")
    names = ["default"] + ["soup_"+str(i) for i in range(1,len(adapters)+1)]
    for name,path in zip(names[1:],adapters,strict=True):
        model.load_adapter(path, adapter_name=name, is_trainable=False)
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
                    copy_uniform(weight[row, col], merged)
    merged_model = model.unload()
    if (
        merged_model.get_input_embeddings().weight.data_ptr()
        == merged_model.get_output_embeddings().weight.data_ptr()
    ):
        raise ValueError("Soup head remains tied to the input embedding")
    return merged_model
