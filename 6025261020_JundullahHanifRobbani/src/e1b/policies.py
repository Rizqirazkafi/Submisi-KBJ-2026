"""Division rules for CPU and memory among pods that share one node.

Every rule is a pure function. It takes the claim of each tenant (called "demand" in the code and in
the logs) and the budget to divide, and returns the share of each tenant. The rules keep no state: the
credit balances of the credit rule and the arrival order of the first-come rule are held by the caller.
The module is imported by fairrec/fair_recommender.py (the in-cluster recommender) and by arbiter_b.py
(the external controller and logger).

Units: CPU in millicores (m), memory in mebibytes (Mi). Tenants are identified by string keys.

Rule labels used in the code and in the data, with the names used in the paper:
  P1  Static      equal cap B/n per tenant
  P2  Pro-rata    every claim scaled by the same factor when the claims exceed the budget
  P3  Max-min     water-filling on the claims
  P4  (no paper name) strict priority order; not among the rules compared in the paper
  P5  Credit      weighted max-min, with weights taken from a per-tenant credit balance
  P6  DRF         Dominant Resource Fairness over CPU and memory jointly
  P7  First-come  incumbents keep what they hold, growth requests are served in arrival order

Single-resource rules (P1 to P5, P7) take {tenant: claim} and a scalar budget. The multi-resource layer
(allocate, finalize_multi, p6_drf) takes {tenant: {resource: claim}} and {resource: budget}.
"""

# Smallest CPU target ever written for a tenant, in millicores. finalize() and finalize_multi() raise
# any smaller share to this value.
FLOOR_M = 50


# ---------------- single-resource rules ----------------
def p1_static(d, B):
    """Static rule (P1): cap every claim at an equal share of the budget.

    Args:
        d: {tenant: claim}, in the unit of the resource (m for CPU, Mi for memory).
        B: budget to divide, in the same unit.
    Returns:
        {tenant: min(claim, B / n)} with n the number of tenants. Budget left unused by tenants whose
        claim is below the cap is not given to the others.
    """
    cap = B / len(d)  # equal share per tenant
    return {k: min(v, cap) for k, v in d.items()}


def p2_proportional(d, B):
    """Pro-rata rule (P2): scale all claims by the same factor when their sum exceeds the budget.

    a_i = d_i * B / sum(d) when sum(d) > B. Otherwise every tenant receives its claim unchanged.

    Args:
        d: {tenant: claim}, in the unit of the resource.
        B: budget to divide, in the same unit.
    Returns:
        {tenant: share} as floats.

    Relation to KOSMOS. This function reproduces only the division step of the KOSMOS contention
    manager, the function proportional() in pkg/pod-autoscaler/pkg/contention-manager/logic.go
    (lines 24 to 27 at commit 3acc49a):
    https://github.com/deib-polimi/kosmos/blob/3acc49a3b0ca362324d5472359910235f21fd3d1/pkg/pod-autoscaler/pkg/contention-manager/logic.go#L24
    The rule is taken from that source code. The KOSMOS paper (ICSOC 2021) does not state the rule; it
    only says that the contention manager keeps allocations within node capacity.

    Parts of KOSMOS that are not reproduced here:
      - the clamp of the desired allocation to the SLA minimum and maximum,
      - the budget defined as node capacity minus untracked and non-Guaranteed pods,
      - integer truncation without a floor (finalize() applies the floor FLOOR_M instead),
      - the reset of the PI controller state,
      - the horizontal scale-out component (CONT).
    Results for P2 therefore describe this division rule in isolation, not KOSMOS as a system.
    """
    s = sum(d.values())  # total claim
    if s <= B:  # no contention: every claim is granted in full
        return dict(d)
    return {k: B * v / s for k, v in d.items()}


def p3_maxmin(d, B):
    """Max-min rule (P3): water-filling on the claims.

    The budget is split equally among the tenants not yet served. Every tenant whose claim is at most
    that equal share receives its claim in full and leaves; the budget it does not need is split again
    among the others. When no remaining claim fits, the remaining tenants each receive the current
    equal share. If the claims sum to at most B, every tenant receives its claim.

    Args:
        d: {tenant: claim}, in the unit of the resource.
        B: budget to divide, in the same unit.
    Returns:
        {tenant: share} as floats.
    """
    # out: shares decided so far; left: budget not yet assigned; rem: tenants not yet served
    out, left, rem = {}, B, dict(d)
    while rem:
        share = left / len(rem)  # equal split of the unassigned budget
        small = {k: v for k, v in rem.items() if v <= share}  # claims that fit within the equal split
        if not small:
            # every remaining claim exceeds the equal split: all of them receive the split
            for k in rem:
                out[k] = share
            break
        for k, v in small.items():
            out[k] = v
            left -= v
            del rem[k]
    return out


