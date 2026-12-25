# Source Code (`src/`)

Experiment code and analysis scripts of the paper. The stock VPA path experiment (RQ1) is in this folder, and the rule comparison (RQ2) is in `e1b/`.

## Folder Structure

```text
src/
├── requirements.txt       # Python packages of the analysis
├── run_arm.sh             # RQ1: one run of one actuation path
├── arbiter.py             # RQ1: logger of target, requested and applied CPU
├── analyze.py             # RQ1: per-run summary
├── fairness_e1.py         # RQ1: Jain's index per run
├── hostmon.py             # host and node CPU sampler used during runs
├── promdump.py            # export of a run's Prometheus series
├── manifests/             # priority classes, placeholder pod, RQ1 services, VPA 1.8.1, Linkerd PodMonitor
├── images/                # test service (cpusvc) and open-loop load generator (loadgen), in Go
├── logs/                  # console logs of the run scripts
├── paper/figures/         # make_paper_figures.py draws Fig. 2, 3 and 4
└── e1b/
    ├── policies.py        # the division rules
    ├── fairrec/           # custom VPA recommender, its image and deployment
    ├── arbiter_b.py       # logger of claims, targets and applied CPU
    ├── scenarios.sh       # load schedules of the scenarios
    ├── run_b.sh           # one run of one scenario and rule
    ├── run_h_*.sh, run_h2.sh, run_val.sh       # drivers of the run campaigns
    ├── manifests/         # service templates
    ├── analyze_h.py, analyze_h2.py, analyze_val.py     # per-run and per-tenant summaries
    ├── eda_build.py, eda_recovery.py                   # 10 s bins, need fit and headroom
    ├── rank_outcomes.py, explain_indices.py            # ranks, rank correlations, index values
    ├── slo_sweep.py, slo_invariance.py, rank_pctl.py   # other SLO values, p90 latency check
    ├── eda_model.py, predict_validation.py             # predictions written before the validation runs
    └── gen_chaos.py       # schedules of a scenario that the paper does not report
```

## Names in the Paper and in the Code

| Paper | Code |
|---|---|
| Static, Pro-rata, Max-min, Credit, DRF, First-come | `P1`, `P2`, `P3`, `P5`, `P6`, `P7` |
| Kubelet-only | arm `P3rec-kubelet` |
| Stock-VPA arm | `Uip` |
| Calibration, Overload, Near capacity | scenarios `H0`, `H1`, `H2` |
| Validation at load 0.90 and 1.00 | scenarios `V90`, `V100` |
| CPU limit equal to request | regime `cap` |
| Scheduled claim | demand `oracle` with `DEMAND_MARGIN=1.25` |
| Tenants a, b, c | services `svc-a`, `svc-b`, `svc-c` |
| Test node | kind node `mylab99-worker3` |

A suffix `rec`, as in `P2rec`, means that the rule runs inside the custom recommender. A run folder is named `<scenario>_<rule>-<regime>_<demand>_r<repetition>`.

## Prerequisites

- **Analysis:** Python 3 with the packages of `requirements.txt`, and about 600 MB of disk for the unpacked run logs. No cluster is needed.
- **Experiments:** Docker, kind with Kubernetes v1.37.0, VPA 1.8.1, metrics-server, kube-prometheus and Linkerd (versions in `../README.md`).

## Reproduce the Results

Run the commands from this folder, in this order. They take about a minute in total.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt

# Unpack the run logs into data/ and e1b/data/, and create the output folders.
for a in ../results/raw/*.tar.xz; do tar -xJf "$a"; done
mkdir -p figures e1b/eda

# RQ1, stock VPA path
python analyze.py                  # summary.csv
python fairness_e1.py              # fairness_e1.csv

# RQ2, rule comparison
cd e1b
python analyze_h.py                # calibration and Overload: summary_h_*.csv
python analyze_h2.py               # Near capacity: summary_h2_*.csv
python predict_validation.py       # eda/validation_predictions.csv
python analyze_val.py              # validation: summary_val_*.csv
python eda_build.py                # eda/bins10.csv
python eda_build.py --val          # eda/bins10_val.csv
python eda_recovery.py             # eda/recovery.csv
python rank_outcomes.py            # eda/outcome_ranks.csv, eda/outcome_rank_corr.csv
python explain_indices.py          # eda/index_explain.csv, eda/index_explain_corr.csv
python slo_sweep.py                # eda/slo_sweep_*.csv
python slo_invariance.py           # eda/slo_invariance.csv
python rank_pctl.py                # eda/pctl_*.csv
cd ..

# Figures
python paper/figures/make_paper_figures.py    # paper/figures/fig_*.pdf
```

The rebuilt tables correspond to the copies in `../results/tables/`, and the figures to those in `../results/figures/`.

## Run the Experiments

The run scripts were written for one testbed and name its nodes. Change the node names before a run on another cluster.

1. Create a kind cluster with one control-plane node and three workers. Label the test node `fairvpa/role=test`, taint it `fairvpa/test=true:NoSchedule`, and label the load generator's node `fairvpa/role=loadgen`.
2. Install metrics-server, kube-prometheus (namespace `monitoring`) and Linkerd with linkerd-viz.
3. Deploy VPA with `kubectl apply -k manifests/vpa-1.8.1`, then enable the `InPlace` feature gate and set the updater flags `--updater-interval=10s --min-replicas=1`.
4. Create the namespace `fairvpa` and apply `manifests/00-base.yaml`. The comments in that file say how to size the placeholder pod.
5. Build `images/cpusvc`, `images/loadgen` and `e1b/fairrec`, load them into the kind nodes under the tags that the manifests name, and apply `e1b/fairrec/deploy.yaml`.

```bash
./run_arm.sh inplace 1        # RQ1; arms: inplace, iporrecreate, arbiter
cd e1b
./run_h_matrix.sh aa          # calibration runs
./run_h_matrix.sh h1 1        # Overload, one repetition
./run_h2.sh                   # Near capacity
./run_val.sh                  # validation
```

One run takes about 16 minutes. The manifests in `manifests/vpa-1.8.1/` are unmodified upstream files under the Apache License 2.0 (see `../LICENSE`).
