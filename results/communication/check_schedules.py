"""Construct and check new witnesses at k+1. No historical phases are assumed."""

import argparse
import csv
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PACKAGE = ROOT / "volvo-hard20"
IDS = [f"T{i:02d}" for i in range(1, 21)]


def construct(case, rate, width):
    """Try a 10 ms grid, leaving any unused bit times at the end of each block."""
    block = 10 * rate
    slots = block // width
    blocks = math.lcm(*(r["period_ms"] for r in case["rows"])) // 10
    occupied = set()
    offsets = [None] * len(case["rows"])
    # Place 10 ms messages as late as possible, then other groups as early as
    # possible. Reverse IDs in the first group to preserve increasing offsets.
    def order(r):
        return r["period_ms"], r["deadline_us"], (-1 if r["period_ms"] == 10 else 1) * r["id"]

    for row in sorted(case["rows"], key=order):
        stride, remainder = divmod(row["period_ms"], 10)
        if remainder or not stride:
            raise ValueError("expected periods in whole 10 ms blocks")
        choices = range(stride * slots)
        for pos in reversed(choices) if stride == 1 else choices:
            start_block, slot = divmod(pos, slots)
            phase = start_block * block + slot * width
            if phase + width > row["deadline_us"] * rate // 1000:
                continue
            visits = {(b, slot) for b in range(start_block, blocks, stride)}
            if occupied.isdisjoint(visits):
                occupied.update(visits)
                offsets[row["id"] - 1] = phase
                break
        else:
            raise ValueError("construction failed (inconclusive)")
    return offsets


def check(case, record, summary):
    """Expand every occurrence and check the actual intervals, without a slot grid."""
    rate = case["kbps"] + 1
    width = {11: 135, 29: 160}[case["bits"]]
    rows = case["rows"]
    offsets = record["offsets"]
    if record["kbps"] != rate or len(offsets) != len(rows) or len(rows) != 61:
        raise ValueError("rate or offset count mismatch")
    horizon = math.lcm(*(r["period_ms"] for r in rows)) * rate
    starts, previous = [], {}
    for i, (r, phase) in enumerate(zip(rows, offsets), 1):
        if r["payload_bytes"] != 8 or r["id"] != i or type(phase) is not int:
            raise ValueError(f"invalid message or phase at row {i}")
        period, deadline = r["period_ms"] * rate, r["deadline_us"] * rate // 1000
        if not (0 <= phase and phase + width <= deadline <= period):
            raise ValueError(f"deadline violation at row {i}")
        group = period, deadline
        if phase < previous.get(group, 0):
            raise ValueError(f"ordering violation at row {i}")
        previous[group] = phase + width
        starts.extend(range(phase, horizon, period))
    starts.sort()
    if any(b - a < width for a, b in zip(starts, starts[1:] + [starts[0] + horizon])):
        raise ValueError("overlapping transmissions")
    if (int(summary["minimum_kbps"]) != rate or int(summary["bits"]) != case["bits"]
            or int(summary["kbps"]) != rate - 1 or summary["custom_status"] != "INFEASIBLE"
            or len(starts) * 1000 * rate != horizon * int(summary["events_per_second"])):
        raise ValueError("inconsistent summary")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generate", action="store_true", help="print new witnesses as JSON")
    args = parser.parse_args()
    with (PACKAGE / "summary.csv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if sorted(r["id"] for r in rows) != IDS:
        raise SystemExit("unexpected or duplicate summary IDs")
    data = {} if args.generate else json.loads((ROOT / "schedules.json").read_text(encoding="utf-8"))
    if not args.generate and sorted(data) != IDS:
        raise SystemExit("unexpected schedule IDs")
    for summary in rows:
        name = summary["id"]
        case = json.loads((PACKAGE / "cases" / f"{name}.json").read_text(encoding="utf-8"))
        if case["id"] != name:
            raise SystemExit(f"{name} input ID mismatch")
        if args.generate:
            rate = case["kbps"] + 1
            offsets = construct(case, rate, {11: 135, 29: 160}[case["bits"]])
            data[name] = {"kbps": rate, "offsets": offsets}
        try:
            check(case, data[name], summary)
        except ValueError as error:
            raise SystemExit(f"{name} check failed: {error}") from error
    if args.generate:
        print("{\n" + ",\n".join(f'  "{k}": {json.dumps(data[k])}' for k in IDS) + "\n}")
    else:
        print("20/20 new schedules verified at +1 kbit/s over a full hyperperiod.")


if __name__ == "__main__":
    main()
