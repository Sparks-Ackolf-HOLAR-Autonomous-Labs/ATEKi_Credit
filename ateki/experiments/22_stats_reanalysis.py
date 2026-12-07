"""ATEKi exp 22: seed-level reanalysis of the seven-source band-gap game.

Usage: python 22_stats_reanalysis.py [<7-donor coalitions dir>] [<out.json>]
No campaign is run: every value is a lookup into the 128 logged coalition campaigns (10 matched seeds).
  Pool choice: best pool of each size, 5/5 seed cross-fit of the best pool of each size and of the overall best,
      t interval (9 df) of v(best) - v(N), and a seed bootstrap of the best pool size; early and final windows.
  Meeting games: the games of exp 12 (structures A and B, hypergraph and clique, sum and best-group rule)
      computed per seed, with t intervals for each value and for its change from the unrestricted Shapley value,
      and the share of seeds in which each reported sign or rank holds.
All intervals are over seeds and conditional on one archive and one reference order."""
import importlib.util, json, math, sys
from pathlib import Path
import numpy as np
from scipy import stats

EXP = Path(__file__).resolve().parent; ROOT = EXP.parent
def load(name, fn):
    spec = importlib.util.spec_from_file_location(name, EXP / fn); m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m; spec.loader.exec_module(m); return m
e12 = load("e12", "12_component_rule.py")

cache = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "results/database_attribution/coalitions/expt_zhuo"
out = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "results/stats_reanalysis/seven_source.json"
R = {}
for f in cache.glob("*.json"):
    c = json.loads(f.read_text()); R[c["bitmask"]] = c
donors = R[0]["donors"]; n = len(donors); seeds = sorted(R[0]["per_seed_early"], key=int)
assert len(R) == 1 << n
N = (1 << n) - 1; S = len(seeds); tq = stats.t.ppf(0.975, S - 1)
mem = lambda b: [donors[i] for i in range(n) if b >> i & 1]
size = lambda b: bin(b).count("1")
def tci(x):
    x = np.asarray(x, float); m = x.mean(); h = tq * x.std(ddof=1) / math.sqrt(len(x)); return [float(m - h), float(m + h)]

