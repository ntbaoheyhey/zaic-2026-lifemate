# LifeMate synthetic data for the 11 new apps (teammate machine, standalone)

Written Fri 13/11/2026 22:30 VN. You are a Codex session on a **teammate's machine**. You have **no repository, no history and no access** to the main team's Mac, Kaggle jobs or chat. Everything you need is in this file plus the **input pack** the user sends you (`lifemate-synth-pack-v1.zip`). Read this whole file once, then follow §R.

**Your only job:** produce many **correct, verified, varied** training samples (Vietnamese user requests → exact tool-call answers) for the 11 apps listed in §1.3, in the exact file format of §4, and hand them over in batches (§7). You do **not** train models, run ASR, or touch audio. Another team session (lane A) trains on your data; another (lane C) re-validates it before training.

Messages to the user (the person who gave you this file): **Vietnamese, ≤ 8 lines, numbers first, prefix `[S]`.**

---

## R. Start and resume (every start, every restart, after every autocompact)

1. Work folder: `~/lifemate-synth/` (create it). Unzip the pack into `~/lifemate-synth/pack/` (never edit files inside `pack/`). Save this file as `~/lifemate-synth/PROMPT.md` if it is not there.
2. Keep one state file `~/lifemate-synth/NOW.md` (≤ 15 lines, overwrite): current phase, batch, accepted counts per app, throughput (accepted/hour), next step, blockers. **Write it before every long step.**
3. On restart: read `PROMPT.md` → `NOW.md` → `pack/PACK-README.md` → the last report in `out/`. Continue with the first phase of §6 whose marker `~/lifemate-synth/DONE-<phase>` is missing. Never redo a finished phase.
4. If the pack is **missing**: do phase P0 parts that do not need it (environment, plan of templates from §1.3 and §5), write `[S] Chưa có gói lifemate-synth-pack-v1.zip, cần gửi vào ~/lifemate-synth/` once to the user, then check every 10 minutes.
5. Precedence: if `pack/FORMAT.md` or `pack/PACK-README.md` disagrees with this file on a **file format, field name or script name**, the pack wins (it was generated from the real code). On rules (§2) this file wins.

---

## 1. Context (facts; do not re-derive)

### 1.1 The competition
Zalo AI Challenge 2026, track **LifeMate**: a Vietnamese voice assistant. For each sample the system gets: the user's **current spoken request** (audio; we transcribe it with ASR), the **conversation history** (earlier user turns, earlier assistant turns with their tool calls and tool results), a **context** (current time, timezone, location, user profile, `installed_apps` = the apps and tool names available in this sample), and a simulated app world (**ToolEnv**). The assistant must call tools so that the final app state is correct.

**Scoring per sample** (this decides what "correct data" means):
1. The **final state of all apps** after the predicted calls must equal the reference state (compared by a **state hash**). Free-text fields are compared loosely, all other arguments must be exact (ids, numbers, enums, dates, times). If the state differs: **0 points** for the sample.
2. If the state matches: score = **F1 between the predicted call sequence and the reference call sequence** (name + arguments). **Read calls count**: an unnecessary read (e.g. listing items when the id is already known) lowers F1; a missing necessary read also lowers it.
3. If the correct answer is **no call at all** (chit-chat, thanks, a request no installed app can do), the prediction must be **empty**. If a required detail is missing and cannot be found with a read, the answer is a single call **`sys.ask_missing_info`** (asking the user), never a guess.
In train, answers have 0 calls (7 %), 1 call (24 %), 2 (28 %), 3 (23 %), 4 (10 %), 5 (7 %), 6 (< 1 %); 217 calls are `sys.ask_missing_info`; about 66 % of samples have a history (up to 24 turns).

