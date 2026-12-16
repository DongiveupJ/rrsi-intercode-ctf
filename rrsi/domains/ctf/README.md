# CTF instance: offline InterCode-CTF

* Tasks: 76 InterCode-CTF tasks converted to harbor format by `tools/convert_intercode.py`
  (network-dependent, vision, stale-flag and dead-setup tasks removed). Containers run with
  `network_mode = "no-network"`; grading = exact (case-insensitive) flag in `/submission/flag.txt`.
* Split: `data/evolve.txt` (38) / `data/heldout.txt` (38), category-stratified, seed 20261216.
* Starting harness H_0: the same Terminus-2 fork as the coding instance (`third_party/harbor_terminus2`).
* Policy: `gemini/gemini-3.1-flash-lite` (LiteLLM). Search roles: `gemini/gemini-3.5-flash` via `rrsi/llm.py`'s LiteLLM path.

## Environment

```bash
source ~/.rrsi.env                      # RRSI_POLICY_API_KEY, RRSI_SEARCH_API_KEY
export RRSI_CTF_DATASET=$HOME/rrsi-intercode-ctf/intercode-harbor
export RRSI_SEARCH_MODEL=gemini/gemini-3.5-flash      # default for roles without an explicit model
export RRSI_SEARCH_REASONING_EFFORT=low                 # thinking tokens count against max_tokens
export RRSI_LLM_USAGE_LOG=$PWD/runs/ctf/search_usage.jsonl
python3 rrsi.py --domain ctf smoke
python3 rrsi.py --domain ctf baseline
python3 rrsi.py --domain ctf run
python3 rrsi.py --domain ctf heldout --label base --ref <base commit>
```

## Running from a standalone repo

RRSI drafts candidates in git worktrees of the repository that contains `rrsi.py` and expects
`domains/` at the worktree root. Because `rrsi/` is a subdirectory here, the search runs from a
standalone copy (`~/rrsi-run`, `git init` at the outer commit); its `evolve/ctf` branch is the
edit history and is exported back under `results/` at the end.

## Why 3.5 Flash for the search roles (A/B on one digest, 2026-12-16)

| variant | result |
|---|---|
| 3.8 Flash, effort low | MALFORMED_FUNCTION_CALL on the 3rd action, 2/2 reps (also with the policy prompt removed) |
| 3.8 Flash, default effort | no crash, but hit max turns and the 20K output cap; $0.33 for one digest |
| 3.5 Flash, effort low | 2/2 correct digests, $0.02-0.03 each |
