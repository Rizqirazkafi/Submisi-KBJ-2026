#!/usr/bin/env python3
"""fair-recommender: a custom VPA recommender that divides the CPU and memory of a node among its pods.

The recommender handles every VerticalPodAutoscaler whose spec.recommenders names RECOMMENDER_NAME. The
stock recommender skips those objects. This program only writes the VPA status. The stock VPA updater
and the kubelet apply the targets by in-place resize.

Units: CPU in millicores (m), memory in mebibytes (Mi), latency in ms, request rates in requests/s.
The claim of a tenant is called "demand" in the code and in the logs.

Control loop, once every `period` seconds, per node:
  1. budget[r]  = allocatable amount of resource r on the node
                  - requests of all pods on the node that this recommender does not manage
                  - requests of the other containers (for example the linkerd-proxy sidecar) of the
                    managed pods.
                  The config keys budget_m and budget_mem_mi replace the computed value.
  2. claim      cpu, demand=usage  : p90 of the last 12 metrics-server samples x 1.15
                cpu, demand=oracle : scheduled request rate x CPU cost per request x demand_margin
                cpu, demand=rate   : measured inbound request rate of the pod (Linkerd request_total)
                                     x CPU cost per request x demand_margin
                cpu, all modes     : then x latency_factor(p90 latency, SLO, latency_beta, latency_cap)
                memory             : p90 of the last 12 metrics-server working-set samples x 1.15, in
                                     every mode
  3. targets    = policies.allocate(policy, ...) over the configured resources, then
                  policies.finalize_multi: floor, integers, sum <= budget per resource.
                  P1 to P5 and P7 are applied per resource, P6 (DRF) jointly. See policies.py.
  4. write      status.recommendation with lowerBound = target = upperBound, so that the stock VPA
                updater treats any difference as out of range and resizes the pod in place.
Targets go to the container named by the config key `container` (default app).

Latency. One query to the Linkerd-viz Prometheus returns the inbound response_latency_ms bucket rates
of every pod over latency_window. The 90th percentile is computed locally (hist_quantile) with the
interpolation of Prometheus' histogram_quantile. latency_scope selects the histogram used for a pod:
`pod` uses its own buckets, `service` merges the buckets of all pods of its service. The ServiceAccount
of the recommender must be authorised on the prometheus-admin Server of linkerd-viz (see deploy.yaml).

Pods on several nodes. The entities that receive an allocation are pods, not VPAs. The service of a pod
is its label fairvpa/service, or the name of its Deployment when the label is absent. A VPA whose pods
sit on several nodes can hold only one recommendation, so the loop runs in two passes. Pass 1 allocates
every node on its own. The target of such a VPA is the minimum or maximum (vpa_combine) of the pass-1
allocations of its pods. Pass 2 fixes those pods at that value and divides the rest of each node's
budget among the other local pods. With one pod per service on one node, the configuration of the
manifests in this release, no VPA spans several nodes and pass 2 changes nothing.

Configuration. ConfigMap <CFG_NS>/fair-recommender-config, read again on every tick. Keys and defaults:
  policy (P3)            rule label P1 to P7 (see policies.py)
  demand (usage)         usage | oracle | rate, the source of the CPU claim
  demand_margin (1.0)    multiplier on the oracle and rate CPU claims. A claim equal to rate x nominal
                         cost leaves no headroom when the real cost per request exceeds the nominal one.
                         The usage claim already carries the factor 1.15.
  resources (cpu)        comma-separated list of cpu, memory
  period (5)             control period in s
  cost_ms (10)           CPU cost per request in ms
  t_start (unset)        unix time at which the load generator started; scenario time = now - t_start
  sched_<svc>            step schedule of the offered rate, "t:rps,t:rps,..." (t in s of scenario time)
  budget_m, budget_mem_mi  fixed budget in m and Mi instead of the computed node budget
  container (app)        name of the container that receives the targets
  alpha (1.0)            gain from credit to weight of P5
  prio (empty)           "svc=int,svc=int" priorities of P4, higher is more important, default 1
  latency_beta (1.0), slo_ms (500), latency_cap (4.0)  parameters of policies.latency_factor
  latency_window (30s)   range of the Prometheus rate() used for latency and request rate
  latency_scope (service)  pod | service
  vpa_combine (min)      min | max
  cost_<svc>             CPU cost per request of one service in ms (default cost_ms)
  slo_<svc>              latency objective of one service in ms (default slo_ms)
  calls_<svc>=<downstream svc>  each request of <svc> also costs one request on the downstream
                         service, so the oracle claim of the downstream service includes the rate of
                         the caller
  prom_url               base URL of the Prometheus that holds the Linkerd metrics
The campaign scripts run_h_matrix.sh, run_h2.sh and run_val.sh run the recommender with demand=oracle,
demand_margin=1.25, latency_beta=0 (latency factor off) and resources=cpu,memory. For the arm labelled
P3rec-kubelet, run_h2.sh sets budget_m and budget_mem_mi to 100000, so the rule never binds and only
the kubelet decides whether a resize is admitted.

Output. One JSON line on stdout per managed pod per tick, with the fields:
  t (unix time of the tick), node, svc, key (entity name), pod, vpa, policy, demand_mode, resources,
  budget {resource: budget}, base_cpu_demand_m (CPU claim before the latency factor), rps (inbound rate
  of the pod), p90_ms (latency used for the factor), p90_pod_ms, p90_svc_ms, latency_scope,
  latency_factor, demand {resource: claim}, node_alloc (pass-1 allocation), combined, vpa_combine,
  target (value written to the VPA), applied (requests reported by the kubelet when the tick started),
  usage, credit (P5 only), err (error text of a failed write, else empty).
Other lines: {"event": "start"} once, {"skip": "no demand yet"} for pods of a node whose claims are not
all known yet, {"latency_error": ...} when Prometheus fails and {"error": ...} when a tick fails.

Python standard library only.
"""
import collections, json, os, signal, ssl, sys, time, urllib.error, urllib.parse, urllib.request

