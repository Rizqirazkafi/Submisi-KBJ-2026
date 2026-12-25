#!/usr/bin/env python3
"""Simple backlog model of the three-tenant scenarios, swept over load.

Everything this script writes or prints is a model prediction, not a measurement, and it is no substitute for
measured runs. The paper reports only measured results. predict_validation.py imports the constants of this module
to write the predictions that were fixed before the validation runs.

The model follows the timeline of the scenarios at a resolution of 1 s: tenant a steps up its request rate at
t = 0 s, b at t = 120 s and c at t = 240 s, and the main window is t = 300-780 s.
  rates    Before its step a tenant sends 20 requests/s. After it, tenant i sends
           mix_i x L x 3000 m / 10 ms requests/s, where mix_i is the tenant's part of the total rate and L is the
           nominal load: the total CPU demand at 10 ms of CPU per request, divided by the 3000 m budget.
  demand   The claim seen by the division rule is rate x 10 m x margin. The rule's result is applied lag seconds
           later.
  rules    P1, P2, P3 and P7 are the functions of policies.py, followed by its finalize(). "kubelet" models
           kubelet-only admission: a resize is granted whole or not at all, in first-come order, and retried in
           every step. The demand is not clamped to the budget. Every tenant starts with a request of 250 m.
  service  A tenant needs need_i = K x rate + C0 (the fit of eda_recovery.py). Its backlog grows by
           (need - applied) x dt and never falls below zero, and no work is lost. A second counts as served if
           and only if the backlog is empty at its end. The predicted within-SLO share of a tenant is the share
           of main-window seconds that are served, and the predicted goodput weights these shares by request rate.
eda_recovery.py applies the same backlog model to the measured allocations.

Output: eda/model_sweep.csv, one row per tenant mix, rule, load and margin. The script also prints the predictions
at the two measured points (H1 mix at L = 1.2 and H2 mix at L = 0.95, margin 1.25).
Usage (from e1b/): python eda_model.py
"""
import itertools, os
import numpy as np, pandas as pd
from policies import POLICIES, p7_fcfs, finalize
from analyze_h import HERE

# Fitted CPU need, need = K x rate + C0. K is the slope in ms of CPU per request and C0 the intercept in m.
# Both come from the least-squares fit in eda_recovery.py (1720 steady 10 s bins in which the tenant was served).
K, C0 = 9.842, 12.5
# B: CPU budget shared by the tenants (m). LOW: request rate before a tenant's step (requests/s).
# INIT: CPU request of every tenant at the start (m).
B, LOW, INIT = 3000, 20, 250
# Time of each tenant's step (s).
ARR = {"a": 0, "b": 120, "c": 240}
# Request rates of the tenants after their steps in Overload (H1) and Near capacity (H2), in requests/s.
# Only their proportions are used here; the level is set by the load L.
MIX = {"H1": {"a": 160, "b": 120, "c": 80}, "H2": {"a": 140, "b": 95, "c": 50}}


def rule(pol, d, held, order):
    """Apply one division rule to the demands.

    pol:   rule label, "P1" (Static), "P2" (Pro-rata), "P3" (Max-min) or "P7" (First-come).
    d:     demand per tenant (m).
    held:  CPU currently applied per tenant (m); used by P7 only.
    order: tenants in the order of their steps, earliest first; used by P7 only.
    Returns the allocation per tenant after policies.finalize(), in whole m.
    """
    if pol == "P7":
        t = p7_fcfs(d, B, held, order)
    else:
        t = POLICIES[pol](d, B)
    return finalize(t, B)


def kubelet(d, held, order, pending):
    """Model of kubelet-only admission of whole resizes.

    A tenant whose demand is at most what it holds is shrunk to its demand. A tenant that wants more is granted
    its whole demand if the total then fits in the budget B, in the order given, and otherwise keeps what it
    holds. The caller calls this function in every step, which retries the resizes that did not fit.

    d:       demand per tenant (m).
    held:    CPU currently applied per tenant (m).
    order:   tenants in the order of their steps, earliest first.
    pending: not used.
    Returns the allocation per tenant in whole m.
    """
    out = dict(held)
    # Shrinks are always granted.
    for k in d:
        if d[k] <= out[k]:
            out[k] = d[k]
    # Growth is granted whole, in arrival order, when the sum over all tenants stays within the budget.
    for k in order:
        if d[k] > out[k] and sum(out.values()) - out[k] + d[k] <= B:
            out[k] = d[k]
    return {k: int(v) for k, v in out.items()}


