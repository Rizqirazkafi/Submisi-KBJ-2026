# Where Do Unseen Attacks Go?

**A Leave-One-Family-Out Audit of Open-Set Intrusion Detection under Shortcut Control**

Code, configuration and per-run results for the paper by **Renaldy Junedy**
(Department of Informatics, Institut Teknologi Sepuluh Nopember, Surabaya, Indonesia).

> Status: manuscript submitted to *Computer Networks* (Elsevier).

---

## Abstract

Intrusion detection systems (IDS) are often credited with detecting zero
day attacks because an attack family hidden during training is still labelled
malicious at test time. Such a binary result does not show whether the
detector recognises the traffic as new, which is what an open-set detector
should do. This study audits the distinction with a family-level protocol:
each of 19 attack families in CICIDS-2017, CSE-CIC-IDS2018, UNSW-NB15
and the vehicular VeReMi dataset is held out in turn, suspected shortcut
features are removed in two steps, seven unknown-scores are compared at a
1% false-alarm rate set on validation normal traffic, and every claim is tested
across families rather than across random seeds. Three findings hold over 10
seeds, three feature sets and de-duplicated data. First, a binary detection
rate overstates the recognition of unseen families as unknown about fourfold:
with the Energy score, 61.7% of hidden-family traffic is called malicious but
only 14.4% is flagged as unknown (a gap of 47.4 percentage points), and
18 of 19 families are flagged less than half of the time. Second, hidden
attacks are mostly labelled as the most similar known class; the nearest
known class predicts the main destination in 12 of 19 families against about
3 expected by chance. Third, dependence on shortcut features differs sharply
between datasets and is almost entirely a VeReMi effect once duplicate rows
are removed. No alternative score is significantly better than Energy across
families, and a pre-specified test on 19 further units did not confirm the
best-looking alternative. These results hold for one classifier family and one
main operating point. The protocol, WHERE (Where Hidden attacks End
up: a REporting protocol), is released with code as a reporting standard for
unseen-attack claims.


## The WHERE protocol

**WHERE** = *Where Hidden attacks End up: a REporting protocol*. For every held-out attack family it reports:

1. **Detected (binary):** share of hidden traffic **not** labelled Normal.
2. **Flagged unknown:** share of hidden traffic labelled **Unknown**.
3. **Gap:** Detected − Flagged unknown, in percentage points. This is the share called malicious
   but assigned to a known attack class.
4. **Destinations:** where the rest goes (Normal, or which known attack class).

All claims are tested across attack families (19 units), not across seeds.

![WHERE protocol](figures/fig_protocol.png)

## Setup at a glance

| Item | Setting |
|---|---|
| Datasets | CICIDS-2017, CSE-CIC-IDS2018, UNSW-NB15, VeReMi (main); VeReMi Extension (out-of-sample test) |
| Held-out families | 19 (5 + 4 + 5 + 5), one at a time |
| Splits | 70/30 train/test, train split 80/20 fit/validation, stratified; VeReMi split by simulation run |
| Seeds | 10 reported (45–54); 42 for development, 43–44 for choosing pipeline variants (not reported) |
| Feature sets | **A** all features; **B** suspected shortcuts removed (main); **C** further protocol/geometry fields removed |
| Classifier | XGBoost, 100 trees; top 20% features by mean \|SHAP\| (all features for VeReMi) |
| Unknown-scores | MSP, Energy, Mahalanobis (features), Mahalanobis (logits), kNN, Isolation Forest, Shortcut-dropout |
| Operating point | τ = 99th percentile of the score on validation Normal rows (target: 1% false alarms) |
| Extra metrics | AUROC vs known attacks; ZD@5% (share flagged when 5% of known-attack rows are flagged) |
| Statistics | exact sign-flip tests over 19 units, bootstrap 95% CI over families, Holm correction |
| Robustness | de-duplicated data; pre-specified out-of-sample test on 19 new units |

Removed shortcut features per dataset:

| Dataset | Removed in Set B | Additionally removed in Set C |
|---|---|---|
| CICIDS-2017 / CSE-CIC-IDS2018 | Destination Port | initial forward and backward TCP window bytes |
| UNSW-NB15 | `sttl`, `dttl`, `ct_state_ttl` | protocol, service, state, TCP sequence and window fields |
| VeReMi | absolute claimed and receiver coordinates | receiver-dependent geometry (distance, relative speed, receiver speed) |

## Main results (Energy score, 1% false alarms, 10 seeds, mean over 19 families)

| Feature set | Detected (%) | Flagged unknown (%) | Gap (pp) [95% CI] |
|---|---|---|---|
| A (all features) | 61.0 | 14.9 | 46.1 [29.3, 63.1] |
| **B (shortcuts removed)** | **61.7** | **14.4** | **47.4 [30.1, 64.4]** |
| C (more removed) | 55.7 | 9.5 | 46.2 [29.3, 62.8] |
| B, de-duplicated | 61.5 | 15.4 | 46.1 [28.4, 63.6] |

