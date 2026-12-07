#!/usr/bin/env python3
"""ATEKi exp 08d: controls for the 8-donor band-gap game (Controls 1 and 2).

random K  - Control 1, random-split null. Split seed K moves a random 31,828 of the
            95,920 MP GGA records (the size of the +U part) to channel "mp_gga_u",
            keeping the ICSD subset unsplit, and runs the 8-donor game.
dropU C   - Control 2, chemistry or method. Starting from the +U split, removes from
            donor C (a source not computed with +U) the records in the MP +U
            chemistries (Co, Cr, Fe, Mn, Mo, Ni, V or W with O or F), and reruns the game.
summary   - collects the runs into <root>/split_controls.json.

Coalitions that contain none of the changed donors are copied from results_8donor
(load_cached checks donors and config), so only the others are run.

Usage:
    python 08d_split_controls.py random 1 --universe <bandgap_universe.jsonl> --root <out root> --workers 8
    python 08d_split_controls.py dropU jarvis_mbj --universe <bandgap_universe_splitU.jsonl> --root <out root> --workers 8
    python 08d_split_controls.py summary --root <out root>
"""
import argparse, importlib.util, json, shutil, subprocess, sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
REF = HERE.parent / "results_8donor" / "database_attribution"
N_U = 31828
spec = importlib.util.spec_from_file_location("exp08a", str(HERE / "08a_split_gga_u.py"))
e08a = importlib.util.module_from_spec(spec); spec.loader.exec_module(e08a)


def ref_donors():
    return json.loads((REF / "coalitions" / "expt_zhuo" / "0.json").read_text())["donors"]


def seed_cache(out, changed):
    donors = ref_donors()
    bits = sum(1 << donors.index(c) for c in changed)
    dst = out / "coalitions" / "expt_zhuo"; dst.mkdir(parents=True, exist_ok=True)
    n = 0
    for f in (REF / "coalitions" / "expt_zhuo").glob("*.json"):
        if not int(f.stem) & bits:
            shutil.copy2(f, dst / f.name); n += 1
    return n


def write_universe(src, dst, mode, arg):
    recs = [json.loads(l) for l in open(src, encoding="utf-8")]
    if mode == "random":
        idx = [i for i, r in enumerate(recs) if r["s"] == "mp_gga"]
        assert len(idx) == 95920, len(idx)
        pick = np.random.default_rng(int(arg)).choice(idx, N_U, replace=False)
        for i in pick:
            recs[i]["s"] = "mp_gga_u"
        changed = ["mp_gga", "mp_gga_u"]
    else:
        n0 = len(recs)
        recs = [r for r in recs if not (r["s"] == arg and e08a.plus_u(r["x"].get("formula")))]
        print("dropped %d %s records in the +U chemistries" % (n0 - len(recs), arg))
        changed = [arg]
    with open(dst, "w", encoding="utf-8") as fo:
        for r in recs:
            fo.write(json.dumps(r) + "\n")
    return changed


def run(a):
    out = Path(a.root) / ("%s_%s" % (a.mode, a.arg)); out.mkdir(parents=True, exist_ok=True)
    uni = out / "universe.jsonl"
    changed = write_universe(a.universe, uni, a.mode, a.arg)
    print("copied %d unchanged coalitions" % seed_cache(out, changed))
    cmd = [sys.executable, str(HERE / "08b_eight_donor_attribution.py"), "--universe", str(uni),
           "--seeds", "10", "--workers", str(a.workers), "--output-dir", str(out)]
    r = subprocess.run(cmd).returncode
    uni.unlink()
    return r


def summary(a):
    root = Path(a.root)
    ref = json.loads((REF / "expt_zhuo" / "database_attribution.json").read_text())["exact"]["shapley"]
    res = {"observed": ref, "random": {}, "dropU": {}}
    for d in sorted(root.glob("*_*/expt_zhuo/database_attribution.json")):
        mode, arg = d.parents[1].name.split("_", 1)
        res[mode][arg] = json.loads(d.read_text())["exact"]["shapley"]
    r = np.array([v["mp_gga_u"] for v in res["random"].values()])
    if len(r):
        obs = ref["mp_gga_u"]
        res["control1"] = {"n_splits": len(r), "phi_random_min": float(r.min()), "phi_random_max": float(r.max()),
                           "phi_random_mean": float(r.mean()), "observed": obs,
                           "p_one_sided": float((1 + (r <= obs).sum()) / (1 + len(r)))}
    res["control2"] = {c: {"before": ref[c], "after": v[c]} for c, v in res["dropU"].items()}
    (root / "split_controls.json").write_text(json.dumps(res, indent=1))
    print(json.dumps({k: res[k] for k in ("control1", "control2") if k in res}, indent=1))
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["random", "dropU", "summary"])
    ap.add_argument("arg", nargs="?")
    ap.add_argument("--universe"); ap.add_argument("--root", required=True)
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    raise SystemExit(summary(a) if a.mode == "summary" else run(a))
