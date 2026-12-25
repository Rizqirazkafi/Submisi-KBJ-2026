# scenarios.sh: load scenarios for run_b.sh. This file is sourced, not executed.
#
# scenario <name> sets the shell variables that describe one scenario:
#   SVCS          service letters of the scenario (letter a is deployed as svc-a, and so on)
#   SCHED_<X>     step schedule of service X, "<second>:<requests/s>,...", on the load generator clock
#   DUR           length of the run on the load generator clock (s)
#   MEMLIM        memory limit of each service container (default 256Mi)
#   MEMBUDGET_MI  memory request budget of the managed services on the test node (MiB); run_b.sh enforces it
#                 with a memory placeholder pod. Empty (default): no memory budget.
#   ARRIVAL       request arrivals: fixed (default, constant gaps) or poisson
#   CTRL          timed control requests issued by the load generator (default: none)
# Per service X (the services read these with the v3 service template only):
#   BALLAST_X     memory held by the service (MiB, default 0)
#   COST_X        mean CPU time per request (ms, default 10)
#   SIGMA_X       lognormal sigma of the CPU time per request (default 0 = constant)
#   SLEEP_X       non-CPU wait per request (ms, default 0)
#   MEMKB_X       memory held per request in flight (kB, default 0)
#   DOWN_X        letter of a downstream service that is called once per request (default: none)
#   SLO_X         latency objective passed to the recommender (ms, default 500)
# An unknown name prints a message and returns status 2.
#
# Clocks: the load generator clock starts with the load generator. In the scenarios that the paper reports,
# the first 60 s are a warm-up at 20 requests/s per service (0.2 CPU). Analysis time t is the load generator
# clock minus 60 s. At 10 ms of CPU per request, 100 requests/s equal 1 CPU (1000m).
#
# The paper reports H1 (Overload), H2 (Near capacity), H0 (calibration) and V90 / V100 (validation).
# S1-S9 are further scenarios that the paper does not report; they are kept unchanged.

