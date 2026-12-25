#!/usr/bin/env python3
"""External controller and logger for the rule comparison (E1b, directory e1b/).

The script has two roles, selected by --policy.
  obs       Observe only. Every period it logs, per service, the scheduled CPU, the usage, the VPA
            target, the CPU request in the pod spec, the CPU request applied by the kubelet and the
            resize status. run_b.sh starts the script in this mode for every arm whose rule runs
            inside the cluster (labels ending in "rec", computed by fairrec/fair_recommender.py) and
            for the stock VPA arms (labels starting with "U"). In those arms the script changes
            nothing in the cluster.
  P0 to P5  The script computes the targets itself and applies them by patching the `resize`
            subresource of the pods (CPU requests only).

Loop, once every --period seconds:
  1. claim per service ("demand" in the code): oracle (scheduled request rate x CPU cost per request)
     or usage (p90 of the metrics-server usage over the last 60 s, x 1.15)
  2. targets = rule(claims, budget), then policies.finalize (floor, integers, sum <= budget)
  3. shrink before grow: patch all shrinks, wait (at most --shrink-wait s) until the kubelet
     reports them applied, then patch the grows
  4. log one CSV row per service

Values of --policy:
  P0   apply the VPA target as it is, with no division rule and no ordering (as arbiter.py --apply)
  P1   Static      min(d_i, B/n)
  P2   Pro-rata    B * d_i / sum(d) when sum(d) > B, else d
  P3   Max-min     water-filling on the claims
  P4   priority order, lower priorities are shrunk (--prio)
  P5   Credit      weighted max-min with weights from a credit balance (--alpha)
  obs  observe only

CSV columns, one row per service per tick (CPU in millicores, memory in Mi):
  t_unix            time of the tick, unix s
  t_lg              time on the load generator clock in s, that is t_unix minus --t-start
  svc, pod          service (pod label app) and pod name
  oracle_m          scheduled rate x CPU cost per request; empty when the service has no schedule
  usage_m           CPU usage of the container named app, from metrics-server
  usage_demand_m    p90 of usage_m over the last 60 s, x 1.15
  vpa_m             CPU target in the status of the VPA of the service
  demand_m          claim: vpa_m for P0, otherwise oracle_m or usage_demand_m according to --demand
  target_m          target computed in this tick; empty when none was computed
  credit            credit balance of P5; empty otherwise
  spec_m            CPU request in the pod spec
  applied_m         CPU request that the kubelet reports as applied; 0 while the pod is not Running
  status, message   OK, InProgress, the reason of a pending resize (for example Deferred or
                    Infeasible) or Pending-<phase> for a pod that is not Running; message is the
                    text of the pending-resize condition
  action            shrink, grow or patch when this tick patched the pod, ERR:<text> when the patch failed
  shrink_latency_s  time in s until the kubelet reported a shrink as applied; -1 when it was not
                    applied within --shrink-wait
  restarts, last_term  restart count and last termination reason of the app container
  mem_spec_mi, mem_applied_mi, mem_usage_mi  memory request in the spec, memory request applied, and
                    memory usage of the app container
  usage_pod_m       CPU usage of the whole pod, sidecars included

Python standard library only. The cluster is reached through kubectl.
"""
import argparse, collections, csv, json, subprocess, sys, time

from policies import (FLOOR_M, p1_static, p2_proportional, p3_maxmin, p4_priority, p5_credit,
                      update_credits, POLICIES, finalize)


# ---------------- cluster I/O ----------------
def kj(*args):
    """Run `kubectl <args> -o json` and return the decoded JSON.

    Raises RuntimeError with the stderr text when kubectl fails. The call times out after 20 s.
    """
    r = subprocess.run(["kubectl", *args, "-o", "json"], capture_output=True, text=True, timeout=20)
    if r.returncode:
        raise RuntimeError(r.stderr.strip())
    return json.loads(r.stdout)


def mebi(v):
    """Convert a Kubernetes memory quantity to mebibytes.

    Args:
        v: quantity such as "64Mi", "2Gi", "500M" or "1048576" (bytes), or None.
    Returns:
        Mebibytes as a float, None when v is None.
    """
    if v is None:
        return None
    v = str(v)
    # suffix -> multiplier to Mi: binary suffixes Ki, Mi, Gi and decimal suffixes k, M, G
    for suf, mul in (("Ki", 1 / 1024), ("Mi", 1), ("Gi", 1024), ("k", 1e3 / 2 ** 20), ("M", 1e6 / 2 ** 20),
                     ("G", 1e9 / 2 ** 20)):
        if v.endswith(suf):
            return float(v[:-len(suf)]) * mul
    return float(v) / 2 ** 20  # no suffix: bytes