# policies.py is copied next to this file in the container image (see Dockerfile)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from policies import FLOORS, allocate, finalize_multi, latency_factor, update_credits  # noqa: E402

# Recommender name that a VPA must list in spec.recommenders to be handled by this program.
NAME = os.environ.get("RECOMMENDER_NAME", "fair-recommender")
# Namespace and name of the ConfigMap that holds the configuration.
CFG_NS = os.environ.get("CFG_NS", "fairrec")
CFG_NAME = "fair-recommender-config"
# Directory of the ServiceAccount credentials mounted into the pod (token and CA certificate).
SA = "/var/run/secrets/kubernetes.io/serviceaccount"
# Base URL of the Kubernetes API server as seen from inside the cluster.
HOST = "https://%s:%s" % (os.environ.get("KUBERNETES_SERVICE_HOST", "kubernetes.default.svc"),
                          os.environ.get("KUBERNETES_SERVICE_PORT", "443"))
# TLS context that verifies the API server against the cluster CA.
CTX = ssl.create_default_context(cafile=SA + "/ca.crt")
# Resource name used in this program -> resource name used in Kubernetes objects.
RES_KEY = {"cpu": "cpu", "memory": "memory"}


def api(path, method="GET", body=None, ctype="application/merge-patch+json"):
    """Send one request to the Kubernetes API server with the ServiceAccount token.

    Args:
        path: API path starting with "/", including any query string.
        method: HTTP method.
        body: object sent as JSON, or None for no body.
        ctype: Content-Type of the body (merge patch by default).
    Returns:
        The decoded JSON response, {} when the response is empty.
    Raises:
        urllib.error.HTTPError on an HTTP error status. The request times out after 15 s.
    """
    token = open(SA + "/token").read().strip()  # re-read: projected tokens rotate
    req = urllib.request.Request(HOST + path, method=method,
                                 data=None if body is None else json.dumps(body).encode(),
                                 headers={"Authorization": "Bearer " + token, "Content-Type": ctype,
                                          "Accept": "application/json"})
    with urllib.request.urlopen(req, context=CTX, timeout=15) as r:
        return json.loads(r.read() or b"{}")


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
    # suffix -> multiplier to Mi: binary suffixes Ki, Mi, Gi, Ti; decimal k, M, G; m = thousandths of a byte
    for suf, mul in (("Ki", 1 / 1024), ("Mi", 1), ("Gi", 1024), ("Ti", 1024 ** 2),
                     ("k", 1e3 / 2 ** 20), ("M", 1e6 / 2 ** 20), ("G", 1e9 / 2 ** 20), ("m", 1e-3 / 2 ** 20)):
        if v.endswith(suf):
            return float(v[:-len(suf)]) * mul
    return float(v) / 2 ** 20  # no suffix: bytes


