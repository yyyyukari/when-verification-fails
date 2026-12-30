"""Recompute the two small exhibits from their published tables. Python 3.9+."""
import csv
from decimal import Decimal
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"


def read(name):
    with (DATA / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def slacks(row, stage):
    return tuple(Decimal(row[stage + "_" + k + "_ps"]) for k in ("setup", "hold"))


def dominates(a, b):
    """Larger slack is better. Equal pairs do not dominate one another."""
    return a != b and all(x >= y for x, y in zip(a, b))


def select(rows):
    # Decide without looking at the extracted columns.
    return [b for b in rows if not any(
        a["density"] == b["density"] and
        dominates(slacks(a, "global"), slacks(b, "global")) for a in rows
    )]


def check(ok, message):
    if not ok:
        raise ValueError(message)


def uart():
    rows = read("uart.csv")
    grids = ("0.43", "0.47", "0.51")
    designs = ("A1", "A2", "A3", "X2")
    keys = {(r["density"], r["design"]) for r in rows}
    check(len(rows) == 12 and keys == {(g, d) for g in grids for d in designs}, "grid")
    keep = select(rows)
    passed = lambda r, s: min(slacks(r, s)) >= 0
    key = lambda r: r["density"] + "/" + r["design"]
    n0 = sum(passed(r, "control") for r in rows)
    n1 = sum(passed(r, "extracted") for r in rows)
    hits = sum(passed(r, "extracted") for r in keep)
    print(f"UART | pass at 0.8 ns: control {n0}/12, repaired {n1}/12")
    print(f"Selected {len(keep)}/12, passed {hits}/{len(keep)}")
    print("Selected:", ", ".join(map(key, keep)))
    flips = [r for r in rows if passed(r, "global") != passed(r, "extracted")]
    missed = []
    for g in grids:
        viable = [r for r in rows if r["density"] == g and passed(r, "extracted")]
        best = max(viable, key=lambda r: slacks(r, "extracted")[0])
        if best not in keep:
            missed.append(best)
    check((n0, n1, len(keep), hits) == (0, 11, 6, 6), "counts")
    check([key(r) for r in flips] == ["0.51/A1"] and flips[0] not in keep, "flip")
    check([key(r) for r in missed] == ["0.51/A3"], "setup maximum")
    print("Omitted sign flip:", key(flips[0]), "hold",
          slacks(flips[0], "global")[1], "->", slacks(flips[0], "extracted")[1], "ps")
    print("Omitted setup maximum:", key(missed[0]), slacks(missed[0], "extracted")[0], "ps")


def join():
    # Directed witness only. A and B offer one pair on each edge, C and D are idle.
    # The root cannot emit. The tree stores one left pair at its root,
    # one at the left output, then one in the two input slots.
    root = left = source = flat = 0
    rows = read("join.csv")
    check(len(rows) == 6, "trace length")
    print("Join | edge  tree  flat")
    for i, r in enumerate(rows, 1):
        # Use the occupancies BEFORE this edge to evaluate all handshakes.
        move_up = int(left and not root)
        load_left = int(not left or move_up)
        accept_ab = 1 - source
        root += move_up
        left += load_left - move_up
        source += accept_ab - load_left
        flat += 1 - flat  # No way to consume the first pair while C/D remain idle.
        skew = root + left + source
        check((i, skew, flat) == tuple(int(r[k]) for k in ("cycle", "tree", "flat")), "trace")
        print(f"       {i:>5}  {skew:>4}  {flat:>4}")


if __name__ == "__main__":
    uart()
    join()
