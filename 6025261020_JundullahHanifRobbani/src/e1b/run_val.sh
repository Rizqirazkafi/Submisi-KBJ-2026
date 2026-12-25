#!/usr/bin/env bash
# run_val.sh: run the validation experiment: 2 scenarios x 2 rules x 2 repetitions = 8 runs.
#
# Scenarios V90 and V100: the tenant mix of H2 scaled to a nominal load of 0.90 and 1.00 x the 3000m budget.
# Settings of every run, the same as for H2: cap regime, oracle demand x 1.25, LATBETA=0 (latency factor off),
# RESOURCES=cpu,memory, test node container at a physical cap of 4.5 cores (the script does not set the cap at
# the start; it restores this value on exit).
# Arms: P2rec (Pro-rata) and P3rec (Max-min)   -> data/<V90|V100>_<POL>-cap_oracle_r<rep>
# Order: the 8 (scenario, arm, repetition) triples form one sequence, shuffled with the fixed seed 20261118.
# The design and the predictions that analyze_val.py compares with these runs were fixed before the runs.
# Safety: the script refuses to start if any output directory exists and aborts after 3 failed runs. On exit
# it sets the test node container back to CPU set 0-7 and a cap of 4.5 cores.
# DRYRUN=1 prints the order and the output directories and exits without touching the cluster.
# Requires: the directory ../logs and a Python environment with pandas at ../.venv (for analyze_val.py).
# To stop it: pkill -f run_val.sh; pkill -f run_b.sh

# Treat unset variables as errors; run from this directory.
set -u
cd "$(dirname "$0")"

# Build the 8 (scenario, arm, repetition) triples and shuffle them with the fixed seed.
cells=(); for r in 1 2; do for s in V90 V100; do for a in P2rec P3rec; do cells+=("$s $a $r"); done; done; done
mapfile -t cells < <(printf '%s\n' "${cells[@]}" | python3 -c "import sys,random; l=sys.stdin.read().split('\n')[:-1]; random.Random(20261118).shuffle(l); print('\n'.join(l))")
# dir <scenario> <arm> <rep>: output directory of a run.
dir(){ echo data/$1_$2-cap_oracle_r$3; }
# Dry run: list the order and the output directories (marking the ones that exist) and exit.
if [ "${DRYRUN:-0}" = 1 ]; then
  for c in "${cells[@]}"; do set -- $c; echo "$c -> $(dir $1 $2 $3) $([ -e $(dir $1 $2 $3) ] && echo EXISTS)"; done; exit 0
fi

# LOG: log of this batch, with the start time in its name. say <message>: time-stamped message to the terminal
# and to $LOG.
LOG=../logs/run_val_$(date +%m%d_%H%M).log
say(){ echo "$(date -Is) $*" | tee -a $LOG; }
# restore: reset the CPU set and the CPU cap of the test node container and log both values. Runs on exit.
restore(){ docker update --cpuset-cpus 0-7 --cpus 4.5 mylab99-worker3 >/dev/null; say "restored worker3: cpuset $(docker inspect -f '{{.HostConfig.CpusetCpus}}' mylab99-worker3), cpus $(docker inspect -f '{{.HostConfig.NanoCpus}}' mylab99-worker3 | awk '{print $1/1e9}')"; }
trap restore EXIT
# Refuse to start if an output directory already exists (exit status 1).
for c in "${cells[@]}"; do set -- $c; [ -e $(dir $1 $2 $3) ] && { say "ABORT: $(dir $1 $2 $3) exists"; exit 1; }; done
say "VAL order: $(printf '%s; ' "${cells[@]}")"

# Main loop: one run_b.sh call per triple, with its output appended to $LOG.
# fails: number of failed runs so far. i: position of the current run in the sequence.
fails=0; i=0
for c in "${cells[@]}"; do
  set -- $c; sc=$1 arm=$2 rep=$3; i=$((i+1))
  say "START $i/8 $sc $arm r$rep"
  CPU_REGIME=cap TAG=cap DEMAND_MARGIN=1.25 LATBETA=0 RESOURCES=cpu,memory \
    ./run_b.sh $sc $arm oracle $rep >> $LOG 2>&1 || { say "RUN FAILED $sc $arm r$rep"; fails=$((fails+1)); }
  say "DONE $i/8 $sc $arm r$rep -> $(dir $sc $arm $rep)"
  # Abort after 3 failed runs (exit status 2).
  [ $fails -ge 3 ] && { say "ABORT: $fails failed runs"; exit 2; }
done
say "VAL DONE ($fails failed)"

# Summarise all validation runs with analyze_val.py.
../.venv/bin/python analyze_val.py > ../logs/val_analysis.txt 2>&1 && say "analysis -> logs/val_analysis.txt"
