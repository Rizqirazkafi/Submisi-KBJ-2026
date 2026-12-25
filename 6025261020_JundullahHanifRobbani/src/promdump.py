#!/usr/bin/env python3
"""Export the metrics of one run from the kube-prometheus stack of the cluster.

The series come from standard exporters: the container metrics of the kubelet (container_* series),
kube-state-metrics, node-exporter and the Linkerd proxies (scraped through the PodMonitor in
manifests/linkerd-podmonitor.yaml). The script only reads: it calls the Prometheus HTTP API through
the proxy of the Kubernetes API server, with kubectl.

Usage: promdump.py --out <run dir> --start <unix s> --end <unix s> [--step <s>, default 10]
Output: <out>/prom.csv in long format with the columns
  t_unix  sample time, unix s
  series  key of the query in QUERIES
  labels  labels of the series as "name=value;name=value", sorted by name
  value   sample value, in the unit given for the query below
A query that fails is reported on stdout and skipped.
"""
import argparse, csv, json, os, subprocess, urllib.parse

# API server proxy path of the range query endpoint of Prometheus (service
# monitoring-kube-prometheus-prometheus, port 9090, namespace monitoring).
PROM = "/api/v1/namespaces/monitoring/services/http:monitoring-kube-prometheus-prometheus:9090/proxy/api/v1/query_range"
# Namespace of the experiment services.
NS = "fairvpa"
# Series key -> PromQL expression. Rates are taken over 1 min for the container and host series and
# over 30 s for the Linkerd series.
QUERIES = {
    # Per container of the experiment services, from the container metrics of the kubelet:
    # CPU use in cores, memory working set in MiB, and the share of CFS periods that were throttled.
    "pod_cpu_cores": f'sum by (pod, container) (rate(container_cpu_usage_seconds_total{{namespace="{NS}", container!=""}}[1m]))',
    "pod_mem_working_set_mib": f'sum by (pod, container) (container_memory_working_set_bytes{{namespace="{NS}", container!=""}}) / 2^20',
    "pod_cfs_throttled_frac": f'sum by (pod, container) (rate(container_cpu_cfs_throttled_periods_total{{namespace="{NS}", container!=""}}[1m]))'
                              f' / sum by (pod, container) (rate(container_cpu_cfs_periods_total{{namespace="{NS}", container!=""}}[1m]))',
    # Requests in the pod spec as seen by kube-state-metrics (one series per container and resource).
    "pod_request": f'kube_pod_container_resource_requests{{namespace="{NS}"}}',
    # CPU use in cores of everything that runs on the test node, summed per namespace.
    "worker3_ns_cpu_cores": 'sum by (namespace) (rate(container_cpu_usage_seconds_total{node="mylab99-worker3", container!=""}[1m]))',
    # Host CPU in use, in cores. The kind nodes share the kernel of the host, so node-exporter reports the
    # whole host on every node (one series per node, all equal up to sampling). The maximum keeps one.
    "host_cpu_busy_cores": 'max(sum by (instance) (rate(node_cpu_seconds_total{mode!="idle", mode!="iowait"}[1m])))',
    # Linkerd inbound latency per service (label deployment) in ms, as the 90th and 99th percentile of the
    # proxy histograms, and the inbound response rate per service in responses/s.
    "linkerd_p90_ms": f'histogram_quantile(0.9, sum by (le, deployment) (rate(response_latency_ms_bucket{{namespace="{NS}", direction="inbound"}}[30s])))',
    "linkerd_p99_ms": f'histogram_quantile(0.99, sum by (le, deployment) (rate(response_latency_ms_bucket{{namespace="{NS}", direction="inbound"}}[30s])))',
    "linkerd_rps": f'sum by (deployment) (rate(response_total{{namespace="{NS}", direction="inbound"}}[30s]))',
}


def query_range(q, start, end, step):
    """Run one range query on Prometheus.

    Args:
        q: PromQL expression.
        start, end: time range in unix s.
        step: resolution in s.
    Returns:
        The list data.result of the response: one entry per series, with its labels under "metric" and
        its samples under "values" as [time, value] pairs.
    Raises:
        RuntimeError with the first 200 characters of stderr when kubectl fails. The call times out
        after 60 s.
    """
    path = PROM + "?" + urllib.parse.urlencode({"query": q, "start": start, "end": end, "step": step})
    r = subprocess.run(["kubectl", "get", "--raw", path], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError(r.stderr.strip()[:200])
    return json.loads(r.stdout)["data"]["result"]


def main():
    """Parse the command line, run every query in QUERIES and write <out>/prom.csv.

    For each query one line with the number of series and points, or the failure, is printed.
    """
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--start", type=float, required=True)
    ap.add_argument("--end", type=float, required=True)
    ap.add_argument("--step", type=float, default=10)
    a = ap.parse_args()
    with open(os.path.join(a.out, "prom.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["t_unix", "series", "labels", "value"])
        for name, q in QUERIES.items():
            try:
                res = query_range(q, a.start, a.end, a.step)
            except Exception as e:
                print(f"{name}: FAILED {e}")
                continue
            n = 0  # number of points written for this query
            for s in res:
                # labels of the series as one string, without the metric name and the labels job, endpoint,
                # service, instance and uid
                lab = ";".join(f"{k}={v}" for k, v in sorted(s["metric"].items()) if k not in ("__name__", "job", "endpoint", "service", "instance", "uid"))
                for t, v in s["values"]:
                    w.writerow([t, name, lab, v])
                    n += 1
            print(f"{name}: {len(res)} series, {n} points")


if __name__ == "__main__":
    main()
