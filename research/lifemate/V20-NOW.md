v20.5 full autonomy active
v20.6 initiatives pre-approved; v20.7 no job-count cap; one job/account.
v20.8 unblock active
Base Qwen3-4B-Instruct-2507; standard JSON/all-turn B03; Qwen3.5 closed for new training.
RUNNING F1 acc12<=6h;F2 acc10<=4h;I08 acc9 zaic26-v20-i08-merge-b-01<=0.75h;G1-B01 OOM collected.
Next: verify G1-B02 LoRA-autocast memory repair,then relaunch acc11<=12h;next status15:24VN.
G1 early stop: epoch1 H150<45 or any A152 execution error; pass stays H150>=60/A152>=34.393463.
G2 assembly04 5396 rows; G3 candidate04 6980 rows/2094 masks; not frozen.
Waiting on user:none; acc13 CUDA/IAM unresolved, use verified accounts.
BEST W1-a035 public32.65/A15235.09 unchanged.
On track with v20.8? Yes: F1/F2/G1-B RUNNING before15:00; next F1/G1-epoch1 verdict due23:00.
Updated 2026-11-11T15:18:57.098920+07:00;G1-B01 spent0.629645h/no checkpoint;memory CPU parity PASS;I08 private/shared launched15:13.
