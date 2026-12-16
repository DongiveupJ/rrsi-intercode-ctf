#!/usr/bin/env bash
# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
# Run the forked AgentHarness on a LOCAL harbor dataset directory (converted InterCode-CTF).
# Usage: run_eval.sh <job-name> <dataset-dir> [n_attempts] [n_concurrent] [extra harbor flags...]
#   extra flags: --jobs-dir <dir> (default <this checkout>/runs/jobs), -i <task> ...
# Model/infra invariants are pinned here (frozen; not evolvable).
set -euo pipefail
REPO="${RRSI_CODING_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}"

JOB_NAME="${1:?job name required}"
DATASET="${2:?local dataset directory required (RRSI_CTF_DATASET)}"
N_ATTEMPTS="${3:-1}"
N_CONCURRENT="${4:-4}"
shift $(( $# > 4 ? 4 : $# ))

JOBS_DIR="$REPO/runs/jobs"
EXTRA=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --jobs-dir) JOBS_DIR="$2"; shift 2;;
    *) EXTRA+=("$1"); shift;;
  esac
done

export PATH="$REPO/bin:$PATH"            # docker shim (plain docker under WSL)
export PYTHONPATH="$(cd "$REPO/../.." && pwd)/third_party"   # so --agent harbor_terminus2:AgentHarness resolves
# Policy calls go through LiteLLM's gemini/ provider, which reads GEMINI_API_KEY.
# RRSI_POLICY_API_KEY (free-tier key) is kept separate from the search key (RRSI_SEARCH_API_KEY).
export GEMINI_API_KEY="${RRSI_POLICY_API_KEY:?set RRSI_POLICY_API_KEY (policy Gemini key)}"
VENV="${RRSI_CODING_VENV:-$REPO/.venv}"

exec "$VENV/bin/harbor" run \
  -p "$DATASET" \
  --agent harbor_terminus2:AgentHarness \
  -m "${MODEL:?MODEL required}" \
  --agent-kwarg 'llm_kwargs={"num_retries": 10}' \
  -k "$N_ATTEMPTS" \
  -n "$N_CONCURRENT" \
  --jobs-dir "$JOBS_DIR" \
  --job-name "$JOB_NAME" \
  "${EXTRA[@]}"
