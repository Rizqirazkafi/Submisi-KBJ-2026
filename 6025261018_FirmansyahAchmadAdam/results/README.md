# Experimental Results

Summary of the 272 controlled runs (32,640 frame decisions) and 15-image YOLOv8 detector calibration stored under `tables/` and `figures/`.

## Summary of Measurements

1. **Main 48-Run Unpinned Benchmark (`tables/main_48_aggregate.csv`, `tables/paired_permutation_tests.csv`, `figures/fig2_main_tradeoff.png`):**
   With thresholds `{0.16, 0.19, 0.36}`, AITS-Edge sends `36.2 +/- 1.9%` of frames (`320,587 +/- 16,893 B`, or `313.1 KB` per 120-frame run), cutting payload by `80.4%` compared with Fixed (`1,598.4 KB`, `p = 0.0004`) and `74.0%` compared with Motion-Only (`1,202.9 KB`, `p = 0.0004`). Decision accuracy increases from `24.2%` (Fixed) and `86.1%` (Motion-Only) to `93.3 +/- 1.8%`. On the 512 kbps `limited` profile, 95th-percentile RTT drops from `1,840.7 ms` (`30.0%` deadline misses in Motion-Only) to `575.6 ms` (`2.4%` misses).

2. **Cloud Feedback Ablation and Recall Trade-Off (`figures/fig3_ablation_singlecore.png`):**
   Turning off cloud feedback (`nofb`) reduces event recall to `60.4%` (`50.0%` on Normal and Loss) and active accuracy to `8.3%`. Re-enabling feedback lifts event recall to `83.3%` (`+22.9 pp`, `p = 0.0172`) and active accuracy to `79.9%`. Motion-Only still reaches `100.0%` recall (`-16.7 pp` gap, `p = 0.00695`) because it sends ~12 HIGH 1280p frames per run.

3. **1-Core CPU Pinned Benchmark (`tables/pi_80_aggregate.csv`, `tables/pi_80_per_run.csv`, `figures/fig3_ablation_singlecore.png`):**
   Across 80 runs pinned with `--pin-cpu 1`, splitting by test date separates 30 runs from Oct 28 (`{0.16, 0.19, 0.36}`, `321 KB` AITS-Edge) from 50 runs on Nov 5 (`{0.15, 0.16, 0.18}`, `conf = 0.02`). Nov 5 tuning reaches `100.0%` recall (`98.8%` pooled), but shrinking the MEDIUM interval to `[0.16, 0.18)` pushes `29-35` frames/run (`mean 32.3`) into ~86 KB HIGH uploads, raising 512 kbps traffic to `3,028 KB` (`+89.4%` above Fixed 640p). Co-located 1-core execution also raises inference time from `56.0 ms` to `118.4 ms`, causing Fixed to miss `54.7%` of 1,000 ms deadlines on Normal.

4. **Multi-Trace Stress Tests (`tables/sparse_48_aggregate.csv`, `tables/dense_48_aggregate.csv`, `tables/dynamic_light_48_aggregate.csv`, `figures/fig4_multitrace.png`):**
   - `trace_sparse` (10.8% active): AITS-Edge gets `89.5%` accuracy (`95.8%` Delay) and `100.0%` recall (`-14.8%` bytes vs. Fixed, `p = 0.0004`); `nofb` drops to `75.0%` pooled recall (`50.0%` Delay and Loss).
   - `trace_dense` (50.8% active): Rapid event transitions reduce AITS-Edge recall to `80.6%` (`66.7-88.9%`).
   - `trace_dynamic_light` (+/-12% sinusoidal lighting oscillation, negative result): Global brightness changes trigger raw pixel differencing during idle periods, pushing AITS-Edge to `72.4%` sent (`5.37 MB/run`) and `65.8%` accuracy (below Motion-Only `71.5%` and No-FB `78.9%`, `p = 0.0004`).

5. **YOLOv8 Frame-Level Calibration (`tables/frame_level_eval_summary.csv`):**
   Changing `conf` from `0.10` to `0.02` on 15 labeled test images (`IoU = 0.50`) raises recall from `26.7%` (4/15, `F1 = 42.1%`) to `86.7%` (13/15, `precision = 100.0%`, `F1 = 92.9%`).

## Files

- `tables/main_48_aggregate.csv`: 48-run unpinned main benchmark means and standard deviations.
- `tables/paired_permutation_tests.csv`: Two-sided sign-flip permutation tests (20,000 resamples, N = 12 pairs).
- `tables/pi_80_aggregate.csv`: 80-run 1-core CPU-pinned aggregate metrics.
- `tables/pi_80_per_run.csv`: Per-run table for all 80 pinned runs.
- `tables/sparse_48_aggregate.csv`: 48-run sparse trace aggregate results.
- `tables/dense_48_aggregate.csv`: 48-run dense trace aggregate results.
- `tables/dynamic_light_48_aggregate.csv`: 48-run dynamic lighting aggregate results.
- `tables/frame_level_eval_summary.csv`: YOLOv8 confidence threshold evaluation on 15 ground-truth images.
- `figures/fig1_architecture.png` to `figures/fig4_multitrace.png`: 300 DPI figures matching the paper.
