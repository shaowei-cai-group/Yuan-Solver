"""Check Energy94 records and repeated outputs, then reproduce summary.csv."""

import argparse
import csv
import io
import json
import math
import statistics
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
IDS = [f"E{i:03d}" for i in range(1, 95)]
KINDS = ("mip", "lp")
RUNS = ("solve", "serial")


def require(ok, context):
    if not ok:
        raise ValueError(f"check failed for {context}")


def require_file(path):
    require(path.is_file() and path.stat().st_size > 0, path)


def check_witnesses(root, name, pair):
    # One binary64 per variable in the solution or per constraint in the dual.
    for ext, size in (("sol", pair["cols"]), ("dual", pair["rows"])):
        reference = root / f"proofs/solve/{name}.mip.{ext}"
        expected = reference.read_bytes()
        require(size > 0 and len(expected) == 8 * size, reference)
        for run in RUNS:
            for kind in KINDS:
                path = root / f"proofs/{run}/{name}.{kind}.{ext}"
                if path != reference:
                    require(path.read_bytes() == expected, path)


def record(path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_audit(root):
    with (root / "proofs/audit.csv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    index = {(r["id"], r["kind"]): r for r in rows}
    require(len(rows) == len(index) == 188, "unique audit entries")
    return index


def summarize(root):
    audit = read_audit(root)
    spans = {run: [] for run in RUNS}
    for run in RUNS:
        require_file(root / f"logs/{run}/solve-batch.log")
    require_file(root / "logs/original/original-batch.log")
    rows = []
    for name in IDS:
        pair = record(root / f"proofs/audit/{name}.json")
        require(pair["same_relaxation"] and pair["passed"], name)
        check_witnesses(root, name, pair)
        require_file(root / f"logs/original/{name}.log")
        original = record(root / f"logs/original/{name}.run.json")
        require((original["id"], original["kind"], original["limit_s"], original["status"])
                == (name, "lp", 5, "timeout"), f"{name} original LP")
        for kind in KINDS:
            key = f"{name}.{kind}"
            a = audit[name, kind]
            model = root / f"dataset/{kind}/{name}.mps"
            require_file(model)
            require(a["same_repeat"] == a["same_relaxation"] == a["passed"] == "True", key)
            require(pair[kind]["passed"] and all(float(a[k]) == v for k, v in pair[kind].items()
                                                 if k != "passed"), key)
            times = {}
            for run, intervals in spans.items():
                t = record(root / f"logs/{run}/{key}.timing.json")
                require((t["id"], t["kind"]) == (name, kind)
                        and Path(t["model"]).parts[-2:] == (kind, model.name), f"{run}/{key}")
                require(t["complete"] and math.isfinite(t["wall_s"]) and t["wall_s"] > 0, key)
                intervals.append(tuple(datetime.fromisoformat(t[k]) for k in ("started_at", "finished_at")))
                times[run] = t["wall_s"]
                log = record(root / f"logs/{run}/{key}.stdout")
                require(t["exit"] == 0 and not t["external_timeout"] and log["status"] == "certified", key)
                require(log["objective"] == float(a["objective"]), key)
                require(all(log[k] == pair[k] for k in ("rows", "cols", "nnz")), key)
                require(log["binaries"] == (pair["binaries"] if kind == "mip" else 0), key)
            rows.append(dict(id=name, kind=kind, rows=pair["rows"], cols=pair["cols"],
                             binaries=pair["binaries"] if kind == "mip" else 0,
                             objective=a["objective"], audit_lower_bound=a["lower_bound"],
                             audit_gap=a["gap"], audit_max_violation=a["violation"],
                             solve_wall_s=times["solve"], serial_wall_s=times["serial"]))
    for run, intervals in spans.items():
        peak = max(sum(start <= t < end for start, end in intervals) for t, _ in intervals)
        require(peak == (1 if run == "serial" else 47), f"{run} peak concurrency")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", nargs="?", type=Path, default=HERE / "energy94-dataset-logs-proofs")
    parser.add_argument("--csv", action="store_true", help="print the recomputed CSV instead of comparing it")
    args = parser.parse_args()
    root = args.directory.resolve()
    rows = summarize(root)
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    if args.csv:
        sys.stdout.write(out.getvalue())
        return
    require((HERE / "summary.csv").read_text(encoding="utf-8") == out.getvalue(), "summary.csv")
    print("Verified records for 94 MIP/LP pairs, repeated outputs and summary.csv.")
    for kind in KINDS:
        group = [row for row in rows if row["kind"] == kind]
        for run in RUNS:
            ms = [1000 * row[f"{run}_wall_s"] for row in group]
            print(f"{kind} {run} mean {statistics.mean(ms):.3f} ms, median {statistics.median(ms):.3f} ms")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError) as error:
        sys.exit(str(error))
