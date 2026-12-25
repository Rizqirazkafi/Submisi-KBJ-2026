#!/usr/bin/env bash
# run_h_campaign.sh: unattended driver of the Overload campaign. It is started while a calibration batch
# (run_h_matrix.sh aa) is running or finished, and then
#   1. waits until the calibration log $AALOG contains the line "MATRIX DONE"
#   2. measures the background CPU of the test node in the calibration runs: CPU of the node container minus
#      CPU of the service containers, averaged over t = 300-780 s and over the H0 runs (cores). The physical
#      cap for weight-regime runs then follows a rule that was fixed before the runs: CAP_WEIGHT = 3.3 cores
#      if the background lies in [0.2, 0.4] cores or could not be measured, otherwise 3.0 + background
#   3. runs analyze_h.py on the calibration runs                         -> ../logs/h_aa_analysis.txt
#   4. runs H1 repetitions 1-3 (14 runs each, order shuffled per repetition), then the cap-regime extension,
#      repetitions 4-6 (P2rec, P3rec, P7rec, Uip)
#   5. after each batch, aborts if at least 3 of the last 6 START / RUN FAILED lines of its log are failures;
#      at the end runs analyze_h.py on all H0 and H1 runs                -> ../logs/h_final_analysis.txt
# Input: AALOG, path of the calibration log (default ../logs/run_h_aa_1110_2105.log).
# The log messages of this script call the calibration batch "A/A".
# Requires: the directory ../logs, a Python environment with pandas at ../.venv, kubectl and docker.
# To stop it: pkill -f run_h_campaign.sh; pkill -f run_h_matrix.sh   (the run_b.sh in progress restores the
# CPU cap of the node container when it exits)

# Treat unset variables as errors; run from this directory.
set -u
cd "$(dirname "$0")"

# AALOG: calibration log to wait for. LOG: log of this campaign, with the start time in its name.
# PY: Python interpreter with pandas, used for step 2 and for the analysis steps.
AALOG=${AALOG:-../logs/run_h_aa_1110_2105.log}
LOG=../logs/run_h_campaign_$(date +%m%d_%H%M).log
PY=../.venv/bin/python

# say <message>: time-stamped message to the terminal and to $LOG.
# journal <message>: append a time-stamped progress line to the journal ../logs/campaign_journal.log.
say(){ echo "$(date -Is) $*" | tee -a $LOG; }
journal(){ echo "- $(date -Is) campaign: $*" >> ../logs/campaign_journal.log; }

# Step 1: wait for the calibration batch (polled every 30 s).
say "waiting for A/A ($AALOG)"
until grep -q 'MATRIX DONE' "$AALOG" 2>/dev/null; do sleep 30; done
say "A/A done"

# Step 2: background CPU of the test node. For every H0 run the embedded Python reads the load generator
# start from run.log, sums the CPU of the service containers ("app") in prom.csv, averages the sum over
# t = 300-780 s, and subtracts it from the mean CPU of the node container (host.csv, column worker3_cpu) in
# the same window. It prints the mean over the runs in cores and the number of runs, or "nan 0" if no run
# could be read.
BG=$($PY - <<'EOF' 2>/dev/null
import glob, re, pandas as pd
v = []
for d in sorted(glob.glob("data/H0_*_r*")):
    try:
        s = float(re.search(r"loadgen START (\d+)", open(d + "/run.log").read()).group(1))
        p = pd.read_csv(d + "/prom.csv"); p = p[(p.series == "pod_cpu_cores") & p.labels.str.contains("container=app")]
        p["t"] = p.t_unix - s - 60
        app = p[(p.t >= 300) & (p.t < 780)].groupby("t_unix").value.sum().mean()
        h = pd.read_csv(d + "/host.csv"); h["t"] = h.t_unix - s - 60
        v.append(h[(h.t >= 300) & (h.t < 780)].worker3_cpu.mean() - app)
    except Exception:
        pass
print(f"{sum(v)/len(v):.3f} {len(v)}" if v else "nan 0")
EOF
)
# Split the output into value and count, then apply the cap rule: 3.3 cores for a background in [0.2, 0.4]
# cores or NaN, otherwise 3.0 + background, rounded to 0.01.
read BGV BGN <<< "$BG"
CAP_WEIGHT=$(python3 -c "b=float('$BGV'); print(3.3 if b!=b or 0.2<=b<=0.4 else round(3.0+b,2))")
say "background ${BGV} CPU over ${BGN} A/A runs -> CAP_WEIGHT=${CAP_WEIGHT}"
journal "A/A finished; background ${BGV} CPU (n=${BGN}) -> weight-regime cap ${CAP_WEIGHT} (rule fixed before the runs)"

# Step 3: analysis of the calibration runs.
$PY analyze_h.py > ../logs/h_aa_analysis.txt 2>&1; say "A/A analysis -> logs/h_aa_analysis.txt"

# Step 4: batches. The variable fails is set here but not used; the failure guard is inside batch().
fails=0

# batch <mode> <rep>: run one run_h_matrix.sh batch with the chosen CAP_WEIGHT and append its output to $LOG.
batch(){  # mode rep
  local before after
  before=$(grep -c 'RUN FAILED' $LOG 2>/dev/null || true)
  CAP_WEIGHT=$CAP_WEIGHT ./run_h_matrix.sh "$1" "$2" 2>&1 | tee -a $LOG | grep -E 'START|FAILED|MATRIX' >/dev/null
  # Failure guard: abort if at least 3 of the last 6 START / RUN FAILED lines of the log are failures.
  if [ "$(grep -E ' START | RUN FAILED ' $LOG | tail -6 | grep -c 'RUN FAILED')" -ge 3 ]; then
    say "ABORT: 3 failed runs in the last batch window"; journal "ABORTED after repeated failures in $1 $2 (see $LOG)"; exit 1
  fi
}

# H1 repetitions 1-3 (all arms, both regimes), then the cap-regime extension, repetitions 4-6.
for r in 1 2 3; do say "H1 rep $r"; batch h1 $r; journal "H1 rep $r done"; done
for r in 4 5 6; do say "extension rep $r"; batch ext $r; journal "extension rep $r done"; done

# Step 5: analysis of all H0 and H1 runs.
$PY analyze_h.py > ../logs/h_final_analysis.txt 2>&1
say "CAMPAIGN DONE; analysis -> logs/h_final_analysis.txt"
journal "CAMPAIGN DONE (H1 reps 1-3 + extension 4-6); analysis logs/h_final_analysis.txt"
