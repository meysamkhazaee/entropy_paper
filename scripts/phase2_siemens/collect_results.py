#!/usr/bin/env python3
"""Collect Phase-2 Siemens EFL evaluation results into Markdown tables (stdout)."""
import csv
import json
import os
import re
from collections import defaultdict
from pathlib import Path
from statistics import mean

# Experiment work dir: $W, default <umbrella repo>/work/siemens
W = Path(os.environ.get("W") or Path(__file__).resolve().parents[2] / "work" / "siemens")
ALGS = [("legacy", "basic"), ("enhanced", "enhanced")]
NS = [1, 2, 3, 4, 5]
FORMULAS = ["ochiai", "dstar2", "tarantula", "barinel", "op2", "jaccard"]


def read_csv(p):
    with open(p, newline="") as fh:
        return list(csv.DictReader(fh))


def fb(v):
    return str(v).lower() == "true"


def f(v, d=3):
    return "-" if v is None else f"{v:.{d}f}"


def eval_dir(label, n):
    return W / f"03-eval-{label}" / f"ngram-{n}"


def main():
    out = []
    p = out.append
    # ---------------- main table ----------------
    p("### Main EFL results (C++ backend, aggregate over oracle-exact versions)\n")
    p("Line-level, tie-aware ranks (average position of the first tied group containing a faulty line); CC metrics micro-averaged over all passing tests (macro F1 in brackets). MFR = paper-compatible mean first rank (deterministic tie-break by file/line).\n")
    p("| Algorithm | N | Versions | Top-1 | Top-3 | Top-5 | Top-10 | MRR | EXAM | MFR (paper) | Top-1 (paper) | Top-5 (paper) | CC P | CC R | CC F1 [macro F1] | Pred. CC total |")
    p("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    perprog = defaultdict(dict)
    sbfl = {}
    stats = {}
    for alg, label in ALGS:
        for n in NS:
            d = eval_dir(label, n)
            if not (d / "aggregate.json").is_file():
                p(f"| {label} | {n} | (missing) |")
                continue
            agg = json.loads((d / "aggregate.json").read_text())
            g = agg["groups"][0]
            fl = g["fault_localization_macro"]
            cc = g["cc_micro"]
            pa = read_csv(d / "paper_aggregate.csv")
            direct = next(r for r in pa if r["method"] == "efl_direct")
            rows = read_csv(d / "version_metrics.csv")
            elig = [r for r in rows if fb(r["aggregate_eligible"])]
            pred_total = sum(int(r["predicted_cc"]) for r in elig)
            p(f"| {label} | {n} | {g['aggregate_eligible_versions']} | {f(fl['line_top1_rate'])} | {f(fl['line_top3_rate'])} | "
              f"{f(fl['line_top5_rate'])} | {f(fl['line_top10_rate'])} | {f(fl['line_mrr'])} | {f(fl['line_exam'])} | "
              f"{f(float(direct['mfr']),2)} | {f(float(direct['top1_rate']))} | {f(float(direct['top5_rate']))} | "
              f"{f(cc['precision'])} | {f(cc['recall'])} | {f(cc['f1'])} [{f(g['cc_macro']['f1'])}] | {pred_total} |")
            byp = defaultdict(list)
            for r in elig:
                byp[r["program"]].append(r)
            for prog, rs in byp.items():
                tp = sum(int(r["cc_tp"]) for r in rs); fp = sum(int(r["cc_fp"]) for r in rs); fn = sum(int(r["cc_fn"]) for r in rs)
                pr = tp / (tp + fp) if tp + fp else 0.0; rc = tp / (tp + fn) if tp + fn else 0.0
                f1 = 2 * pr * rc / (pr + rc) if pr + rc else 0.0
                perprog[(label, n)][prog] = dict(
                    v=len(rs),
                    top1=mean(fb(r["line_top1"]) for r in rs), top5=mean(fb(r["line_top5"]) for r in rs),
                    top10=mean(fb(r["line_top10"]) for r in rs),
                    mrr=mean(float(r["line_mrr"] or 0) for r in rs), exam=mean(float(r["line_exam"] or 1) for r in rs),
                    ccp=pr, ccr=rc, ccf1=f1)
            sbfl[(label, n)] = {(r["method"], r["scenario"]): r for r in pa}
            stats[(label, n)] = {(r["formula"], r["comparison"]): r for r in read_csv(d / "statistical_tests.csv")}
    p("")
    # ---------------- per program ----------------
    progs = sorted({pr for v in perprog.values() for pr in v})
    for metric, title in [("top5", "Top-5 rate"), ("mrr", "MRR"), ("exam", "EXAM"), ("ccf1", "CC F1 (micro)"), ("top1", "Top-1 rate")]:
        p(f"### Per-program {title} (line level)\n")
        p("| Algorithm | N | " + " | ".join(progs) + " |")
        p("|---|---|" + "---|" * len(progs))
        for alg, label in ALGS:
            for n in NS:
                if (label, n) not in perprog:
                    continue
                vals = [f(perprog[(label, n)].get(pr, {}).get(metric)) for pr in progs]
                p(f"| {label} | {n} | " + " | ".join(vals) + " |")
        p("")
    p("### Per-program CC precision / recall (micro), N=3\n")
    p("| Algorithm | " + " | ".join(progs) + " |")
    p("|---|" + "---|" * len(progs))
    for alg, label in ALGS:
        if (label, 3) in perprog:
            p(f"| {label} | " + " | ".join(f"{f(perprog[(label,3)][pr]['ccp'],2)} / {f(perprog[(label,3)][pr]['ccr'],2)}" for pr in progs) + " |")
    p("")
    # ---------------- SBFL ----------------
    ref = sbfl.get(("basic", 1))
    if ref:
        p("### SBFL baselines (independent of EFL algorithm/N): raw vs oracle-CC treatments\n")
        p("Paper-compatible line ranks (deterministic tie-break). MFR = mean first rank.\n")
        p("| Formula | raw MFR | raw EXAM | raw Top-1 | raw Top-5 | oracle-cleansed MFR | oracle-cleansed Top-1 | oracle-cleansed Top-5 | oracle-relabelled MFR | oracle-relabelled Top-5 |")
        p("|---|---|---|---|---|---|---|---|---|---|")
        for fm in FORMULAS:
            r = ref[(fm, "raw")]; oc = ref[(fm, "oracle_cc_cleansed")]; orl = ref[(fm, "oracle_cc_relabelled")]
            p(f"| {fm} | {f(float(r['mfr']),2)} | {f(float(r['mean_exam']))} | {f(float(r['top1_rate']))} | {f(float(r['top5_rate']))} | "
              f"{f(float(oc['mfr']),2)} | {f(float(oc['top1_rate']))} | {f(float(oc['top5_rate']))} | {f(float(orl['mfr']),2)} | {f(float(orl['top5_rate']))} |")
        p("")
        p("### SBFL cleansed with EFL-predicted CC (predicted_cc_cleansed) vs raw SBFL\n")
        p("Cells: MFR (Top-5 rate) and Wilcoxon conclusion vs raw (Bonferroni-adjusted, as produced by the evaluator). Lower MFR is better.\n")
        p("| Algorithm | N | " + " | ".join(FORMULAS) + " |")
        p("|---|---|" + "---|" * len(FORMULAS))
        p("| raw | - | " + " | ".join(f"{f(float(ref[(fm,'raw')]['mfr']),2)} ({f(float(ref[(fm,'raw')]['top5_rate']),2)})" for fm in FORMULAS) + " |")
        for alg, label in ALGS:
            for n in NS:
                s = sbfl.get((label, n))
                if not s:
                    continue
                cells = []
                for fm in FORMULAS:
                    r = s[(fm, "predicted_cc_cleansed")]
                    st = stats[(label, n)].get((fm, "predicted_cc_cleansed"), {})
                    concl = {"improved": "better", "worse": "worse"}.get(st.get("conclusion"), "n.s.")
                    cells.append(f"{f(float(r['mfr']),2)} ({f(float(r['top5_rate']),2)}) {concl}")
                p(f"| {label} | {n} | " + " | ".join(cells) + " |")
        p("")
        p("### SBFL relabelled with EFL-predicted CC (predicted_cc_relabelled) vs raw SBFL\n")
        p("| Algorithm | N | " + " | ".join(FORMULAS) + " |")
        p("|---|---|" + "---|" * len(FORMULAS))
        for alg, label in ALGS:
            for n in NS:
                s = sbfl.get((label, n))
                if not s:
                    continue
                cells = []
                for fm in FORMULAS:
                    r = s[(fm, "predicted_cc_relabelled")]
                    st = stats[(label, n)].get((fm, "predicted_cc_relabelled"), {})
                    concl = {"improved": "better", "worse": "worse"}.get(st.get("conclusion"), "n.s.")
                    cells.append(f"{f(float(r['mfr']),2)} ({f(float(r['top5_rate']),2)}) {concl}")
                p(f"| {label} | {n} | " + " | ".join(cells) + " |")
        p("")
        p("### Direct EFL ranking vs raw SBFL (Wilcoxon on paper ranks)\n")
        p("| Algorithm | N | EFL MFR | " + " | ".join(f"vs {fm}" for fm in FORMULAS) + " |")
        p("|---|---|---|" + "---|" * len(FORMULAS))
        for alg, label in ALGS:
            for n in NS:
                s = sbfl.get((label, n))
                if not s:
                    continue
                cells = []
                for fm in FORMULAS:
                    st = stats[(label, n)].get((fm, "efl_direct"), {})
                    cells.append(f"{st.get('conclusion','-')} (RImp {f(float(st['mean_rimp_percent']),0) if st else '-'}%)")
                p(f"| {label} | {n} | {f(float(s[('efl_direct','direct')]['mfr']),2)} | " + " | ".join(cells) + " |")
        p("")
    # ---------------- runtime ----------------
    p("### Runtime and memory (C++ analysis, --analysis-jobs 4 --cpp-threads 2)\n")
    p("| Algorithm | N | Stage wall (s) | Sum per-dataset wall (s) | Max per-dataset wall (s) | Peak RSS per efl_cpp (MB) | Program with peak RSS | Output size (MB) | Eval wall (s) |")
    p("|---|---|---|---|---|---|---|---|---|")
    times = []
    tfile = W / "logs" / "cpp_time.tsv"
    for line in tfile.read_text().splitlines():
        parts = line.split("\t")
        if len(parts) < 4 or not re.match(r"^[0-9.]+$", parts[0]):
            continue
        cmd = parts[3]
        m = re.search(r"--output (\S+)/cpp/(?:enhanced-)?ngram-(\d+)/(\w+)/v(\d+)/full", cmd)
        a = re.search(r"--algorithm (\w+)", cmd)
        if not m:
            continue
        times.append(dict(wall=float(parts[0]), rss=int(parts[1]) / 1024, rc=int(parts[2]), root=m.group(1), n=int(m.group(2)),
                          prog=m.group(3), alg=a.group(1) if a else "legacy"))
    for alg, label in ALGS:
        for n in NS:
            log = W / "logs" / f"02-analyze-{alg}-cpp-ngram-{n}.log"
            wall = "-"
            if log.is_file():
                mm = re.search(r"WALL=([0-9.]+)", log.read_text())
                wall = mm.group(1) if mm else "-"
            elog = W / "logs" / f"03-evaluate-{alg}-cpp-ngram-{n}.log"
            ewall = "-"
            if elog.is_file():
                mm = re.search(r"WALL=([0-9.]+)", elog.read_text())
                ewall = mm.group(1) if mm else "-"
            ts = [t for t in times if t["alg"] == alg and t["n"] == n and "/02-efl-" in t["root"]]
            bucket = (f"ngram-{n}" if alg == "legacy" else f"enhanced-ngram-{n}")
            od = W / f"02-efl-{label}" / "cpp" / bucket
            size = sum(x.stat().st_size for x in od.rglob("*") if x.is_file()) / 1e6 if od.is_dir() else 0
            if ts:
                pk = max(ts, key=lambda t: t["rss"])
                p(f"| {label} | {n} | {wall} | {sum(t['wall'] for t in ts):.1f} | {max(t['wall'] for t in ts):.1f} | {pk['rss']:.0f} | {pk['prog']} | {size:.1f} | {ewall} |")
            else:
                p(f"| {label} | {n} | {wall} | - | - | - | - | {size:.1f} | {ewall} |")
    p("")
    p("### Peak RSS (MB) per program, max over versions\n")
    p("| Algorithm | N | " + " | ".join(progs) + " |")
    p("|---|---|" + "---|" * len(progs))
    for alg, label in ALGS:
        for n in NS:
            ts = [t for t in times if t["alg"] == alg and t["n"] == n and "/02-efl-" in t["root"]]
            if ts:
                p(f"| {label} | {n} | " + " | ".join(f"{max([t['rss'] for t in ts if t['prog']==pr] or [0]):.0f}" for pr in progs) + " |")
    nonzero = [t for t in times if t["rc"] != 0]
    p(f"\nefl_cpp invocations recorded: {len(times)}; non-zero exits: {len(nonzero)}\n")
    for t in nonzero:
        p(f"- non-zero exit rc={t['rc']}: {t['alg']} N={t['n']} {t['prog']} (wall {t['wall']}s, rss {t['rss']:.0f} MB)")
    print("\n".join(out))


if __name__ == "__main__":
    main()
