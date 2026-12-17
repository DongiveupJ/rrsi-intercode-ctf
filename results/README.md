# Results: RRSI harness self-improvement on offline InterCode-CTF

Exported from the run directory after the experiment finished (2026-12-17).
Agent trajectories, terminal recordings and verifier logs are **not** included: they contain
the gold flags of the picoCTF-derived tasks. Any `picoCTF{...}`-style string in the
exported files has been replaced with `picoCTF{REDACTED}`, and local home paths were replaced with `~`.

## Setup

| | |
|---|---|
| Tasks | 76 offline InterCode-CTF tasks, fixed category-stratified split: 38 evolve (`evolve.txt`) / 38 held-out (`heldout.txt`), no overlap |
| Policy (solves tasks) | `gemini/gemini-3.1-flash-lite`, Terminus-2 agent (harbor), 300 s per task, k=1, no network egress (DNS and ICMP not blocked) |
| Search roles (analyst / proposer / critic) | `gemini/gemini-3.5-flash`, reasoning effort low |
| RRSI hyperparameters | T=3, m=2 candidates per round, k=1, 15 fail + 4 success traces per round, up to 3 critic repairs |
| Noise band | delta = 0.0526 (2 tasks), from two baseline runs on the evolve set (30/38 and 31/38) |

No model weights change. Only harness files (prompt template, skills, agent code) are edited.

## Held-out result (the main comparison)

Same 38 held-out tasks, base harness `54087d3` vs final harness `cf9f99e`.

| | base (`heldout_base`) | final (`heldout_final`) |
|---|---|---|
| Solved | 29/38 (0.763) | 28/38 (0.737) |
| Input / cached / output tokens | 1,450,774 / 868,348 / 69,077 | 750,231 / 312,957 / 64,067 |
| Mean tokens per task | 39,996 | 21,429 (-46%) |
| Policy cost (estimated) | $0.271 | $0.213 |

- Gained (base fail -> final solve): ctf-51, 92, 93
- Lost (base solve -> final fail): ctf-45, 46, 75, 81
- Failed by both: ctf-0, 12, 15, 69, 70, 72

The -1 difference is inside the noise band.

## Rounds (evolve set)

| Round | Candidate | Component | S | Outcome |
|---|---|---|---|---|
| 0 | A | prompt | 0.816 (31/38) | rejected: gain within delta, cost +82% |
| 0 | B | skill + prompt | 0.789 (30/38) | **accepted**: same S, cost -62% -> `cf9f99e` |
| 1 | A | skill | - | smoke failed (transient "Docker daemon is not running") |
| 1 | B | prompt | 0.737 (28/38) | rejected |
| 2 | A | skill | 0.711 (27/38) | rejected: below S* - delta |
| 2 | B | prompt (removes one line) | 0.763 (29/38) | rejected: within delta, cost +188% |

Round 2 is the re-measurement (`reevaluate --t 2`) of the same committed candidates. The first
measurement was invalidated by Gemini billing errors (402 prepaid credits depleted, then 429 monthly
spend cap) and is not included here.

## Files

- `history.jsonl`: one record per edit (hypothesis, component, S, C, outcome). `frontier.json`, `calibration.json`: RRSI state.
- `rounds/r*/`: analyst report, directives and selection decisions per round. Per candidate: proposal, critic verdicts, smoke and evaluation summaries, and the diff.
- `harness/`: the diff of each evaluated candidate against its parent. `final_vs_base.diff` is the whole change kept by the run.
- `per_task.csv`: every trial of every evaluation (task, solved, tokens, exception, times). `jobs_summary.csv`: per-evaluation totals.

Costs are estimated from token counts at list prices: 3.1 Flash-Lite $0.25 / $0.025 / $1.50 per 1M input / cached / output tokens; 3.5 Flash $1.50 / $0.15 / $9.00. They are not billing records.
