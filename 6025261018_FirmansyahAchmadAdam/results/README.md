# Research Results Summary

This folder contains the verified aggregate tables (`tables/`) and 300 DPI publication figures (`figures/`) summarizing **272 controlled experimental runs (32,640 frame decisions)** plus a 15-image YOLOv8 detector threshold calibration study.

## Key Empirical Findings

1. **Main 48-Run Unpinned Benchmark (`tables/main_48_aggregate.csv`, `tables/paired_permutation_tests.csv`, `figures/fig2_main_tradeoff.png`):**
   Under calibrated thresholds `{0.16, 0.19, 0.36}`, AITS-Edge transmits `36.2 +/- 1.9%` of frames (`320,587 +/- 16,893 B`, or `313.1 KB` per 120-frame run), reducing data volume by **80.4%** vs. Fixed (`1,598.4 KB`, `p = 0.0004`) and **74.0%** vs. Motion-Only (`1,202.9 KB`, `p = 0.0004`). Decision accuracy rises from `24.2%` (Fixed) and `86.1%` (Motion-Only) to **93.3 +/- 1.8%**. Under 512 kbps bandwidth throttling (`limited`), AITS-Edge reduces 95th-percentile RTT from `1,840.7 ms` (`30.0%` deadline misses in Motion-Only) to **575.6 ms** (`2.4%` misses).

2. **Closed-Loop Detection Feedback Ablation & Recall Trade-Off (`figures/fig3_ablation_singlecore.png`):**
   Disabling cloud feedback (`nofb`) drops event recall to `60.4%` (`50.0%` on Normal and Loss) and active-segment accuracy to `8.3%`. Re-enabling feedback raises event recall to **83.3%** (`+22.9 pp`, `p = 0.0172`) and active accuracy to `79.9%`. Motion-Only still holds higher aggregate recall (`100.0%`, `-16.7 pp` gap, `p = 0.00695`) at the cost of bursty 1280p uploads.

3. **1-Core CPU Pinned Benchmark & Threshold Sensitivity Split (`tables/pi_80_aggregate.csv`, `tables/pi_80_per_run.csv`, `figures/fig3_ablation_singlecore.png`):**
   Across 80 runs pinned via `--pin-cpu 1`, disaggregating by calibration date isolates 30 runs on Oct 28 (`{0.16, 0.19, 0.36}`, `321 KB` AITS-Edge) from 50 resumed runs on Nov 5 (`{0.15, 0.16, 0.18}`, `conf = 0.02`). While Nov 5 tuning achieves `100.0%` recall (`98.8%` pooled), shrinking the MEDIUM interval to `[0.16, 0.18)` pushes `29-35` frames/run (`mean 32.3`) into ~86 KB HIGH uploads, inflating 512 kbps payload to `3,028 KB` (`+89.4%` above Fixed 640p). Co-located 1-core execution also doubles inference time (`56.0 ms` -> `118.4 ms`) and raises Fixed Normal deadline misses to `54.7%`.

4. **Multi-Trace Stress Generalization & Negative Result (`tables/sparse_48_aggregate.csv`, `tables/dense_48_aggregate.csv`, `tables/dynamic_light_48_aggregate.csv`, `figures/fig4_multitrace.png`):**
   - `trace_sparse` (10.8% active): AITS-Edge reaches `89.5%` accuracy (`95.8%` Delay) and `100.0%` recall (`-14.8%` bytes vs. Fixed, `p = 0.0004`), while `nofb` falls to `75.0%` pooled recall (`50.0%` Delay/Loss).
   - `trace_dense` (50.8% active): Frequent transitions lower AITS-Edge recall to `80.6%` (`66.7-88.9%`) due to inter-segment feedback lag.
   - `trace_dynamic_light` (+/-12% sinusoidal brightness shift, **negative result**): Global luminance changes elevate grayscale pixel differencing, inflating AITS-Edge traffic to `72.4%` sent (`5.37 MB/run`) and lowering accuracy to `65.8%` (below Motion-Only `71.5%` and No-FB `78.9%`, `p = 0.0004`).

5. **YOLOv8 Frame-Level Detector Calibration (`tables/frame_level_eval_summary.csv`):**
   Lowering confidence threshold from `0.10` to `0.02` on 15 labeled test images (`IoU = 0.50`) raises detector recall from `26.7%` (4/15, `F1 = 42.1%`) to **86.7%** (13/15, `precision = 100.0%`, `F1 = 92.9%`).

## Files Inventory

### Tables (`tables/`)
- `main_48_aggregate.csv`: 48-run unpinned main benchmark means and standard deviations (4 arms x 4 networks).
- `paired_permutation_tests.csv`: Two-sided sign-flip permutation tests (20,000 resamples, N = 12 pairs).
- `pi_80_aggregate.csv`: 80-run 1-core CPU-pinned aggregate metrics.
- `pi_80_per_run.csv`: Per-run metrics for all 80 pinned runs (enabling Oct 28 vs. Nov 5 disaggregation).
- `sparse_48_aggregate.csv`: 48-run low-activity trace results.
- `dense_48_aggregate.csv`: 48-run high-activity trace results.
- `dynamic_light_48_aggregate.csv`: 48-run dynamic lighting negative-result trace metrics.
- `frame_level_eval_summary.csv`: YOLOv8 confidence threshold evaluation on 15 ground-truth images.

### Figures (`figures/`)
- `fig1_architecture.png`: Closed-loop AITS-Edge architecture with HTTP netem proxy and single-clock RTT timer.
- `fig2_main_tradeoff.png`: Main 48-run p95 RTT stability across network profiles and payload vs. accuracy Pareto plane.
- `fig3_ablation_singlecore.png`: Action tier shift (baseline vs. Nov 5 HIGH inflation) and feedback ablation across networks.
- `fig4_multitrace.png`: Cross-trace decision accuracy and communication volume across Sparse, Dense, and Dynamic Light traces.