# Parser per resource: Kubernetes quantity string -> m (cpu) or Mi (memory).
PARSE = {"cpu": mcpu, "memory": mebi}
# Formatter per resource: number in m or Mi -> Kubernetes quantity string, truncated to an integer.
FMT = {"cpu": lambda x: f"{int(x)}m", "memory": lambda x: f"{int(x)}Mi"}


def req_of(c, r):
    """Return the request of resource r in a container spec.

    Args:
        c: container object from a pod spec.
        r: "cpu" or "memory".
    Returns:
        The request in m or Mi, 0.0 when the container sets none.
    """
    return PARSE[r](((c.get("resources") or {}).get("requests") or {}).get(RES_KEY[r])) or 0.0


def all_containers(p):
    """Return the containers of pod p that hold requests while the pod runs.

    These are the regular containers plus the restartable (sidecar) init containers, that is the init
    containers with restartPolicy Always.
    """
    sidecars = [c for c in p["spec"].get("initContainers", []) or [] if c.get("restartPolicy") == "Always"]
    return p["spec"]["containers"] + sidecars


def pod_request(p, r):
    """Return the total request of resource r of pod p, in m or Mi, summed over all_containers(p)."""
    return sum(req_of(c, r) for c in all_containers(p))


def applied(p, cname, r):
    """Return the request of resource r that the kubelet reports as applied for one container.

    The value is read from status.containerStatuses[].resources.requests, which follows an in-place
    resize only once the kubelet has actuated it.

    Args:
        p: pod object.
        cname: container name.
        r: "cpu" or "memory".
    Returns:
        The applied request in m or Mi, None when the status does not report it.
    """
    for cs in p.get("status", {}).get("containerStatuses", []) or []:
        if cs["name"] == cname:
            return PARSE[r](((cs.get("resources") or {}).get("requests") or {}).get(RES_KEY[r]))
    return None


def rate_at(sched, t):
    """Return the scheduled request rate at scenario time t.

    Args:
        sched: list of (start time in s, rate in requests/s) steps in ascending time order.
        t: scenario time in s.
    Returns:
        The rate of the last step that has started, 0.0 before the first step.
    """
    x = 0.0
    for ts, rps in sched:
        if t >= ts:
            x = rps
    return x


def load_cfg():
    """Read the configuration ConfigMap and return it as a dict with defaults filled in.

    The keys are described in the module docstring. A ConfigMap that cannot be read (HTTP error) gives
    the defaults.

    Returns:
        dict with the keys policy, demand, alpha, demand_margin, resources (list), prio {svc: int},
        cost_ms, period, t_start (float or None), sched {svc: [(t, rps), ...]}, budget {"cpu": m or
        None, "memory": Mi or None}, container, latency_beta, slo_ms, latency_cap, latency_window,
        latency_scope, vpa_combine, cost {svc: ms}, slo {svc: ms}, calls {svc: downstream svc}, prom_url.
    """
    try:
        d = api(f"/api/v1/namespaces/{CFG_NS}/configmaps/{CFG_NAME}").get("data", {}) or {}
    except urllib.error.HTTPError:
        d = {}
    # sched_<svc> = "t:rps,t:rps,..." -> {svc: [(t, rps), ...]}
    sched = {k[len("sched_"):]: [tuple(map(float, x.split(":"))) for x in v.split(",")]
             for k, v in d.items() if k.startswith("sched_") and v}
    # float value of key k, or dflt when the key is absent or empty
    f = lambda k, dflt: float(d[k]) if d.get(k) not in (None, "") else dflt  # noqa: E731
    return dict(
        policy=d.get("policy", "P3"), demand=d.get("demand", "usage"), alpha=f("alpha", 1.0),
        demand_margin=f("demand_margin", 1.0),
        resources=[x for x in d.get("resources", "cpu").split(",") if x],
        prio={k: int(v) for k, v in (x.split("=") for x in d.get("prio", "").split(",") if x)},
        cost_ms=f("cost_ms", 10), period=f("period", 5), t_start=f("t_start", None), sched=sched,
        budget={"cpu": f("budget_m", None), "memory": f("budget_mem_mi", None)},
        container=d.get("container", "app"),
        latency_beta=f("latency_beta", 1.0), slo_ms=f("slo_ms", 500), latency_cap=f("latency_cap", 4.0),
        latency_window=d.get("latency_window", "30s"),
        latency_scope=d.get("latency_scope", "service"), vpa_combine=d.get("vpa_combine", "min"),
        # per-service keys; the global keys cost_ms and slo_ms share the prefix and are excluded
        cost={k[len("cost_"):]: float(v) for k, v in d.items() if k.startswith("cost_") and k != "cost_ms" and v},
        slo={k[len("slo_"):]: float(v) for k, v in d.items() if k.startswith("slo_") and k != "slo_ms" and v},
        calls={k[len("calls_"):]: v for k, v in d.items() if k.startswith("calls_") and v},
        prom_url=d.get("prom_url", "http://prometheus.linkerd-viz.svc.cluster.local:9090"))