res = {"donors": donors, "seeds": seeds, "note": "intervals over 10 matched seeds (t, 9 df); conditional on one archive and one reference order"}
for window in ("early", "final"):
    V = np.array([[R[b]["per_seed_%s" % window][s] for s in seeds] for b in range(1 << n)])
    avg = V.mean(1); r = {"v_empty": float(avg[0]), "v_full": float(avg[N]), "v_full_t95": tci(V[N])}
    bysize = {}
    for k in range(n + 1):
        bs = [b for b in range(1 << n) if size(b) == k]; b = max(bs, key=lambda x: avg[x])
        bysize[k] = {"members": mem(b), "v": float(avg[b]), "t95": tci(V[b]), "n_pools": len(bs),
                     "minus_full_t95": tci(V[b] - V[N])}
    r["best_by_size"] = bysize
    A, B = list(range(S // 2)), list(range(S // 2, S))
    cf = {}
    for k in list(range(1, n + 1)) + ["any"]:
        bs = [x for x in range(1 << n) if k == "any" or size(x) == k]
        rows = []
        for sel, ev in ((A, B), (B, A)):
            bb = max(bs, key=lambda x: V[x, sel].mean())
            rows.append({"chosen": mem(bb), "in_sample": float(V[bb, sel].mean()), "held_out": float(V[bb, ev].mean()),
                         "held_out_minus_full": V[bb, ev] - V[N, ev]})
        d = np.concatenate([x.pop("held_out_minus_full") for x in rows])
        cf[k] = {"folds": rows, "in_sample": float(np.mean([x["in_sample"] for x in rows])),
                 "held_out": float(np.mean([x["held_out"] for x in rows])),
                 "held_out_minus_full": float(d.mean()), "held_out_minus_full_t95": tci(d)}
    r["crossfit"] = cf
    bestb = max(range(1 << n), key=lambda x: avg[x])
    r["best_overall"] = {"members": mem(bestb), "v": float(avg[bestb]), "minus_full": float(avg[bestb] - avg[N]),
                         "minus_full_t95": tci(V[bestb] - V[N])}
    rng = np.random.default_rng(2); bsz = []
    for _ in range(2000):
        a = V[:, rng.integers(0, S, S)].mean(1); bsz.append(size(int(np.argmax(a))))
    r["boot_argmax_size"] = {int(k): int(v) for k, v in zip(*np.unique(bsz, return_counts=True))}
    res[window] = r

# meeting games per seed (early window)
V = np.array([[R[b]["per_seed_early"][s] for s in seeds] for b in range(1 << n)])
def game(col):
    v = V[:, col]; return lambda T: float(v[e12.mask_of(T, donors)] - v[0])
P = donors
structs = {"A": e12.ORGS + [e12.BEYOND_GGA], "B": e12.ORGS + [e12.BEYOND_GGA, e12.GGA_LEVEL]}
per = {"unrestricted": []}
for k in range(S):
    w = game(k); per["unrestricted"].append(e12.exact(P, w))
    for lab, H in structs.items():
        for kind, edges in (("hyper", H), ("clique", e12.clique(H))):
            for rule in ("sum", "max"):
                per.setdefault("%s_%s_%s" % (lab, kind, rule), []).append(e12.exact(P, e12.RuleRestricted(P, w, edges, rule)))
avgv = V.mean(1); wbar = lambda T: float(avgv[e12.mask_of(T, donors)] - avgv[0])
pt = {"unrestricted": e12.exact(P, wbar)}
for lab, H in structs.items():
    for kind, edges in (("hyper", H), ("clique", e12.clique(H))):
        for rule in ("sum", "max"):
            pt["%s_%s_%s" % (lab, kind, rule)] = e12.exact(P, e12.RuleRestricted(P, wbar, edges, rule))
meet = {}
U = per["unrestricted"]
for cond, rows in per.items():
    m = {}
    for p in P:
        x = np.array([row[p] for row in rows]); dx = x - np.array([u[p] for u in U])
        ranks = [e12.ranks_of(row)[p] for row in rows]
        m[p] = {"value_seed_mean_game": float(pt[cond][p]), "seed_mean": float(x.mean()), "t95": tci(x),
                "change_from_unrestricted": float(dx.mean()), "change_t95": tci(dx),
                "positive_seeds": int((x > 1e-12).sum()), "rank_seeds": ranks}
    meet[cond] = m
# pairwise claims in the text: SNUMAT GGA above SNUMAT HSE06 under A hyper sum; OptB88vdW above zero
for cond in per:
    rows = per[cond]
    meet[cond]["_snumat_gga_minus_hse_t95"] = tci([r_["snumat_gga"] - r_["snumat_hse"] for r_ in rows])
    meet[cond]["_snumat_gga_above_hse_seeds"] = int(sum(r_["snumat_gga"] > r_["snumat_hse"] + 1e-12 for r_ in rows))
res["meetings_early"] = meet
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(res, indent=1, default=float)); print("wrote", out)
e = res["early"]
print("v(N)", round(e["v_full"], 4), "best", e["best_overall"]["members"], round(e["best_overall"]["v"], 4), e["best_overall"]["minus_full_t95"])
for k, c in e["crossfit"].items(): print("cf", k, round(c["in_sample"], 4), round(c["held_out"], 4), [round(x, 4) for x in c["held_out_minus_full_t95"]])
print("boot size", e["boot_argmax_size"])
a = meet["A_hyper_sum"]["jarvis_optb88vdw"]; print("OptB88 A hyper sum", a["seed_mean"], a["t95"], a["change_t95"], a["positive_seeds"])
