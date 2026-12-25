#!/usr/bin/env python3
"""CPU sampler for the host and for the kind nodes, started by run_arm.sh and e1b/run_b.sh for each run.

The script reads cgroup v2 files and /proc only. It needs no root and changes nothing. The kind nodes
are docker containers on the host, so their CPU use is read from the cgroup of each container. The
script expects the cgroup layout of docker with the systemd driver
(/sys/fs/cgroup/system.slice/docker-<id>.scope) and node containers whose names start with "mylab99-".

Every --period s it writes one row to <out>/host.csv. CPU values are in cores (1.0 = one full CPU):
  t_unix             time of the sample, unix s
  host_busy          CPU in use on the host (all time that is not idle or iowait)
  host_load1         1-minute load average of the host
  host_psi_some10    CPU pressure of the host: % of the last 10 s in which at least one task waited for CPU
  per kind node <n> (container name without the prefix "mylab99-"):
    <n>_cpu          CPU used by the node container
    <n>_thr_frac     share of CFS periods in which the node container was throttled (0 to 1)
    <n>_psi_some10   CPU pressure inside the node container, same definition as for the host
  split of the test node (--test-node):
    test_pods_cpu      CPU of the pods in the namespace --test-ns
    other_pods_cpu     CPU of all other pods on the node
    node_overhead_cpu  CPU of the node container outside pods (kubelet, container runtime and others)
  other_docker_cpu   CPU of docker containers that are not kind nodes
  host_other_cpu     host_busy minus the CPU of all docker containers
Every 60 s it writes the 10 processes of the host with the highest CPU use over the last interval to
<out>/host_procs.csv: t_unix, rank, pid, comm (process name), cpu (cores).
"""
import argparse, csv, glob, json, os, re, subprocess, time

# Mount point of the cgroup v2 hierarchy.
CG = "/sys/fs/cgroup"
# Clock ticks per second, the unit of the CPU times in /proc/<pid>/stat.
HZ = os.sysconf("SC_CLK_TCK")


def read_kv(path):
    """Read a cgroup file of "key value" lines, such as cpu.stat.

    Args:
        path: file path.
    Returns:
        {key: value as float}. Empty when the file cannot be opened.
    """
    out = {}
    try:
        for line in open(path):
            k, v = line.split()[:2]
            out[k] = float(v)
    except OSError:
        pass
    return out


def psi_some10(path):
    """Read the 10 s average of the "some" line of a pressure stall information (PSI) file.

    Args:
        path: a PSI file, /proc/pressure/cpu or the cpu.pressure file of a cgroup.
    Returns:
        avg10 in percent: the share of the last 10 s in which at least one task was stalled.
        None when the file cannot be opened or has no "some" line.
    """
    try:
        for line in open(path):
            if line.startswith("some"):
                return float(re.search(r"avg10=([\d.]+)", line).group(1))
    except OSError:
        pass
    return None


def host_cpu():
    """Read the cumulative CPU counters of the host from the first line of /proc/stat.

    Returns:
        (total, idle): the sum of the first eight counters of the aggregate cpu line and the sum of
        its idle and iowait counters, both in clock ticks since boot.
    """
    f = open("/proc/stat").readline().split()[1:]
    v = list(map(int, f[:8]))
    return sum(v), v[3] + v[4]  # total, idle+iowait


def containers():
    """List the running docker containers and their cgroup directories.

    Returns:
        {container name: cgroup directory}. A container without a directory
        system.slice/docker-<id>.scope under CG is left out.
    """
    r = subprocess.run(["docker", "ps", "--no-trunc", "--format", "{{.ID}} {{.Names}}"], capture_output=True, text=True)
    out = {}
    for line in r.stdout.split("\n"):
        if line.strip():
            cid, name = line.split()
            d = f"{CG}/system.slice/docker-{cid}.scope"
            if os.path.isdir(d):
                out[name] = d
    return out