- In Set B, 18 of 19 families have less than half of their traffic flagged unknown.
- Hidden traffic mostly goes to a similar known class, e.g. UNSW-NB15 DoS → Exploits (94.8%),
  CICIDS-2017 Bot → Normal (99.8%).
- The gap barely changes across feature sets, so it is not caused by shortcut features.
  A clear shortcut effect remains only for VeReMi after de-duplication.
- No alternative score is significantly better than Energy after Holm correction. The pre-specified
  test of Mahalanobis (logits) vs Energy passed on AUROC (+0.131, p = 0.046) but not on ZD@5%
  (+0.083, p = 0.169), so the criterion (both must pass) was not met.

See the paper for all tables, per-dataset results and the data-quality audit.


```
open-set-ids-audit/
├── README.md
├── requirements.txt
├── config.json                 # experiment settings (seeds, feature sets, fpr)
├── data/                       # NOT included: put the raw datasets here (see "Data")
├── src/
│   ├── run_experiments.py      # TODO: name of the main script that writes runs.csv
│   ├── check_leakage.py        # duplicates, label conflicts, test/hidden rows found in training
│   └── testC_final.py          # pre-specified out-of-sample test (Mahalanobis logits vs Energy)
├── analysis/
│   ├── gen_tables.py           # builds every LaTeX table in the paper from the result CSVs
│   ├── show_table2.py          # rebuilds Table 2 directly from runs.csv
│   └── validate_runs.py        # consistency checks on all runs*.csv files
├── figures/
│   ├── fig_protocol.py         # Figure 1 (protocol overview)
│   ├── fig_protocol.png        # Figure 1 as image, shown in this README
│   └── fig_where_hidden_goes.pdf
└── results/
    ├── runs*.csv               # one row per (seed, family, feature set, score, fpr)
    └── leak_*.csv              # data-quality checks per dataset
```

## Data

The datasets are **not** redistributed here. Download them from their original providers:

| Dataset | Source |
|---|---|
| CICIDS-2017 | Canadian Institute for Cybersecurity, University of New Brunswick: <https://www.unb.ca/cic/datasets/ids-2017.html> |
| CSE-CIC-IDS2018 | Canadian Institute for Cybersecurity: <https://www.unb.ca/cic/datasets/ids-2018.html> |
| UNSW-NB15 | UNSW Canberra: <https://research.unsw.edu.au/projects/unsw-nb15-dataset> |
| VeReMi | <https://veremi-dataset.github.io/> |
| VeReMi Extension | Zenodo, DOI [10.5281/zenodo.20090854](https://doi.org/10.5281/zenodo.20090854) |


## How to reproduce

https://github.com/wiesaharuna/shap-based_fs_smote. I just directly reproduce code what a paper Zawiyah Saharuna as a first author with title SHAVA: An open-source Python framework for interpretable intrusion 
detection in VANETs

```bash
# 1. Environment
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 2. Run the leave-one-family-out experiments (all datasets, Sets A/B/C, seeds 45-54)
python src/run_experiments.py --config config.json

# 3. Data-quality checks (Tables 9-10)
python src/check_leakage.py

# 4. Pre-specified out-of-sample test (Table 8)
python src/testC_final.py

# 5. Check all result files, then build tables and figures
python analysis/validate_runs.py results/runs*.csv
python analysis/gen_tables.py
python figures/fig_protocol.py
```

The full run takes several hours. Per-run results are included in `results/`, so steps 4–5 can be run
without repeating the experiments.

### Results file format

Each row of `runs*.csv` is one experiment. Important columns:

| Column | Meaning |
|---|---|
| `dataset`, `hidden`, `feature_set`, `seed` | which experiment |
| `arm` | unknown-score: `none` (MSP), `energy`, `maha`, `mahalogit`, `knn`, `iforest`, `shortcut_dropout` |
| `to_Normal`, `to_Unknown`, `to_<class>` | share of hidden-family rows sent to each destination |

Detected = 1 − `to_Normal`; Flagged unknown = `to_Unknown`; Gap = Detected − Flagged unknown.

## Citation


```bibtex
@unpublished{junedy2026where,
  author = {Junedy, Renaldy},
  title  = {Where Do Unseen Attacks Go? A Leave-One-Family-Out Audit of Open-Set
            Intrusion Detection under Shortcut Control},
  note   = {Manuscript submitted to Computer Networks},
  year   = {2026}
}
```

## LICENSE

  1. Source code (everything in src/ and results/): MIT License
  2. Paper (everything in paper/: article.tex, article.bib, article.docx,
     article.pdf and the figures): Creative Commons Attribution-NonCommercial-
     NoDerivatives 4.0 International (CC BY-NC-ND 4.0)

     [Uploading LICENSE…]()


## Acknowledgements

This work was supported by the Indonesia Endowment Fund for Education Agency (LPDP),
Ministry of Finance, Republic of Indonesia.