scenario() {
  # Defaults; a scenario below overrides what it needs.
  MEMLIM=256Mi; MEMBUDGET_MI=""; ARRIVAL=fixed; CTRL=""
  for X in A B C D E; do  # per-service archetype knobs (cpusvc v3); defaults = the original CPU-only service
    eval "BALLAST_$X=0 COST_$X=10 SIGMA_$X=0 SLEEP_$X=0 MEMKB_$X=0 DOWN_$X= SLO_$X=500"
  done
  case $1 in
  # ---- Scenarios of the rule comparison. Three tenants arrive one after another and grow in place on the test
  # node (CPU request budget 3000m). Tenant b holds 900 MiB of memory ballast. The memory budget is 1536 MiB
  # and the latency objective is 50 ms for every tenant.
  #
  # H1 (Overload): a steps to 160 requests/s (1.6 CPU) at 60 s, b to 120 requests/s (1.2 CPU) at 180 s and c to
  # 80 requests/s (0.8 CPU) at 300 s of the load generator clock, that is at t = 0, 120 and 240 s. All three
  # stay high until 840 s (t = 780 s). The real load of 3.6 CPU is 1.2 x the budget, so every division rule
  # leaves at least one tenant short.
  H1) SVCS="a b c"; SCHED_A="0:20,60:160,840:20"; SCHED_B="0:20,180:120,840:20"; SCHED_C="0:20,300:80,840:20"; DUR=960
      BALLAST_B=900; MEMLIM=3Gi; MEMBUDGET_MI=1536; SLO_A=50; SLO_B=50; SLO_C=50;;
  # H0 (calibration): the schedule of H1 under a separate name. Repeated with one rule, it gives the spread
  # between identical runs (noise floor).
  H0) SVCS="a b c"; SCHED_A="0:20,60:160,840:20"; SCHED_B="0:20,180:120,840:20"; SCHED_C="0:20,300:80,840:20"; DUR=960
      BALLAST_B=900; MEMLIM=3Gi; MEMBUDGET_MI=1536; SLO_A=50; SLO_B=50; SLO_C=50;;
  # H2 (Near capacity): H1 with lower rates. The real load is 1.40 + 0.95 + 0.50 = 2.85 CPU = 0.95 x the budget.
  # With the demand margin of 1.25 that the drivers use, the demands sum to 3562.5m = 1.19 x the budget: the
  # real load fits on the node, the demands with margin do not.
  H2) SVCS="a b c"; SCHED_A="0:20,60:140,840:20"; SCHED_B="0:20,180:95,840:20"; SCHED_C="0:20,300:50,840:20"; DUR=960
      BALLAST_B=900; MEMLIM=3Gi; MEMBUDGET_MI=1536; SLO_A=50; SLO_B=50; SLO_C=50;;
  # V90 / V100 (validation): the tenant mix of H2 scaled to a nominal load of 0.90 x the budget (270
  # requests/s) and 1.00 x the budget (300 requests/s). Only the rates differ from H2.
  V90) SVCS="a b c"; SCHED_A="0:20,60:133,840:20"; SCHED_B="0:20,180:90,840:20"; SCHED_C="0:20,300:47,840:20"; DUR=960
      BALLAST_B=900; MEMLIM=3Gi; MEMBUDGET_MI=1536; SLO_A=50; SLO_B=50; SLO_C=50;;
  V100) SVCS="a b c"; SCHED_A="0:20,60:147,840:20"; SCHED_B="0:20,180:100,840:20"; SCHED_C="0:20,300:53,840:20"; DUR=960
      BALLAST_B=900; MEMLIM=3Gi; MEMBUDGET_MI=1536; SLO_A=50; SLO_B=50; SLO_C=50;;

  # ---- Scenarios that the paper does not report.
  # S1: two services; A is high from 60 s, B from 240 s (the timeline of the status quo experiment).
  S1) SVCS="a b"; SCHED_A="0:20,60:200,840:20"; SCHED_B="0:20,240:200,840:20"; DUR=960;;
  # S2: A and B are high in turn (A 60-360 s, B from 360 s), then both are high from 660 s.
  S2) SVCS="a b"; SCHED_A="0:20,60:200,360:30,660:200,960:20"; SCHED_B="0:20,60:30,360:200,660:200,960:20"; DUR=1020;;
  # S3: three services with constant, unequal rates (200, 100 and 50 requests/s) from 60 s.
  S3) SVCS="a b c"; SCHED_A="0:20,60:200,960:20"; SCHED_B="0:20,60:100,960:20"; SCHED_C="0:20,60:50,960:20"; DUR=1020;;
  # S4: A is high from 60 s; B stays low and steps up late, at 540 s.
  S4) SVCS="a b"; SCHED_A="0:20,60:200,960:20"; SCHED_B="0:10,540:200,960:20"; DUR=1020;;
  # S5: A and B send alternating 60 s bursts; the bursts of B are shifted by 30 s.
  S5) SVCS="a b"; SCHED_A="0:20,60:200,120:20,180:200,240:20,300:200,360:20,420:200,480:20,540:200,600:20,660:200,720:20,780:200,840:20,900:200,960:20"; SCHED_B="0:20,90:200,150:20,210:200,270:20,330:200,390:20,450:200,510:20,570:200,630:20,690:200,750:20,810:200,870:20,930:200,960:20"; DUR=1020;;
  # S6 (for DRF): the timing of S1. A is CPU-dominant (2 CPU, no ballast), B is memory-dominant (1.5 CPU,
  # 1600 MiB ballast). Budgets 3000m CPU and 1536 MiB memory: both resources are oversubscribed, so DRF and
  # per-resource max-min give different divisions.
  S6) SVCS="a b"; SCHED_A="0:20,60:200,840:20"; SCHED_B="0:20,240:150,840:20"; DUR=960;
      BALLAST_B=1600; MEMLIM=3Gi; MEMBUDGET_MI=1536;;
  # S7 / S8: five service types on a CPU request budget of 3000m and a memory budget of 1408 MiB, with the
  # node container capped at 4.5 CPU. The peak offered CPU of S7 is about 3.35 CPU, above the budget.
  #   a  CPU-bound            10 ms of CPU per request
  #   b  memory-bound cache   2 ms per request, 900 MiB ballast; also the downstream of e
  #   c  I/O-bound            1 ms of CPU + 700 ms of wait per request, so its latency exceeds the default
  #                           500 ms objective whatever its CPU allocation
  #   d  heavy-tailed         8 ms mean CPU per request with lognormal sigma 1, and 1 MiB held per request in
  #                           flight, so its memory grows with its queue
  #   e  front end            3 ms per request + one call to b (the demand of b includes the rate of e)
  # S7 uses staggered arrivals with fixed gaps. S8 takes its schedules from a helper script gen_chaos.py
  # (seeded on/off rates), uses Poisson arrivals, and resizes the ballast of b at 480 s and 780 s.
  S7|S8) SVCS="a b c d e"; DUR=960; MEMLIM=3Gi; MEMBUDGET_MI=1408
      COST_B=2; BALLAST_B=900; COST_C=1; SLEEP_C=700; COST_D=8; SIGMA_D=1; MEMKB_D=1024; COST_E=3; DOWN_E=b
      if [ $1 = S7 ]; then  # zoo: staggered entry, fixed arrivals
        SCHED_A="0:20,60:150,660:20"; SCHED_B="0:50,60:100"; SCHED_C="0:50,120:100"
        SCHED_D="0:20,240:100,840:20"; SCHED_E="0:30,300:150,840:30"
      else                  # chaos: seeded on/off Markov rates, Poisson arrivals, b's ballast grows then shrinks
        eval "$(python3 gen_chaos.py ${REP:-1})"; ARRIVAL=poisson
        CTRL="480>http://svc-b.fairvpa:8080/ballast?mi=1300|780>http://svc-b.fairvpa:8080/ballast?mi=600"
      fi;;
  # S9 (call chain): a CPU-heavy service a (240 requests/s at 10 ms, 2.4 CPU) next to a front end e (150
  # requests/s from 180 s, 2 ms per request + one call to b) whose latency depends on its downstream b (4 ms per
  # request, 50 requests/s of its own). It tests whether a latency-driven rule raises the demand of the caller
  # (e) when the bottleneck is the callee (b).
  S9) SVCS="a b e"; DUR=960; MEMLIM=512Mi
      COST_B=4; COST_E=2; DOWN_E=b
      SCHED_A="0:20,60:240,840:20"; SCHED_B="0:20,60:50,840:20"; SCHED_E="0:20,180:150,840:20";;
  # Unknown scenario name.
  *) echo "unknown scenario $1"; return 2;;
  esac
}