### 1.2 Why your data matters
The labelled train set (1,545 samples) covers ~45 "old" apps (smart_home, banking, calendar, food_delivery, ride_hailing, …). The hidden test set also uses **11 new apps that never appear in train labels**. Our best system (public score 45.98) is weak exactly there: it often returns nothing, asks again although the request is clear, skips a condition or the last step. We already have ~1–2 k **rigid program-generated** tasks for these apps; what is missing is **natural, varied, spoken Vietnamese** with **correct multi-step behaviour**. That is your job.

### 1.3 The 11 new apps (34 tools)
`grocery`, `recipes`, `parking`, `public_transit`, `pantry`, `train_bus_tickets`, `ecommerce`, `event_tickets`, `stocks`, `translator`, `habit_tracker`.
Their full tool specifications (names, descriptions, parameters, types, enums, required fields) are in `pack/tools/new_apps_tools.json`. Old apps' specs are in `pack/tools/all_tools.json` (you need them for mixed samples and for `installed_apps`). **Count the tools on start; if it is not 34 for the 11 apps, write the number in NOW.md and use the pack's number.**

### 1.4 What is in the pack (built by the main team; see `pack/PACK-README.md` for exact names)
| Item | Use |
|---|---|
| `tools/` | tool specs (all apps; the 11 new ones separately) |
| `kit/zaic_tools/` (or similar) | the official simulator runtime (**ToolEnv**) incl. the 11 new apps' code, plus validation helpers. Read the code of each new app before writing templates: it tells you which ids exist, what each tool returns, what changes the state, and what raises an error |
| `fixtures/` | how to create an **initial app state** for a sample (invented by our program generator, no test data) + one worked example per new app |
| `examples/train-*.jsonl` | ~30 **real train samples** (old apps) as format and style models: single/multi-call, conditions, history, `sys.ask_missing_info`, empty answer |
| `examples/synth-format-*.jsonl` | rows in the **exact format** the trainer ingests (§4) |
| `conventions.md` | read-before-write habits measured on train (when the reference reads first, when it does not) |
| `asr_confusions.json` (may come in pack v2) | real ASR error patterns measured on **train** audio, for the noisy view (§5.6) |
| `validate_synth.py` | the team's validator; your batches must pass it (§6) |

---

## 2. Rules (hard; breaking one makes the whole batch unusable)

1. **No test data, ever.** You do not have and must not seek: public/private test utterances, transcripts, audio, conversation histories, contexts, initial states, predictions, scores or anyone's notes about them. Do not ask the user for "examples from the test". Do not imitate a test sample even if you see one quoted somewhere. Ids starting with `public_` or `private_` must never appear in your output. If the pack accidentally contains such a file, do not open it, tell the user in one `[S]` line and continue without it.
2. **Allowed inputs only:** the tool specs and runtime code of the apps (what the assistant sees at run time), the train examples in the pack, your own invention, and general knowledge of Vietnamese. *Legal note for the user, already decided by the team:* the new apps' specs ship with the official kit as the tool catalog the agent receives at run time; using **only the spec** (no test sentence, answer, state or audio) is how the team's existing generator works. If the organisers say otherwise, the team drops your data; nothing else changes.
3. **Every sample is verified** by executing its reference calls on ToolEnv (§6 P3). Unverified samples are never delivered.
4. **Answers are computed, not guessed.** The reference call sequence is produced by your program from the sample's initial state and the request's meaning (a "solver"), not written free-hand by an LLM. LLMs (including you, Codex) may write the **wording**; the program decides the **calls**.
5. No external paid APIs with this data; no upload anywhere except the handover in §7. Keep the data private (team only).
6. Speed beats perfection: a first verified batch early is worth more than a perfect batch late (§7 deadlines).

---

## 3. What a good sample looks like

