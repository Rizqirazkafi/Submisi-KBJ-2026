#!/usr/bin/env python3
"""Observer and optional resize applier for the status quo experiment (E1, started by run_arm.sh).

Every --period seconds, for each pod labelled fairvpa/svc=true in the namespace, the script reads
  desired = CPU target of the container app in the status of the VPA that targets the pod's service
  spec    = spec.containers[].resources.requests.cpu           (what was asked for)
  applied = status.containerStatuses[].resources.requests.cpu  (what the kubelet actuated)
  limit   = status.containerStatuses[].resources.limits.cpu
  usage   = CPU usage of the pod from metrics.k8s.io, summed over its containers

With --apply (arm "arbiter" of run_arm.sh, VPA in mode Off): when desired differs from spec by at
least 1 m, the script patches the `resize` subresource of the pod with requests.cpu = desired. The pods
have no CPU limit. There is no arbitration between the pods: every pod is asked to get exactly what its
VPA recommends, in the order of the pod names, and the kubelet decides whether the resize is admitted
(for example Deferred).
Without --apply (arms "inplace" and "iporrecreate") the script only observes.

Output: one CSV row per pod per tick, with CPU in millicores (m):
  t_unix     time of the tick, unix s
  pod, svc   pod name and service (pod label app)
  desired_m  VPA target, empty when the VPA has no recommendation yet
  spec_m     CPU request in the pod spec
  applied_m  CPU request that the kubelet reports as applied; 0 for a pod that is not Running
  limit_m    CPU limit that the kubelet reports as applied, empty when there is none
  usage_m    CPU usage of the pod
  status     Deferred, Infeasible, InProgress, Error or OK; Pending-<phase> for a pod that is not Running
  message    message of the resize condition, or the kubectl error text of a rejected patch
  patched    1 when this tick patched the pod, 0 when it did not try, -1 when the patch was rejected
  restarts, last_term  restart count and last termination reason of the container app

Python standard library only. The cluster is reached through kubectl.
"""
import argparse, csv, json, subprocess, sys, time


def kj(*args):
    """Run `kubectl <args> -o json` and return the decoded JSON.

    Raises RuntimeError with the stderr text when kubectl fails. The call times out after 20 s.
    """
    out = subprocess.run(["kubectl", *args, "-o", "json"], capture_output=True, text=True, timeout=20)
    if out.returncode != 0:
        raise RuntimeError(out.stderr.strip())
    return json.loads(out.stdout)


def raw(path):
    """Run `kubectl get --raw <path>` and return the decoded JSON.

    Used for API paths that have no kubectl resource name, here the metrics API. Raises RuntimeError
    with the stderr text when kubectl fails. The call times out after 20 s.
    """
    out = subprocess.run(["kubectl", "get", "--raw", path], capture_output=True, text=True, timeout=20)
    if out.returncode != 0:
        raise RuntimeError(out.stderr.strip())
    return json.loads(out.stdout)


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
    if v.endswith("n"):  # nanocores
        return float(v[:-1]) / 1e6
    if v.endswith("u"):  # microcores
        return float(v[:-1]) / 1e3
    if v.endswith("m"):  # millicores
        return float(v[:-1])
    return float(v) * 1000  # no suffix: whole cores


def resize_status(pod):
    """Return the in-place resize status of a pod from its conditions.

    Args:
        pod: pod object.
    Returns:
        (status, message). A PodResizePending condition gives its reason as the status (Deferred or
        Infeasible; "Pending" when the reason is missing). Otherwise a PodResizeInProgress condition
        gives "Error" when its reason is Error and "InProgress" in any other case. With neither
        condition the result is ("OK", "").
    """
    for c in pod["status"].get("conditions", []) or []:
        if c["type"] == "PodResizePending":
            return c.get("reason", "Pending"), c.get("message", "")
    for c in pod["status"].get("conditions", []) or []:
        if c["type"] == "PodResizeInProgress":
            if c.get("reason") == "Error":
                return "Error", c.get("message", "")
            return "InProgress", c.get("message", "")
    return "OK", ""