def mcpu(v):
    """Convert a Kubernetes CPU quantity to millicores.

    Args:
        v: quantity such as "250m", "1500000n", "200u" or "2" (cores), or None.
    Returns:
        Millicores as a float, None when v is None.
    """
    if v is None:
        return None
    v = str(v)
    # suffix -> divisor to millicores: n = nanocores, u = microcores, m = millicores
    for suf, div in (("n", 1e6), ("u", 1e3), ("m", 1)):
        if v.endswith(suf):
            return float(v[:-1]) / div
    return float(v) * 1000  # no suffix: whole cores


def parse_sched(s):
    """Parse a step schedule "t:rps,t:rps,..." into a list of (start time in s, requests/s) tuples."""
    return [tuple(map(float, p.split(":"))) for p in s.split(",")]


def rate_at(sc, t):
    """Return the scheduled request rate at time t.

    Args:
        sc: list of (start time in s, rate in requests/s) steps in ascending time order.
        t: time on the load generator clock in s.
    Returns:
        The rate of the last step that has started, 0.0 before the first step.
    """
    r = 0.0
    for ts, rps in sc:
        if t >= ts:
            r = rps
    return r


def snapshot(ns):
    """Read the state of the experiment pods (label fairvpa/svc=true) in a namespace.

    Pods that are being deleted are skipped. All values refer to the container named app.

    Args:
        ns: namespace.
    Returns:
        {service (pod label app): dict} with the keys
          pod          pod name
          phase        pod phase
          spec         CPU request in the pod spec (m)
          applied      CPU request reported as applied by the kubelet (m), None if not reported
          mem_spec     memory request in the pod spec (Mi)
          mem_applied  memory request reported as applied (Mi), None if not reported
          restarts     restart count of the container
          last_term    reason of its last termination, "" if none
          status       "OK", "InProgress", the reason of the PodResizePending condition (for example
                       Deferred or Infeasible), or "Pending-<phase>" when the pod is not Running
          msg          message of the PodResizePending condition, cut to 120 characters
    """
    pods = {}
    for p in kj("-n", ns, "get", "pods", "-l", "fairvpa/svc=true")["items"]:
        if p["metadata"].get("deletionTimestamp"):
            continue
        svc = p["metadata"]["labels"]["app"]
        c = [c for c in p["spec"]["containers"] if c["name"] == "app"][0]  # spec of the app container
        cs = [s for s in p["status"].get("containerStatuses", []) if s["name"] == "app"]  # its status, if any
        st, msg = "OK", ""
        for cond in p["status"].get("conditions", []) or []:
            if cond["type"] == "PodResizePending":
                st, msg = cond.get("reason", "Pending"), cond.get("message", "")
            elif cond["type"] == "PodResizeInProgress" and st == "OK":
                st = "InProgress"
        if p["status"].get("phase") != "Running":
            st = "Pending-" + str(p["status"].get("phase"))
        pods[svc] = dict(
            pod=p["metadata"]["name"], phase=p["status"].get("phase"),
            spec=mcpu(c["resources"].get("requests", {}).get("cpu")),
            applied=mcpu(cs[0].get("resources", {}).get("requests", {}).get("cpu")) if cs else None,
            mem_spec=mebi(c["resources"].get("requests", {}).get("memory")),
            mem_applied=mebi(cs[0].get("resources", {}).get("requests", {}).get("memory")) if cs else None,
            restarts=cs[0].get("restartCount", 0) if cs else None,
            last_term=((cs[0].get("lastState") or {}).get("terminated") or {}).get("reason", "") if cs else "",
            status=st, msg=msg[:120])
    return pods


def usage(ns, detail=None):
    """Read the current CPU usage of the pods of a namespace from metrics-server.

    The usage of a pod is that of its container named app. For a pod without such a container the
    usage of all its containers is summed.

    Args:
        ns: namespace.
        detail: optional dict. When given it is filled with
            {pod name: (CPU of the whole pod including sidecars in m, memory of the app container in Mi)}.
    Returns:
        {pod name: CPU usage in m}, {} when the metrics API cannot be read.
    """
    r = subprocess.run(["kubectl", "get", "--raw", f"/apis/metrics.k8s.io/v1beta1/namespaces/{ns}/pods"],
                       capture_output=True, text=True, timeout=20)
    out = {}
    if r.returncode == 0:
        for m in json.loads(r.stdout)["items"]:
            cs = m["containers"]
            app = [c for c in cs if c["name"] == "app"] or cs  # the app container, else all containers
            out[m["metadata"]["name"]] = sum(mcpu(c["usage"]["cpu"]) for c in app)
            if detail is not None:
                detail[m["metadata"]["name"]] = (sum(mcpu(c["usage"]["cpu"]) for c in cs),
                                                 sum(mebi(c["usage"]["memory"]) for c in app))
    return out