- **Natural spoken Vietnamese**, the way people talk to a phone assistant: short, casual, sometimes run-on, fillers ("ờ", "à", "nha", "nhé", "giùm", "dùm", "cho mình", "với"), southern/northern/central words ("hổng", "nghen", "mô", "rứa", "chi"), numbers said as words or digits ("hai trăm rưỡi", "250 nghìn", "3 giờ chiều", "mười lăm phút nữa"), English brand/product words as Vietnamese people say them. No formal written style, no emojis, no markdown.
- **The reference is minimal and exact:** only the calls needed to reach the right state, in a sensible order; ids taken from the state or the history; enums and formats exactly as the spec requires; read calls only when the information is not already known (see `conventions.md`).
- **Context is realistic:** `current_time` in 2026, timezone `Asia/Ho_Chi_Minh`, an invented user profile, `installed_apps` with **8–14 apps** mixing old and new ones in random order (the needed app(s) plus distractors). Never put an app the answer needs outside `installed_apps`, except on purpose for a "cannot do it → empty answer" sample.

---

## 4. Output format (exactly; the pack's `FORMAT.md` is the final word on field names)

One JSON object per line (`.jsonl`, UTF-8, `ensure_ascii=False`). Default schema = the train schema plus the initial state and metadata:

```json
{
  "id": "syn-s1-b01-000123",
  "audio_text": "Ờ đặt giùm mình hai vé xe khách đi Đà Lạt tối thứ sáu này nha, ghế nào cũng được",
  "audio_text_asr": "ờ đặt dùm mình hai vé xe khác đi đà lạt tối thứ sáu này nha ghế nào cũng được",
  "context": {
    "current_time": "2026-11-18T09:40:00+07:00",
    "timezone": "Asia/Ho_Chi_Minh",
    "location": {"lat": 10.7769, "lng": 106.7009},
    "user_profile": {"name": "Chị Ngân", "home_address": "...", "work_address": "...", "city": "TP. Hồ Chí Minh"},
    "installed_apps": {"train_bus_tickets": {"tools": ["train_bus_tickets.<tool>", "..."]}, "banking": {"tools": ["..."]}}
  },
  "history": [
    {"role": "user", "audio_text": "..."},
    {"role": "assistant", "text": "...", "tool_calls": [{"name": "...", "arguments": {}}], "tool_results": [{}]}
  ],
  "label": {"tool_calls": [{"name": "train_bus_tickets.<search tool>", "arguments": {}}, {"name": "train_bus_tickets.<book tool>", "arguments": {}}]},
  "environment": { "...initial state in the exact structure ToolEnv loads (see pack/fixtures)..." },
  "meta": {"family": "two_step_search_book", "apps": ["train_bus_tickets"], "new_apps": ["train_bus_tickets"], "n_calls": 2, "has_history": false, "behaviours": ["date_math", "colloquial"], "generator": "template-v3", "state_hash_final": "<from ToolEnv>", "batch": "b01", "seed": 123}
}
```

- `id`: `syn-s1-b<batch>-<6 digits>`, unique across all batches.
- `history` user turns have **no** `audio` field (there is no audio). Assistant turns in the history carry the calls **and the real `tool_results`** obtained by executing them on ToolEnv in order (copy the exact structure from the train examples). The current request's reference calls (`label.tool_calls`) start from the state **after** the history calls.
- `audio_text_asr`: a noisy "as if heard by ASR" copy (§5.6) for ~40 % of samples, otherwise omit the key. The label never changes.
- `label.tool_calls` = `[]` for empty answers; `[{"name": "sys.ask_missing_info", "arguments": {...}}]` for asks (copy the argument structure from the train examples exactly).
- `meta.state_hash_final` = the hash ToolEnv gives after replaying history + label from `environment`.

Per batch also write `manifest.json`: `{batch, created, count, per_app, per_family, per_behaviour, n_calls_hist, generator_versions, validator_version, sha256}` and `REPORT.md` (§6 P4).

---

## 5. How to generate (fast, verifiable)

