"""Diagnose tokenizer serialization using the exact offline runtime, without models."""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import tokenizers
import transformers
from transformers import AutoTokenizer


def pins(root):
    return {
        p.name: {"bytes": p.stat().st_size, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
        for p in sorted(Path(root).glob("*"))
        if p.is_file() and p.suffix in {".json", ".jinja", ".txt"}
    }


reference = AutoTokenizer.from_pretrained("/reference", local_files_only=True)
packaged = AutoTokenizer.from_pretrained("/packaged", local_files_only=True)
checks = {
    "same_tokenizer_class": type(reference).__name__ == type(packaged).__name__,
    "same_vocabulary": reference.get_vocab() == packaged.get_vocab(),
    "same_special_tokens": reference.all_special_tokens == packaged.all_special_tokens,
    "same_special_ids": reference.all_special_ids == packaged.all_special_ids,
    "same_chat_template": reference.chat_template == packaged.chat_template,
    "same_eos": reference.eos_token_id == packaged.eos_token_id,
    "same_padding": reference.pad_token_id == packaged.pad_token_id,
}
texts = [
    "", " ", "\n\t", "Xin chào, ngày mai lúc 09:15.",
    'Ghi chú: "mua sữa"; số 0123456789; 12,5; -2.0; 1e-5.',
    "Tên tự tạo: Nguyễn Ánh; Đỗ Bình; Trần Mỹ.",
    "<|im_start|>assistant\n<tool_call>{\"name\":\"example\"}</tool_call><|im_end|>",
    "a\u0301 é Đ đ 中文 日本語 العربية 🙂\u200d↔️", "\r\n\n  multiple   spaces\tend",
]
texts += [f"Mục {i:04d}: {chr(0x100 + i)} / {i - 128}.25\n" for i in range(256)]
texts += ["Trước\n" + text + "\nSau" for text in list(texts)]
left = reference(texts, add_special_tokens=False)["input_ids"]
right = packaged(texts, add_special_tokens=False)["input_ids"]
checks["identical_encoded_probes"] = left == right
checks["identical_decoded_probes"] = reference.batch_decode(left) == packaged.batch_decode(right)
all_ids = sorted(set(reference.get_vocab().values()))
checks["identical_all_vocabulary_decode"] = reference.decode(all_ids) == packaged.decode(all_ids)
tools = [{"type": "function", "function": {"name": "example_note", "description": "Lưu ghi chú minh họa.", "parameters": {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]}}}]
rendered = encoded = 0
for text in texts[:64]:
    messages = [{"role": "system", "content": "Use the supplied tools."}, {"role": "user", "content": text}]
    for supplied_tools in (None, tools):
        kwargs = {"tools": supplied_tools, "add_generation_prompt": True, "enable_thinking": False}
        rendered += reference.apply_chat_template(messages, tokenize=False, **kwargs) == packaged.apply_chat_template(messages, tokenize=False, **kwargs)
        encoded += reference.apply_chat_template(messages, tokenize=True, **kwargs) == packaged.apply_chat_template(messages, tokenize=True, **kwargs)
checks["identical_chat_text_probes"] = rendered == 128
checks["identical_chat_token_probes"] = encoded == 128
report = {
    "time": datetime.now(timezone.utc).isoformat(),
    "status": "PASS" if all(checks.values()) else "FAIL",
    "runtime": {"transformers": transformers.__version__, "tokenizers": tokenizers.__version__},
    "checks": checks, "text_probes": len(texts), "chat_probes": 128,
    "vocabulary_ids": len(all_ids), "reference": pins("/reference"),
    "packaged": pins("/packaged"), "network": "none", "models_loaded": False,
    "scope": "Tokenizer-only structural and invented-text probes. Full GPU prediction parity and C final-tokenizer context probes remain separate requirements.",
}
Path("/evidence/tokenizer-runtime-comparison.json").write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps({k: report[k] for k in ("status", "runtime", "checks", "text_probes", "chat_probes", "vocabulary_ids")}))
raise SystemExit(0 if report["status"] == "PASS" else 1)
