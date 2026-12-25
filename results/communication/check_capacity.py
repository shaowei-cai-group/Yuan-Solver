"""Independent, post-hoc infeasibility check for the 20 nominal Volvo rates.

Use only the published cases. Assume synchronous releases, one non-preemptive
bus, equal frame widths w, and a fixed offset for each periodic message.
All times below are integer bit times, with deadlines rounded down.

Choose a 10 ms message with period P, deadline d and unknown offset a <= d-w.
Its starts a, a+P, ... cannot be crossed by any frame. For a cutoff D=qP+r:

* If r >= d, the starts split [0,D) into lengths a, q copies of P, and r-a.
  The two end pieces together hold at most floor(r/w) complete frames.
* If r = 0 and q >= 1, the end pieces a and P-a hold at most floor(P/w)
  frames in total, with q-1 full periods between them.

Either way at most q*floor(P/w)+floor(r/w) frames can finish by D. All frames
due by D must fit. One strict violation proves infeasibility. Failure to find
one is inconclusive. This checks neither higher rates nor historical timings.
"""

import json
from collections import Counter
from pathlib import Path


CASES = Path(__file__).resolve().parent / "volvo-hard20" / "cases"


def positive_int(value):
    return type(value) is int and value > 0


def certificate(case, name):
    if not isinstance(case, dict) or case.get("id") != name:
        raise ValueError("unexpected case ID")
    rate, bits, rows = case["kbps"], case["bits"], case["rows"]
    if not positive_int(rate) or type(bits) is not int or bits not in (11, 29):
        raise ValueError("unsupported rate or identifier width")
    if not isinstance(rows, list) or len(rows) != 61:
        raise ValueError("expected 61 messages")
    width = {11: 135, 29: 160}[bits]
    period = 10 * rate
    due = Counter()
    anchor_deadlines = []
    for index, row in enumerate(rows, start=1):
        if not isinstance(row, dict) or row.get("id") != index:
            raise ValueError(f"unexpected message ID at row {index}")
        ms, us = row["period_ms"], row["deadline_us"]
        if not positive_int(ms) or not positive_int(us) or row["payload_bytes"] != 8:
            raise ValueError(f"unsupported period, deadline or payload at row {index}")
        step, deadline = ms * rate, us * rate // 1000
        if not width <= deadline <= step:
            raise ValueError(f"invalid deadline at row {index}")
        if step == period:
            anchor_deadlines.append(deadline)
        # Any finite prefix suffices. Check deadlines in the first second.
        due.update(range(deadline, 1000 * rate + 1, step))
    if not anchor_deadlines:
        raise ValueError("missing 10 ms message")
    anchor = min(anchor_deadlines)
    demand = 0
    for cutoff, count in sorted(due.items()):
        demand += count
        q, r = divmod(cutoff, period)
        if r != 0 and r < anchor:
            continue
        capacity = q * (period // width) + r // width
        if demand > capacity:
            return rate, width, period, anchor, cutoff, demand, capacity
    raise ValueError("inconclusive, no capacity violation found")


def main():
    expected = {f"T{i:02d}" for i in range(1, 21)}
    if {path.stem for path in CASES.glob("*.json")} != expected:
        raise SystemExit(f"Expected T01.json through T20.json in {CASES}")
    print("ID   kbps    w      P      d        D   due   capacity")
    for name in sorted(expected):
        try:
            data = json.loads((CASES / f"{name}.json").read_text(encoding="utf-8"))
            rate, w, p, d, cutoff, demand, capacity = certificate(data, name)
        except (OSError, ValueError, KeyError, TypeError) as error:
            raise SystemExit(f"{name} check failed: {error}") from error
        print(f"{name}  {rate:4}  {w:3}  {p:5}  {d:5}  {cutoff:7}  {demand:4}   {capacity:8}")
    print("20/20 nominal rates proved infeasible (due > capacity).")


if __name__ == "__main__":
    main()
