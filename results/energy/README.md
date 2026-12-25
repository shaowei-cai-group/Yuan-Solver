# Power system scheduling · Energy94

[Benchmark index](../README.md) · [Results by model](summary.csv) · [Record checker](verify.py) · [Numerical checker](check_certificates.cpp)

Energy94 contains 94 instances (E001–E094) covering large-scale thermal unit commitment, coordinated scheduling of pumped-storage hydropower, and cross-regional optimization of hydropower resources.

Each instance has a mixed-integer programming (MIP) model and its linear programming (LP) relaxation, for a total of 188 model files. **All 94 model pairs passed independent numerical checks.** For each pair, the same solution satisfies both models, including the MIP integrality constraints. Its objective value agrees with the lower bound computed from the LP dual vector within the tolerances given below.

The serial and concurrent runs produced byte-for-byte identical primal and dual vectors.

## Extract the archive and verify the records

The repository contains the results table and verification tools. Checking the solutions requires the separate archive [energy94-dataset-logs-proofs.zip](https://github.com/shaowei-cai-group/Yuan-Solver/releases/download/industrial-v1.0/energy94-dataset-logs-proofs.zip) (about 2 GB compressed and 10 GiB extracted).

The SHA-256 checksum of the ZIP file is `ff28a3495a16b08672c451ede1d0afcd5c2d079720ccf6a99c37c2da96839284`.

The public logs use archive-relative paths for models and outputs. Commands retain only the executable names. These changes remove server directory names while preserving the recorded results.

Once you have the archive, place it in `results/energy/` and run the following commands from that directory. Extract the files into a fresh directory to avoid mixing versions. If the directory below already exists, set `data` to an unused path.

```sh
data=energy94-dataset-logs-proofs
mkdir "$data" &&
  unzip -q energy94-dataset-logs-proofs.zip -d "$data" &&
  python3 -B verify.py "$data"
```

`verify.py` requires Python 3.9 or later and uses only the standard library. It checks that all required files are present, compares each model’s primal and dual vectors byte for byte across the two runs, and checks the audit records, run statuses and peak concurrency. It then rebuilds the results table and compares it with [summary.csv](summary.csv). To print the rebuilt table, run `python3 -B verify.py "$data" --csv`.

| Archive path | Contents |
| --- | --- |
| `dataset/{mip,lp}/E001.mps` | Two models for the same instance. The LP relaxes binary variables to the interval [0, 1]. |
| `logs/{solve,serial}/` | Logs and statuses for the concurrent and serial runs |
| `logs/original/` | A separate set of 94 LP attempts, all of which ended without a completed solve |
| `proofs/{solve,serial}/` | Primal solution vectors (`.sol`) and row dual vectors (`.dual`) |
| `proofs/audit.csv`, `proofs/audit/` | The original audit table by model and detailed audit records by instance |

## Independently verify the objective values

The checker requires a C++17 compiler. No commercial solver is needed. In the same terminal and directory, run the following commands to check E001 and then all 94 model pairs. The `$data` directory from the previous step contains `dataset/`, `logs/` and `proofs/`.

```sh
c++ -O2 -std=c++17 check_certificates.cpp -o check-energy
./check-energy "$data" E001
./check-energy "$data"
```

The checker reads the MPS files and the vectors in `proofs/solve/` directly, without consulting the original audit results. Each vector is a headerless sequence of little-endian IEEE 754 double-precision values, ordered by variable (`x1…xn`) for the primal solution and by row (`c1…cm`) for the dual vector. The parser supports only the model format and variable bounds used in this archive.

1. Compare the objective, constraint matrix, right-hand side and variable bounds in each pair. Verify that the LP relaxes the MIP integrality constraints.
2. Check the primal solution `x` against every row constraint, variable bound and binary integrality requirement. Recompute the minimization objective `z = cᵀx`.
3. Check the signs of the dual multipliers `y`. Use the bounds `0 ≤ x ≤ u` to compute `L = bᵀy + Σⱼ min(0, uⱼ(c − Aᵀy)ⱼ)`. This LP lower bound also applies to the corresponding MIP.

The checker uses an absolute feasibility tolerance of `1e-7` and requires the relative gap `|z − L| / max(1, |z|)` to be at most `1e-9`. The maximum row violation was approximately `4.44e-12`. Variable bound, integrality and dual sign violations were all zero.

The summary columns `audit_lower_bound` and `audit_gap` come from the original audit’s `lower_bound` and `gap` fields and include its roundoff margin. The largest recorded gap was approximately `1.465e-13`. Both the original audit and the independent checker use floating-point arithmetic.