def test_pod_uids(node, ns):
    """List the pods on a node and mark those that belong to the test namespace.

    Args:
        node: node name.
        ns: test namespace.
    Returns:
        {pod uid with "-" replaced by "_": True when the pod is in ns, else False}. The underscore
        form is the one used in the names of the pod cgroup directories. None when kubectl fails.
    """
    r = subprocess.run(["kubectl", "get", "pods", "-A", "--field-selector", f"spec.nodeName={node}", "-o", "json"],
                       capture_output=True, text=True, timeout=20)
    if r.returncode:
        return None
    return {p["metadata"]["uid"].replace("-", "_"): p["metadata"]["namespace"] == ns
            for p in json.loads(r.stdout)["items"]}


def pod_dirs(node_dir):
    """Find the cgroup directories of the pods that run inside a kind node container.

    Args:
        node_dir: cgroup directory of the node container.
    Returns:
        {pod uid in underscore form: cgroup directory of the pod}, found below
        kubelet.slice/kubelet-kubepods.slice in directories named kubelet-kubepods*-pod<uid>.slice.
    """
    return {re.search(r"pod([0-9a-f_]{36})\.slice$", d).group(1): d
            for d in glob.glob(node_dir + "/kubelet.slice/kubelet-kubepods.slice/**/kubelet-kubepods*-pod*.slice",
                               recursive=True)
            if re.search(r"pod([0-9a-f_]{36})\.slice$", d)}


def proc_ticks():
    """Read the cumulative CPU time of every process on the host.

    Returns:
        {pid: (process name, CPU time in clock ticks)}, where the CPU time is the sum of the two
        counters utime and stime of /proc/<pid>/stat. A process whose stat file cannot be read or
        parsed is skipped.
    """
    out = {}
    for p in os.listdir("/proc"):
        if p.isdigit():
            try:
                s = open(f"/proc/{p}/stat").read()
                comm = s[s.index("(") + 1:s.rindex(")")]  # the name is enclosed in parentheses and may contain spaces
                f = s[s.rindex(")") + 2:].split()  # fields after the name; index 0 is the process state
                out[int(p)] = (comm, int(f[11]) + int(f[12]))  # utime + stime
            except (OSError, ValueError):
                pass
    return out