def main():
    """Parse the command line and run the observation loop for --duration seconds.

    Command-line defaults: namespace fairvpa, period 5 s, duration 0 (run until stopped), observe only.
    """
    ap = argparse.ArgumentParser()
    ap.add_argument("--ns", default="fairvpa")
    ap.add_argument("--period", type=float, default=5.0)
    ap.add_argument("--duration", type=float, default=0, help="seconds; 0 = forever")
    ap.add_argument("--apply", action="store_true", help="patch resizes (arm c); otherwise observe only")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    f = open(a.out, "w", newline="")
    w = csv.writer(f)
    w.writerow(["t_unix", "pod", "svc", "desired_m", "spec_m", "applied_m", "limit_m",
                "usage_m", "status", "message", "patched", "restarts", "last_term"])
    t_end = time.time() + a.duration if a.duration else float("inf")
    next_t = time.time()  # start time of the next tick
    while time.time() < t_end:
        now = time.time()
        try:
            pods = kj("-n", a.ns, "get", "pods", "-l", "fairvpa/svc=true")["items"]
            # vpas: name of the targeted Deployment -> CPU target of the container app (m)
            vpas = {}
            try:
                for v in kj("-n", a.ns, "get", "vpa")["items"]:
                    tgt = v["spec"]["targetRef"]["name"]
                    recs = (v.get("status", {}).get("recommendation", {}) or {}).get("containerRecommendations", [])
                    for r in recs:
                        if r["containerName"] == "app":
                            vpas[tgt] = mcpu(r["target"]["cpu"])
            except Exception as e:
                print("vpa read failed:", e, file=sys.stderr)
            # usage: pod name -> CPU usage summed over the containers of the pod (m)
            usage = {}
            try:
                for m in raw(f"/apis/metrics.k8s.io/v1beta1/namespaces/{a.ns}/pods")["items"]:
                    usage[m["metadata"]["name"]] = sum(mcpu(c["usage"]["cpu"]) for c in m["containers"])
            except Exception as e:
                print("metrics read failed:", e, file=sys.stderr)
            for p in sorted(pods, key=lambda p: p["metadata"]["name"]):
                if p["metadata"].get("deletionTimestamp"):  # pod is being deleted
                    continue
                if p["status"].get("phase") != "Running":
                    # a pod that is not Running is logged with applied_m = 0 and no other measurement
                    w.writerow([f"{now:.3f}", p["metadata"]["name"], p["metadata"]["labels"]["app"], None, None, 0, None,
                                None, "Pending-" + str(p["status"].get("phase")), "", 0, None, ""])
                    continue
                name = p["metadata"]["name"]
                svc = p["metadata"]["labels"]["app"]
                c = [c for c in p["spec"]["containers"] if c["name"] == "app"][0]  # spec of the app container
                spec_m = mcpu(c["resources"].get("requests", {}).get("cpu"))
                cs = [s for s in p["status"].get("containerStatuses", []) if s["name"] == "app"]  # its status, if any
                applied = mcpu(cs[0].get("resources", {}).get("requests", {}).get("cpu")) if cs else None
                limit = mcpu(cs[0].get("resources", {}).get("limits", {}).get("cpu")) if cs else None
                restarts = cs[0].get("restartCount", 0) if cs else None
                last_term = ((cs[0].get("lastState") or {}).get("terminated") or {}).get("reason", "") if cs else ""
                desired = vpas.get(svc)
                status, msg = resize_status(p)
                patched = 0
                # apply the VPA target when it differs from the spec by at least 1 m
                if a.apply and desired is not None and abs(desired - spec_m) >= 1:
                    d = int(round(desired))
                    body = {"spec": {"containers": [{"name": "app", "resources": {
                        "requests": {"cpu": f"{d}m"}}}]}}
                    r = subprocess.run(["kubectl", "-n", a.ns, "patch", "pod", name, "--subresource", "resize",
                                        "--type", "strategic", "-p", json.dumps(body)],
                                       capture_output=True, text=True, timeout=20)
                    if r.returncode == 0:
                        patched = 1
                    else:
                        # rejected patch: Infeasible when the error text mentions the node allocatable, else Error
                        status, msg, patched = ("Infeasible" if "allocatable" in r.stderr else "Error"), r.stderr.strip()[:200], -1
                w.writerow([f"{now:.3f}", name, svc, desired, spec_m, applied, limit,
                            None if name not in usage else round(usage[name], 1), status, msg, patched,
                            restarts, last_term])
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