def vpa_targets(ns):
    """Read the CPU targets of all VPAs in a namespace.

    Args:
        ns: namespace.
    Returns:
        {name of the targeted Deployment: CPU target of the container app in m}. VPAs without a
        recommendation are left out. A read error is reported on stderr and gives the entries read so far.
    """
    out = {}
    try:
        for v in kj("-n", ns, "get", "vpa")["items"]:
            for r in (v.get("status", {}).get("recommendation", {}) or {}).get("containerRecommendations", []):
                if r["containerName"] == "app":
                    out[v["spec"]["targetRef"]["name"]] = mcpu(r["target"]["cpu"])
    except Exception as e:
        print("vpa read failed:", e, file=sys.stderr)
    return out


def patch(ns, pod, m):
    """Request an in-place resize of the CPU request of the container app of one pod.

    Args:
        ns: namespace.
        pod: pod name.
        m: new CPU request in m (truncated to an integer).
    Returns:
        (ok, err): ok is True when kubectl accepted the patch, err is the stderr text cut to 160 characters.
    """
    body = {"spec": {"containers": [{"name": "app", "resources": {"requests": {"cpu": f"{int(m)}m"}}}]}}
    r = subprocess.run(["kubectl", "-n", ns, "patch", "pod", pod, "--subresource", "resize", "--type", "strategic",
                        "-p", json.dumps(body)], capture_output=True, text=True, timeout=20)
    return r.returncode == 0, r.stderr.strip()[:160]


