#!/usr/bin/env python3
"""Random on/off load schedules for scenario S8, which the paper does not report.
Prints shell assignments SCHED_<service>="t:rps,..." that scenarios.sh evaluates. The output is the same for the same seed.
Usage: python gen_chaos.py <seed>

Loadgen clock: 0-60 s warmup at base rate, scenario t=0 at 60 s, run ends at DUR=960.
Each service is a two-state Markov chain over 30 s segments: on -> on with p=0.7, off -> on with p=0.3, starting
off. 'on' uses the service's peak rate scaled by U(0.7, 1.3); 'off' uses its base rate. The last 120 s are all off
(cool-down, as in the other scenarios). Arrivals are Poisson (loadgen ARRIVAL=poisson, SEED=seed).
"""
import random
import sys

# SEG: length of one on/off segment (s). START, END: first and last second of the random part on the load generator's
# clock. DUR: length of the run (s); not used here, kept next to the other times for reference.
SEG, START, END, DUR = 30, 60, 840, 960
# service: (base rps, peak rps); archetypes and costs are the same as S7 (scenarios.sh)
SVC = {"A": (20, 150), "B": (50, 100), "C": (50, 100), "D": (20, 100), "E": (30, 150)}


def gen(seed):
    """Return {service letter: schedule string "t:rps,t:rps,..."} for the given integer seed.
    Times are seconds on the load generator's clock and rates are requests per second."""
    rng = random.Random(seed)
    out = {}
    for k, (base, peak) in SVC.items():
        # warm-up at the base rate, starting in the off state
        steps, on = [f"0:{base}"], False
        for t in range(START, END, SEG):
            # stay on with probability 0.7, switch on with probability 0.3
            on = rng.random() < (0.7 if on else 0.3)
            # an on segment uses the peak rate scaled by a uniform factor in [0.7, 1.3]
            r = round(peak * rng.uniform(0.7, 1.3)) if on else base
            steps.append(f"{t}:{r}")
        # cool-down at the base rate until the end of the run
        steps.append(f"{END}:{base}")
        out[k] = ",".join(steps)
    return out


if __name__ == "__main__":
    for k, v in gen(int(sys.argv[1])).items():
        print(f'SCHED_{k}="{v}"')
