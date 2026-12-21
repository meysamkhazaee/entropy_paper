"""Pipeline diagnosis without any method output: status counts and failure reasons. usage: inspect_runs.py PROJECT-ID ..."""
import collections, sys
import pipeline as P
for k in sys.argv[1:]:
    p, i = k.rsplit("-", 1)
    for ph in ("buggy", "fixed"):
        o = P.W / "bugs" / p / i / "runs" / ph
        if not o.exists():
            continue
        T, _, _ = P.results(o)
        S = lambda s: [r for r in T.values() if r["status"] == s]
        print(k, ph, {s: len(S(s)) for s in "TFSU"}, "broken files", sum("broken" in r for f in o.glob("*.log") for r in P.readlog(f)), "of", len(list(o.glob("*.file"))),
              collections.Counter(r.get("why", "")[-120:] for r in S("F")).most_common(3))