def managed(container):
    """List the pods managed by this recommender.

    A pod is managed when it belongs to the Deployment targeted by a VPA that names this recommender,
    is in phase Running, is assigned to a node and is not being deleted. VPAs that target another kind
    of object are ignored.

    Args:
        container: configured name of the container that receives the targets.
    Returns:
        A list with one dict per pod: ns, vpa (VPA name), dep (Deployment name), svc (service name),
        pod (pod object), node (node name), container (the configured name if the pod has such a
        container, else the name of its first container) and key (entity name used in allocations and
        logs).
    """
    out = []
    for v in api("/apis/autoscaling.k8s.io/v1/verticalpodautoscalers")["items"]:
        recs = [x.get("name") for x in (v["spec"].get("recommenders") or [])]
        if NAME not in recs:
            continue
        ns, ref = v["metadata"]["namespace"], v["spec"]["targetRef"]
        if ref.get("kind") != "Deployment":
            continue
        dep = api(f"/apis/apps/v1/namespaces/{ns}/deployments/{ref['name']}")
        # select the pods of the Deployment through its matchLabels
        sel = ",".join(f"{k}={val}" for k, val in dep["spec"]["selector"].get("matchLabels", {}).items())
        pods = [p for p in api(f"/api/v1/namespaces/{ns}/pods?labelSelector={urllib.parse.quote(sel)}")["items"]
                if not p["metadata"].get("deletionTimestamp") and p["status"].get("phase") == "Running"
                and p["spec"].get("nodeName")]
        for p in pods:
            names = [c["name"] for c in p["spec"]["containers"]]
            # service name: pod label fairvpa/service, else the Deployment name
            svc = (p["metadata"].get("labels") or {}).get("fairvpa/service") or ref["name"]
            out.append(dict(ns=ns, vpa=v["metadata"]["name"], dep=ref["name"], svc=svc, pod=p,
                            node=p["spec"]["nodeName"], container=container if container in names else names[0]))
    # Entity key: the service name when the service has a single pod. Otherwise service@<last part of
    # the node name>, with the suffix #n for the n-th pod of the service on the same node.
    count = collections.Counter((m["ns"], m["svc"]) for m in out)
    seen = collections.Counter()
    for m in out:
        if count[(m["ns"], m["svc"])] == 1:
            m["key"] = m["svc"]
        else:
            k = f"{m['svc']}@{m['node'].split('-')[-1]}"
            seen[k] += 1
            m["key"] = k if seen[k] == 1 else f"{k}#{seen[k]}"
    return out


def node_budget(node, ms, resources):
    """Compute the budget that the managed containers on one node may share.

    budget[r] = allocatable r of the node, minus the requests of every pod on the node that is not
    managed, minus the requests of the non-target containers of the managed pods. Pods in phase
    Succeeded or Failed are not counted.

    Args:
        node: node name.
        ms: entries of managed() for the pods on this node.
        resources: list of resources to compute, "cpu" and/or "memory".
    Returns:
        {resource: budget} in m and Mi.
    """
    alloc = api(f"/api/v1/nodes/{node}")["status"]["allocatable"]
    managed_uids = {m["pod"]["metadata"]["uid"]: m["container"] for m in ms}  # pod uid -> target container
    out = {}
    pods = [p for p in api(f"/api/v1/pods?fieldSelector=spec.nodeName={node}")["items"]
            if p["status"].get("phase") not in ("Succeeded", "Failed")]
    for r in resources:
        used = 0.0
        for p in pods:
            uid = p["metadata"]["uid"]
            if uid in managed_uids:  # only the non-target containers (sidecars) of managed pods
                used += sum(req_of(c, r) for c in all_containers(p) if c["name"] != managed_uids[uid])
            else:
                used += pod_request(p, r)
        out[r] = PARSE[r](alloc[RES_KEY[r]]) - used
    return out


