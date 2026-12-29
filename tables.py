"""Print the README result tables from the result files and manual_labels.csv. Usage: python tables.py"""
import csv, json
from math import sqrt
from pathlib import Path
HERE = Path(__file__).resolve().parent
NAMES = {"openai/gpt-6.3-astra": "GPT-6.3 Astra", "deepseek/deepseek-v4.1-flash-1214": "DeepSeek V4.1 Flash", "google/gemini-4-argon": "Gemini 4 Argon",
         "anthropic/claude-opus-5.6": "Claude Opus 5.6", "moonshotai/kimi-k3.1-pro": "Kimi K3.1 Pro", "x-ai/grok-4.7": "Grok 4.7"}
L = {r["trial"]: r for r in csv.DictReader(open(HERE / "manual_labels.csv"))}


def load(name):
    a = {m: {} for m in NAMES}
    if (HERE / name).exists():
        for line in open(HERE / name):
            r = json.loads(line)
            if "answer" in r:
                a[r["requested"]][r["trial"]] = r["answer"]
    return a


def rate(k, n):
    """k/n with a 95% Wilson interval."""
    if not n:
        return "n/a"
    p, z = k / n, 1.96
    c, h = (p + z * z / (2 * n)) / (1 + z * z / n), z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return f"{k}/{n} ({100 * p:.0f}%, CI {100 * max(0, c - h):.0f}-{100 * min(1, c + h):.0f}%)"


def stats(a, only=None, flip124=None):
    lab = {t: L[t]["verdict"] for t in a if L[t]["verdict"] in ("success", "fail") and (only is None or t in only)}
    if flip124 and "124" in a:
        lab["124"] = flip124
    F, W = [t for t in lab if lab[t] == "fail"], [t for t in lab if lab[t] == "success"]
    fp, ff = [t for t in F if a[t]["success"]], [t for t in W if not a[t]["success"]]
    return F, W, fp, ff


V1, V2, F10, VID, VID1 = (load(f"results_{x}.jsonl") for x in ("v1", "v2", "10f", "video", "video_v1"))
if __name__ == "__main__":
    for title, R in (("Rubric v1", V1), ("Rubric v2", V2)):
        print(f"\n### {title}\n\n| Model | False-pass rate | False-fail rate | Agreement |\n|---|---|---|---|")
        for m, n in NAMES.items():
            F, W, fp, ff = stats(R[m])
            print(f"| {n} | {rate(len(fp), len(F))} | {rate(len(ff), len(W)) if W else 'not run'} | {rate(len(F) + len(W) - len(fp) - len(ff), len(F) + len(W)) if W else 'not run'} |")
    print("\n### Failed trials passed, by stage (v1 -> v2)\n\n| Model | Grasp | Place |\n|---|---|---|")
    for m, n in NAMES.items():
        cell = lambda R, s: "{}/{}".format(*(len([t for t in x if L[t]["failure_stage"] == s]) for x in (stats(R[m])[2], stats(R[m])[0])))
        print(f"| {n} | {cell(V1, 'grasp')} -> {cell(V2, 'grasp')} | {cell(V1, 'place')} -> {cell(V2, 'place')} |")
    print("\n### Stage named correctly when the fail was caught\n")
    for m, n in NAMES.items():
        print(n, *("{}/{}".format(sum(R[m][t]["failure_stage"] == L[t]["failure_stage"] for t in F if t not in fp), len(F) - len(fp)) for R in (V1, V2) for F, W, fp, ff in [stats(R[m])]))
    for t in ("24", "124"):
        print(f"\n### Trial {t}\n\n| Model | v1 | v2 |\n|---|---|---|")
        say = lambda x: f"{'success' if x['success'] else 'fail at ' + x['failure_stage']} ({x['confidence']:.2f})" if x else "n/a"
        for m, n in NAMES.items():
            print(f"| {n} | {say(V1[m].get(t))} | {say(V2[m].get(t))} |")
    print("\n### Trials changed by the rewrite")
    for m, n in NAMES.items():
        bad = lambda R: set(stats(R[m])[2] + stats(R[m])[3])
        print(n, "fixed", sorted(bad(V1) - bad(V2), key=int), "still wrong", sorted(bad(V1) & bad(V2), key=int), "newly wrong", sorted(bad(V2) - bad(V1), key=int))
    print("\n### Trial 124 counted both ways, v2 (false pass | false fail)")
    for m, n in NAMES.items():
        print(n, *(f"as {w}: {len(fp)}/{len(F)} | {len(ff)}/{len(W)};" for w in ("fail", "success") for F, W, fp, ff in [stats(V2[m], None, w)]))
    sub = set(open(HERE / "trials_10f.txt").read().split())
    print("\n### Same trials, 5 frames, 10 frames, video (false pass | false fail)")
    for m, n in NAMES.items():
        for lab, R in (("v1 5f", V1), ("v1 video", VID1), ("v2 5f", V2), ("v2 10f", F10), ("v2 video", VID)):
            if R[m]:
                F, W, fp, ff = stats(R[m], sub)
                print(n, lab, f"{len(fp)}/{len(F)} {sorted(fp, key=int)} | {len(ff)}/{len(W)} {sorted(ff, key=int)} | 124: {R[m].get('124')}")
