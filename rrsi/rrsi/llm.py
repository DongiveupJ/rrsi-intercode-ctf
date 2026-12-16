# Copyright 2026 The rrsi Authors.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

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
"""Claude client for the three search roles (proposer, analyst, critic).

Claude Opus 4.8 via AnthropicVertex, round-robin over the configured GCP
projects with retry-and-rotate on failure. `cache_prefix` sends a large stable
leading block (constitution + harness source) as its own ephemeral-cached
content block so repeated turns pay to read it once.
"""

from __future__ import annotations

import itertools
import os
import re
import threading
import time

MODEL = os.environ.get("RRSI_SEARCH_MODEL", "claude-opus-4-8")
_PROJECTS = [
    {"project_id": p.strip(), "region": os.environ.get("RRSI_VERTEX_REGION", "global")}
    for p in os.environ.get("RRSI_VERTEX_PROJECTS", "").split(",")
    if p.strip()
]
MAX_TOKENS = 20_000

_clients: dict = {}
_clients_lock = threading.Lock()
_rr = itertools.count()
_JSON_SUFFIX = ("\n\nOutput ONLY a single valid JSON object. No prose before or "
                "after, no markdown fences.")


def _client_for(idx: int):
    from anthropic import AnthropicVertex
    if not _PROJECTS:
        raise RuntimeError("set RRSI_VERTEX_PROJECTS to a comma-separated list of GCP "
                           "projects with Claude on Vertex AI enabled")
    with _clients_lock:
        c = _clients.get(idx)
        if c is None:
            c = AnthropicVertex(**_PROJECTS[idx])
            _clients[idx] = c
        return c


def extract_json(text: str) -> str:
    t = text.strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", t, re.S)
    if m:
        t = m.group(1).strip()
    if not t.startswith("{") and not t.startswith("["):
        start = min([i for i in (t.find("{"), t.find("[")) if i != -1], default=-1)
        if start != -1:
            t = t[start:]
    if t and t[0] == "{" and not t.endswith("}"):
        end = t.rfind("}")
        if end != -1:
            t = t[:end + 1]
    if t and t[0] == "[" and not t.endswith("]"):
        end = t.rfind("]")
        if end != -1:
            t = t[:end + 1]
    return t


def _usage_log(model: str, usage: dict, seconds: float) -> None:
    """Append one JSONL record per search-role call (for the cost report)."""
    path = os.environ.get("RRSI_LLM_USAGE_LOG")
    if not path:
        return
    import json
    rec = {"t": time.time(), "model": model, "seconds": round(seconds, 2), **usage}
    with _clients_lock, open(path, "a") as f:
        f.write(json.dumps(rec) + "\n")


_NO_TOOLS_NUDGE = ("\n\nIMPORTANT: you have NO tools or functions in this conversation. "
                   "Write your next action as ONE plain JSON object in the text of your reply; "
                   "never emit a function call.")
_EFFORT_CYCLE = ("low", "medium")  # attempt 1 -> medium, 2 -> low, ...