### 5.1 Architecture (program first)
`fixtures → task sampler → solver → wording → validator`, all in Python on CPU.
1. **Fixture**: build an initial state for the needed apps with the pack's fixture code; randomise contents (names, prices, times, stock levels, routes, seats, events, tickers, habits…) with **Vietnamese-realistic** values. Invent new entity lists yourself (shops, dishes, stations, bus companies, venues, artists, products, tickers, languages, habits); keep them plausible, never copy from anywhere test-related.
2. **Task sampler** picks a family (§5.3), app(s), slots and behaviours.
3. **Solver** = small Python function per family that reads the fixture and returns the exact reference calls (incl. needed reads, ids, computed dates). It must also decide when the right answer is `sys.ask_missing_info` or empty.
4. **Wording**: produce the Vietnamese request (and history turns) from **phrasing banks** (§5.2) with slot filling, then light random variation (fillers, word order, number style, regional words). Lock entity strings: the slot values in the text must map back to the solver's arguments (or to the state, e.g. "cái hẹn lúc 3 giờ" → the event id with start 15:00).
5. **Validator** (§6 P3) accepts or rejects.

### 5.2 Wording: you are the LLM
Write the phrasing banks **yourself, now, as data files** (`banks/<app>.yaml`): for each of the 34 tools and each family, **≥ 25 distinct natural phrasings** with slots, mixing registers and regions; plus banks for history turns, corrections, conditions, thanks/chit-chat, unsupported requests. That is thousands of templates written once, then sampled for free. Read the train examples first and match their spoken style (length, casualness, how numbers and times are said), but **do not copy train sentences**. Reuse old-app phrasing styles for analogous actions (e.g. "đặt", "huỷ", "xem giúp", "còn bao nhiêu", "mua thêm").

**Optional local small LLM paraphraser** (only if this machine has an NVIDIA GPU ≥ 16 GB or Apple Silicon ≥ 32 GB): e.g. Qwen2.5-7B-Instruct or Qwen3-8B (vLLM on GPU / MLX on Mac), batched, prompt = template sentence + locked slot list → 3 casual rewrites; keep a rewrite only if **every locked slot string survives exactly** and length ≤ 1.6× the source. **Throughput gate:** run it 10 minutes, measure accepted rewrites/hour; if < 1,500/hour, **stop using it** and rely on the banks. (Lesson from our team: a teacher model that took 57 s per sample produced 728 of 10,824 planned items in 11.6 GPU-hours and was dropped.) Never let a model write calls.

### 5.3 Families (target share of accepted samples)
| Family | Share | What it trains |
|---|---|---|
| Single action, all slots given (each of the 34 tools at least 40 times over the whole set, write tools more) | 20 % | basic tool/argument mapping |
| Lookup → act (search/list then book/buy/add/cancel with the found id) | 20 % | correct reads, ids from results |
| Conditions and exclusions ("nếu … thì …", "trừ …", "cái nào rẻ nhất / gần nhất / còn chỗ", "dưới 200 nghìn thôi") | 15 % | skipped-condition errors |
| Multi-item / repeated writes (add 3 items to cart, log 2 habits, buy several tickets) | 8 % | the "last step skipped" error |
| Date/time arithmetic ("tối thứ sáu này", "sáng mai", "tuần sau", "15 phút nữa", "cuối tháng") relative to `current_time` | 8 % | exact dates/times |
| History-dependent (≥ 1 earlier turn; "cái đó", "vé hồi nãy", "đổi sang chuyến sau", corrections "à không, lấy 3 cái thôi") | 12 % | using history ids, change of mind |
| Mixed old + new app ("mua đồ nấu món này rồi nhắn cho vợ", "đặt vé rồi thêm vào lịch", "bán bớt cổ phiếu rồi chuyển tiền") | 7 % | cross-app chains |
| `sys.ask_missing_info` (a required slot truly missing and not findable by a read: which date? how many? which station?) | 6 % | ask only when needed |
| Empty answer (thanks, chit-chat, a request no installed app supports, needed app not installed) | 4 % | returning nothing |
Also include the **contrast pairs**: the same request with and without the missing slot (ask vs act), and with the id already known in history (no read) vs unknown (read). These teach exactly the errors our model makes.

