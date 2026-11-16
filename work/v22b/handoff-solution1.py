"""Create the concrete upload instructions only after archive and smoke validation."""
import datetime
import fcntl
import json
import shutil
import sys
from pathlib import Path

sys.path[:0]=['.worktrees/ship/scripts','.worktrees/ship/src']
from lifemate.run_io import atomic_json
from v20_g1_evaluate import sha

root=Path('outputs/release/v22-solution1')
bus=Path('outputs/handoff/v22')
load=lambda p:json.loads(Path(p).read_text())
archive=load(root/'archive-receipt.json')
image=load(root/'image-receipt.json')
smoke=load(root/'cpu3-receipt.json')
release=load(root/'context/release.json')
parity=load('outputs/kaggle/v22b-release-cuda20-s1-01/collected/collection.json')
access=load('work/v22b/solution1-resource-access.json')
assert archive['status']=='VERIFIED' and smoke['status']=='PASS' and parity['status']=='PASS'
assert archive['image_id']==image['image_id']==smoke['image_id']
assert archive['release_sha256']==image['release_sha256']==sha(root/'context/release.json')
assert access['all_private_and_group_access']
assert not (bus/'B7.done').exists(), 'Do not replace a completed handoff'
weights={key:value['parameters_conservative'] for key,value in release['models'].items()}
total=sum(weights.values())
archive_path=Path(archive['archive'])
assert archive_path.is_file() and archive_path.stat().st_size==archive['bytes']
text=f'''# Solution #1: C2-c1178 alpha1 + ASR2

Status: verified safety archive, ready for the user to upload. No Drive upload or
portal submission has been performed by Codex. Keep this archive until the final
submission is confirmed; keep the submitted final archive through 24 November.

## File and checksums

- Archive: `{archive_path}`
- Size: {archive['bytes']:,} bytes ({archive['gib']:.3f} GiB).
- MD5: `{archive['md5']}`
- SHA256: `{archive['sha256']}`
- Image: `{image['image_tag']}`
- Image ID: `{image['image_id']}`
- Platform: linux/amd64. CUDA 13.0.2 runtime, PyTorch 2.11.0+cu130 with sm_120 support.
- Sealed release SHA256: `{archive['release_sha256']}`.

## Upload steps from the official guide

1. Upload the unchanged `.tar.gz` above to Google Drive using your account.
2. The official guide (pages18-19) asks for Drive sharing set to **Anyone with the link**.
3. Copy that file's Drive link and the **MD5** above into the competition solution-submission portal.
4. Select Solution #1 / the first available solution submission and use the description below.
5. Check the portal's upload/submission receipt; record its confirmation time and checksum.

The team has at most **two solution submissions**, and **the last one counts**.
This is the early safety package authorized by v22.2-A. Its model selection is
reassessed on 14 November at 20:00 VN. The safety upload target is Sunday 15 November;
the final freeze is 16 November 2026 at 23:59 GMT+7. The final replacement, if needed,
must be ready by 16 November 14:00; start uploading it by 16:00.

Training resources remain private on Kaggle and are shared with **Zalo AI Challenge
2026**. Access to all 14 required private resources was verified before handoff.
Keep their pinned versions unchanged after the submission deadline.

## Models and measured evidence

| Component | Model | Conservative parameters |
|---|---|---:|
| LLM | Qwen3-4B-Instruct-2507, C2-c1178, merged alpha1 | {weights['llm']:,} |
| ASR | ASR2, adapted Qwen3-ASR-0.6B, merged FP16 | {weights['asr']:,} |
| Total | Both models loaded for inference | {total:,} |

Both models are Apache-2.0 and predate 26 October2026. The exact revisions, release
dates and file hashes are in `release.json`. Context is limited to 16,384 tokens.
The inference image contains only the final inference weights; the training
reproduction folder links the pinned base models and original training inputs.

The same checkpoint/ASR scored **35.50 public**, reported by the user. That public
file used a 50-second watchdog. This official Docker uses a 30-second hard watchdog
and a 27-second internal deadline; 35.50 is not a separately measured Docker score.

The frozen Docker source passed the T4 public20 comparison: {parity['exact']} exact
predictions and {parity['timeout_prefixes']} explained deadline prefix, zero other
differences. Both arms used a 30-second watchdog and sample-batched ASR. The full
CPU suite passed 2016 tests (47 skipped) and Ruff passed before qualification/build.

The exact image completed three real public samples on the Mac CPU with
`--network none`, valid tool calls and ToolEnv state hashes, no execution errors
or timeouts. **Only this CPU smoke used a 7200-second watchdog per sample** because
linux/amd64 runs through emulation. It establishes container functionality, not
official GPU timing. Production defaults remain 30 seconds. The archive passed
gzip integrity verification and `docker load` restored the exact image ID.

The official guide specifies one **RTX 5090 32GB**, superseding the older A30 note.
GPU qualification ran on T4; no RTX5090 timing measurement is claimed.

## Re-run on the organisers' NVIDIA host

```sh
docker load --input zac2026_lifemate_solution1.tar.gz
docker run --rm --platform linux/amd64 --gpus '"device=0"' --network none \\
  -v /absolute/path/to/test-root:/data:ro -v /absolute/path/to/result:/result \\
  {image['image_tag']} bash /code/predict.sh
```

The test root contains the supplied public_test or private_test split and its
own zaic_tools. Output is `/result/submission.jsonl`. For the timing notebook,
start `/code/start_jupyter.sh` on port 9777 with token `zac2026`, then run all cells
of `/code/predict_notebook.ipynb`; its output is `/result/jupyter_submission.jsonl`.
Model loading is in a separate cell, outside each sample's timed execution.

## Vietnamese description

Giải pháp sử dụng ASR2 tinh chỉnh từ Qwen3-ASR-0.6B để nhận dạng toàn bộ âm thanh
lịch sử và yêu cầu hiện tại theo batch. Qwen3-4B-Instruct-2507, checkpoint C2-c1178,
được tinh chỉnh LoRA và gộp trọng số FP16 ở alpha1; bộ điều khiển I10 thực hiện
vòng lặp gọi công cụ với cache tiền tố. Mỗi mẫu dùng đúng một ToolEnv, ghi các lời
gọi thực tế và state_hash do môi trường trả về. Giới hạn ngữ cảnh 16.384 token,
watchdog cứng 30 giây và inference hoàn toàn offline. Tổng số tham số theo cách
đếm bảo thủ là {total:,}. Docker có notebook đo thời gian, mã nguồn huấn luyện,
seed và liên kết dữ liệu/mô hình gốc cố định để BTC tái lập.

## English description

ASR2, adapted from Qwen3-ASR-0.6B, transcribes each sample's history and current
audio in one batch. The C2-c1178 Qwen3-4B-Instruct-2507 checkpoint is merged from
LoRA into FP16 at alpha1. The I10 controller performs real tool calls with an exact
prefix cache. Each sample has one supplied ToolEnv; outputs retain its actual
calls and state hash. Inference is offline, with a 16,384-token context limit and
a 30-second hard watchdog. The conservative total is {total:,} parameters. The
image includes the timing notebook and frozen training source, seeds, pinned
data/model URLs and hashes for reproduction.
'''
(root/'SUBMIT.md').write_text(text)
now=datetime.datetime.now().astimezone().isoformat()
done={'step':'B7','status':'READY_FOR_USER_UPLOAD','time':now,'checkpoint':'C2-c1178','alpha':1.0,'asr':'ASR2',
      'archive':archive,'image_id':image['image_id'],'submit_md':str(root/'SUBMIT.md'),'submit_md_sha256':sha(root/'SUBMIT.md'),
      'parameters_conservative':weights,'public_score':35.5,'public_score_watchdog':50,'production_watchdog':30,
      'parity_job':'v22b-release-cuda20-s1-01','cpu_smoke':{'samples':3,'network':'none','watchdog':7200,'status':'PASS'},
      'user_upload_confirmed':False,'drive_upload_performed':False,'portal_submission_performed':False}
