# Periodic communication scheduling · Volvo Hard20

[Benchmark index](../README.md) · [Experiment details](volvo-hard20/README.md) · [Results by instance](volvo-hard20/summary.csv) · [80 reference solver runs](volvo-hard20/solver-runs.csv)

## Verify the results

Run these commands from `results/communication/` with Python 3.9 or later. The checks use only the standard library.

```sh
python3 -B volvo-hard20/verify.py
python3 -B check_capacity.py
python3 -B check_schedules.py
```

| Check | What it verifies |
| --- | --- |
| [Package integrity](volvo-hard20/verify.py) | Verifies 240 file checksums and matches the 80 reference solver runs to the 20 inputs. |
| [Capacity bound](check_capacity.py) | Finds a deadline in each input by which more frames must finish than the bus can accommodate. |
| [Feasible schedules](check_schedules.py) | Reads [schedules.json](schedules.json) and checks deadlines, ordering within groups of identical messages, and non-overlap over a full hyperperiod, including the wraparound boundary. |

The `volvo-hard20/` directory contains the experimental files and their checksum manifest. The independent checks and schedules are stored alongside that directory. Run `python3 -B check_schedules.py --generate` to print newly constructed schedules. Each `offsets` array lists start offsets in bit times, in order of message IDs 1–61. These schedules were constructed independently after the experiment. The original program's schedules are unavailable.

## How the checks establish the minimum rate

The [model](volvo-hard20/models.py) releases all messages synchronously at time zero. Each message uses a fixed offset in every period. Frames cannot be interrupted or overlap. Within an instance, each frame occupies the same number of bit times, either 135 or 160. Relative deadlines are rounded down to whole bit times.

### Capacity at the specified rate

Choose a message with a 10 ms period. In bit times, let `P` denote its period, `d` its relative deadline, `a` its offset, and `w` the frame width. No other frame can straddle any of its start times `a, a + P, …`.

Consider a deadline `D = qP + r`, with `0 ≤ r < P`. The start times divide the interval from zero to `D` into full periods and two end segments.

- If `r ≥ d`, there are `q` full periods. The end segments have a combined length of `r`.
- If `r = 0` and `q ≥ 1`, there are `q − 1` full periods. The end segments have a combined length of `P`.

In either case, at most `q × floor(P/w) + floor(r/w)` frames can finish by `D`.

For example, in [T01](volvo-hard20/cases/T01.json) at 215 kbit/s, 120 frames must finish within 79 ms. The bus can fit at most `7 × floor(2150/135) + floor(1935/135) = 119` frames. No schedule can meet all deadlines at that rate.

### Feasibility at the next integer rate

At 1 kbit/s above the specified rate, the constructor divides each 10 ms block into equal-width slots. It places messages with a 10 ms period as late as their deadlines allow. It then processes the remaining messages in order of increasing period, choosing the earliest slot available for every repetition of each message. The checker examines the actual transmission intervals directly, so the check works independently of the slot grid.

### Why lower integer rates are infeasible

Suppose a schedule is feasible at a positive integer rate `b`. At any higher integer rate `b′`, multiply each offset by `b′/b` and round down. Periods remain integral in bit times. A gap of at least one frame width between consecutive starts remains at least that wide, and each transmission still meets its deadline.

Feasibility at any lower rate would therefore imply feasibility at the specified rate, contradicting the capacity bound. Together with the schedule at the next integer rate, this establishes the `minimum_kbps` value for each instance under this model.

## Reference runs and reproducibility

At the specified rates, CP-SAT 9.15.6755 and COPT 8.0.7 each ran two model configurations. CP-SAT returned `UNKNOWN` in all 40 runs. COPT returned `TIMEOUT` in all 40 runs. Neither status establishes infeasibility. The [experiment details](volvo-hard20/README.md) explain how to rerun the reference solvers on Linux.

The package omits the specialized program, the original fixed schedules, and the script that generated the inputs from the source case. The supplied files let readers check the conclusions for these 20 inputs. Reconstructing the selection process would require additional information.

### Reusing the COPT model

The COPT formulation in [models.py](volvo-hard20/models.py) has a boundary case for other inputs. When `(2*w - e) % g == 0`, the lower bound on the auxiliary integer variable is one too high. Here `w` is the frame width, `e` is the earlier-indexed message's deadline, and `g` is the greatest common divisor of the two periods. The general lower bound is `-((e + g - 2*w) // g)`. None of the 20 instances triggers this case at either tested rate. The archived model code is unchanged.
