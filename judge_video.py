"""Send the full overhead video of each trial in trials_10f.txt to Gemini, the only one of the four models that takes video.

Usage: python judge_video.py <ffmpeg> <rubric.txt> <out.jsonl> <total_cap_usd> [<max_trials>]
Same rubric, answer format and settings as judge.py; only the sentence describing the input changes. Resumable.
"""
import base64, csv, json, subprocess, sys, time
from pathlib import Path
import requests
HERE = Path(__file__).resolve().parent
MODEL, WORST = "google/gemini-4-argon", 0.30
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["success", "confidence", "failure_stage"], "properties": {
    "success": {"type": "boolean"}, "confidence": {"type": "number"},
    "failure_stage": {"type": "string", "enum": ["reach", "grasp", "transport", "place", "none"]}}}
ffmpeg, rubric_path, out, cap = sys.argv[1], Path(sys.argv[2]), HERE / sys.argv[3], float(sys.argv[4])
limit = int(sys.argv[5]) if len(sys.argv) > 5 else None
old = "You see 5 frames from a fixed overhead camera, in time order: the first frame, three evenly spaced middle frames, and the last frame of the trial."
rubric = rubric_path.read_text()
assert rubric.count(old) == 1
rubric = rubric.replace(old, "You see the full video of the trial from a fixed overhead camera.")
T = {r["trial"]: r for r in csv.DictReader(open(HERE.parent / "so101_videos/trials.csv"))}
key = (Path.home() / ".config/openrouter/key").read_text().strip()
read = lambda p: [json.loads(line) for line in open(p)] if p.exists() else []
done = {r["trial"] for r in read(out) if "answer" in r}
spent = sum(r["cost"] for p in HERE.glob("*.jsonl") for r in read(p))
(HERE / "videos").mkdir(exist_ok=True)
for t in [t for t in open(HERE / "trials_10f.txt").read().split() if t not in done][:limit]:
    if spent + WORST > cap:
        print("stopped at the cap before trial", t)
        break
    r = T[t]
    f = HERE / f"videos/{r['session']}_ep{int(r['episode']):03d}.mp4"
    if not f.exists():
        subprocess.run([ffmpeg, "-y", "-v", "error", "-ss", r["top_from_s"], "-t", str(float(r["top_to_s"]) - float(r["top_from_s"])), "-i", r["top_video"],
                        "-c:v", "libx264", "-crf", "23", "-pix_fmt", "yuv420p", "-an", str(f)], check=True)
    body = {"model": MODEL, "max_output_tokens": 1200, "reasoning": {"effort": "low"}, "provider": {"require_parameters": True},
            "text": {"format": {"type": "json_schema", "name": "verdict", "strict": True, "schema": SCHEMA}},
            "input": [{"role": "user", "content": [{"type": "input_text", "text": rubric},
                {"type": "input_video", "video_url": "data:video/mp4;base64," + base64.b64encode(f.read_bytes()).decode()}]}]}
    rec = {"trial": t, "session": r["session"], "episode": r["episode"], "requested": MODEL, "rubric": rubric_path.stem, "input": "video"}
    try:
        for attempt in range(5):  # OpenRouter asks to retry (unbilled) while earlier calls still hold credit
            resp = requests.post("https://openrouter.ai/api/v1/responses", json=body, headers={"Authorization": f"Bearer {key}"}, timeout=180)
            if "in_flight_budget_exhausted" not in resp.text:
                break
            time.sleep(10)
        d = resp.json()
        if resp.status_code != 200 or d.get("error"):
            rec |= {"error": f"HTTP {resp.status_code} {json.dumps(d.get('error'))[:300]}", "cost": 0}
        else:
            u = d.get("usage") or {}
            rec |= {"answered_by": d.get("model"), "cost": u.get("cost"), "tokens_in": u.get("input_tokens"), "tokens_out": u.get("output_tokens")}
            rec["raw"] = "".join(c.get("text", "") for o in d["output"] if o["type"] == "message" for c in o["content"])
            rec["answer"] = json.loads(rec["raw"])
    except Exception as e:
        rec["error"] = f"{type(e).__name__}: {str(e)[:300]}"
    if rec.get("cost") is None:  # unknown charge: assume the worst case
        rec |= {"cost": WORST, "cost_assumed": True}
    spent += rec["cost"]
    open(out, "a").write(json.dumps(rec) + "\n")
    print(t, f"{float(r['top_to_s']) - float(r['top_from_s']):.1f}s", rec.get("tokens_in"), f"${rec['cost']:.4f}", rec.get("answer"), rec.get("error", ""), flush=True)
    if "error" in rec:
        break
print(f"total spent ${spent:.4f}")
