#!/usr/bin/env python3
"""ATEKi exp 08b: the 8-donor band-gap game (MP GGA and MP GGA+U as separate donors).

Runs exp 08 unchanged on the universe written by 08a_split_gga_u.py. The only
difference is the channel filter of exp 26's load_universe: a source enters the
game when it holds at least 2 anion families of >= 30 records (exp 26 uses 4),
because the MP GGA+U channel covers only oxides and halides. On the unsplit
universe both filters keep the same seven sources (--check). exp 26 itself is
not edited: its source is loaded, the one threshold is replaced, and the
patched module is registered under the name exp 08 imports, before exp 08 runs.

Usage:
    python 08b_eight_donor_attribution.py --universe <bandgap_universe_splitU.jsonl> \
        --seeds 10 --workers 8 --output-dir results_8donor/database_attribution
    python 08b_eight_donor_attribution.py --check <bandgap_universe.jsonl> <bandgap_universe_splitU.jsonl>
"""
import importlib.util, multiprocessing, sys
from pathlib import Path

MIN_FAMILIES = 2
HERE = Path(__file__).resolve().parent
EXP26 = HERE.parents[1] / "campaign_protocols" / "code" / "experiments" / "26_paired_campaign.py"
EXP08 = HERE / "08_database_attribution.py"
OLD = "if len(kept) >= 4:"


def patched_exp26(min_families=MIN_FAMILIES, name="exp26_paired_campaign"):
    src = EXP26.read_text(encoding="utf-8")
    assert src.count(OLD) == 1, "exp 26 channel filter not found"
    src = src.replace(OLD, "if len(kept) >= %d:" % min_families)
    spec = importlib.util.spec_from_loader(name, loader=None, origin=str(EXP26))
    mod = importlib.util.module_from_spec(spec)
    mod.__file__ = str(EXP26)
    sys.modules[name] = mod
    exec(compile(src, str(EXP26), "exec"), mod.__dict__)
    return mod


def check(original, split):
    spec = importlib.util.spec_from_file_location("exp26_original", str(EXP26))
    orig = importlib.util.module_from_spec(spec); spec.loader.exec_module(orig)
    pat = patched_exp26(name="exp26_check")
    a = sorted(orig.load_universe(Path(original), 30)); b = sorted(pat.load_universe(Path(original), 30))
    c = sorted(pat.load_universe(Path(split), 30))
    print("unsplit, filter 4:", a); print("unsplit, filter 2:", b); print("split, filter 2:", c)
    assert a == b, "the relaxed filter changes the seven-source game"
    assert set(c) - set(a) == {"mp_gga_u"}, c
    return 0


def main():
    if sys.argv[1:2] == ["--check"]:
        return check(sys.argv[2], sys.argv[3])
    # workers inherit the patched module through fork
    assert multiprocessing.get_start_method() == "fork", "08b needs the fork start method"
    patched_exp26()
    spec = importlib.util.spec_from_file_location("exp08_database_attribution", str(EXP08))
    exp08 = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = exp08  # workers unpickle _eval_coalition by module name
    spec.loader.exec_module(exp08)
    return exp08.main()


if __name__ == "__main__":
    raise SystemExit(main())
