"""Update human-facing drafts from the actual accepted qualification."""
import json
from pathlib import Path
root=Path(__file__).resolve().parents[2]
p=root/'outputs/release/v27-g1d-c720/SUBMIT.md'
text=p.read_text()
text=text.replace('Current stage: five primary qualification jobs running; three infrastructure-only rescue attempts preregistered before result inspection. No c720 seal, image, archive or C4 approval exists yet. Do not upload this draft.',
'Current stage: all five primary jobs completed and raw checked; v28 parity accepted632exact+2verified hard-timeout prefixes, notebook317/317, P30zero unexplained. User explicitly chose c720 after timing4timeouts@50/66T4slow. Three rescue attempts were skipped after the11:30deadline during the user-requested pause. c720 sealed context is now prepared; image/archive/C4 still pending. Do not upload this draft.')
text=text.replace('c720 P30 is pending and must be added when collected.',
'c720 P30 is now independently checked:634executions,0hard kills,0worker restarts,0model_unavailable. Across all8P30runs,2536executions showed0hard kills/restarts. This still does not prove zero risk on future private inputs.')
text=text.replace('P50 identity, permitted hard-timeout prefixes, P30 unexplained, notebook identity: PENDING.',
'P50:632/634exact+2strict hard-timeout prefixes under v28W1.2; both prefix states independently reexecuted. P30:575exact+59deadline prefixes/0unexplained, all59prefix states reexecuted. Notebook:317/317exact against CLI. P50timing:4timeouts@50/66T4samples>27.5seconds; numeric gate fails but user explicitly approved c720 under W1.6. Source/runtime/controller bytes unchanged.')
p.write_text(text)
p=root/'research/lifemate/v28-final-summary.md'
text=p.read_text().replace('c720 P30 supplement: PENDING.','c720 P30:634executions,0hard kills/0restarts/0model_unavailable, independently checked. Total8P30runs/2536executions all0hard kills/restarts.')
text=text.replace('Five primary jobs are terminal at11:43, collection/checks underway.','Five primary jobs completed and were collected/raw checked by11:45.')
text=text.replace('P50/P30/notebook, timing, K1–K5/K5b, CPU3, K3 twice on identical MD5, C4: PENDING.',
'V28parityGO:632/634exact+2verified hard-timeout prefixes; P30zero unexplained,59verified deadline prefixes; notebook317/317. All61prefix states were reexecuted through ToolEnv. Timing4timeouts@50/66T4slow: explicit user approval to continue c720. Old stricter-v279NO-GO receipts preserved. K1–K5/K5b,CPU3,K3twice,C4 remain PENDING.')
p.write_text(text)
print('Updated submission and final-summary drafts with exact v28/W2 results.')
