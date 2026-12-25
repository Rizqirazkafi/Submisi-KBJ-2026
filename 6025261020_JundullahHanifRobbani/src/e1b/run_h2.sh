#!/usr/bin/env bash
# run_h2.sh: run the Near capacity experiment (scenario H2): 4 arms x 3 repetitions = 12 runs.
#
# Scenario H2: the real load is 0.95 x the 3000m budget; the demands with the margin of 1.25 sum to 1.19 x.
# Settings of every run: cap regime, oracle demand x 1.25, LATBETA=0 (latency factor off),
# RESOURCES=cpu,memory. The design was fixed before the runs.
# Arms:
#   P2rec, P3rec, P7rec   Pro-rata, Max-min, First-come   -> data/H2_<POL>-cap_oracle_r<rep>
#   kubelet               Kubelet-only                     -> data/H2_P3rec-kubelet_oracle_r<rep>
#                         The recommender budget is set to 100000m CPU and 100000 MiB memory, far above the
#                         node, so every demand passes through the rule unchanged and only the kubelet, which
#                         admits or defers each resize, limits the allocation.
# Order: the 12 (arm, repetition) pairs form one sequence, shuffled with the fixed seed 20261116.
# Safety: the script refuses to start if any output directory exists and aborts after 3 failed runs. On exit
# it sets the test node container back to CPU set 0-7 and a cap of 4.5 cores.
# Requires: the directory ../logs and a Python environment with pandas at ../.venv (for analyze_h2.py).
# To stop it: pkill -f run_h2.sh; pkill -f run_b.sh

# Treat unset variables as errors; run from this directory.
set -u
cd "$(dirname "$0")"

# LOG: log of this batch, with the start time in its name. say <message>: time-stamped message to the terminal
# and to $LOG.
LOG=../logs/run_h2_$(date +%m%d_%H%M).log
say(){ echo "$(date -Is) $*" | tee -a $LOG; }
# restore: reset the CPU set and the CPU cap of the test node container and log both values. Runs on exit.
restore(){ docker update --cpuset-cpus 0-7 --cpus 4.5 mylab99-worker3 >/dev/null; say "restored worker3: cpuset $(docker inspect -f '{{.HostConfig.CpusetCpus}}' mylab99-worker3), cpus $(docker inspect -f '{{.HostConfig.NanoCpus}}' mylab99-worker3 | awk '{print $1/1e9}')"; }
trap restore EXIT

# Build the 12 (arm, repetition) pairs and shuffle them with the fixed seed.
cells=(); for r in 1 2 3; do for a in P2rec P3rec P7rec kubelet; do cells+=("$a $r"); done; done
mapfile -t cells < <(printf '%s\n' "${cells[@]}" | python3 -c "import sys,random; l=sys.stdin.read().split('\n')[:-1]; random.Random(20261116).shuffle(l); print('\n'.join(l))")
# dir <arm> <rep>: output directory of a run.
dir(){ [ $1 = kubelet ] && echo data/H2_P3rec-kubelet_oracle_r$2 || echo data/H2_$1-cap_oracle_r$2; }
# Refuse to start if an output directory already exists (exit status 1).
for c in "${cells[@]}"; do set -- $c; [ -e $(dir $1 $2) ] && { say "ABORT: $(dir $1 $2) exists"; exit 1; }; done
say "H2 order: $(printf '%s; ' "${cells[@]}")"

# Main loop: one run_b.sh call per pair, with its output appended to $LOG.
# fails: number of failed runs so far. i: position of the current run in the sequence.
fails=0; i=0
for c in "${cells[@]}"; do
  set -- $c; arm=$1 rep=$2; i=$((i+1))
  say "START $i/12 $arm r$rep"
  # The Kubelet-only arm differs from the P3rec arm in the budget override and in the directory label (TAG).
  if [ $arm = kubelet ]; then
    BUDGET_M=100000 BUDGET_MEM_MI=100000 CPU_REGIME=cap TAG=kubelet DEMAND_MARGIN=1.25 LATBETA=0 RESOURCES=cpu,memory \
      ./run_b.sh H2 P3rec oracle $rep >> $LOG 2>&1 || { say "RUN FAILED $arm r$rep"; fails=$((fails+1)); }
  else
    CPU_REGIME=cap TAG=cap DEMAND_MARGIN=1.25 LATBETA=0 RESOURCES=cpu,memory \
      ./run_b.sh H2 $arm oracle $rep >> $LOG 2>&1 || { say "RUN FAILED $arm r$rep"; fails=$((fails+1)); }
  fi
  say "DONE $i/12 $arm r$rep -> $(dir $arm $rep)"
  # Abort after 3 failed runs (exit status 2).
  [ $fails -ge 3 ] && { say "ABORT: $fails failed runs"; exit 2; }
done
say "H2 DONE ($fails failed)"

# Summarise all H2 runs with analyze_h2.py.
../.venv/bin/python analyze_h2.py > ../logs/h2_analysis.txt 2>&1 && say "analysis -> logs/h2_analysis.txt"