def p4_priority(d, B, prio):
    """Priority rule (P4): serve tenants in priority order.

    Emulates resize preemption in the style of KEP-5836. The highest priority level is served first, up
    to its claims. Lower levels receive what is left, so they are the ones that shrink. Tenants of the
    same level share by max-min (p3_maxmin) when their claims exceed what is left for that level.
    Not among the rules compared in the paper.

    Args:
        d: {tenant: claim}, in the unit of the resource.
        B: budget to divide, in the same unit.
        prio: {tenant: integer priority}, higher is more important. Tenants not listed have priority 0.
    Returns:
        {tenant: share} as floats.
    """
    out, left = {}, B
    for pr in sorted(set(prio.get(k, 0) for k in d), reverse=True):  # priority levels, highest first
        grp = {k: v for k, v in d.items() if prio.get(k, 0) == pr}  # claims of this level
        alloc = p3_maxmin(grp, left) if sum(grp.values()) > left else dict(grp)
        out.update(alloc)
        left = max(0.0, left - sum(alloc.values()))
    return out


def p5_credit(d, B, credits, alpha):
    """Credit rule (P5): weighted max-min, with weights taken from a credit balance per tenant.

    Weighted water-filling with weight_i = max(0.1, 1 + alpha * credit_i). The lower bound 0.1 keeps
    every weight positive. With all credits at zero the weights are equal and the result is that of
    p3_maxmin. The balances are updated by the caller with update_credits() before each call.

    The rule is inspired by Karma (OSDI 2023, Algorithm 1) but it is not that algorithm. Differences:
      - no guaranteed share (Karma's alpha * f),
      - no credit earned for budget left idle or donated: update_credits() counts
        min(claim, fair share) - applied, which is 0 for an idle tenant whose small claim is met,
      - no free credits per quantum,
      - soft weights instead of a strict order by highest credit first.
    The argument `alpha` here is a gain from credit to weight, not Karma's guaranteed-share fraction.

    Args:
        d: {tenant: claim}, in the unit of the resource.
        B: budget to divide, in the same unit.
        credits: {tenant: credit}, dimensionless, in fair-share-minutes (see update_credits). Tenants
            not listed have credit 0.
        alpha: gain from credit to weight (dimensionless).
    Returns:
        {tenant: share} as floats.
    """
    w = {k: max(0.1, 1 + alpha * credits.get(k, 0.0)) for k in d}  # weight per tenant
    # out: shares decided so far; left: budget not yet assigned; rem: tenants not yet served
    out, left, rem = {}, B, dict(d)
    while rem:
        tw = sum(w[k] for k in rem)  # total weight of the tenants not yet served
        share = {k: left * w[k] / tw for k in rem}  # weighted split of the unassigned budget
        small = {k: v for k, v in rem.items() if v <= share[k]}  # claims that fit within their split
        if not small:
            # every remaining claim exceeds its weighted split: all of them receive the split
            out.update(share)
            break
        for k, v in small.items():
            out[k] = v
            left -= v
            del rem[k]
    return out


def update_credits(credits, d, alloc, B, dt, cap=5.0):
    """Update the credit balances of the credit rule (P5) in place.

    credit_i += (min(d_i, fair) - alloc_i) / fair * dt / 60, with fair = B / n. A tenant gains credit
    while it is held below min(claim, fair share) and spends credit while it holds more than that.
    One unit of credit equals one fair share withheld for one minute.

    Args:
        credits: {tenant: credit}, modified in place. Missing tenants start at 0.
        d: {tenant: claim}, in the unit of the resource.
        alloc: {tenant: amount currently applied}, in the same unit. Missing tenants count as 0.
        B: budget, in the same unit.
        dt: time since the previous update, in seconds.
        cap: bound on the balance; credits are clamped to [-cap, cap] (fair-share-minutes).
    Returns:
        None.
    """
    fair = B / len(d)  # equal share of the budget
    for k in d:
        c = credits.get(k, 0.0) + (min(d[k], fair) - alloc.get(k, 0.0)) / fair * dt / 60
        credits[k] = max(-cap, min(cap, c))