### 5.4 Per-app ideas (check against the spec and code; the code wins)
grocery (search products, cart, order, delivery slot) · recipes (find recipe, ingredients, servings scaling, save) · parking (find lots near a place, book/extend/end a session, plate numbers like "51G-123.45") · public_transit (routes between two places, next departure, bus line numbers) · pantry (what is at home, quantities, expiry, add/remove/use) · train_bus_tickets (search trips by date/route/time, seats, book, cancel) · ecommerce (search, filter by price/rating, cart, order, track/cancel/return) · event_tickets (find events, venues, dates, ticket classes, buy) · stocks (quotes, buy/sell with quantity/price type, watchlist; tickers as people say them "vi en em", "FPT", "Vinamilk") · translator (text + source/target language, language names said in Vietnamese) · habit_tracker (create habit, log/check-in, streaks, reminders). Cross-app pairs: recipes→pantry→grocery, event_tickets/train_bus_tickets→calendar/reminders, stocks→banking/ewallet, parking/public_transit→ride_hailing/maps-like old apps, ecommerce→sms/chat.

### 5.5 Volume and balance
- Each of the 11 apps ≥ 7 % of accepted samples; no app > 15 %.
- `n_calls` distribution close to train (§1.1) but shifted to more 2–4 call samples.
- ≥ 30 % of samples with history; ≥ 10 % with history ≥ 3 turns.
- Distinct requests: normalised `audio_text` unique; no phrasing template used for > 0.5 % of a batch.

### 5.6 Noisy view `audio_text_asr` (~40 % of samples)
Our ASR (fine-tuned PhoWhisper) makes these error types on Vietnamese speech; apply 1–3 per sentence, randomly, to a lowercase, unpunctuated copy:
- **tone/diacritic swaps on keywords**: đỗ ↔ đổ/đổi, vé ↔ về, giá ↔ gia, mua ↔ múa, bán ↔ bạn, xe khách ↔ xe khác;
- **near-homophone consonants**: tr/ch, s/x, r/d/gi, n/l (regional), final n/ng, c/t;
- **numbers**: words ↔ digits, "rưỡi" dropped, "tư" ↔ "bốn", a dropped unit ("tháng", "giờ");
- **names and English words** written phonetically ("Shopee" → "sốp pi"), split or merged words;
- **dropped short words** at the start or end, a repeated word, fillers kept.
If `pack/asr_confusions.json` exists, **sample from it instead** (it is measured on train audio, weights included). Never touch the label. Keep the noise realistic (character error rate 5–12 %); a sentence that becomes meaningless is not useful.

---

## 6. Phases (markers `~/lifemate-synth/DONE-<phase>`)

### P0. Setup (≤ 30 min) → `DONE-P0`
Python ≥ 3.10 venv; install only what the pack's README needs (+ `pyyaml`, `orjson` if you like). Run the pack's self-test (`pack/PACK-README.md`, e.g. `python pack/validate_synth.py --selftest`) and the worked fixture example for each new app: create env, run every one of the 34 tools once with valid arguments, record result structure and state change in `notes/tools.md` (one table row per tool: read/write, required args, enums, ids it needs, what it returns, error cases). Tell the user `[S] Đã sẵn sàng: 34 tool chạy được trên ToolEnv` (or what failed).

### P1. Pilot (≤ 60 min after P0) → `DONE-P1`
Banks for all 11 apps (single + lookup→act families first), solvers, wording, validator loop. Generate 300, validate, **read 30 random accepted samples yourself** (request, calls, state): ≥ 27/30 must be fully right (natural, minimal, correct). Fix and repeat until it passes. Measure accepted samples per minute. **Throughput check at 10 minutes of generation**: if the projection is < 1,000 accepted/hour on this machine, simplify (fewer LLM steps, more banks, multiprocessing) before scaling.

### P2. Batch production (loop) → one marker per batch `DONE-b01`, `DONE-b02`, …
Add the remaining families (§5.3) in this order: conditions/exclusions → history + corrections → multi-item → date/time → mixed old+new → ask/empty contrast pairs → noisy view. Each batch is self-contained (own manifest, report, sha256).