def main():
    """Parse the command line and sample until --duration seconds have passed.

    Command-line defaults: period 5 s, test node mylab99-worker3, test namespace fairvpa.
    """
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, help="run directory")
    ap.add_argument("--duration", type=float, required=True)
    ap.add_argument("--period", type=float, default=5)
    ap.add_argument("--test-node", default="mylab99-worker3")
    ap.add_argument("--test-ns", default="fairvpa")
    a = ap.parse_args()
    cons = containers()
    kind = sorted(n for n in cons if n.startswith("mylab99-"))  # node containers of the kind cluster
    other = [n for n in cons if n not in kind]  # every other docker container
    tdir = cons.get(a.test_node)  # cgroup directory of the test node, None when no such container was found
    cols = ["t_unix", "host_busy", "host_load1", "host_psi_some10"]
    for n in kind:
        s = n.replace("mylab99-", "")  # short node name used in the column names
        cols += [f"{s}_cpu", f"{s}_thr_frac", f"{s}_psi_some10"]
    cols += ["test_pods_cpu", "other_pods_cpu", "node_overhead_cpu", "other_docker_cpu", "host_other_cpu"]
    f = open(os.path.join(a.out, "host.csv"), "w", newline="")
    w = csv.writer(f)
    w.writerow(cols)
    pf = open(os.path.join(a.out, "host_procs.csv"), "w", newline="")
    pw = csv.writer(pf)
    pw.writerow(["t_unix", "rank", "pid", "comm", "cpu"])

    def snap():
        """Take one snapshot of all cumulative counters.

        Returns:
            dict with t (unix s), host (result of host_cpu), cg {container: its cpu.stat values},
            pods {pod uid: usage_usec of the pod cgroup on the test node} and uids (result of
            test_pod_uids, {} when the test node container was not found).
        """
        uids = test_pod_uids(a.test_node, a.test_ns) if tdir else {}
        pods = pod_dirs(tdir) if tdir else {}
        return dict(t=time.time(), host=host_cpu(),
                    cg={n: read_kv(d + "/cpu.stat") for n, d in cons.items()},
                    pods={u: read_kv(d + "/cpu.stat").get("usage_usec", 0.0) for u, d in pods.items()}, uids=uids)

    # prev: previous counter snapshot; pprev: previous per-process CPU times; pt: time at which pprev was taken
    prev, pprev, pt = snap(), proc_ticks(), time.time()
    t_end = time.time() + a.duration
    next_t = time.time() + a.period  # time of the next sample
    while time.time() < t_end:
        time.sleep(max(0.0, next_t - time.time()))
        next_t += a.period
        cur = snap()
        dt = cur["t"] - prev["t"]  # length of the interval in s
        (t1, i1), (t2, i2) = prev["host"], cur["host"]
        ncpu = os.cpu_count()
        # host_busy: share of non-idle ticks in the interval, scaled to the number of CPUs
        # (max(1, ...) avoids a division by zero when no tick has elapsed)
        row = {"t_unix": round(cur["t"], 3),
               "host_busy": round(ncpu * ((t2 - t1) - (i2 - i1)) / max(1, t2 - t1), 3),
               "host_load1": float(open("/proc/loadavg").read().split()[0]),
               "host_psi_some10": psi_some10("/proc/pressure/cpu")}

        def cpu_of(n):
            """Return the CPU used by docker container n over the interval, in cores (usage_usec is in microseconds)."""
            return (cur["cg"][n].get("usage_usec", 0) - prev["cg"][n].get("usage_usec", 0)) / 1e6 / dt

        docker_total = 0.0  # CPU of all docker containers, in cores
        for n in kind:
            s = n.replace("mylab99-", "")
            c = cpu_of(n)
            docker_total += c
            # CFS periods elapsed and periods throttled in the interval, for the node container
            dp = cur["cg"][n].get("nr_periods", 0) - prev["cg"][n].get("nr_periods", 0)
            dth = cur["cg"][n].get("nr_throttled", 0) - prev["cg"][n].get("nr_throttled", 0)
            row[f"{s}_cpu"] = round(c, 3)
            row[f"{s}_thr_frac"] = round(dth / dp, 4) if dp > 0 else 0.0
            row[f"{s}_psi_some10"] = psi_some10(cons[n] + "/cpu.pressure")
        oth = sum(cpu_of(n) for n in other)
        docker_total += oth
        if tdir and cur["uids"] is not None:
            # split the CPU of the test node into test pods (tp), other pods (op) and the rest
            tp = op = 0.0
            for u, us in cur["pods"].items():
                c = (us - prev["pods"].get(u, us)) / 1e6 / dt  # a pod first seen in this sample counts as 0
                if cur["uids"].get(u):
                    tp += c
                else:
                    op += c
            row["test_pods_cpu"], row["other_pods_cpu"] = round(tp, 3), round(op, 3)
            row["node_overhead_cpu"] = round(cpu_of(a.test_node) - tp - op, 3)
        row["other_docker_cpu"] = round(oth, 3)
        row["host_other_cpu"] = round(row["host_busy"] - docker_total, 3)
        w.writerow([row.get(c) for c in cols])
        f.flush()
        prev = cur
        if time.time() - pt >= 60:  # once per minute: the 10 busiest processes since the last list
            pc = proc_ticks()
            el = time.time() - pt  # length of the process interval in s
            # (CPU in cores, pid, name) for processes present in both readings, highest CPU first, top 10
            d = sorted(((t - pprev[p][1]) / HZ / el, p, c) for p, (c, t) in pc.items() if p in pprev)[::-1][:10]
            for i, (c, p, comm) in enumerate(d, 1):
                pw.writerow([round(time.time(), 3), i, p, comm, round(c, 3)])
            pf.flush()
            pprev, pt = pc, time.time()
    f.close()
    pf.close()


if __name__ == "__main__":
    main()
