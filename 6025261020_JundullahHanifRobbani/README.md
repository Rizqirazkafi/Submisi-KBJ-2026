# Allocation Fairness and Request Latency in In-Place Vertical Pod Autoscaling

- **Full name:** Jundullah Hanif Robbani
- **NRP:** 6025261020
- **Course:** Network Centric Computation (KBJ), Department of Informatics, Institut Teknologi Sepuluh Nopember (ITS)

## Abstract

In-place pod resize lets the Kubernetes Vertical Pod Autoscaler (VPA) change the CPU of running pods. When pods of equal priority grow on a full node, the kubelet admits each resize whole or defers it, and no component divides the remaining capacity. On a single-node testbed, for pods without CPU limits, the stock VPA path gave the first pod to grow at least 2.4 of 3 CPU during 10 minutes of equal demand in all 6 runs. With a custom VPA recommender we compared six division rules at a real load of 1.19, the tenants' total CPU need over the CPU budget, and three of them with kubelet-only admission at 0.95 (39 runs), and validated at 0.90 and 1.00 (8 indicative runs). We rank the rules by the share of requests answered within a service-level objective (SLO), and the ranking held for any SLO from 12 to 1999 ms. A tenant was answered in time only when its allocation covered its CPU need. Of 177 tenant-runs, every one allocated at least 1.042 times its fitted need answered at least 98% of requests in time once steady, and every one below 1.01 times its need at most 0.2%. Jain's index did not order the rules by outcome. The proportional (pro-rata) rule answered at least 77% of every tenant's requests in time at real loads 0.90 and 0.95, and under 0.3% at 1.00 and 1.19. The results come from one node and one synthetic service that neither sheds load nor cancels work.

## Keywords

Kubernetes, vertical autoscaling, in-place pod resize, fairness, fair division, SLO

## License scope

- **Source code (`src/`):** MIT License
- **Paper, figures, tables and run data (`paper/`, `results/`):** Creative Commons Attribution 4.0 International (CC BY 4.0)
- **Files from other projects:** the VPA manifests in `src/manifests/vpa-1.8.1/` (Apache License 2.0) and `paper/IEEEtran.cls`, `paper/IEEEtran.bst` (LPPL 1.3)

The file [LICENSE](./LICENSE) holds the terms.

## Contents

```text
6025261020_JundullahHanifRobbani/
├── README.md      this file
├── LICENSE        MIT (code), CC BY 4.0 (paper and results), notices for files from other projects
├── datasets.md    no external dataset; description of the run data produced by the study
├── paper/         article.tex, article.bib, article.pdf, figures/, IEEEtran.cls, IEEEtran.bst
├── src/           experiment code and analysis scripts (see src/README.md)
└── results/       tables, figures and raw run logs, with a short explanation (see results/README.md)
```

## Reproduce the results

The analysis needs no cluster. `src/README.md` lists the commands, in order: they unpack the raw logs from `results/raw/` (about 600 MB on disk), run the analysis scripts and redraw the figures. They take about a minute in total.

To rebuild the paper:

```bash
cd paper
pdflatex article && bibtex article && pdflatex article && pdflatex article
```

Running new experiments needs a Kubernetes cluster. `src/README.md` lists the set-up and the commands of the runs.

## Software versions

No container or environment file pins the whole set-up, so the versions used are listed here.

Analysis:

- Python 3.14.3
- numpy 2.5.4, pandas 3.1.0, matplotlib 3.11.2 (`src/requirements.txt`)
- TeX Live 2023 (pdfLaTeX, BibTeX), IEEEtran class V1.8b

Experiments:

- Host: Linux 6.19.6, cgroup v2, Docker 29.3.0
- Cluster: kind, Kubernetes v1.37.0, containerd 2.3.4, kubectl v1.34.5
- Vertical Pod Autoscaler 1.8.1 (upstream manifests in `src/manifests/vpa-1.8.1/`)
- Linkerd edge-26.9.3 (sidecar proxy)
- metrics-server and kube-prometheus (versions not recorded)
- Test service and load generator: Go 1.26.0 and Go 1.25.4 (`src/images/*/go.mod`)
- Custom recommender: Python 3.12 (`python:3.12-alpine`, `src/e1b/fairrec/Dockerfile`)
- Run scripts: Bash, Python 3