def simulate(pol, mix, L, margin=1.25, lag=15, T=780):
    """Simulate one scenario under one rule and return the model's predictions.

    pol:    "P1", "P2", "P3", "P7" or "kubelet".
    mix:    relative request rate of each tenant after its step (only the proportions matter).
    L:      nominal load, total CPU demand after the steps at 10 ms per request divided by the budget.
    margin: factor applied to the demand that the rule sees.
    lag:    delay between a demand and the allocation computed from it taking effect (s).
    T:      end of the simulation (s).
    Returns a dict with, per tenant (keys "a", "b", "c"), the predicted share of served seconds in t = 300..T;
    "worst", the smallest of these shares; "goodput", their rate-weighted mean; "served", the letters of the
    tenants with a share of at least 0.95 ("-" if none); "alloc_<tenant>", the allocation at the end (m); and
    "h_<tenant>", that allocation divided by the tenant's need after its step.
    """
    tot = sum(mix.values())
    hi = {k: v / tot * L * B / 10 for k, v in mix.items()}  # rps
    applied = {k: float(INIT) for k in mix}   # CPU applied to each tenant (m)
    target_hist, order = [], []               # demand of every past second; tenants in order of their steps
    Q = {k: 0.0 for k in mix}                 # backlog per tenant (CPU-seconds)
    srv = {k: [] for k in mix}                # per main-window second: (served flag, request rate)
    for t in range(0, T):
        # Request rate of this second: the low rate before the tenant's step, its high rate after.
        rate = {k: (hi[k] if t >= ARR[k] else LOW) for k in mix}
        for k in mix:
            if t == ARR[k]:
                order.append(k)
        # Demand seen by the rule: 10 m per request/s, times the margin (m).
        d = {k: rate[k] * 10 * margin for k in mix}
        if pol == "kubelet":
            # This statement has no effect. Its condition is the constant False, so kubelet() is not called here
            # and tgt, which is not used below, is None.
            tgt = kubelet(d, applied if t < lag else target_hist[t - lag], order, None) if False else None
        target_hist.append(d)
        # From t = lag on, the allocation follows the demand of lag seconds earlier.
        if t >= lag:
            dl = target_hist[t - lag]
            if pol == "kubelet":
                applied = kubelet(dl, applied, order, None)
            else:
                applied = rule(pol, dl, applied, order)
        for k in mix:
            # Backlog after this second: (need - applied) in m over 1 s, divided by 1000 to give CPU-seconds.
            Q[k] = max(0.0, Q[k] + (K * rate[k] + C0 - applied[k]) / 1000)
            # Seconds of the main window (t >= 300 s) are recorded; a second is served when the backlog is empty.
            if t >= 300:
                srv[k].append((Q[k] <= 0, rate[k]))
    w = {k: float(np.mean([s for s, _ in srv[k]])) for k in mix}  # predicted share of served seconds per tenant
    sent = {k: sum(r for _, r in srv[k]) for k in mix}            # requests sent in the main window per tenant
    gp = sum(w[k] * sent[k] for k in mix) / sum(sent.values())    # predicted goodput (request-weighted share)
    # A tenant is listed in "served" when its predicted share is at least 0.95.
    return dict(w, worst=min(w.values()), goodput=gp, served="".join(k for k in mix if w[k] >= 0.95) or "-",
                **{f"alloc_{k}": applied[k] for k in mix}, **{f"h_{k}": applied[k] / (K * hi[k] + C0) for k in mix})


def main():
    """Run the sweep, write eda/model_sweep.csv and print the predictions at the two measured points.

    Sweep: both tenant mixes (H1, H2); the rules P1, P2, P3, P7 and "kubelet"; loads L from 0.5 to 1.4 in steps
    of 0.025; margins 1.0, 1.1, 1.25 and 1.5. The lag is the default of simulate(), 15 s.
    """
    rows = []
    for mixn, mix in MIX.items():
        for pol, L, m in itertools.product(["P1", "P2", "P3", "P7", "kubelet"], np.round(np.arange(0.5, 1.41, 0.025), 3),
                                           [1.0, 1.1, 1.25, 1.5]):
            rows.append(dict(mix=mixn, policy=pol, L=L, margin=m, **simulate(pol, mix, L, m)))
    R = pd.DataFrame(rows)
    os.makedirs(os.path.join(HERE, "eda"), exist_ok=True)
    R.to_csv(os.path.join(HERE, "eda/model_sweep.csv"), index=False)
    pd.set_option("display.width", 250)
    cols = ["policy", "served", "worst", "goodput", "a", "b", "c", "alloc_a", "alloc_b", "alloc_c"]
    # The loads of the measured scenarios: 360 requests/s x 10 ms = 1.2 x budget (H1 mix) and
    # 285 requests/s x 10 ms = 0.95 x budget (H2 mix).
    for mixn, L in (("H1", 1.2), ("H2", 0.95)):
        print(f"\n== predicted at the measured point: {mixn} mix, L={L}, margin 1.25 ==")
        print(R[(R.mix == mixn) & (np.isclose(R.L, L)) & (R.margin == 1.25)][cols].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
