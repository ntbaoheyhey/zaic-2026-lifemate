from pathlib import Path
from datetime import datetime
import json
now=datetime.now().astimezone().isoformat();p=Path('work/v2010-tool-transfer');e=json.loads((p/'feasibility.json').read_text());assert e['status']=='PASS_CPU_ELIGIBILITY'
with Path('outputs/handoff/v20/INITIATIVES.md').open('a') as f:
 f.write('''
## I20 — Transfer an existing native Qwen3-2507 tool adapter
Idea: evaluate broad prior tool learning without spending another training epoch,using the unchanged native controller and retained I13 H50 reference.
Evidence: v2010-external-xlam-card and v2010-apigen-dataset;March2026 MIT adapter on Qwen3-2507,rank16/alpha32,claimed3epochs on60000external API examples. CPU50/50 prompts/token IDs match the exact retained base tokenizer;no thinking scaffold. No published candidate benchmark,Vietnamese or long-history evidence.
Ceiling: speculative+10points through broad schema/argument transfer;other APIGen models' results are not this adapter's quality. Below active S3/I19.
Cheapest test: CPU licence/date/tokenizer/merge contract,then one inference-only H50 run with pinned base+66MB adapter,no demos or in-domain training;reuse retained I13 control metrics without new baseline inference.
Pass rule: complete50/50,H50>=64.866667(retained I13+3),zero execution errors,at most1timeout,within1GPUh. Subsequent full clean H150>=60/A152>=34.393463 and original public/S2 rules remain required;no G3 authority.
GPU-h:<=1 including setup/merge/evaluation. Native256output tokens,16384context,30s watchdog;projection-only safe merge preserves unadapted embeddings/head and existing prefix cache. USER PRE-APPROVED v20.6.
''')
with Path('outputs/handoff/v20/BOARD.md').open('a') as f:
 f.write('''
| I20 external native tool adapter | Broad API supervision may transfer without new training | H50>=64.866667,50complete,0errors,<=1timeout;full G1/public gates later | 1 | CPU PASS50/50 exact prompt/token parity,March2026 MIT/Apache/CC-BY evidence;runtime pending;no GPU |

DECIDED v20.6: prepare I20 inference-only pilot from the pinned native Qwen3-2507 projection adapter after CPU eligibility PASS. Existing I10 merge requires a trained output head;this adapter has none,so preserve unchanged embeddings/head with safe projection-only merge and cache. No thinking-template repair,output-budget change,baseline rerun or training. Evidence:work/v2010-tool-transfer/feasibility.json.
''')
with Path('outputs/handoff/v20/RESEARCH-V20.md').open('a') as f:
 f.write('''
## R-2.8 — Existing native tool-adapter transfer (I20)
The pinned [adapter card](https://huggingface.co/prabhu-nithin/qwen3-4b-xlam-function-calling-60k-lora/blob/2775d1071c2ce584d9907c5e89cdca619c7ba0ff/README.md),unnumbered Hyperparameters table,reports3QLoRA epochs,rank16/alpha32,batch8,LR2e-4 and2048tokens. Its March8 revision precedes October26;metadata declares MIT,with Apache-2.0 base and CC-BY-4.0 data attribution. Exact native template/vocabulary match our pinned Qwen3-2507. Fifty visible prompts have identical text/token IDs,max8415tokens;no model loaded.
The [official APIGen dataset card](https://huggingface.co/datasets/Salesforce/xlam-function-calling-60k),Dataset and Benchmark Results sections,describes60000English query/tool/answer examples and3673APIs. Historical2024 BFCL scores are different models' results. No candidate quality table,Vietnamese or long-history evaluation is published. Short training context,QLoRA-to-FP16 transfer and domain forgetting are counter-evidence. Distinct broad prior tool learning avoids I05's reasoning scaffold;it justifies a bounded test,not a score claim.
Code inspection finds our I10 merger requires a trained LoRA output head. This adapter targets seven projection families only;checked safe merge must preserve embedding/head bytes and retain sample-local prefix cache. Runtime validation precedes the1h H50 pilot.
→ Changes: register I20 under unchanged clean/full/public gates. Does not change: active S3/I19,ASR2,G3 eligibility or BEST.
''')
sources=[{'id':'v2010-external-xlam-card','title':'Pinned native Qwen3-2507 function-calling adapter','url':'https://huggingface.co/prabhu-nithin/qwen3-4b-xlam-function-calling-60k-lora/blob/2775d1071c2ce584d9907c5e89cdca619c7ba0ff/README.md','year':2026,'what it measured':'Author-reported unnumbered Hyperparameters table;no quality benchmark','the number':'rank16,alpha32,3epochs,batch8,2048tokens','how it transfers to us':'Same native base/template;prior broad API training','counter-evidence':'No Vietnamese or multi-turn measurement;QLoRA precision and short context','decision':'I20 bounded inference pilot after CPU contract'},{'id':'v2010-apigen-dataset','title':'Official APIGen function-calling dataset card','url':'https://huggingface.co/datasets/Salesforce/xlam-function-calling-60k','year':2024,'what it measured':'Dataset and historical BFCL results for different models','the number':'60000English examples,3673APIs;2024release','how it transfers to us':'External schema diversity,not competition data','counter-evidence':'Query/tool/answer rows do not prove Vietnamese multi-turn state-match','decision':'Only a cheap measurement;preserve fixed full gates'}]
with Path('outputs/handoff/v20/SOURCES.jsonl').open('a') as f:
 for row in sources:f.write(json.dumps({**row,'time':now})+'\n')
with Path('research/lifemate/V20-FINDINGS.jsonl').open('a') as f:
 f.write(json.dumps({'id':'v2010-i20-native-eligibility','time':now,'claim':'Pinned March2026 native Qwen3-2507 external tool adapter passes licence/date and50/50exact prompt/token parity;max8415tokens. Its66MB projection-only LoRA lacks the trained output head required by our I10 merger,so preserve embedding/head bytes. No model inference,weights download or quality gain measured;register1h I20 pilot against retained I13 control.','status':'confirmed','evidence':'work/v2010-tool-transfer/feasibility.json'})+'\n')
p=Path('research/lifemate/V20-NOW.md');lines=p.read_text().splitlines();lines[5]='Next: implement/check I20 projection-only adapter pilot;acc17 planned<=1h;collect I19/S3 at06:21VN.';lines[-1]='Updated '+now+';I20 CPU50/50 parity PASS;exact S3 epoch reuse retained.';p.write_text('\n'.join(lines)+'\n')
print('I20 preregistered;GPU not launched.')
