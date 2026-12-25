"""Verify the supplied files and recompute the reported timing statistics."""
import csv
import hashlib
import json
import math
from itertools import product
from pathlib import Path
from statistics import mean, median

ROOT = Path(__file__).resolve().parent
IDS = [f"T{i:02d}" for i in range(1, 21)]


def check(valid, message):
    if not valid:
        raise ValueError(message)


def read(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def rows(name):
    with (ROOT / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def stats(values):
    v = sorted(values)
    return dict(runs=len(v), median_ms=median(v) / 1e6, mean_ms=mean(v) / 1e6,
                p95_ms=v[math.ceil(.95 * len(v)) - 1] / 1e6,
                max_ms=max(v) / 1e6, le_2ms=sum(t <= 2_000_000 for t in v))


def main():
    files = {}
    for line in (ROOT / "SHA256SUMS").read_text().splitlines():
        expected, name = line.split(maxsplit=1)
        path = (ROOT / name).resolve()
        check(ROOT in path.parents and name not in files, name)
        check(hashlib.sha256(path.read_bytes()).hexdigest() == expected, name)
        files[name] = expected
    summary = {r["id"]: r for r in rows("summary.csv")}
    check(sorted(summary) == IDS, "Case coverage")
    for key in IDS:
        c = read(f"cases/{key}.json")
        check(c["id"] == key and len(c["rows"]) == 61 and c["kbps"] == int(summary[key]["kbps"]), key)
    meta = read("results/meta.json")
    logs = rows("solver-runs.csv")
    pending = set(product(IDS, ["cp", "copt"], ["plain", "ordered"]))
    for row in logs:
        name, engine, mode = row["id"], row["engine"], row["mode"]
        pending.remove((name, engine, mode))
        tag = f"{name}-{engine}-{mode}"
        run = read(f"results/{tag}.json")
        check(run["source_sha"] == row["source_sha"] == files[f"cases/{name}.json"], tag)
        check(run["script_sha"] == meta["script_sha"], tag)
        check(run["threads"] == 1 and run["limit_s"] == 300 and run["increment"] == 0, tag)
        check(run["status"] == row["status"] and run["timeout"] == (row["timeout"] == "True"), tag)
        check(run["wall_s"] == float(row["wall_s"]) == float(summary[name][f"{engine}_{mode}_wall_s"]), tag)
        check(run["kbps"] == int(summary[name]["kbps"]), tag)
        if run["timeout"]:
            check(run["wall_s"] >= 299.7 and run["status"] in ("UNKNOWN", "TIMEOUT"), tag)
            check(summary[name][f"{engine}_{mode}"] == "TIMEOUT", tag)
        if engine == "copt" and run["timeout"]:
            check("time limit reached" in (ROOT / f"results/{tag}.log").read_text(), tag)
    check(not pending, "Missing solver trials")
    metrics = read("metrics.json")
    count = 0
    for batch in ("solo", "parallel", "rebuilt"):
        data = rows(f"timing/{batch}/native.csv")
        pending = set(product(IDS, [0, 1], range(51)))
        groups = {(i, j): [] for i, j in product(IDS, [0, 1])}
        for row in data:
            name, inc, rep = row["id"], int(row["increment"]), int(row["rep"])
            pending.remove((name, inc, rep))
            check(int(row["status"]) == (1 if inc else -1) and int(row["total_ns"]) > 0, name)
            groups[name, inc].append(int(row["total_ns"]))
            count += 1
        check(not pending, "Missing timing records")
        for inc, result in enumerate(("unsat", "sat")):
            totals = stats([ns for name in IDS for ns in groups[name, inc]])
            check(totals == metrics[f"{batch}_{result}"], batch)
            if inc and batch != "solo":
                continue
            prefix = "sat" if inc else batch
            for key in IDS:
                for field, val in stats(groups[key, inc]).items():
                    check(val == float(summary[key][f"{prefix}_{field}"]), key)
    print(f"OK | {len(files)} file checksums | {len(IDS)} cases | {len(logs)} solver trials | {count} timing records")


if __name__ == "__main__":
    main()
