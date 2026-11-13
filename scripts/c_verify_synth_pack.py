"""Execute README commands and adversarial validator checks in a clean temp venv."""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def verify(pack, report):
    with tempfile.TemporaryDirectory(prefix="lifemate-synth-clean-") as directory:
        root = Path(directory) / "pack"
        shutil.copytree(
            pack, root, ignore=shutil.ignore_patterns("__pycache__", "*.pyc")
        )
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        env.pop("PYTHONPATH", None)
        alias = Path(directory) / "bin"
        alias.mkdir()
        (alias / "python3").symlink_to(Path(sys.executable).resolve())
        env["PATH"] = str(alias) + os.pathsep + env["PATH"]
        records = []
        commands = re.search(
            r"```sh\n(.*?)```", (root / "PACK-README.md").read_text(), re.DOTALL
        )[1].splitlines()
        for command in commands:
            run = subprocess.run(
                check=False,
                args=command,
                shell=True,
                cwd=root,
                env=env,
                text=True,
                capture_output=True,
            )
            records.append(
                {
                    "command": command,
                    "exit": run.returncode,
                    "stdout": run.stdout[-1800:],
                    "stderr": run.stderr[-1000:],
                }
            )
            if run.returncode:
                raise RuntimeError(json.dumps(records[-1], ensure_ascii=False))
        python = root / ".venv/bin/python"
        inline = re.search(
            r"```python\n(.*?)```", (root / "PACK-README.md").read_text(), re.DOTALL
        )[1]
        run = subprocess.run(
            check=False,
            args=[python, "-c", inline],
            cwd=root,
            env=env,
            capture_output=True,
            text=True,
        )
        assert run.returncode == 0, run.stderr
        demos = []
        for path in sorted((root / "fixtures").glob("demo_*.py")):
            run = subprocess.run(
                check=False,
                args=[python, path],
                cwd=root,
                env=env,
                capture_output=True,
                text=True,
            )
            assert run.returncode == 0, run.stderr
            demos.append(
                {
                    "file": str(path.relative_to(root)),
                    "state_hash": run.stdout.splitlines()[-1],
                }
            )
        code = """import copy,json
from synthlib import load_rows,render,write_rows,ROOT
from validate_synth import worker,batch
rows=load_rows(ROOT/'examples/teammate-format-5.jsonl')
base=rows[0]
checks=[]
def test(row,reason):
 result=worker((row,'teammate'))
 assert result.get('reason')==reason, (reason,result)
 checks.append(reason)
x=copy.deepcopy(base);x['label']['tool_calls'][0]['name']='grocery.invalid';test(x,'TOOL_UNKNOWN')
x=copy.deepcopy(base);x['label']['tool_calls'][0]['arguments']={};test(x,'ARG_REQUIRED')
x=copy.deepcopy(base);x['label']['tool_calls'][0]['arguments']['query']=12;test(x,'ARG_TYPE')
x=copy.deepcopy(base);x['label']['tool_calls'][0]['arguments']['extra']=1;test(x,'ARG_EXTRA')
x=copy.deepcopy(base);x['state_hash_final']='0'*64;test(x,'STATE_HASH')
x=copy.deepcopy(base);x['label']['tool_calls']+=x['label']['tool_calls'][:1];test(x,'DUPLICATE_CALL')
x=copy.deepcopy(base);x['label']['tool_results'][0]['ok']=False;test(x,'LABEL_RESULT_MISMATCH')
x=copy.deepcopy(base);x['history']=[{'role':'user','audio_text':base['audio_text']},{'role':'assistant','text':'','tool_calls':x['label']['tool_calls'][:2],'tool_results':x['label']['tool_results'][:2]}];x['label']['tool_calls']=x['label']['tool_calls'][2:];x['label']['tool_results']=x['label']['tool_results'][2:]
assert worker((x,'teammate'))['pass'];checks.append('history_positive')
y=copy.deepcopy(x);y['history'][1]['tool_results'][0]['ok']=False;test(y,'HISTORY_RESULT_MISMATCH')
y=copy.deepcopy(x);y['meta']['environment_stage']='current';test(y,'HISTORY_BASE_REQUIRED')
y=render(base);y['messages'][-1]['content']='tamper';assert worker((y,'trainer')).get('reason')=='TRAINER_RENDER_MISMATCH';checks.append('trainer_tamper')
train=load_rows(ROOT/'examples/train-30.jsonl')[0]
x=copy.deepcopy(base);x['audio_text']=train['audio_text'];results,_=batch([x],jobs=1);assert results[0].get('reason')=='TRAIN_SENTENCE';checks.append('train_sentence')
results,_=batch([base,base],jobs=1);assert results[1].get('reason')=='DUPLICATE_ID';checks.append('duplicate_id')
x=copy.deepcopy(base);x['id']+='-copy';results,_=batch([base,x],jobs=1);assert results[1].get('reason')=='DUPLICATE_TEXT';checks.append('duplicate_text')
x=copy.deepcopy(base);x['audio_text_asr']=x['audio_text'].replace('Mua','Mùa',1);twins=[render(x),render(x,noisy=True)];checks_pair,_=batch(twins,fmt='trainer',jobs=1);assert all(r['pass'] for r in checks_pair),checks_pair;checks.append('clean_noisy_pair')
results,_=batch([],jobs=1);checks.append('empty_batch')
write_rows(ROOT/'benchmark-input.jsonl',[dict(copy.deepcopy(rows[i%5]),id='bench-'+str(i)) for i in range(2000)])
print(json.dumps({'status':'PASS','checks':checks}))
"""
        run = subprocess.run(
            check=False,
            args=[python, "-c", code],
            cwd=root,
            env=env,
            capture_output=True,
            text=True,
        )
        assert run.returncode == 0, run.stderr
        negative = json.loads(run.stdout)
        run = subprocess.run(
            check=False,
            args=[
                python,
                "validate_synth.py",
                "benchmark-input.jsonl",
                "--jobs",
                "4",
                "--output",
                "benchmark-accepted.jsonl",
                "--report",
                "benchmark-report.json",
            ],
            cwd=root,
            env=env,
            capture_output=True,
            text=True,
        )
        assert run.returncode == 1, (
            run.stderr
        )  # Expected duplicate rejects, all rows replayed.
        benchmark = json.loads((root / "benchmark-report.json").read_text())
        assert benchmark["samples_per_second"] >= 50, benchmark["samples_per_second"]
        result = {
            "status": "PASS",
            "clean_venv_outside_repo": True,
            "python": subprocess.check_output([python, "--version"], text=True).strip(),
            "commands": records,
            "inline_api_example": "PASS",
            "demos": demos,
            "adversarial": negative,
            "benchmark": {k: v for k, v in benchmark.items() if k != "rejected"},
            "benchmark_scope": "2000 replayed U2 rows with unique IDs, 5 requests; duplication intentionally rejected after replay. No benchmark row is training data.",
        }
        report.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
        print(
            json.dumps(
                {
                    "status": "PASS",
                    "commands": len(records),
                    "demos": len(demos),
                    "checks": len(negative["checks"]),
                    "samples_per_second": benchmark["samples_per_second"],
                }
            )
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    verify(args.pack, args.report)