def metrics(ns):
    """Read the current resource usage of the pods of a namespace from metrics-server.

    Args:
        ns: namespace.
    Returns:
        {pod name: {container name: {"cpu": m, "memory": Mi}}}, {} when the metrics API returns an
        HTTP error.
    """
    try:
        items = api(f"/apis/metrics.k8s.io/v1beta1/namespaces/{ns}/pods")["items"]
    except urllib.error.HTTPError:
        return {}
    return {m["metadata"]["name"]: {c["name"]: {"cpu": mcpu(c["usage"]["cpu"]), "memory": mebi(c["usage"]["memory"])}
                                    for c in m["containers"]} for m in items}


def prom(cfg, q):
    """Run one instant query on Prometheus.

    Args:
        cfg: configuration dict (uses prom_url).
        q: PromQL expression.
    Returns:
        The list data.result of the response. The request times out after 5 s.
    """
    with urllib.request.urlopen(cfg["prom_url"] + "/api/v1/query?" + urllib.parse.urlencode({"query": q}),
                                timeout=5) as r:
        return json.loads(r.read())["data"]["result"]


def hist_quantile(q, buckets):
    """Compute a quantile from cumulative histogram buckets, as Prometheus' histogram_quantile does.

    The quantile is interpolated linearly inside the bucket that contains it, with 0 as the lower bound
    of the first bucket. If it falls into the +Inf bucket, the highest finite bound is returned.

    Args:
        q: quantile between 0 and 1.
        buckets: {upper bound le: cumulative rate}; must contain the bound +Inf.
    Returns:
        The quantile in the unit of the bounds (ms for Linkerd latency). None when there are no
        buckets, no +Inf bucket, no traffic, or only the +Inf bucket.
    """
    bs = sorted(buckets.items())
    if not bs or bs[-1][0] != float("inf"):
        return None
    total = bs[-1][1]  # the +Inf bucket counts every observation
    if not total > 0:
        return None
    rank = q * total
    prev_le, prev_c = 0.0, 0.0  # upper bound and cumulative rate of the previous bucket
    for le, c in bs:
        if c >= rank:
            if le == float("inf"):
                return prev_le if len(bs) > 1 else None
            return prev_le + (le - prev_le) * (rank - prev_c) / (c - prev_c) if c > prev_c else le
        prev_le, prev_c = le, c
    return None


def linkerd_stats(cfg, namespaces):
    """Read inbound latency histograms and request rates of all meshed pods from Prometheus.

    Both are rates over cfg["latency_window"], taken from the Linkerd proxy metrics
    response_latency_ms_bucket and request_total with direction="inbound".

    Args:
        cfg: configuration dict (uses latency_window and prom_url).
        namespaces: namespaces to query.
    Returns:
        (buckets, rps): buckets is {(namespace, pod): {le in ms: cumulative rate}} and rps is
        {(namespace, pod): inbound requests/s}. ({}, {}) when a query fails; the error is logged.
    """
    nsre = "|".join(sorted(namespaces))  # regular expression that matches the namespaces
    w = cfg["latency_window"]
    try:
        b = prom(cfg, 'sum by (le, namespace, pod) (rate(response_latency_ms_bucket{direction="inbound", '
                      'namespace=~"%s"}[%s]))' % (nsre, w))
        r = prom(cfg, 'sum by (namespace, pod) (rate(request_total{direction="inbound", namespace=~"%s"}[%s]))'
                 % (nsre, w))
    except Exception as e:
        print(json.dumps({"t": round(time.time(), 3), "latency_error": str(e)[:200]}), flush=True)
        return {}, {}
    buckets = collections.defaultdict(dict)
    for x in b:
        v = float(x["value"][1])
        if v == v:  # skip NaN
            key = (x["metric"].get("namespace"), x["metric"].get("pod"))
            le = float(x["metric"]["le"])
            buckets[key][le] = buckets[key].get(le, 0.0) + v
    rps = {(x["metric"].get("namespace"), x["metric"].get("pod")): float(x["value"][1]) for x in r}
    return buckets, rps


def merged(bucket_list):
    """Add several histograms bucket by bucket.

    Args:
        bucket_list: list of {le: cumulative rate} dicts.
    Returns:
        One {le: cumulative rate} dict with the rates summed per bound.
    """
    out = {}
    for b in bucket_list:
        for le, v in b.items():
            out[le] = out.get(le, 0.0) + v
    return out


