# Yuan-Solver

[Chinese overview](overview.zh-CN.md)

Yuan-Solver is a self-improving meta-solver that can **design algorithms while solving a problem**. A language model agent coordinates solvers for Boolean satisfiability (SAT), pseudo-Boolean satisfiability (PBS), and mixed-integer programming (MIP). After each batch of problems, the system adds reusable methods to a shared library and refines how the agent chooses and tests them.

In our evaluation, Yuan-Solver **solved all 2,513 distinct instances** across the 2024–2026 SAT Competition Main Track, both decision tracks of the 2024–2026 Pseudo-Boolean Competition, and the MIPLIB 2017 benchmark set.

## Benchmark results

| Benchmark | Solved / total | Solve rate | Time limit per instance | Threads |
| --- | ---: | ---: | ---: | ---: |
| SAT Main Track | 1,166 / 1,166 | 100% | 5,000 s | 1 |
| PBS linear decision (DEC-LIN) | 1,080 / 1,080 | 100% | 3,600 s | 1 |
| PBS nonlinear decision (DEC-NLC) | 27 / 27 | 100% | 3,600 s | 1 |
| [MIPLIB 2017][miplib] | 240 / 240 | 100% | 7,200 s | 12 |
| **Total** | **2,513 / 2,513** | **100%** | — | — |

We ran Yuan-Solver on AMD EPYC 9Y54 servers. Counting each instance once across years leaves 2,273 competition instances. Of these, **131 SAT instances and 87 PBS instances** went unsolved by every entrant in their track in at least one year. The PBS count includes both sequential and parallel entries.

<details>
<summary>Compare results by competition, track, and year</summary>

Each row counts the original competition set, including instances that appeared in other years. The organizers published the results for the SAT Main Track winners and the sequential PBS solvers that solved the most instances in each track. We evaluated Yuan-Solver separately.

| Track | Instances | Reference solver | Reference solved | Yuan-Solver solved |
| --- | ---: | --- | ---: | ---: |
| [SAT 2024][sat24] | 400 | Kissat-sc2024 | 306 | 400 |
| [SAT 2025][sat25] | 400 | AE-Kissat-MAB | 327 | 400 |
| [SAT 2026][sat26] | 400 | Satsuma-iter+Kissat | 276 | 400 |
| [PBS 2024 DEC-LIN][pb24] | 397 | Hybrid-CASHWMaxSATDisjCadSP+Exact | 312 | 397 |
| [PBS 2025 DEC-LIN][pb25] | 502 | SCIP-NaPS | 406 | 502 |
| [PBS 2026 DEC-LIN][pb26lin] | 492 | Local-PB | 399 | 492 |
| [PBS 2024 DEC-NLC][pb24] | 10 | FiberSCIP | 9 | 10 |
| [PBS 2025 DEC-NLC][pb25] | 10 | pb_picat | 9 | 10 |
| [PBS 2026 DEC-NLC][pb26] | 10 | scip-printemps | 8 | 10 |

Across the three editions, the SAT Main Track winners solved 909 of 1,200 entries (75.75%). The leading sequential PBS solvers solved 1,117 of 1,391 linear entries (80.30%) and 26 of 30 nonlinear entries (86.67%).

</details>

In the [published MIPLIB 2017 benchmark results][milp], the best-performing commercial solver [solved 225 of 240 instances][milp-results] (93.75%). In our evaluation, Yuan-Solver solved all 240 instances in the MIPLIB 2017 benchmark set (100%).

## How it works

1. **Design algorithms during search.** A built-in solver starts searching as soon as it receives the input. In parallel, the agent analyzes the constraints and the search log. It can call another solver or write and compile a program with specialized search and pruning rules. The system checks the result against the original constraints within the same time limit.
2. **Divide the work across solvers.** The agent selects methods from a shared library based on the mathematical structure of each subproblem. On the MIPLIB instance [`supportcase22`][case], a MIP solver found a feasible solution, giving an upper bound on the minimum. A parallel SAT solver that the system had refined over successive rounds then proved that no feasible solution had a lower objective value. The matching bounds established optimality.
3. **Recursive self-improvement (RSI).** After each batch, the system identifies slow search steps and investigates failed attempts. It generalizes successful algorithms for reuse and revises how the agent recognizes structure, designs algorithms, and verifies results. The update program can also revise its own code. Each new version must pass an independent evaluation before use.

[View the framework diagram in Chinese](yuan-solver-zh.png)

## Industrial applications

- **[Real-time communication in construction equipment](results/communication/README.md).** We built 20 scheduling instances from public data released by Volvo Construction Equipment. Under the fixed-phase model, all 20 are infeasible at the specified rate and feasible at 1 kbit/s above it.
- **[Power system scheduling](results/energy/README.md).** The 94 instances cover large-scale thermal unit commitment, coordinated scheduling of pumped-storage hydropower, and cross-regional optimization of hydropower resources. All 94 MIP instances and their LP relaxations passed independent numerical checks.

### Industrial Benchmarks and Results

| Benchmark | Instances | Results | Dataset | Verification |
| --- | ---: | --- | --- | --- |
| Communication Scheduling | 20 | [Results](./results/communication/volvo-hard20/summary.csv) | [Download ZIP](./results/communication/volvo-hard20.zip) | [Verify](./results/communication/README.md) |
| Power System Scheduling | 94 | [Results](./results/energy/summary.csv) | [Download ZIP](https://github.com/shaowei-cai-group/Yuan-Solver/releases/download/industrial-v1.0/energy94-dataset-logs-proofs.zip) | [Verify](./results/energy/README.md) |

See the [benchmark index](./results/README.md) for dataset contents and verification requirements.

## Team

Yuan-Solver is a collaboration between the [Institute of Software, Chinese Academy of Sciences](https://www.iscas.ac.cn/) (ISCAS) and [SeedMath](https://www.seedmath.com/).

The ISCAS team members, in author order, are Yiwen Sun, Yi Chu, Jiahao Zhou, and Shaowei Cai (team lead).

[sat24]: https://satcompetition.github.io/2024/results.html
[sat25]: https://satcompetition.github.io/2025/satcomp25slides.pdf#page=19
[sat26]: https://satcompetition.github.io/2026/downloads/satcomp26slides.pdf#page=18
[pb24]: https://www.cril.univ-artois.fr/PB24/results/ranking.php?idev=108
[pb25]: https://www.cril.univ-artois.fr/PB25/results/ranking.php?idev=115&wcLimit=3605
[pb26lin]: https://www.cril.univ-artois.fr/PB26/results/solver.php?idev=123&idsolver=3595
[pb26]: https://www.cril.univ-artois.fr/PB26/results/ranking.php?idev=123&par2=1
[miplib]: https://miplib.zib.de/download.html
[milp]: https://plato.asu.edu/ftp/milp.html
[milp-results]: https://plato.asu.edu/ftp/milp_tables/12threads.res
[case]: https://miplib.zib.de/instance_details_supportcase22.html