atomic_json(bus/'B7.done',done)
handoff=load(bus/'B2A.json');handoff['updated']=now
handoff['B7_preparation']['early_selection'].update(status='READY_FOR_USER_UPLOAD',weights_downloaded=True,archive=archive,submit_md=str(root/'SUBMIT.md'))
atomic_json(bus/'B2A.json',handoff)
state=(bus/'B-NOW.md').read_text().splitlines()
state[0]='Step: B7 Solution1 READY; B8 waits final selection and user upload confirmation; preserve B4 status below.'
state[2]='Next: user uploads safety archive; reassess Solution1 at14Nov20:00; continue/collect any remaining crossfit job.'
state[3]='Waiting on user: Solution1 upload confirmation; exact tar/checksums/steps in outputs/release/v22-solution1/SUBMIT.md.'
state[5]=f'SOLUTION: C1178 alpha1+ASR2; sealed image/CPU3/network-none/archive load PASS; tar {archive["gib"]:.3f}GiB ready.'
state[6]=f'Disk:{shutil.disk_usage(root).free/2**30:.1f}GiB free; retain submitted tar through24Nov; current weights cleanup follows verified archive.'
state[-1]='Updated: '+now
(bus/'B-NOW.md').write_text(chr(10).join(state)+chr(10))
row={'session':'B','time':now,'model':'C2-c1178 + ASR2','recipe':'Frozen safety Docker; offline CPU3 and archive reload','epoch':0,'metric':'solution1_archive_ready','value':True,'clips':3,'job':'v22b-solution1-build','archive_sha256':archive['sha256'],'image_id':image['image_id']}
with (bus/'RESULTS.jsonl').open('a+') as handle:
    fcntl.flock(handle,fcntl.LOCK_EX)
    handle.seek(0)
    existing=[json.loads(line) for line in handle if line.strip()]
    if not any(x.get('job')==row['job'] and x.get('metric')==row['metric'] for x in existing):
        handle.write(json.dumps(row)+chr(10))
print(json.dumps({'status':done['status'],'archive':str(archive_path),'md5':archive['md5'],'sha256':archive['sha256'],'gib':archive['gib']}),flush=True)