def _generate_litellm(mdl: str, sys_prompt: str, prompt: str, max_tokens: int,
                      cache_prefix: str | None, max_retries: int,
                      json_only: bool = False) -> str:
    """Provider-prefixed model strings (e.g. "gemini/gemini-3.5-flash") go through LiteLLM.
    The search roles use RRSI_SEARCH_API_KEY, kept apart from the policy key."""
    import litellm
    user = (cache_prefix + "\n\n" + prompt) if cache_prefix else prompt
    messages = ([{"role": "system", "content": sys_prompt}] if sys_prompt else []) + \
        [{"role": "user", "content": user}]
    kwargs = {"model": mdl, "messages": messages, "max_tokens": max_tokens}
    key = os.environ.get("RRSI_SEARCH_API_KEY")
    if key:
        kwargs["api_key"] = key
    # Thinking tokens count against max_tokens on Gemini; at the default effort the
    # analyst's digests hit the 20K cap and came back truncated (round 0, 2026-12-16).
    # The digester/analyst speak in JSON "actions" (read_file, grep, ...). Without a JSON
    # response type Gemini sometimes treats them as function calls and fails with
    # MALFORMED_FUNCTION_CALL (round 0 restart, 2026-12-16). JSON mode rules that out.
    if json_only:
        kwargs["response_format"] = {"type": "json_object"}
    effort = os.environ.get("RRSI_SEARCH_REASONING_EFFORT")
    if effort:
        kwargs["reasoning_effort"] = effort
    last_err: Exception | None = None
    malformed_nudged = False
    for attempt in range(max_retries):
        try:
            t0 = time.time()
            resp = litellm.completion(**kwargs)
            u = getattr(resp, "usage", None)
            finish = getattr(resp.choices[0], "finish_reason", None)
            _usage_log(mdl, {"finish_reason": finish,
                             "reasoning_tokens": getattr(getattr(u, "completion_tokens_details", None),
                                                         "reasoning_tokens", None),
                             "prompt_tokens": getattr(u, "prompt_tokens", None),
                             "completion_tokens": getattr(u, "completion_tokens", None),
                             "cached_tokens": getattr(getattr(u, "prompt_tokens_details", None),
                                                      "cached_tokens", None)},
                       time.time() - t0)
            text = resp.choices[0].message.content or ""
            if finish == "length":
                print(f"[llm] WARNING {mdl} output hit max_tokens={max_tokens} (truncated)", flush=True)
            if text:
                return text
            last_err = RuntimeError("empty response")
        except Exception as e:  # noqa: BLE001
            last_err = e
            if "MALFORMED_FUNCTION_CALL" in str(e):
                # Identical retries fail identically. Vary the request: an explicit
                # no-tools reminder, then a different thinking effort (round 0, 2026-12-16).
                print(f"[llm] {mdl} MALFORMED_FUNCTION_CALL (attempt {attempt + 1}); "
                      "retrying with a varied request", flush=True)
                if not malformed_nudged:
                    msgs = [dict(m) for m in kwargs["messages"]]
                    msgs[-1]["content"] += _NO_TOOLS_NUDGE
                    kwargs["messages"] = msgs
                    malformed_nudged = True
                else:
                    kwargs["reasoning_effort"] = _EFFORT_CYCLE[attempt % len(_EFFORT_CYCLE)]
                continue
        time.sleep(min(2 ** attempt, 60))
    raise RuntimeError(f"generate failed after {max_retries} tries: {last_err}")


def generate(prompt: str, system: str | None = None, max_retries: int = 6,
             json_only: bool = False, model: str | None = None,
             max_tokens: int = MAX_TOKENS, cache_prefix: str | None = None) -> str:
    mdl = model or MODEL
    sys_prompt = (system or "") + (_JSON_SUFFIX if json_only else "")
    content = ([{"type": "text", "text": cache_prefix,
                 "cache_control": {"type": "ephemeral"}},
                {"type": "text", "text": prompt}] if cache_prefix else prompt)
    if "/" in mdl:
        text = _generate_litellm(mdl, sys_prompt, prompt, max_tokens, cache_prefix, max_retries,
                                 json_only=json_only)
        return extract_json(text) if json_only else text
    n = len(_PROJECTS)
    start = next(_rr)
    last_err: Exception | None = None
    for attempt in range(max_retries):
        idx = (start + attempt) % n
        try:
            client = _client_for(idx)
            kwargs = {"model": mdl, "max_tokens": max_tokens,
                      "messages": [{"role": "user", "content": content}]}
            if sys_prompt:
                kwargs["system"] = sys_prompt
            resp = client.messages.create(**kwargs)
            text = "".join(b.text for b in resp.content
                           if getattr(b, "type", "") == "text")
            if text:
                return extract_json(text) if json_only else text
            last_err = RuntimeError("empty response")
        except Exception as e:  # noqa: BLE001 - rotate to the other project
            last_err = e
            time.sleep(min(2 ** attempt, 30))
    raise RuntimeError(f"generate failed after {max_retries} tries: {last_err}")


if __name__ == "__main__":
    print(generate("Reply with exactly: OK", max_tokens=16))
