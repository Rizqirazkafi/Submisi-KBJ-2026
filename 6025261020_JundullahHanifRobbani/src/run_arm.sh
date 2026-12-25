#!/usr/bin/env bash
# run_arm.sh: run one repetition of the status quo experiment (stock VPA path, two services A and B).
#
# Usage: ./run_arm.sh <arm> <rep>
#   arm  inplace       stock VPA with updateMode InPlace
#        iporrecreate  stock VPA with updateMode InPlaceOrRecreate
#        arbiter       VPA in mode Off; arbiter.py applies each VPA target to its pod directly (in-place
#                      resize) with no arbitration between the services
#   rep  repetition number (integer); used only in the name of the output directory
#
# Load timeline on the load generator clock (seconds since the load generator started):
#     0-60   warm-up, both services at LOW requests/s
#    60      service A steps to HIGH       (analysis time t = 0)
#   240      service B steps to HIGH       (t = 180 s)
#   840      both services return to LOW   (t = 780 s), after 10 min of equal high demand
#   960      end of the run
# One request costs 10 ms of CPU (COST_MS in manifests/10-services.yaml), so 100 requests/s = 1 CPU.
#
# Output: data/<arm>_r<rep>/ with run.log, vpa_objects.yaml, node_alloc_start.txt, worker3_cpu_cap_m.txt,
#   arbiter.csv, host.csv, vpa_updater.log, events.jsonl, loadgen.log, latency.csv, prom.csv, pods_end.txt and
#   vpa_end.yaml. analyze.py and fairness_e1.py read arbiter.csv, latency.csv and loadgen.log.
# The test node is the kind node mylab99-worker3. Requires kubectl, docker and python3 on the host.

# Stop at the first failing command, unset variable or failing pipeline stage.
set -euo pipefail

# Arguments, the namespace of the services and the load generator, and the output directory (relative to the
# directory of this script).
ARM=$1; REP=$2; NS=fairvpa
cd "$(dirname "$0")"
OUT=data/${ARM}_r${REP}; mkdir -p $OUT
# Load levels in requests/s (LOW = 0.2 CPU, HIGH = 2.0 CPU at 10 ms per request) and length of the run in s.
LOW=20; HIGH=200; DUR=960
# log <message>: write a time-stamped message to the terminal and to run.log.
log(){ echo "$(date -Is) [$ARM r$REP] $*" | tee -a $OUT/run.log; }
# VPA updateMode of the arm. An unknown arm ends the script with exit status 2.
case $ARM in inplace) MODE=InPlace;; iporrecreate) MODE=InPlaceOrRecreate;; arbiter) MODE=Off;; *) exit 2;; esac

# Stage 1: reset. Remove the load generator, the VPA objects and checkpoints and the services of the previous
# run, and restart the stock VPA recommender so that it starts without usage history.
log "reset: delete loadgen, VPAs, checkpoints, service pods; restart recommender"
kubectl -n $NS delete pod loadgen --ignore-not-found --wait=true
kubectl -n $NS delete vpa --all --ignore-not-found
kubectl -n $NS delete verticalpodautoscalercheckpoints --all --ignore-not-found
kubectl -n $NS delete deploy svc-a svc-b --ignore-not-found --wait=true
kubectl -n $NS wait --for=delete pod -l fairvpa/svc=true --timeout=120s || true
kubectl -n kube-system rollout restart deploy/vpa-recommender
kubectl -n kube-system rollout status deploy/vpa-recommender --timeout=120s

# Stage 2: create services A and B (initial CPU request 250m each) and wait until both are rolled out.
kubectl apply -f manifests/10-services.yaml
kubectl -n $NS rollout status deploy/svc-a --timeout=120s
kubectl -n $NS rollout status deploy/svc-b --timeout=120s

# Stage 3: one VPA object per service. Only CPU is controlled; a recommendation is never below 50m.
for s in a b; do cat <<V | kubectl apply -f -
apiVersion: autoscaling.k8s.io/v1
kind: VerticalPodAutoscaler
metadata: {name: vpa-$s, namespace: $NS}
spec:
  targetRef: {apiVersion: apps/v1, kind: Deployment, name: svc-$s}
  updatePolicy: {updateMode: "$MODE"}
  resourcePolicy:
    containerPolicies:
    - {containerName: app, controlledResources: [cpu], minAllowed: {cpu: 50m}}
