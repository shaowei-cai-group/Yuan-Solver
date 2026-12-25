"""Run selected CP-SAT and COPT trials on unchanged, published test inputs."""
import argparse
import hashlib
import json
import math
import os
import platform
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from itertools import product
from pathlib import Path

from models import arr, build, mip

ROOT = Path(__file__).resolve().parent
IDS = [f"T{i:02d}" for i in range(1, 21)]


def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

def utc(): return datetime.now(timezone.utc).isoformat()

def store(p,d):
    with p.open('x') as f: json.dump(d,f,indent=2)

def solve(name,engine,mode,cpu,limit,out,positive):
    os.sched_setaffinity(0,{cpu})
    src=ROOT/'cases'/(name+'.json')
    c=json.loads(src.read_text())
    b=c['kbps']+positive
    jobs=arr(c,b)
    horizon=math.lcm(*(t for t,d,w in jobs))
    key=f'{name}-{engine}-{mode}'
    if engine=='cp':
        import ortools
        from ortools.sat.python import cp_model as cp
        version=ortools.__version__
    else:
        import coptpy as cp
        env=cp.Envr()
        version='.'.join(str(getattr(cp.COPT,'VERSION_'+k)) for k in ['MAJOR','MINOR','TECHNICAL'])
    meta=dict(id=name,engine=engine,mode=mode,cpu=cpu,threads=1,kbps=b,increment=positive,
              version=version,python=platform.python_version(),source_sha=sha(src),
              script_sha=sha(ROOT/'race.py'),limit_s=limit,start_utc=utc())
    clock=time.process_time()
    start=time.perf_counter()
    if engine=='cp':
        model,x=build(cp,jobs,horizon,mode)
        solver=cp.CpSolver()
        p=solver.parameters
        p.num_workers=1
        p.random_seed=42
        model_s=time.perf_counter()-start
        p.max_time_in_seconds=max(.001,limit-model_s)
        r=solver.solve(model)
        total=time.perf_counter()-start
        cpu_s=time.process_time()-clock
        status=solver.status_name(r)
        phase=[solver.value(v) for v in x] if status in ('FEASIBLE','OPTIMAL') else []
        meta.update(solver_s=solver.wall_time,branches=solver.num_branches,conflicts=solver.num_conflicts,
                    deterministic_time=solver.deterministic_time,seed=p.random_seed,symmetry_level=p.symmetry_level,
                    parameters=str(p),response=solver.response_stats(),
                    variables=len(model.proto.variables),constraints=len(model.proto.constraints))
        timeout=status=='UNKNOWN' and total>=limit*.999
    else:
        m,x=mip(cp,env,jobs,mode,key+'.log')
        model_s=time.perf_counter()-start
        m.setParam('TimeLimit',max(.001,limit-model_s))
        m.solve()
        total=time.perf_counter()-start
        cpu_s=time.process_time()-clock
        names={getattr(cp.COPT,s):s for s in ['TIMEOUT','INFEASIBLE','OPTIMAL','UNBOUNDED','INF_OR_UNB','INTERRUPTED']}
        status=names.get(m.status,'OTHER')
        phase=[round(v.x) for v in x] if m.HasMipSol else []
        meta.update(status_code=m.status,has_mip_sol=m.HasMipSol,solver_s=m.SolvingTime,
                    nodes=m.NodeCnt,variables=m.Cols,constraints=m.Rows,
                    parameters=dict(Threads=m.getParam('Threads'),TimeLimit=m.getParam('TimeLimit')))
        timeout=status=='TIMEOUT' and not phase and total>=limit*.999
    meta.update(status=status,timeout=timeout,wall_s=total,cpu_s=cpu_s,model_s=model_s,phase=phase)
    store(out/(key+'.json'),meta)
    print(key,status,round(total,4),flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="new output directory")
    parser.add_argument("--engine", choices=("cp", "copt", "both"), default="both")
    parser.add_argument("--mode", choices=("plain", "ordered", "both"), default="both")
    parser.add_argument("--case", choices=IDS, action="append", help="repeat to select multiple cases")
    parser.add_argument("--cp-python", default=sys.executable)
    parser.add_argument("--copt-python", default=sys.executable)
    parser.add_argument("--limit", type=float, default=300, help="seconds per query including model build")
    parser.add_argument("--cpus", help="comma-separated Linux CPU IDs, one query at a time per ID")
    parser.add_argument("--positive", action="store_true", help="optional test at 1 kbit/s above input")
    parser.add_argument("--job", nargs=4, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if not hasattr(os, "sched_setaffinity"):
        parser.error("CPU affinity requires Linux")
    if not math.isfinite(args.limit) or args.limit <= 0:
        parser.error("--limit must be positive")
    out = args.folder.resolve()
    engines = ["cp", "copt"] if args.engine == "both" else [args.engine]
    modes = ["plain", "ordered"] if args.mode == "both" else [args.mode]
    if args.job:
        name, engine, mode, cpu = args.job
        if name not in IDS or engine not in engines or mode not in modes:
            parser.error("Invalid task")
        solve(name, engine, mode, int(cpu), args.limit, out, int(args.positive))
        return
    allowed = os.sched_getaffinity(0)
    try:
        cpus = list(map(int, args.cpus.split(","))) if args.cpus else [min(allowed)]
    except ValueError:
        parser.error("Invalid CPU list")
    if len(cpus) != len(set(cpus)) or not set(cpus) <= allowed:
        parser.error("CPU IDs must be distinct and available")
    cases = list(dict.fromkeys(args.case or IDS))
    recorded = {row.split()[1]: row.split()[0] for row in (ROOT / "SHA256SUMS").read_text().splitlines()}
    for case in cases:
        path = f"cases/{case}.json"
        if sha(ROOT / path) != recorded[path]:
            parser.error(f"Input checksum mismatch for {path}")
    tasks = [(*job, cpus[i % len(cpus)]) for i, job in enumerate(product(cases, engines, modes))]
    if out.exists():
        parser.error("Output directory exists. Choose a new path to preserve previous runs.")
    out.mkdir(parents=True)
    store(out / "meta.json", dict(jobs=tasks, started=utc(), load=os.getloadavg(),
          limit_s=args.limit, increment=int(args.positive), script_sha=sha(ROOT / "race.py"),
          build_sha=sha(ROOT / "models.py")))
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")

    def batch(group):
        for name, engine, mode, cpu in group:
            exe = args.cp_python if engine == "cp" else args.copt_python
            if os.sep in exe:
                exe = os.path.abspath(os.path.expanduser(exe))
            command = [exe, "-B", str(ROOT / "race.py"), str(out), "--limit", str(args.limit),
                       "--job", name, engine, mode, str(cpu)]
            if args.positive:
                command.append("--positive")
            key = f"{name}-{engine}-{mode}"
            log = out / f"{key}.txt"
            with log.open("x") as stream:
                proc = subprocess.run(command, env=env, cwd=out, stdout=stream, stderr=subprocess.STDOUT)
            if proc.returncode or not (out / f"{key}.json").is_file():
                raise RuntimeError(f"Solver process failed. See {log}")
            print(log.read_text().splitlines()[-1], flush=True)

    workers = min(len(cpus), len(tasks))
    with ThreadPoolExecutor(workers) as pool:
        list(pool.map(batch, [tasks[k::workers] for k in range(workers)]))


if __name__ == "__main__":
    main()