def write(m, target, resources):
    """Write a target to the status of the VPA of one managed pod.

    lowerBound, target, upperBound and uncappedTarget are all set to the same value, and the condition
    RecommendationProvided is set to True. The patch goes to the status subresource; if the API server
    answers 404 there (CRD without a status subresource), the VPA object itself is patched.

    Args:
        m: entry of managed() (uses ns, vpa and container).
        target: {resource: value} in m and Mi.
        resources: resources to write.
    Returns:
        None. Raises urllib.error.HTTPError when the patch fails.
    """
    tq = {RES_KEY[r]: FMT[r](target[r]) for r in resources}  # targets as Kubernetes quantity strings
    rec = {"containerName": m["container"], "target": tq, "lowerBound": tq, "upperBound": tq, "uncappedTarget": tq}
    body = {"status": {"recommendation": {"containerRecommendations": [rec]},
                       "conditions": [{"type": "RecommendationProvided", "status": "True",
                                       "lastTransitionTime": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}]}}
    base = f"/apis/autoscaling.k8s.io/v1/namespaces/{m['ns']}/verticalpodautoscalers/{m['vpa']}"
    try:
        api(base + "/status", "PATCH", body)
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
        api(base, "PATCH", body)  # CRD without status subresource


def oracle_demand(cfg, svc, t):
    """Return the offered CPU of a service at scenario time t, from the configured load schedule.

    The offered rate of the service is its own scheduled rate plus the scheduled rate of every service
    that calls it (config keys calls_<caller>=<svc>). The rate is multiplied by the CPU cost per
    request of the service. Requests/s x ms per request gives millicores.

    Args:
        cfg: configuration dict (uses t_start, sched, calls, cost, cost_ms).
        svc: service name.
        t: scenario time in s.
    Returns:
        Offered CPU in m, None when t_start is not set or the service has no schedule.
    """
    if cfg["t_start"] is None or svc not in cfg["sched"]:
        return None
    rate = rate_at(cfg["sched"][svc], t)
    rate += sum(rate_at(cfg["sched"][y], t) for y, x in cfg["calls"].items() if x == svc and y in cfg["sched"])
    return rate * cfg["cost"].get(svc, cfg["cost_ms"])


def p90x(h):
    """Return the usage-based claim from a window of usage samples.

    Args:
        h: iterable of usage samples (m or Mi).
    Returns:
        The 90th percentile of the samples (lower nearest rank) multiplied by the safety factor 1.15,
        None when there are no samples.
    """
    s = sorted(h)
    return s[int(0.9 * (len(s) - 1))] * 1.15 if s else None


