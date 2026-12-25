# Datasets

## External datasets

None. The study uses no public or third-party dataset.

## Data produced by the study

All data are logs of runs on the author's own Kubernetes test cluster, with a synthetic service and a synthetic load. They contain no personal data. They are stored in this folder, so there is no external URL.

| Archive in `results/raw/` | Content | Size | Unpacked |
|---|---|---|---|
| `rq1_stock_vpa_runs.tar.xz` | Stock VPA path (RQ1): 6 runs | 7.3 MB | 49 MB, 66 files |
| `rq2_calibration_overload_runs.tar.xz` | Rule comparison (RQ2): 6 calibration runs, 41 Overload runs, 4 excluded calibration runs | 39.1 MB | 426 MB, 983 files |
| `rq2_nearcapacity_validation_runs.tar.xz` | Rule comparison (RQ2): 12 Near-capacity runs and 8 validation runs | 13.6 MB | 143 MB, 400 files |

One run folder holds the latency of every request sent (`latency.csv`), the claim, target and applied CPU of every service over time (`arbiter.csv`), the recommender's log and configuration, the CPU of the host and the node (`host.csv`), container metrics from Prometheus (`prom.csv`), the load schedule (`scenario.json`) and the cluster state and events.

The tables derived from these logs are in `results/tables/`. `src/README.md` gives the commands that unpack the archives and rebuild the tables.
