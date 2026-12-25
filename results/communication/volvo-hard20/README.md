# Periodic communication scheduling on 20 benchmark instances

This benchmark tests whether a shared bus can carry all scheduled messages at a fixed bit rate. The 20 synthetic stress tests derive from a single public Volvo Construction Equipment communication dataset. The team fixed the instances before running the general-purpose solvers. Results apply only to this model, these instances and the tested configurations.

## Files

- The [workbook](benchmark-20.xlsx) covers all 20 instances and 80 general-purpose solver runs.
- Machine-readable results include the [instance summary](summary.csv), [solver runs](solver-runs.csv) and [aggregate metrics](metrics.json).
- [cases](cases/) contains the original JSON inputs T01 through T20. [models.py](models.py) implements the two solver models, and [race.py](race.py) runs them.
- [results](results/) contains the JSON record and standard output for each run, plus COPT logs. CP-SAT statistics appear in the `response` field of each CP-SAT record. [results-run.txt](results-run.txt) lists the exit codes for the batch.
- [validation](validation/) contains separate checks by both solvers on fixed schedules and schedules with deliberate conflicts. These checks are excluded from the main benchmark.

## Results

| Solver (one thread, 300 s per instance) | Plain model timeouts | Ordered model timeouts |
| --- | ---: | ---: |
| OR-Tools CP-SAT 9.15.6755 | 20/20 | 20/20 |
| COPT 8.0.7 | 20/20 | 20/20 |

CP-SAT returned `UNKNOWN` and COPT returned `TIMEOUT`. The summary counts both as timeouts. Neither status establishes infeasibility.

The specialized program reported all 20 instances as infeasible at the supplied rates. The [independent verification guide](../README.md) gives infeasibility proofs at those rates and feasible schedules at 1 kbit/s above each rate.

## Verify the files and rerun the benchmark

Run the following command from this directory. It uses only the Python standard library to check file hashes and match inputs to run records.

```bash
python3 -B verify.py
```

Rerunning the solvers requires Linux. The original experiment used Python 3.13.12 on an AMD EPYC 9Y24. Use a separate Python environment if possible. COPT requires a valid local license. To run CP-SAT alone, install only `ortools==9.15.6755` and specify `--engine cp`. Choose a new output directory for each run.

```bash
python3 -m pip install -r requirements.txt
python3 -B race.py trial-t01 --case T01 --engine cp --mode ordered --limit 5
python3 -B race.py full-run --limit 300
```

The first `race.py` command checks the setup on T01. The second runs all 80 combinations of instance, solver and model variant. Runs are serial by default. If the solvers use separate environments, specify their interpreter paths with `--cp-python` and `--copt-python`.

| Option | Values and behavior |
| --- | --- |
| `--engine` | `cp`, `copt` or `both` (default) |
| `--mode` | `plain`, `ordered` or `both` (default) |
| `--case` | T01 through T20. Repeat to select multiple instances. Defaults to all. |
| `--cpus` | Comma-separated CPU IDs available on the host, e.g. `0,1,2,3`. Each CPU runs one task at a time. |
| `--limit` | Combined time limit in seconds for model construction and solving. Defaults to 300. |
| `--positive` | Increase each supplied rate by 1 kbit/s for a separate experiment. Off by default. |

The original experiment ran 80 single-threaded tasks concurrently on separate physical cores. CP-SAT used random seed 42. The `script_sha` and `build_sha` fields in the logs refer to the original scripts. Moving the modeling functions into `models.py` for this release changed the script hashes. Compare `source_sha` directly with the hash of the corresponding instance file.

## Inputs and models

Each instance has 61 periodic message types on one shared bus. The first frame of every type is released at time zero. Each type has a fixed transmission offset within its period. Every frame must finish by its relative deadline. Transmissions are nonpreemptive and cannot overlap. The model covers offline static scheduling and omits bus arbitration, queuing and retransmissions.

In each JSON file, `kbps` gives the test rate in kbit/s and `bits` gives the identifier length in bits. Each entry in `rows` identifies the message (`id`) and its sender (`sender`), period (`period_ms`), relative deadline (`deadline_us`) and payload size (`payload_bytes`). The models use integer bit times and round deadlines down. Each frame carries an 8-byte payload and occupies 135 bit times with a standard identifier or 160 with an extended identifier.

CP-SAT applies `NoOverlap` across one full hyperperiod. COPT uses pairwise modular constraints with integer variables. The `plain` variant leaves symmetry handling to the solver. The `ordered` variant also orders offsets by message ID for messages with identical periods, deadlines and frame widths. Each solver builds its model independently from the input, with no supplied schedule or assumed outcome.