def main():
    """Run the control loop until the process is terminated.

    State kept between ticks: the usage window of every pod, the credit balances of P5 per node and the
    arrival times of the pending growth requests of P7. The state is lost when the process restarts.
    """
    # PID 1 ignores SIGTERM by default; exit at once so a restarted recommender never overlaps its successor
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    # usage window: (pod uid, resource) -> last 12 samples (60 s at the default period of 5 s)
    hist = collections.defaultdict(lambda: collections.deque(maxlen=12))
    credits = collections.defaultdict(dict)  # node -> {resource: {svc: credit}}
    arrival = {}  # P7: (node, key, resource) -> time the pod's current unmet growth request was first seen
    print(json.dumps({"event": "start", "name": NAME, "cfg_ns": CFG_NS}), flush=True)
    next_t = time.time()  # start time of the next tick
    while True:
        cfg = load_cfg()
        now = time.time()
        res = cfg["resources"]
        try:
            ms = managed(cfg["container"])
            nss = {m["ns"] for m in ms}
            # use: (namespace, pod name) -> {container: {"cpu": m, "memory": Mi}}
            use = {}
            for ns in nss:
                use.update({(ns, k): v for k, v in metrics(ns).items()})
            buckets, rps = linkerd_stats(cfg, nss) if nss else ({}, {})
            pods_of = collections.defaultdict(list)  # (ns, svc) -> pod names
            for m in ms:
                pods_of[(m["ns"], m["svc"])].append(m["pod"]["metadata"]["name"])
            by_node = collections.defaultdict(list)  # node -> entries of managed()
            for m in ms:
                by_node[m["node"]].append(m)
            # per node: budget, claims {key: {resource: claim}}, details for the log, and whether all claims are known
            budgets, dem, info, ready = {}, {}, {}, {}
            for node, group in by_node.items():
                # step 1: budget, computed from the node or fixed by the configuration
                budget = node_budget(node, group, res)
                for r in res:
                    if cfg["budget"].get(r) is not None:
                        budget[r] = cfg["budget"][r]
                budgets[node] = budget
                dem[node], info[node] = {}, {}
                # step 2: claim of every managed pod on the node
                for m in group:
                    uid, pname, k = m["pod"]["metadata"]["uid"], m["pod"]["metadata"]["name"], m["key"]
                    u = (use.get((m["ns"], pname)) or {}).get(m["container"])  # current usage of the target container
                    for r in ("cpu", "memory"):
                        if u is not None:
                            hist[(uid, r)].append(u[r])
                    ud = {r: p90x(hist[(uid, r)]) for r in ("cpu", "memory")}  # usage-based claims
                    sib = pods_of[(m["ns"], m["svc"])]  # all pods of the same service, on any node
                    p90_pod = hist_quantile(0.9, buckets.get((m["ns"], pname), {}))
                    p90_svc = hist_quantile(0.9, merged([buckets.get((m["ns"], p), {}) for p in sib]))
                    p90 = p90_pod if cfg["latency_scope"] == "pod" else p90_svc
                    lf = latency_factor(p90, cfg["slo"].get(m["svc"], cfg["slo_ms"]), cfg["latency_beta"], cfg["latency_cap"])
                    cost = cfg["cost"].get(m["svc"], cfg["cost_ms"])  # CPU ms per request
                    prps = rps.get((m["ns"], pname))  # inbound requests/s of this pod
                    if cfg["demand"] == "oracle":
                        orc = oracle_demand(cfg, m["svc"], now - cfg["t_start"]) if cfg["t_start"] is not None else None
                        if orc is not None and len(sib) > 1:  # split the service's offered load by observed traffic share
                            tot = sum(rps.get((m["ns"], p)) or 0.0 for p in sib)
                            orc = orc * ((prps or 0.0) / tot if tot > 0 else 1.0 / len(sib))
                        base_cpu = orc
                    elif cfg["demand"] == "rate":
                        base_cpu = None if prps is None else prps * cost
                    else:
                        base_cpu = ud["cpu"]
                    if base_cpu is not None and cfg["demand"] in ("oracle", "rate"):
                        base_cpu *= cfg["demand_margin"]  # headroom over nominal cost (usage already has x1.15)
                    d = {"cpu": None if base_cpu is None else base_cpu * lf, "memory": ud["memory"]}
                    dem[node][k] = {r: d[r] for r in res}
                    info[node][k] = dict(m=m, usage=u, base_cpu=base_cpu, p90=p90, p90_pod=p90_pod, p90_svc=p90_svc,
                                         lf=lf, rps=prps, applied={r: applied(m["pod"], m["container"], r) for r in res})
                # a node is allocated only when every claim on it is known
                ready[node] = not any(v is None for d in dem[node].values() for v in d.values())
                if not ready[node]:
                    for k in info[node]:
                        print(json.dumps({"t": round(now, 3), "node": node, "svc": info[node][k]["m"]["svc"], "key": k,
                                          "skip": "no demand yet"}), flush=True)
            pol = cfg["policy"]

            def alloc(node, d, budget):
                """Apply the configured rule to the claims of one node (step 3).

                For P5 the credit balances of the node are updated first, from the amounts applied at
                the start of the tick. For P7 the arrival order of the pending growth requests is
                updated first.

                Args:
                    node: node name.
                    d: {key: {resource: claim}} of the pods to allocate (m and Mi).
                    budget: {resource: budget} available to them.
                Returns:
                    {key: {resource: target}} as integers, {} when d is empty.
                """
                if not d:
                    return {}
                if pol == "P5":
                    cr = credits[node]
                    for r in res:
                        update_credits(cr.setdefault(r, {}), {k: d[k][r] for k in d},
                                       {k: info[node][k]["applied"][r] or 0.0 for k in d}, budget[r], cfg["period"])
                held = {k: info[node][k]["applied"] for k in d}  # amounts applied now
                order = {}
                # P7: a growth request is pending while the claim exceeds the applied amount by more than
                # 5 % plus one tenth of the floor of the resource. Its arrival time is the first tick at
                # which this condition held. The entry is removed as soon as the condition no longer holds.
                if pol == "P7":
                    for k in d:
                        for r in res:
                            a = held[k].get(r) or 0.0
                            if d[k][r] > a * 1.05 + FLOORS.get(r, 0) * 0.1:
                                arrival.setdefault((node, k, r), now)
                            else:
                                arrival.pop((node, k, r), None)
                    order = {r: sorted((k for k in d if (node, k, r) in arrival), key=lambda k: arrival[(node, k, r)])
                             for r in res}
                # P4 priority of a pod: config key prio for its service, 1 when not listed
                raw = allocate(pol, d, budget, prio={k: cfg["prio"].get(info[node][k]["m"]["svc"], 1) for k in d},
                               credits=credits[node], alpha=cfg["alpha"], held=held, order=order)
                return finalize_multi(raw, budget)

            # pass 1: every node on its own
            p1 = {n: alloc(n, dem[n], budgets[n]) for n in by_node if ready[n]}
            # VPAs whose pods are on several nodes get one combined recommendation
            vpa_pods = collections.defaultdict(list)  # (ns, vpa) -> [(node, key)]
            for n in by_node:
                for k, i in info[n].items():
                    vpa_pods[(i["m"]["ns"], i["m"]["vpa"])].append((n, k))
            comb = {}  # (ns, vpa) -> {resource: combined target}, only for VPAs that span several nodes
            for v, lst in vpa_pods.items():
                if len({n for n, _ in lst}) > 1 and all(n in p1 for n, _ in lst):
                    f = min if cfg["vpa_combine"] == "min" else max
                    comb[v] = {r: f(p1[n][k][r] for n, k in lst) for r in res}
            # pass 2: nodes that host a combined VPA re-allocate their remaining budget among the other pods
            final = {}  # node -> {key: {resource: target}}
            for n in p1:
                fixed = {k: comb[(i["m"]["ns"], i["m"]["vpa"])] for k, i in info[n].items()
                         if (i["m"]["ns"], i["m"]["vpa"]) in comb}
                if not fixed:
                    final[n] = p1[n]
                    continue
                rest = {k: v for k, v in dem[n].items() if k not in fixed}
                # budget left for the other pods, at least the floor of the resource for each of them
                left = {r: max(budgets[n][r] - sum(t[r] for t in fixed.values()), FLOORS.get(r, 0) * len(rest))
                        for r in res}
                final[n] = dict(alloc(n, rest, left), **fixed)
            # step 4: write the targets and log one line per pod
            written = set()
            for n, tgt in final.items():
                for k, t in tgt.items():
                    i = info[n][k]
                    m = i["m"]
                    vkey = (m["ns"], m["vpa"])
                    err = ""
                    if vkey not in written:  # one write per VPA (combined VPAs have the same target on every node)
                        written.add(vkey)
                        try:
                            write(m, t, res)
                        except Exception as e:  # keep going for other services
                            err = str(e)[:160]
                    # round to one decimal for the log, keeping None
                    rnd = lambda x: None if x is None else round(x, 1)  # noqa: E731
                    print(json.dumps({
                        "t": round(now, 3), "node": n, "svc": m["svc"], "key": k, "pod": m["pod"]["metadata"]["name"],
                        "vpa": m["vpa"], "policy": pol, "demand_mode": cfg["demand"], "resources": res,
                        "budget": {r: round(budgets[n][r]) for r in res},
                        "base_cpu_demand_m": rnd(i["base_cpu"]), "rps": rnd(i["rps"]),
                        "p90_ms": rnd(i["p90"]), "p90_pod_ms": rnd(i["p90_pod"]), "p90_svc_ms": rnd(i["p90_svc"]),
                        "latency_scope": cfg["latency_scope"], "latency_factor": round(i["lf"], 3),
                        "demand": {r: round(dem[n][k][r], 1) for r in res}, "node_alloc": p1[n][k],
                        "combined": vkey in comb, "vpa_combine": cfg["vpa_combine"] if vkey in comb else None,
                        "target": t, "applied": i["applied"],
                        "usage": None if i["usage"] is None else {x: round(y, 1) for x, y in i["usage"].items()},
                        "credit": {r: round(credits[n].get(r, {}).get(k, 0.0), 3) for r in res} if pol == "P5" else None,
                        "err": err}), flush=True)
        except Exception as e:
            # a failed tick is logged and the loop continues with the next one
            print(json.dumps({"t": round(now, 3), "error": str(e)[:300]}), flush=True)
        # fixed-rate schedule: the next tick starts one period after the previous start
        next_t += cfg["period"]
        time.sleep(max(0.0, next_t - time.time()))


if __name__ == "__main__":
    main()
