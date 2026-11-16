"""Localize same32 FP16 drift; no optimizer or model save."""
import json
import math
import time
from pathlib import Path

import mlx.core as mx
import numpy as np
from mlx import nn
from mlx.utils import tree_flatten
from mlx_lm import load
from mlx_lm.models.base import create_attention_mask, create_ssm_mask
from mlx_lm.tuner.utils import linear_to_lora_layers
from r11_mlx_backward_probe import configure_training_mode, lora_configuration
from r11_rationalize import digest, verify_model

from lifemate.run_io import atomic_json, timestamp

job = "v11-r26-prefix-diagnostic-02"
out = Path("outputs") / job
owner = json.loads(Path("outputs/handoff/mac-model.lockdir/owner.json").read_text())
assert owner["session"] == "R" and owner["job"] == job
assert not json.loads(Path("outputs/train-state.json").read_text())["user_paused"]
out.mkdir(exist_ok=False)
r = {"job": job, "started_at": timestamp(), "status": "running",
     "source_sha256": digest(__file__), "no_optimizer_or_candidate": True,
     "gate_effect": "diagnostic only;old failures unchanged;no length advance"}
atomic_json(out / "run.json", r)
t0 = time.monotonic()
try:
    r["model_identity"] = verify_model(Path("models/v10-d-main-4bit"))
    model, tokenizer = load("models/v10-d-main-4bit", lazy=False, trust_remote_code=False)
    model.freeze()
    mx.random.seed(2026)
    linear_to_lora_layers(model, 1, lora_configuration(1)["lora_parameters"])
    mx.eval(model.parameters())
    baseline = {k: np.array(v) for k, v in tree_flatten(model.trainable_parameters())}
    base = tokenizer.encode("Hãy bật đèn phòng khách và báo lại kết quả. ", add_special_tokens=False)
    tokens = (base * (32 // len(base) + 1))[:32]
    batch = mx.array([tokens])
    inputs, targets = batch[:, :-1], batch[:, 1:]
    mask = mx.arange(1, 32) >= 16
    def loss(logits):
        values = nn.losses.cross_entropy(logits, targets)
        return (values * mask).astype(mx.float32).sum() / mask.sum()
    def diff(a, b):
        a, b = np.array(a, dtype=np.float64), np.array(b, dtype=np.float64)
        return {"max_abs": float(np.max(np.abs(a - b))),
                "relative_l2": float(np.linalg.norm(a - b) / max(np.linalg.norm(a), 1e-12)),
                "exact": bool(np.array_equal(a, b))}
    text = model.language_model
    core = text.model
    assert core.pipeline_size == 1 and len(model.layers) == 32 and not model.layers[-1].is_linear
    model.eval()
    stock_logits = model(inputs)
    stock_loss = loss(stock_logits)
    mx.eval(stock_logits, stock_loss)
    r["stock_loss"] = stock_loss.item()
    configure_training_mode(model, True)
    embed = core.embed_tokens(inputs)
    fa_mask, ssm_mask = create_attention_mask(embed, None), create_ssm_mask(embed, None)
    def head(m, h):
        t = m.language_model
        h = t.model.norm(h)
        return t.model.embed_tokens.as_linear(h) if t.args.tie_word_embeddings else t.lm_head(h)
    def manual(m):
        h = m.language_model.model.embed_tokens(inputs)
        states = []
        for layer in m.layers:
            h = layer(h, mask=ssm_mask if layer.is_linear else fa_mask, cache=None)
            states.append(h)
        logits = head(m, h)
        return loss(logits), (logits, *states)
    manual_loss, plain = manual(model)
    mx.eval(manual_loss, plain)
    (full_loss, transformed), full_gradients = nn.value_and_grad(model, manual)(model)
    mx.eval(full_loss, transformed, full_gradients)
    r["manual_plain_stock_logits"] = diff(stock_logits, plain[0])
    r["manual_plain_loss"] = manual_loss.item()
    r["full_autodiff_loss"] = full_loss.item()
    r["layer_drift"] = [{"layer": i, "is_linear": model.layers[i].is_linear, **diff(a, b)}
                        for i, (a, b) in enumerate(zip(plain[1:], transformed[1:], strict=True))]
    frozen = mx.array(plain[31])  # plain[1] is block0, plain[31] is block30.
    mx.eval(frozen)
    def suffix(m):
        hidden = m.layers[-1](frozen, mask=fa_mask, cache=None)
        logits = head(m, hidden)
        return loss(logits), (logits,)
    suffix_plain, (suffix_plain_logits,) = suffix(model)
    mx.eval(suffix_plain, suffix_plain_logits)
    (suffix_loss, (suffix_logits,)), gradients = nn.value_and_grad(model, suffix)(model)
    mx.eval(suffix_loss, suffix_logits, gradients)
    flat = {k: np.array(v.astype(mx.float32)) for k, v in tree_flatten(gradients)}
    old = {k: np.array(v.astype(mx.float32)) for k, v in tree_flatten(full_gradients)}
    norm = math.sqrt(sum(float(np.square(v.astype(np.float64)).sum()) for v in flat.values()))
    r.update(status="complete", suffix_plain_loss=suffix_plain.item(), suffix_autodiff_loss=suffix_loss.item(),
             suffix_plain_vs_stock=diff(stock_logits, suffix_plain_logits),
             suffix_autodiff_vs_stock=diff(stock_logits, suffix_logits),
             suffix_loss_relative_to_stock=abs(suffix_loss.item()-stock_loss.item())/abs(stock_loss.item()),
             suffix_gradient_l2=norm, suffix_gradient_finite=all(np.isfinite(v).all() for v in flat.values()),
             suffix_gradient_vs_full_relative=math.sqrt(sum(float(np.square(flat[k].astype(np.float64)-old[k]).sum()) for k in flat))/norm,
             adapters_unchanged=all(np.array_equal(baseline[k], np.array(v)) for k,v in tree_flatten(model.trainable_parameters())))
    np.savez(out / "suffix-gradients.npz", **flat)
except BaseException as error:
    r.update(status="failed", error=repr(error))
    raise
finally:
    r.update(finished_at=timestamp(), elapsed_seconds=time.monotonic()-t0)
    atomic_json(out / "run.json", r)
print(json.dumps({k:v for k,v in r.items() if k not in ("model_identity", "layer_drift")}), flush=True)