def p7_fcfs(d, B, held, order):
    """First-come rule (P7): incumbents keep what they hold, growth is granted in arrival order.

    A baseline defined for this study: greedy partial fill in order of arrival. It is not a Kubernetes
    mechanism. The kubelet grants or defers a resize as a whole (KEP-1287) and makes no partial grants.
    P7 is the first-come counterpart of P2, which divides in proportion to the claims.

    Steps:
      1. Every tenant keeps min(claim, amount it already holds). A shrink is therefore always granted.
      2. If the kept amounts alone exceed the budget (the budget became smaller), they are scaled down
         pro rata (p2_proportional) and nothing else is granted.
      3. Otherwise the rest of the budget goes to the growth requests in arrival order. Each request
         takes as much of its missing claim as is left.

    Args:
        d: {tenant: claim}, in the unit of the resource.
        B: budget to divide, in the same unit.
        held: {tenant: amount currently applied}, in the same unit. None or a missing key counts as 0.
        order: list of tenant keys with a pending growth request, earliest first. Tenants not in the
            list are served after those in it, in key order.
    Returns:
        {tenant: share} as floats.
    """
    keep = {k: min(v, max(0.0, held.get(k) or 0.0)) for k, v in d.items()}  # step 1
    tot = sum(keep.values())
    if tot > B:  # step 2
        return p2_proportional(keep, B)
    out, left = dict(keep), B - tot
    # step 3: listed tenants by position in `order`, then the unlisted ones; ties broken by key
    for k in sorted(d, key=lambda k: (order.index(k) if k in order else len(order), k)):
        g = min(d[k] - keep[k], left)  # growth granted to this tenant
        if g > 0:
            out[k] += g
            left -= g
    return out


# Single-resource rules whose only arguments are the claims and the budget, by label.
POLICIES = {"P1": p1_static, "P2": p2_proportional, "P3": p3_maxmin}


def finalize(t, B):
    """Turn the output of a single-resource rule into CPU targets that can be written.

    Each share is truncated to an integer number of millicores and raised to FLOOR_M if it is smaller.
    If the floor makes the sum exceed the budget, the excess is subtracted from the largest target.

    Args:
        t: {tenant: share in m} (floats).
        B: budget in m (integer).
    Returns:
        {tenant: target in m} (integers).
    """
    t = {k: max(FLOOR_M, int(v)) for k, v in t.items()}
    over = sum(t.values()) - B
    if over > 0:  # take the excess from the largest
        k = max(t, key=t.get)
        t[k] -= over
    return t


# ---------------- multi-resource layer ----------------
# Claims and budgets are given per resource: d = {svc: {"cpu": m, "memory": Mi}}, B = {"cpu": m, "memory": Mi}.
# With resources == ["cpu"] every rule below reduces exactly to its single-resource version above.

# Smallest memory target ever written for a tenant, in mebibytes.
MEM_FLOOR_MI = 64
# Floor per resource, in the unit of the resource (cpu: m, memory: Mi).
FLOORS = {"cpu": FLOOR_M, "memory": MEM_FLOOR_MI}


def p6_drf(d, B):
    """DRF rule (P6): Dominant Resource Fairness with claims as caps.

    Follows the continuous progressive filling of Dominant Resource Fairness (NSDI 2011, Appendix A),
    unweighted. The dominant share of a tenant is its largest claim relative to the managed budget B,
    not relative to node capacity. The proofs of DRF assume uncapped demand, so its properties are not
    proven for this version, in which a tenant stops at its claim.

    The allocation of each tenant grows along its own claim vector, a_i = lambda_i * d_i with
    lambda_i <= 1, and the dominant shares s_i = lambda_i * max_r(d_ir / B_r) are raised together.
    A tenant stops when its claim is met (lambda_i = 1) or when a resource it uses is exhausted. The
    other tenants keep filling.

    Args:
        d: {tenant: {resource: claim}} (cpu in m, memory in Mi).
        B: {resource: budget}, in the same units. Its keys define the resources considered.
    Returns:
        {tenant: {resource: share}} as floats. A tenant whose claims are all zero receives zero.
    """
    res = list(B)
    # dominant share of each tenant at its full claim (dimensionless fraction of the budget)
    dom = {k: max((d[k][r] / B[r]) if B[r] > 0 else 0.0 for r in res) for k in d}
    out = {k: {r: 0.0 for r in res} for k in d}
    active = {k for k in d if dom[k] > 0}  # tenants still filling
    used = {r: 0.0 for r in res}  # amount of each resource assigned so far
    s = 0.0  # common dominant share reached by all active tenants
    while active:
        # rate at which each resource is consumed per unit increase of the common dominant share
        rate = {r: sum(d[k][r] / dom[k] for k in active) for r in res}
        # distance in dominant share to the next event: a tenant reaches its claim ("cap") ...
        steps = [(dom[k] - s, ("cap", k)) for k in active]
        # ... or a resource is exhausted ("sat")
        steps += [((B[r] - used[r]) / rate[r], ("sat", r)) for r in res if rate[r] > 0]
        ds, (kind, who) = min(steps, key=lambda x: x[0])
        ds = max(0.0, ds)  # the common share never moves backwards
        s += ds
        for r in res:
            used[r] += rate[r] * ds
        for k in active:
            for r in res:
                out[k][r] = s * d[k][r] / dom[k]
        if kind == "cap":
            # tenants whose claim is now met (1e-9: tolerance on the dominant share)
            done = {k for k in active if dom[k] - s <= 1e-9}
        else:
            # tenants that use the exhausted resource cannot grow further
            done = {k for k in active if d[k][who] > 0}
        active -= done
    return out