V
done

# Stage 4: record the starting state: the VPA objects, the allocated resources of the test node, and the
# physical CPU cap of the node container in millicores (docker --cpus).
kubectl -n $NS get vpa -o yaml > $OUT/vpa_objects.yaml
kubectl describe node mylab99-worker3 | sed -n '/Allocated resources/,/Events/p' > $OUT/node_alloc_start.txt
docker inspect -f '{{.HostConfig.NanoCpus}}' mylab99-worker3 | awk '{print $1/1e6}' > $OUT/worker3_cpu_cap_m.txt  # physical cap (docker --cpus), millicores

# Stage 5: start the observers in the background. They run 60 s longer than the load.
#   arbiter.py   every 5 s, per pod: VPA target, CPU request in the pod spec, CPU request applied by the
#                kubelet, CPU usage and resize status -> arbiter.csv. With --apply (arm "arbiter" only) it also
#                patches each pod to its VPA target.
#   hostmon.py   CPU use of the host and of the kind nodes -> host.csv
#   kubectl      log of the VPA updater -> vpa_updater.log; events of the namespace -> events.jsonl
APPLY=""; [ $ARM = arbiter ] && APPLY=--apply
python3 arbiter.py --out $OUT/arbiter.csv --duration $((DUR+60)) $APPLY 2> $OUT/arbiter.err &
APID=$!
python3 hostmon.py --out $OUT --duration $((DUR+60)) 2> $OUT/hostmon.err &
HPID=$!
kubectl -n kube-system logs -f deploy/vpa-updater --since=1s > $OUT/vpa_updater.log 2>&1 &
UPID=$!
kubectl get events -n $NS -w -o json > $OUT/events.jsonl 2>/dev/null &
EPID=$!

# Stage 6: start the load generator pod on a node labelled fairvpa/role=loadgen. SCHED_A and SCHED_B are step
# schedules "<second>:<requests/s>,..." on the load generator clock; DURATION is in seconds.
cat <<P | kubectl apply -f -
apiVersion: v1
kind: Pod
metadata: {name: loadgen, namespace: $NS}
spec:
  nodeSelector: {fairvpa/role: loadgen}
  restartPolicy: Never
  containers:
  - name: lg
    image: docker.io/fairvpa/loadgen:v2
    imagePullPolicy: Never
    env:
    - {name: TARGETS, value: "A=http://svc-a.$NS:8080/work,B=http://svc-b.$NS:8080/work"}
    - {name: SCHED_A, value: "0:$LOW,60:$HIGH,840:$LOW"}
    - {name: SCHED_B, value: "0:$LOW,240:$HIGH,840:$LOW"}
    - {name: DURATION, value: "$DUR"}
    - {name: OUT, value: /out/latency.csv}
    volumeMounts: [{name: out, mountPath: /out}]
    resources: {requests: {cpu: 500m, memory: 256Mi}}
  volumes: [{name: out, emptyDir: {}}]
P

# Stage 7: wait until the load generator is ready and then until it prints DONE (polled every 15 s). Copy its
# log and the per-request latency file (one row per request).
kubectl -n $NS wait --for=condition=Ready pod/loadgen --timeout=60s
log "loadgen started"
until kubectl -n $NS logs loadgen | grep -q DONE; do sleep 15; done
kubectl -n $NS logs loadgen > $OUT/loadgen.log
kubectl -n $NS cp loadgen:/out/latency.csv $OUT/latency.csv
log "loadgen done; $(wc -l < $OUT/latency.csv) latency rows"

# Stage 8: export Prometheus metrics from 30 s before the load generator start (T0, unix seconds) until now.
T0=$(awk '/^START/{print $2}' $OUT/loadgen.log); python3 promdump.py --out $OUT --start $((T0-30)) --end $(date +%s) > $OUT/promdump.log 2>&1 || true

# Stage 9: wait for the observers that end by themselves, stop the two log followers, save the final pod and
# VPA state, and delete the load generator pod.
wait $APID || true
wait $HPID || true
kill $UPID $EPID 2>/dev/null || true
kubectl -n $NS get pods -o wide > $OUT/pods_end.txt
kubectl -n $NS get vpa -o yaml > $OUT/vpa_end.yaml
kubectl -n $NS delete pod loadgen --wait=false
log "arm finished"
