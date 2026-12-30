"""Explore fixed timing shortlists and paired ready traces. Python 3.9+."""
import argparse
from decimal import Decimal, InvalidOperation
import re

from replay import check, dominates, read, slacks


def threshold(text):
    try:
        value = Decimal(text)
        if value.is_finite() and value >= 0:
            return value
    except InvalidOperation:
        pass
    raise argparse.ArgumentTypeError("expected a finite nonnegative hold margin in ps")


def frontier(points):
    return {key for key, pair in points.items()
            if not any(dominates(other, pair) for other in points.values())}


def names(keys):
    return ",".join(sorted(keys)) or "-"


def recovered(selected, target):
    return f"{len(selected & target)}/{len(target)}" if target else "n/a"


def timing(rows, hold):
    def passes(pair):
        return pair[0] >= 0 and pair[1] >= hold

    print(f"\nUART | setup >= 0 ps, hold >= {hold} ps")
    for stage in ("place", "global"):
        selected = set()
        feasible = set()
        target = set()
        winners = set()
        flips = set()
        print(f"{stage} | density  selected  passed  frontier  recovered  best setup  estimated pass -> fail")
        for density in sorted({r["density"] for r in rows}):
            group = [r for r in rows if r["density"] == density]
            estimates = {r["design"]: slacks(r, stage) for r in group}
            keep = frontier(estimates)  # Fixed before applying the hold margin.
            actual = {r["design"]: slacks(r, "extracted") for r in group}
            good = {k: v for k, v in actual.items() if passes(v)}
            front = frontier(good)
            peak = max((v[0] for v in good.values()), default=None)
            best = {k for k, v in good.items() if v[0] == peak}
            failed = {k for k, v in estimates.items() if passes(v) and k not in good}
            print(f"  {density}  {names(keep)}  {len(keep & good.keys())}/{len(keep)}"
                  f"  {names(front)}  {recovered(keep, front)}"
                  f"  {names(best)}  {names(failed)}")
            for total, keys in ((selected, keep), (feasible, good), (target, front),
                                (winners, best), (flips, failed)):
                total.update(f"{density}/{key}" for key in keys)

        print(f"  Total selected {len(selected)}/{len(rows)}, feasible {len(feasible)}/{len(rows)},"
              f" selected passed {len(selected & feasible)}/{len(selected)},"
              f" frontier recovered {recovered(selected, target)},"
              f" best setup recovered {recovered(selected, winners)},"
              f" estimated pass -> fail {len(flips)} ({len(flips & selected)} selected)")


def trace(rows, column):
    counts = [0] * 4
    held = 0
    history = []
    gaps = []
    for t, row in enumerate(rows, 1):
        check(row["cycle"] == str(t), "cycle order")
        for field in ("valid", column):
            check(re.fullmatch("[01]{4}", row[field]), f"invalid {field} at cycle {t}")
        valid, ready = int(row["valid"], 2), int(row[column], 2)
        check(not (held & ~valid), f"{column}: valid withdrawn at cycle {t}")
        held = valid & ~ready
        for i in range(4):
            counts[i] += ((valid & ready) >> (3 - i)) & 1
        history.append(tuple(counts))
        gaps.append(max(counts) - min(counts))
    first = next((t for t, gap in enumerate(gaps, 1) if gap > 1), "none")
    print(f"{column} | cycle 5 ABCD {history[4]}, first gap > 1 {first}, peak {max(gaps)}")
    return history


def pause():
    rows = read("pause.csv")
    check(len(rows) == 10, "expected ten cycles")
    print("\nJoin | accepted input counts")
    a, b = (trace(rows, "ready_" + mode) for mode in ("always", "paused"))
    first = next((t for t, (x, y) in enumerate(zip(a, b), 1) if x != y), "none")
    print("First count difference at cycle", first)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hold", type=threshold, help="minimum hold slack in ps (default: show 0 and 1)")
    margin = parser.parse_args().hold
    uart = read("uart.csv")
    for limit in ([margin] if margin is not None else [Decimal(0), Decimal(1)]):
        timing(uart, limit)
    pause()