def allocate(policy, d, B, prio=None, credits=None, alpha=1.0, held=None, order=None):
    """Apply one rule to claims over several resources.

    P6 (DRF) treats the resources jointly. Every other rule is applied to each resource independently.

    Args:
        policy: rule label, "P1" to "P7".
        d: {tenant: {resource: claim}} (cpu in m, memory in Mi).
        B: {resource: budget}, in the same units. Its keys define the resources considered.
        prio: {tenant: priority} for P4.
        credits: {resource: {tenant: credit}} for P5, one balance per resource. A missing resource
            entry is created. Required when policy is "P5".
        alpha: gain from credit to weight for P5.
        held: {tenant: {resource: amount currently applied}} for P7.
        order: {resource: [tenant keys, earliest growth request first]} for P7.
    Returns:
        {tenant: {resource: share}} as floats, before floor and rounding (see finalize_multi).
    """
    res = list(B)
    if policy == "P6":
        return p6_drf(d, B)
    per = {}  # resource -> {tenant: share}
    for r in res:
        dr = {k: d[k][r] for k in d}  # claims for this resource only
        if policy == "P7":
            per[r] = p7_fcfs(dr, B[r], {k: (held or {}).get(k, {}).get(r) for k in d}, (order or {}).get(r, []))
        elif policy == "P4":
            per[r] = p4_priority(dr, B[r], prio or {})
        elif policy == "P5":
            per[r] = p5_credit(dr, B[r], credits.setdefault(r, {}), alpha)
        else:
            per[r] = POLICIES[policy](dr, B[r])
    return {k: {r: per[r][k] for r in res} for k in d}


def finalize_multi(t, B):
    """Turn the output of allocate() into targets that can be written, per resource.

    For each resource, every share is truncated to an integer and raised to the floor of that resource
    (FLOORS) if it is smaller. If the floor makes the sum exceed the budget, the excess is subtracted
    from the largest target of that resource.

    Args:
        t: {tenant: {resource: share}} (floats; cpu in m, memory in Mi).
        B: {resource: budget}, in the same units.
    Returns:
        {tenant: {resource: target}} as integers.
    """
    out = {k: {} for k in t}
    for r in B:
        fl = FLOORS.get(r, 0)
        col = {k: max(fl, int(t[k][r])) for k in t}  # targets of all tenants for this resource
        over = sum(col.values()) - int(B[r])
        if over > 0:  # take the excess from the largest
            k = max(col, key=col.get)
            col[k] -= over
        for k in t:
            out[k][r] = col[k]
    return out


def latency_factor(p90_ms, slo_ms, beta, cap):
    """Multiplier applied to a CPU claim when the measured latency exceeds the SLO.

    factor = 1 + beta * max(0, p90 / SLO - 1), clamped to [1, cap].

    Latency is not a divisible resource, so it cannot be a dimension of DRF. It enters every rule
    through the claim instead. A service whose CPU usage is bounded by its current share cannot show a
    usage-based claim above that share, while its latency rises; the factor raises its claim in that
    case. With beta <= 0 the factor is switched off and the function returns 1.

    Args:
        p90_ms: 90th percentile of the response latency in ms, or None when there is no latency data.
        slo_ms: latency objective in ms.
        beta: gain (dimensionless). 0 or less disables the factor.
        cap: upper bound of the factor (dimensionless).
    Returns:
        The factor as a float, 1.0 when p90_ms is None, slo_ms <= 0 or beta <= 0.
    """
    if p90_ms is None or slo_ms <= 0 or beta <= 0:
        return 1.0
    return max(1.0, min(cap, 1.0 + beta * max(0.0, p90_ms / slo_ms - 1.0)))
