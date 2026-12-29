"""Compare model answers with manual_labels.csv. Usage: python score.py <results.jsonl> [--common]

--common: only trials that every model answered (for partial runs).
"""
import csv, json, sys
from collections import Counter
L = {r["trial"]: r for r in csv.DictReader(open("manual_labels.csv"))}
A = {}
for line in open(sys.argv[1]):
    r = json.loads(line)
    if "answer" in r:
        A.setdefault(r["requested"], {})[r["trial"]] = r["answer"]
common = set.intersection(*(set(a) for a in A.values()))
for m, a in sorted(A.items()):
    use = [t for t in a if L[t]["verdict"] in ("success", "fail") and ("--common" not in sys.argv or t in common)]
    fails = [t for t in use if L[t]["verdict"] == "fail"]
    wins = [t for t in use if L[t]["verdict"] == "success"]
    fp = [t for t in fails if a[t]["success"]]
    ff = [t for t in wins if not a[t]["success"]]
    caught = [t for t in fails if not a[t]["success"]]
    stage = Counter((L[t]["failure_stage"], "passed" if a[t]["success"] else "caught") for t in fails)
    pct = lambda x, n: f"{x}/{n}" + (f" ({100 * x / n:.1f}%)" if n else "")
    print(f"\n{m}: {len(use)} trials\n  agree {pct(len(use) - len(fp) - len(ff), len(use))}\n  false pass {pct(len(fp), len(fails))} trials {sorted(map(int, fp))}"
          f"\n  false fail {pct(len(ff), len(wins))} trials {sorted(map(int, ff))}\n  by stage {dict(stage)}"
          f"\n  right stage {pct(sum(a[t]['failure_stage'] == L[t]['failure_stage'] for t in caught), len(caught))}"
          f"\n  ep 23 (trial 24): {a.get('24')}\n  trial 124 (UNVERIFIED): {a.get('124')}")
