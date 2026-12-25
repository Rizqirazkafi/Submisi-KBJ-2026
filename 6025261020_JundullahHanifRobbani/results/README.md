# Results

This folder holds the figures, the tables behind the numbers of the paper, and the raw logs of all runs.

## Stock VPA Path (RQ1)

Two services, A and B, with the same priority and no CPU limit demanded 2 CPU each on a node with a 3 CPU request budget. A grew first. Medians over 6 runs:

- A held 2406 m and B 247 m on average during the 10 minutes of equal demand.
- B's resize stayed Deferred for 485 s of those 600 s.

## Comparison of Division Rules (RQ2)

Table IV of the paper. Three tenants (a, b, c) grew one after another, and a custom VPA recommender divided a 3000 m CPU budget by one of six rules, or left the decision to the kubelet. Outcome values are medians over runs at the 50 ms SLO.

| Scenario | Rule | Runs | Allocation a/b/c (m) | J(a) | J(a/d) | min h | Share a/b/c | Worst tenant | Goodput | Rank |
|---|---|---|---|---|---|---|---|---|---|---|
| Overload | First-come | 6 | 2000/750/250 | 0.65 | 0.78 | 0.31 | 1.00/0/0 | 0 | 0.443 | 1 |
| Overload | Static | 3 | 1000/1000/1000 | 1.00 | 0.92 | 0.63 | 0/0/1.00 | 0 | 0.222 | 2 |
| Overload | Max-min | 6 | 1000/1000/1000 | 1.00 | 0.92 | 0.63 | 0/0/1.00 | 0 | 0.222 | 2 |
| Overload | Credit | 3 | 1000/1000/1000 | 1.00 | 0.92 | 0.63 | 0/0/1.00 | 0 | 0.222 | 2 |
| Overload | DRF | 3 | 1202/797/1000 | 0.97 | 0.92 | 0.67 | 0/0/1.00 | 0 | 0.222 | 2 |
| Overload | Pro-rata | 6 | 1333/1000/666 | 0.93 | 1.00 | 0.83 | 0/0/0 | 0 | 0.000 | 3 |
| Near capacity | Pro-rata | 3 | 1473/1000/526 | 0.87 | 1.00 | 1.04 | 1.00/1.00/0.80 | 0.797 | 0.962 | 1 |
| Near capacity | First-come | 3 | 1750/1000/250 | 0.73 | 0.90 | 0.50 | 1.00/0.92/0 | 0 | 0.797 | 2 |
| Near capacity | Kubelet-only | 3 | 1750/250/625 | 0.65 | 0.80 | 0.26 | 1.00/0/1.00 | 0 | 0.666 | 3 |
| Near capacity | Max-min | 3 | 1187/1187/625 | 0.93 | 0.97 | 0.85 | 0/1.00/1.00 | 0 | 0.508 | 4 |
| Load 0.90 (validation) | Pro-rata | 2 | 1477/1000/522 | 0.87 | 1.00 | 1.10 | 1.00/1.00/0.99 | 0.988 | 0.996 | 1 |
| Load 0.90 (validation) | Max-min | 2 | 1287/1125/587 | 0.92 | 0.99 | 0.97 | 0/1.00/1.00 | 0 | 0.507 | 2 |
| Load 1.00 (validation) | Max-min | 2 | 1168/1168/662 | 0.95 | 0.97 | 0.80 | 0/1.00/1.00 | 0 | 0.509 | 1 |
| Load 1.00 (validation) | Pro-rata | 2 | 1470/1000/530 | 0.87 | 1.00 | 0.99 | 0/0/0 | 0 | 0.002 | 2 |

## Key Findings

1. The most equal allocations did not answer the most requests in time. In Overload, the rules with Jain's index 1.00 over CPU reached a goodput of 0.222, and first-come, with the lowest index, reached 0.443.
2. A tenant was answered in time only when its allocation covered its CPU need. Every tenant-run with headroom of at least 1.042 answered at least 98% of its requests in time once steady, and every one below 1.01 at most 0.2%.
3. Pro-rata gave every tenant a share of at least 0.77 at real loads 0.90 and 0.95, and almost none at 1.00 and 1.19.

## Files

- `figures/`: the three data figures of the paper (Fig. 2, 3 and 4), as PDF and PNG.
- `tables/rq1/`: `summary.csv` (one row per run of RQ1) and `fairness_e1.csv` (fairness values per run).
- `tables/rq2/`: `summary_h_*.csv` (calibration and Overload), `summary_h2_*.csv` (Near capacity) and `summary_val_*.csv` (validation), per run and per tenant.
- `tables/rq2/eda/`: derived tables: 10 s bins, need fit and headroom, ranks and rank correlations, shares at other SLO values, the p90 latency check.
- `raw/`: the raw run logs in three archives (see `../datasets.md`).

The commands in `../src/README.md` rebuild the tables and figures from `raw/`.
