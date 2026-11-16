import hashlib,json,sys,unicodedata
from pathlib import Path
from transformers import AutoTokenizer
texts=["", "Xin chào!", "  Hai dòng\n\tMột dòng  ", "language Vietnamese<asr_text>", "<|im_start|>user\n<|audio_start|><|audio_pad|><|audio_end|><|im_end|>\n<|im_start|>assistant\nlanguage Vietnamese<asr_text>", "Tiếng Việt, English, 中文, 日本語, العربية, café.", "email@example.invalid /path?a=1&b=2 #tag @user"]
for n in [0,1,12,123,1234,12345,123456,1234567]:
 for sign in ["", "+", "−", "-"]:
  texts.append(f"Số {sign}{n}, tiền {n}.500 đồng, {n}/12/2026, giờ 07:30, mã A{n}B.")
texts += [unicodedata.normalize("NFD",x) for x in texts]
tokenizer=AutoTokenizer.from_pretrained(sys.argv[1],local_files_only=True,trust_remote_code=False)
encoded=[tokenizer.encode(t,add_special_tokens=False) for t in texts]
parts=json.loads(tokenizer.backend_tokenizer.to_str())
part_hashes={k:hashlib.sha256(json.dumps(v,sort_keys=True).encode()).hexdigest() for k,v in parts.items()}
result={"backend_parts_sha256":part_hashes,"cases":len(texts),"ids":encoded,"ids_sha256":hashlib.sha256(json.dumps(encoded).encode()).hexdigest(),"pretokenizer":json.loads(tokenizer.backend_tokenizer.to_str())["pre_tokenizer"],"class":type(tokenizer).__name__}
Path(sys.argv[2]).write_text(json.dumps(result))
print(json.dumps({k:v for k,v in result.items() if k not in ["ids","pretokenizer"]}))
