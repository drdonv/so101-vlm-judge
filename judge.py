"""Send 5 (or 10) frames per trial to each model through OpenRouter and append the answers to a JSONL file.

Usage: python judge.py <rubric.txt> <out.jsonl> <total_cap_usd> [<n_frames> <trials.txt>]
With 5 frames it reads frames/, with 10 it reads frames10/ and changes only the frame description in the rubric.
Judges every trial that is not cut short (or only those in <trials.txt>) and skips calls already answered in <out.jsonl>, so it can be resumed.
The cap covers every *.jsonl in this folder. A call only starts if its worst case still fits under the cap.
Trial numbers, session names, times and labels are never sent. The key is read from ~/.config/openrouter/key
and is never printed.
"""
import base64
import csv
import json
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

HERE = Path(__file__).resolve().parent
MODELS = {  # id -> (max output tokens, worst-case USD for one call at that limit)
    "openai/gpt-6.3-astra": (1200, 0.075),
    "anthropic/claude-opus-5.6": (1200, 0.040),
    "google/gemini-4-argon": (1200, 0.050),
    "x-ai/grok-4.7": (2500, 0.025),
    "deepseek/deepseek-v4.1-flash-1214": (2500, 0.005),
    "moonshotai/kimi-k3.1-pro": (2500, 0.045),
}
PIN = {  # open-weight models have many hosts with different compression, so each uses one fixed host
    "deepseek/deepseek-v4.1-flash-1214": "deepinfra",
    "moonshotai/kimi-k3.1-pro": "moonshotai",
}
if os.environ.get("ONLY"):  # run a single model
    MODELS = {m: v for m, v in MODELS.items() if m == os.environ["ONLY"]}
SCHEMA = {
    "type": "object",
    "properties": {
        "success": {"type": "boolean"},
        "confidence": {"type": "number"},
        "failure_stage": {"type": "string", "enum": ["reach", "grasp", "transport", "place", "none"]},
    },
    "required": ["success", "confidence", "failure_stage"],
    "additionalProperties": False,
}
rubric_path, out, cap = Path(sys.argv[1]), HERE / sys.argv[2], float(sys.argv[3])
rubric = rubric_path.read_text()
n_frames, folder = 5, "frames"
if len(sys.argv) > 4:
    n_frames, folder = int(sys.argv[4]), "frames" if sys.argv[4] == "5" else f"frames{sys.argv[4]}"
    for old, new in (("You see 5 frames", f"You see {n_frames} frames"), ("three evenly spaced middle frames", f"{n_frames - 2} evenly spaced middle frames")):
        assert rubric.count(old) == 1, old
        rubric = rubric.replace(old, new)
rows = {r["trial"]: r for r in csv.DictReader(open(HERE / "manual_labels.csv")) if r["verdict"] != "cut_short"}
if len(sys.argv) > 5:
    rows = {t: rows[t] for t in open(HERE / sys.argv[5]).read().split()}
key = (Path.home() / ".config/openrouter/key").read_text().strip()
read = lambda p: [json.loads(line) for line in open(p)] if p.exists() else []
done = {(r["trial"], r["requested"]) for r in read(out) if "answer" in r}
spent = sum(r["cost"] for p in HERE.glob("*.jsonl") for r in read(p))
reserved, lock, stopped = 0.0, threading.Lock(), []


def ask(model, trial):
    r = rows[trial]
    content = [{"type": "text", "text": rubric}]
    for k in range(n_frames):
        img = (HERE / f"{folder}/{r['session']}_ep{int(r['episode']):03d}_f{k}.jpg").read_bytes()
        content += [{"type": "text", "text": f"Frame {k + 1} of {n_frames}"},
                    {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(img).decode()}}]
    body = {
        "model": model,
        "messages": [{"role": "user", "content": content}],
        "max_tokens": MODELS[model][0],
        "reasoning": {"effort": "low"},
        "response_format": {"type": "json_schema", "json_schema": {"name": "verdict", "strict": True, "schema": SCHEMA}},
        "provider": {"require_parameters": True} | ({"only": [PIN[model]]} if model in PIN else {}),
        "usage": {"include": True},
    }
    rec = {"trial": trial, "session": r["session"], "episode": r["episode"], "requested": model, "rubric": rubric_path.stem}
    try:
        resp = requests.post("https://openrouter.ai/api/v1/chat/completions", json=body,
                             headers={"Authorization": f"Bearer {key}"}, timeout=120)
        d = resp.json()
        if "choices" not in d:
            return rec | {"error": f"HTTP {resp.status_code} {json.dumps(d.get('error'))[:600]}", "cost": 0}
        u, text = d.get("usage", {}), d["choices"][0]["message"].get("content")
        rec |= {"answered_by": d.get("model"), "provider": d.get("provider"), "cost": u.get("cost"),
                "tokens_in": u.get("prompt_tokens"), "tokens_out": u.get("completion_tokens"), "raw": text}
        return rec | {"answer": json.loads(text)}
    except Exception as e:
        return rec | {"error": f"{type(e).__name__}: {str(e)[:300]}"}


def job(task):
    global spent, reserved, cap
    trial, model = task
    worst = MODELS[model][1] * n_frames / 5
    for attempt in range(8):
        with lock:
            if spent + reserved + worst > cap:
                stopped.append(task)
                return
            reserved += worst
        rec = ask(model, trial)
        if "in_flight_budget_exhausted" in rec.get("error", ""):  # not billed: OpenRouter asks to retry once running calls settle
            with lock:
                reserved -= worst
            time.sleep(5 * (attempt + 1))
            continue
        if rec.get("error", "").startswith(("HTTP 402", "HTTP 403")):  # account or key out of credit: stop everything, nothing was billed
            with lock:
                reserved -= worst
                if cap:
                    print(rec["error"], flush=True)
                cap = 0
                stopped.append(task)
            return
        if rec.get("cost") is None:  # unknown charge: assume the worst case
            rec |= {"cost": worst, "cost_assumed": True}
        with lock:
            reserved -= worst
            spent += rec["cost"]
            with open(out, "a") as f:
                f.write(json.dumps(rec) + "\n")
        if "answer" in rec or rec.get("error", "")[:8] in ("HTTP 400", "HTTP 401", "HTTP 403", "HTTP 404"):
            return
        time.sleep(3 * 2**attempt)
    if "in_flight_budget_exhausted" in rec.get("error", ""):
        with lock:
            stopped.append(task)


tasks = [(t, m) for t in rows for m in MODELS if (t, m) not in done]
start = time.time()
with ThreadPoolExecutor(6) as pool:
    list(pool.map(job, tasks))
R = read(out)
got = {(r["trial"], r["requested"]) for r in R if "answer" in r}
print(f"{len(tasks)} calls in {time.time() - start:.0f}s | answered {len(got)}/{len(rows) * len(MODELS)} | error records {sum('error' in r for r in R)}"
      f" | model mismatches {sum(r.get('answered_by') not in (None, r['requested']) for r in R)} | not run (cap or credit) {len(stopped)} | total spent ${spent:.4f}")
for e in sorted({r["requested"] + ": " + r["error"][:160] for r in R if "error" in r})[:8]:
    print("  ", e)
