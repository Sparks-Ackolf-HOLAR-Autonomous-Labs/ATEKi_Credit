#!/usr/bin/env python3
"""ATEKi exp 08a: split MP GGA into its +U chemistries and the rest (8-donor band-gap game).

The Materials Project applies GGA+U to oxides and fluorides that contain Co, Cr,
Fe, Mn, Mo, Ni, V or W. This script relabels the MP GGA records (channel
"mp_gga") whose reduced formula meets that rule as a separate channel
"mp_gga_u"; every other record, including the ICSD-provenance subset
("mp_gga_expsynth"), is copied unchanged. The output universe feeds
08b_eight_donor_attribution.py.

Usage:
    python 08a_split_gga_u.py --universe <bandgap_universe.jsonl> --out <bandgap_universe_splitU.jsonl>
"""
import argparse, json, re
from pathlib import Path

U_METALS = {"Co", "Cr", "Fe", "Mn", "Mo", "Ni", "V", "W"}
U_ANIONS = {"O", "F"}
_EL = re.compile(r"([A-Z][a-z]?)")


def elements(formula: str) -> set:
    return set(_EL.findall(formula or ""))


def plus_u(formula: str) -> bool:
    el = elements(formula)
    return bool(el & U_METALS) and bool(el & U_ANIONS)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--universe", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    n = moved = 0
    with open(a.universe, encoding="utf-8") as fi, open(a.out, "w", encoding="utf-8") as fo:
        for line in fi:
            r = json.loads(line); n += 1
            if r["s"] == "mp_gga" and plus_u(r["x"].get("formula")):
                r["s"] = "mp_gga_u"; moved += 1
            fo.write(json.dumps(r) + "\n")
    print("records %d, relabelled mp_gga -> mp_gga_u: %d" % (n, moved))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