### P3. Validation of every sample (inside the loop; nothing unvalidated leaves)
A sample is accepted only if **all** hold:
1. Schema exactly as §4 / `FORMAT.md`; all tool names exist in `installed_apps` of that sample and in the spec; all argument names, types, enums, formats (dates `YYYY-MM-DD`, times, ISO strings, currency units) valid; required args present; no extra args.
2. **ToolEnv replay** from `environment`: history calls (results equal the stored `tool_results`), then label calls: no exception, no error result, final `state_hash` recorded.
3. **Effect check:** for write samples the state actually changes and the change is the one requested (re-derive with the solver from the text slots); for ask/empty samples the state does not change.
4. **Minimality:** no duplicate call; every read call's result is used (an id/value appears in a later argument, or it decides a condition); no read for data already given in the request, history or context. Dropping any write must change the final state.
5. **Text ↔ label consistency:** every non-id argument value is stated in the request/history or derivable (date math, "cheapest", context address); no information in the label that the user never gave (else it must be an ask).
6. **Diversity and hygiene:** dedupe on normalised text; no `public_`/`private_` strings; no sentence identical to a train sentence; Vietnamese only (except product/brand words).
7. The pack's `validate_synth.py` returns PASS on the batch file.

### P4. Report per batch (`out/b<NN>/REPORT.md`, ≤ 40 lines)
Counts (generated, accepted, reject reasons top 5), per app, per family, per behaviour, `n_calls` histogram, history share, noisy share, throughput, the 30-sample audit result, 5 example rows (1 per family), known weaknesses.

---

## 7. Deadlines and handover (Vietnam time; the competition freezes Mon 16/11)

| Batch | Content | Accepted samples | Due |
|---|---|---|---|
| **b01** | single + lookup→act for all 11 apps, some conditions, ~20 % noisy view | **≥ 1,000** | **as early as possible; target Sat 14/11 07:00**, at most 4 h after you start |
| b02 | + conditions, history/corrections, multi-item, date/time | cumulative ≥ 3,000 | Sat 14/11 13:00 |
| b03 | + mixed old+new, ask/empty contrast pairs, full noisy view | cumulative 5,000–8,000 | Sat 14/11 21:00 |
| b04 (optional) | fill the weakest families from the reports | up to 10,000 total | **hard stop Sun 15/11 06:00** (nothing later can be trained in time) |

Lane A starts a training run as soon as b01 is validated, and adds later batches to Sunday's run. A batch that misses its time is still delivered as soon as it is ready.

**Handover, per batch** (tell the user in one `[S]` line each time: batch, count, path or link, sha256 of the zip):
- **Preferred:** a **private Kaggle dataset** named `lifemate-synth-bNN` containing `synth-bNN.jsonl`, `manifest.json`, `REPORT.md`, shared (view) with the team's Kaggle group/accounts the user names. Never public.
- **Otherwise:** a zip `lifemate-synth-bNN.zip` (same three files) in `~/lifemate-synth/out/`, which the user forwards (Zalo/Drive). Keep each zip < 50 MB (split if needed).
The main team puts it in `outputs/handoff/v22/synth/incoming/` on their Mac; lane C re-runs the validator and audits 20 samples; rejected batches come back with reasons in a file `FEEDBACK-bNN.md` — fix the generator and redeliver as `bNNr`.

---

## 8. Working rules
- Autonomy: decide and keep going; do not wait for confirmation between batches. Ask the user only for: the pack, a Kaggle sharing target, a rule question, a blocker.
- No idle: if a batch is out, start the next. If feedback arrives, fix that first.
- Keep generator code and banks in `~/lifemate-synth/gen/` (git init locally is fine); never commit or upload the kit code or data anywhere public.
- Stop at Sun 15/11 06:00 VN, deliver what is validated, send a final `[S]` message: total accepted per app/family, files, sha256.