# ---------------- main loop ----------------
def main():
    """Parse the command line and run the control and logging loop until --t-start + --duration.

    Command-line defaults: budget 3000 m, period 5 s, shrink wait 20 s, CPU cost 10 ms per request.
    """
    ap = argparse.ArgumentParser()
    ap.add_argument("--ns", default="fairvpa")
    ap.add_argument("--policy", required=True, choices=["P0", "P1", "P2", "P3", "P4", "P5", "obs"])
    ap.add_argument("--prio", default="", help="P4: svc-a=2,svc-b=1 (higher = more important)")
    ap.add_argument("--alpha", type=float, default=1.0, help="P5 credit weight")
    ap.add_argument("--demand", default="oracle", choices=["oracle", "usage"])
    ap.add_argument("--budget", type=float, default=3000)
    ap.add_argument("--period", type=float, default=5)
    ap.add_argument("--shrink-wait", type=float, default=20)
    ap.add_argument("--cost-ms", type=float, default=10)
    ap.add_argument("--cost", action="append", default=[], help="per-service CPU ms/request: svc-b=2 (S7-S9)")
    ap.add_argument("--calls", action="append", default=[], help="call graph: svc-e=svc-b (e's requests also hit b)")
    ap.add_argument("--t-start", type=float, required=True, help="loadgen START unix time")
    ap.add_argument("--sched", action="append", default=[], help="svc-a=0:20,60:200,... (loadgen clock)")
    ap.add_argument("--duration", type=float, required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    prio = {k: int(v) for k, v in (x.split("=") for x in a.prio.split(",") if x)}  # P4: {svc: priority}
    credits = {}  # P5: {svc: credit balance}
    sched = {k: parse_sched(v) for k, v in (s.split("=", 1) for s in a.sched)}  # {svc: [(t, rps), ...]}
    costs = {k: float(v) for k, v in (s.split("=", 1) for s in a.cost)}  # {svc: CPU ms per request}
    calls = {k: v for k, v in (s.split("=", 1) for s in a.calls)}  # {caller svc: downstream svc}

    def oracle(svc, t):
        """Return the scheduled CPU of a service at load generator time t, in m.

        The rate is the scheduled rate of the service plus the rates of the services that call it,
        multiplied by the CPU cost per request of the service (the same rule as oracle_demand in
        fair_recommender.py). Returns None when the service has no schedule.
        """
        if svc not in sched:
            return None
        r = rate_at(sched[svc], t) + sum(rate_at(sched[y], t) for y, x in calls.items() if x == svc and y in sched)
        return r * costs.get(svc, a.cost_ms)

    # usage window per service: the samples of the last 60 s
    hist = collections.defaultdict(lambda: collections.deque(maxlen=int(60 / a.period)))

    f = open(a.out, "w", newline="")
    w = csv.writer(f)
    w.writerow(["t_unix", "t_lg", "svc", "pod", "oracle_m", "usage_m", "usage_demand_m", "vpa_m", "demand_m",
                "target_m", "credit", "spec_m", "applied_m", "status", "message", "action", "shrink_latency_s",
                "restarts", "last_term", "mem_spec_mi", "mem_applied_mi", "mem_usage_mi", "usage_pod_m"])
    next_t = time.time()  # start time of the next tick
    t_end = a.t_start + a.duration
    while time.time() < t_end:
        now = time.time()
        tl = now - a.t_start  # time on the load generator clock
        try:
            pods = snapshot(a.ns)
            udet = {}  # pod -> (CPU of the whole pod in m, memory of the app container in Mi)
            use = usage(a.ns, udet)
            vt = vpa_targets(a.ns)
            row = {}  # svc -> pod state plus the claims computed below
            for svc, p in pods.items():
                u = use.get(p["pod"])
                if u is not None:
                    hist[svc].append(u)
                h = sorted(hist[svc])
                # usage claim: 90th percentile of the window (lower nearest rank) x safety factor 1.15
                ud = h[int(0.9 * (len(h) - 1))] * 1.15 if h else None
                orc = oracle(svc, tl)
                row[svc] = dict(p, oracle=orc, usage=u, usage_demand=ud, vpa=vt.get(svc))
            running = {s: r for s, r in row.items() if r["phase"] == "Running"}
            # targets: svc -> CPU target (m); actions: svc -> what was patched; lat: svc -> shrink latency (s)
            targets, actions, lat = {}, {}, {}
            if a.policy == "P0":
                targets = {s: r["vpa"] for s, r in running.items() if r["vpa"] is not None}
            elif a.policy in ("P1", "P2", "P3", "P4", "P5") and running:
                dem = {s: (r["oracle"] if a.demand == "oracle" else r["usage_demand"]) for s, r in running.items()}
                if all(v is not None for v in dem.values()):  # divide only when every claim is known
                    if a.policy == "P4":
                        raw = p4_priority(dem, a.budget, prio)
                    elif a.policy == "P5":
                        update_credits(credits, dem, {s: running[s]["applied"] or 0 for s in dem}, a.budget, a.period)
                        raw = p5_credit(dem, a.budget, credits, a.alpha)
                    else:
                        raw = POLICIES[a.policy](dem, a.budget)
                    targets = finalize(raw, int(a.budget))
            if a.policy == "P0":  # no arbitration, no ordering: patch everything as-is
                for s, t in targets.items():
                    if abs(t - running[s]["spec"]) >= 1:  # skip differences below 1 m
                        ok, err = patch(a.ns, running[s]["pod"], t)
                        actions[s] = "patch" if ok else "ERR:" + err
            elif targets:
                # a target within 0.5 m of the current spec is left alone
                shrinks = {s: t for s, t in targets.items() if t < running[s]["spec"] - 0.5}
                grows = {s: t for s, t in targets.items() if t > running[s]["spec"] + 0.5}
                t_sh = time.time()  # time at which the shrinks were sent
                for s, t in shrinks.items():
                    ok, err = patch(a.ns, running[s]["pod"], t)
                    actions[s] = "shrink" if ok else "ERR:" + err
                if shrinks:
                    # poll every 0.5 s until the kubelet reports every shrink as applied, or --shrink-wait expires
                    pending = set(shrinks)
                    while pending and time.time() - t_sh < a.shrink_wait:
                        time.sleep(0.5)
                        snap = snapshot(a.ns)
                        for s in list(pending):
                            ap_ = snap.get(s, {}).get("applied")
                            if ap_ is not None and ap_ <= shrinks[s] + 0.5:
                                lat[s] = round(time.time() - t_sh, 2)
                                pending.discard(s)
                    for s in pending:
                        lat[s] = -1  # not applied within shrink-wait
                # the grows are sent after the wait, whether or not every shrink was applied
                for s, t in grows.items():
                    ok, err = patch(a.ns, running[s]["pod"], t)
                    actions[s] = "grow" if ok else "ERR:" + err
            for s, r in sorted(row.items()):
                # claim reported in the column demand_m
                dem_used = r["vpa"] if a.policy == "P0" else (r["oracle"] if a.demand == "oracle" else r["usage_demand"])
                w.writerow([f"{now:.3f}", f"{tl:.1f}", s, r["pod"], r["oracle"],
                            None if r["usage"] is None else round(r["usage"], 1),
                            None if r["usage_demand"] is None else round(r["usage_demand"], 1),
                            r["vpa"], dem_used, targets.get(s),
                            round(credits[s], 3) if s in credits else "", r["spec"],
                            r["applied"] if r["phase"] == "Running" else 0,
                            r["status"], r["msg"], actions.get(s, ""), lat.get(s, ""),
                            r["restarts"], r["last_term"], r["mem_spec"],
                            r["mem_applied"] if r["phase"] == "Running" else 0,
                            None if r["pod"] not in udet else round(udet[r["pod"]][1], 1),
                            None if r["pod"] not in udet else round(udet[r["pod"]][0], 1)])
            f.flush()
        except Exception as e:
            # a failed tick is reported on stderr and the loop continues
            print("tick failed:", e, file=sys.stderr)
        # fixed-rate schedule: the next tick starts one period after the previous start
        next_t += a.period
        time.sleep(max(0, next_t - time.time()))
    f.close()


if __name__ == "__main__":
    main()
