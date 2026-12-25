#!/usr/bin/env bash
# run_h_matrix.sh: run one batch of the rule comparison by calling run_b.sh once per run.
#
# Usage: e1b/run_h_matrix.sh aa           calibration: scenario H0, Max-min (P3rec), cap regime, repetitions 1-6
#        e1b/run_h_matrix.sh h1 <rep>     Overload (H1): 7 arms x 2 regimes = 14 runs, in an order shuffled with
#                                         seed <rep>. Arms: Uip, P1rec, P2rec, P3rec, P5rec, P6rec, P7rec.
#        e1b/run_h_matrix.sh ext <rep>    Overload (H1), cap regime only: P2rec, P3rec, P7rec and Uip, in an
#                                         order shuffled with seed <rep> (used for repetitions 4-6)
#
# Fixed for every run: oracle demand x DEMAND_MARGIN (default 1.25), LATBETA=0 (latency factor off),
# RESOURCES=cpu,memory. The regime is passed as TAG, so the output directories are
# data/<scenario>_<policy>-<regime>_oracle_r<rep>.
# CAP_WEIGHT (default 3.3 cores): physical CPU cap of the test node container during weight-regime runs;
# run_h_campaign.sh derives it from the calibration runs. Cap-regime runs leave the physical cap unchanged.
# Weight-regime H1 runs are skipped while the file SKIP_WEIGHT_H1 exists (see run_b.sh).
# Output on stdout: one START line per run, "RUN FAILED" after a run whose run_b.sh failed, and a final line
# "MATRIX DONE", which run_h_campaign.sh waits for.

# Run from this directory. MODE: batch type; REP: repetition (0 if absent); CAP_WEIGHT: see above.
cd "$(dirname "$0")"
MODE=$1; REP=${2:-0}; CAP_WEIGHT=${CAP_WEIGHT:-3.3}

# run <scenario> <policy> <regime> <rep>: one run_b.sh call with the fixed settings. In the weight regime the
# physical cap CAP_WEIGHT is passed as CAP_CPUS. A failed run is reported and the batch continues.
run(){  # sc pol regime rep
  local sc=$1 pol=$2 reg=$3 rep=$4 cap=""
  [ $reg = weight ] && cap=$CAP_WEIGHT
  echo "$(date -Is) START $sc $pol $reg r$rep"
  CPU_REGIME=$reg CAP_CPUS=$cap TAG=$reg DEMAND_MARGIN=${DEMAND_MARGIN:-1.25} LATBETA=0 RESOURCES=cpu,memory ./run_b.sh $sc $pol oracle $rep \
    || echo "$(date -Is) RUN FAILED $sc $pol $reg r$rep"
}

# Batches. The orders are shuffled with Python's random.Random(<rep>), so a batch order can be reproduced.
case $MODE in
  # calibration: six identical runs
  aa)  for r in 1 2 3 4 5 6; do run H0 P3rec cap $r; done;;
  # Overload: build the 14 (policy, regime) pairs, shuffle them, run them in that order
  h1)  cells=(); for reg in weight cap; do for p in Uip P1rec P2rec P3rec P5rec P6rec P7rec; do cells+=("$p $reg"); done; done
       mapfile -t cells < <(printf '%s\n' "${cells[@]}" | python3 -c "import sys,random; l=sys.stdin.read().split('\n')[:-1]; random.Random($REP).shuffle(l); print('\n'.join(l))")
       for c in "${cells[@]}"; do set -- $c; run H1 $1 $2 $REP; done;;
  # cap-regime extension: four arms, shuffled
  ext) cells=(P2rec P3rec P7rec Uip)
       mapfile -t cells < <(printf '%s\n' "${cells[@]}" | python3 -c "import sys,random; l=sys.stdin.read().split('\n')[:-1]; random.Random($REP).shuffle(l); print('\n'.join(l))")
       for p in "${cells[@]}"; do run H1 $p cap $REP; done;;
  *) echo "usage: $0 aa | h1 <rep> | ext <rep>"; exit 2;;
esac

# End marker for run_h_campaign.sh.
echo "$(date -Is) MATRIX DONE $MODE $REP"
