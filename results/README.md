# Industrial scheduling benchmarks

These two studies are separate from the 2,513 competition and MIPLIB instances reported in the [project overview](../README.md).

| Study | Instances | Results and verification |
| --- | ---: | --- |
| [Periodic communication scheduling](communication/README.md) | 20 | [Results by instance](communication/volvo-hard20/summary.csv) · [Infeasibility check](communication/check_capacity.py) · [Schedules at the next integer rate](communication/schedules.json) |
| [Power system scheduling](energy/README.md) | 94 | [Results by model](energy/summary.csv) · [Record checks](energy/verify.py) · [Primal and dual checks](energy/check_certificates.cpp) |

Each communication instance is tested at its specified rate and again at 1 kbit/s above that rate. Each energy instance includes a mixed-integer model and its linear programming relaxation. We count each instance once across all settings and repeated runs.

Follow the links in the **Study** column for verification commands. The repository includes the communication inputs. To verify the energy results, you also need the separate [energy94-dataset-logs-proofs.zip](https://github.com/shaowei-cai-group/Yuan-Solver/releases/download/industrial-v1.0/energy94-dataset-logs-proofs.zip) archive, about 2 GB compressed or 10 GiB extracted.
