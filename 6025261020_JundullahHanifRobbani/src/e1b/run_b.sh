#!/usr/bin/env bash
# run_b.sh: run one experiment of the division-rule comparison (one scenario, one arm, one repetition).
#
# Usage: e1b/run_b.sh <scenario> <policy> <demand> <rep>
#   scenario  a name defined in scenarios.sh: H1 (Overload), H2 (Near capacity), H0 (calibration), V90 and V100
#             (validation). S1-S9 are defined as well; the paper does not report them.
#   policy    the arm.
#     P1rec ... P7rec   The division rule runs in the cluster inside the fair-recommender (fairrec/, namespace
#                       fairrec), which writes the result as the VPA target. The stock VPA updater applies the
#                       target in place (updateMode InPlace) and arbiter_b.py only observes. Rules, as named
#                       in the paper: P1 Static, P2 Pro-rata, P3 Max-min, P5 Credit, P6 DRF, P7 First-come.
#                       P4 (priority order) is implemented but not reported.
#     Uip, Uior, Upre   Stock VPA recommender with updateMode InPlace (Uip), InPlaceOrRecreate (Uior), or InPlace
#                       with resize preemption (KEP-5836) left enabled on the test node (Upre).
#     P0, P0v, P1 ... P5  Arms without the in-cluster recommender. arbiter_b.py computes the rule and patches the
#                       pods itself (P0: it applies the stock VPA target without arbitration; P0v: the stock VPA
#                       applies its own target in place and arbiter_b.py only observes). These arms use
#                       manifests/svc.tmpl.yaml and control CPU only.
#   demand    how the CPU demand of a tenant is estimated.
#     oracle  scheduled request rate x CPU cost per request (the "scheduled claim" of the paper); rec arms
#             multiply it by DEMAND_MARGIN
#     usage   90th percentile of the measured CPU usage over the last 60 s x 1.15
#   rep       repetition number; it is also passed to the load generator as its random seed
#
# Environment variables (all optional):
#   TAG             label appended to the policy field of the output directory name (the drivers pass the regime)
#   CPU_REGIME      weight (default): pods have CPU requests only, which act as cgroup CPU weights, so a pod may
#                   use idle CPU beyond its request. cap: CPU limit = CPU request and the VPA controls both, so
#                   an allocation is a hard cap even when the node has idle CPU. The paper reports the cap regime.
#   CAP_CPUS        physical CPU cap of the test node container during this run, in cores (docker --cpus). It is
#                   set back to 4.5 on exit. Unset: the cap is left as it is.
#   DEMAND_MARGIN   multiplier on the oracle demand in the fair-recommender (default 1.0; the drivers pass 1.25)
#   RESOURCES       resources controlled by the VPA and the recommender (default cpu,memory)
#   LATBETA         weight of the latency factor in the recommender's CPU demand (default 1; 0 = factor off)
#   BUDGET_M, BUDGET_MEM_MI   fixed recommender budget for CPU (m) and memory (MiB). Unset: the recommender
#                   computes the budget from the node. The Kubelet-only arm sets both far above the node.
#   PRIO            priorities for P4 (default svc-b=2,svc-a=1: the later arrival B has the higher priority)
#   ALPHA           credit-to-weight gain of P5 (default 1.0)
#   LOWPRIO         service letters, separated by spaces, that get the PriorityClass fairvpa-low (default: none)
#   NOPROXY         1 = services run without the Linkerd sidecar (default: sidecar injected)
#
# Output: data/<scenario>_<policy>[-<TAG>]_<demand>_r<rep>/ with
#   run.log            progress messages, including "loadgen START <unix time>"
#   scenario.json      parameters of the run (read by the analysis scripts)
#   latency.csv        one row per request: send time, service, latency in ms, ok flag
#   arbiter.csv        every 5 s per service: oracle demand, target, CPU request in the spec and as applied by
#                      the kubelet (m), resize status, restarts
#   host.csv           CPU use of the host and of the kind nodes (cores); prom.csv: Prometheus export
#   recommender.log, recommender_config.yaml   decisions and configuration of the fair-recommender (rec arms)
#   vpa_updater.log, events.jsonl, loadgen.log, vpa_objects.yaml, node_alloc_start.txt, node_preemption.json,
#   worker3_cpu_cap_m.txt, pods_end.txt, and vpa_recommender.log (stock-VPA arms)
# The test node is the kind node mylab99-worker3; its CPU request budget for the managed services is 3000m.
# Requires kubectl, docker and python3 on the host.

# Stop at the first failing command, unset variable or failing pipeline stage.
set -euo pipefail

# Arguments. NS: namespace of the services and the load generator. RNS: namespace of the fair-recommender.
SC=$1; POL=$2; DEM=$3; REP=$4; NS=fairvpa; RNS=fairrec
# Run from this directory and load the variables of the scenario (SVCS, SCHED_<X>, DUR, ...) from scenarios.sh.
cd "$(dirname "$0")"; source scenarios.sh; scenario $SC
# Skip switch: while a file named SKIP_WEIGHT_H1 exists in this directory, H1 runs in the weight regime end
# here, before anything is created or changed. Remove the file to run them again.
if [ "$SC" = H1 ] && [ "${CPU_REGIME:-weight}" = weight ] && [ -f SKIP_WEIGHT_H1 ]; then
  echo "$(date -Is) SKIPPED $SC $POL weight r$REP (SKIP_WEIGHT_H1 is set)"; exit 0; fi
# Output directory of the run and logging helper (terminal and run.log).
OUT=data/${SC}_${POL}${TAG:+-$TAG}_${DEM}_r${REP}; mkdir -p $OUT  # TAG: label for ablations (e.g. lat0), kept out of the 4-field split
log(){ echo "$(date -Is) [$SC $POL $DEM r$REP] $*" | tee -a $OUT/run.log; }

# Settings derived from the policy label:
#   MODE  VPA updateMode; Off unless the VPA itself applies the recommendation
#   REC   VPA field that selects the fair-recommender (rec arms), otherwise empty
#   UP    1 for the stock-VPA arms Uip, Uior and Upre
#   V3    1 for rec and stock-VPA arms
MODE=Off; [ $POL = P0v ] && MODE=InPlace
REC=""; if [[ $POL == *rec ]]; then MODE=InPlace; REC="  recommenders: [{name: fair-recommender}]"; fi
UP=""; case $POL in Uip|Upre) MODE=InPlace; UP=1;; Uior) MODE=InPlaceOrRecreate; UP=1;; esac
V3=""; [ -n "$REC$UP" ] && V3=1   # v3 services, CPU+memory VPA control, memory budget
# Resources controlled by the VPA and the recommender.
RESOURCES=${RESOURCES:-cpu,memory}
# CPU regime (see the header). In the weight regime the CPU weights decide the division only when the node
# container is saturated, so CAP_CPUS should then be set close to the 3000m budget plus the CPU that the rest
# of the node uses. Any value other than weight or cap ends the script with exit status 2.
CPU_REGIME=${CPU_REGIME:-weight}; [[ $CPU_REGIME == weight || $CPU_REGIME == cap ]] || { echo "CPU_REGIME must be weight|cap"; exit 2; }
# Optional physical CPU cap of the node container for this run. The EXIT trap sets it back to 4.5 cores.
if [ -n "${CAP_CPUS:-}" ]; then
  trap 'docker update --cpus 4.5 mylab99-worker3 >/dev/null && echo "restored worker3 cap 4.5"' EXIT
  docker update --cpus "$CAP_CPUS" mylab99-worker3 >/dev/null
fi

# Stage 1: pre-flight check. The log line records the regime and the current CPU cap of the node container.
log "reset (cpu_regime=$CPU_REGIME, worker3 cap=$(docker inspect -f '{{.HostConfig.NanoCpus}}' mylab99-worker3 | awk '{print $1/1e9}'))"
# Guard: the CPU requests left for the managed services on the test node must be exactly 3000m. The embedded
# Python sums the CPU requests of every pod on the node except the managed ones (all pods of namespace fairvpa
# other than the pod "placeholder"), ignoring finished and terminating pods, and prints 8000m (the CPU of the
# node assumed here) minus that sum. If the result is not 3000 the run aborts with exit status 3.
BUDGET=$(kubectl get pods -A --field-selector spec.nodeName=mylab99-worker3 -o json | python3 -c '
import json,sys
m=lambda v:(float(v[:-1]) if v.endswith("m") else float(v)*1000)
t=0
for p in json.load(sys.stdin)["items"]:
    md=p["metadata"]
    if p["status"].get("phase") in ("Succeeded","Failed") or md.get("deletionTimestamp"): continue
    if md["namespace"]=="fairvpa" and md["name"]!="placeholder": continue
    cs=p["spec"]["containers"]+[i for i in p["spec"].get("initContainers",[]) or [] if i.get("restartPolicy")=="Always"]
    t+=sum(m(str((c.get("resources",{}).get("requests") or {}).get("cpu","0"))) for c in cs)
print(int(8000-t))')
if [ "$BUDGET" != 3000 ]; then log "ABORT: CPU request budget on worker3 is ${BUDGET}m, expected 3000m (resize the placeholder)"; exit 3; fi

# Stage 2: reset. Remove the load generator, the VPA objects and checkpoints, the services and the memory
# placeholder of the previous run, and restart the stock VPA recommender so that it starts without history.
kubectl -n $NS delete pod loadgen --ignore-not-found --wait=true
kubectl -n $NS delete vpa --all --ignore-not-found
kubectl -n $NS delete verticalpodautoscalercheckpoints --all --ignore-not-found
kubectl -n $NS delete deploy -l fairvpa/svc=true --ignore-not-found --wait=true
kubectl -n $NS wait --for=delete pod -l fairvpa/svc=true --timeout=120s || true
kubectl -n $NS delete pod placeholder-mem --ignore-not-found --wait=true
kubectl -n kube-system rollout restart deploy/vpa-recommender
kubectl -n kube-system rollout status deploy/vpa-recommender --timeout=120s

# Stage 3: memory budget (rec and stock-VPA arms, scenarios that set MEMBUDGET_MI).
if [ -n "$V3" ] && [ -n "$MEMBUDGET_MI" ]; then
  # A placeholder pod that requests only memory leaves exactly MEMBUDGET_MI MiB of memory requests free on the
  # test node for the managed services. The embedded Python prints the free amount in MiB: allocatable memory
  # of the node minus the memory requests of all its pods that have not finished.
  FREE=$(kubectl get pods -A --field-selector spec.nodeName=mylab99-worker3 -o json | python3 -c '
import json,sys,subprocess
def mi(v):
    for s,m in (("Ki",1/1024),("Mi",1),("Gi",1024)):
        if v.endswith(s): return float(v[:-2])*m
    return float(v)/2**20
pods=[p for p in json.load(sys.stdin)["items"] if p["status"].get("phase") not in ("Succeeded","Failed")]
alloc=mi(json.loads(subprocess.check_output(["kubectl","get","node","mylab99-worker3","-o","json"]))["status"]["allocatable"]["memory"])
used=sum(mi(((c.get("resources") or {}).get("requests") or {}).get("memory","0")) for p in pods
         for c in p["spec"]["containers"]+[i for i in p["spec"].get("initContainers",[]) or [] if i.get("restartPolicy")=="Always"])
print(int(alloc-used))')
  # Size of the placeholder (MiB) = free memory requests - budget.
  PH=$((FREE - MEMBUDGET_MI))
  log "memory placeholder: free ${FREE}Mi, placeholder ${PH}Mi, budget ${MEMBUDGET_MI}Mi"
  cat <<P | kubectl apply -f -
apiVersion: v1
kind: Pod
metadata: {name: placeholder-mem, namespace: $NS, labels: {app: placeholder-mem}}
spec:
  priorityClassName: fairvpa-placeholder
  nodeSelector: {fairvpa/role: test}
  tolerations: [{key: fairvpa/test, operator: Exists, effect: NoSchedule}]
  containers:
  - name: pause
    image: registry.k8s.io/pause:3.10
    resources:
      requests: {memory: ${PH}Mi}   # memory only, so the CPU budget stays exactly 3000m
      limits: {memory: ${PH}Mi}
P
  kubectl -n $NS wait --for=condition=Ready pod/placeholder-mem --timeout=60s
fi

# Stage 4 (rec arms): new recommender configuration and a new recommender pod, so that no demand history and
# no credit carry over from the previous run.
if [ -n "$REC" ]; then  # fresh config (no t_start yet) and fresh recommender state (history, credits)
  # Delete the ConfigMap first. 'kubectl apply' keeps keys that earlier runs added with 'kubectl patch', and
  # leftover sched_ or calls_ keys of another scenario would inflate the oracle demand (for example
  # calls_svc-e=svc-b left by S7-S9).
  kubectl -n $RNS delete configmap fair-recommender-config --ignore-not-found
  # Keys: policy (the label without "rec"), demand mode, period (s), controlled resources, latency weight,
  # default latency objective (ms), P5 gain, demand margin, P4 priorities, and the optional budget overrides
  # BUDGET_M (m) and BUDGET_MEM_MI (MiB). Without an override the recommender computes the budget from the node.
  kubectl -n $RNS create configmap fair-recommender-config --dry-run=client -o yaml \
    --from-literal=policy=${POL%rec} --from-literal=demand=$DEM --from-literal=period=5 \
    --from-literal=resources=$RESOURCES --from-literal=latency_beta=${LATBETA:-1} --from-literal=slo_ms=500 \
    --from-literal=alpha=${ALPHA:-1.0} --from-literal=demand_margin=${DEMAND_MARGIN:-1.0} --from-literal=prio=${PRIO:-svc-b=2,svc-a=1} \
    ${BUDGET_M:+--from-literal=budget_m=$BUDGET_M} ${BUDGET_MEM_MI:+--from-literal=budget_mem_mi=$BUDGET_MEM_MI} | kubectl apply -f -
  # Restart the recommender and wait for the rollout.
  kubectl -n $RNS rollout restart deploy/fair-recommender
  kubectl -n $RNS rollout status deploy/fair-recommender --timeout=120s
  # Wait until exactly one recommender pod is left, so that the previous pod cannot write recommendations
  # alongside the new one.
  until [ "$(kubectl -n $RNS get pods -l app=fair-recommender --no-headers | wc -l)" = 1 ]; do sleep 2; done
fi

# Stage 5: VPA container policy. Rec and stock-VPA arms: the VPA controls RESOURCES of the container "app", as
# requests only (weight regime) or as requests and limits (cap regime), with lower bounds of 50m CPU and 64Mi
# memory; the Linkerd sidecar container is not controlled. Other arms: CPU only, lower bound 50m.
if [ -n "$V3" ]; then
  CV=RequestsOnly; [ $CPU_REGIME = cap ] && CV=RequestsAndLimits
  VCTRL="controlledResources: [${RESOURCES//,/, }], controlledValues: $CV, minAllowed: {cpu: 50m, memory: 64Mi}"
  POLICIES_YAML="    - {containerName: app, $VCTRL}
    - {containerName: linkerd-proxy, mode: \"Off\"}"
else
  POLICIES_YAML="    - {containerName: app, controlledResources: [cpu], minAllowed: {cpu: 50m}}"
fi

# Stage 6: resize preemption (KEP-5836) on the test node. It stays enabled only for the Upre arm; for every
# other arm the podPreemptionPolicy of the node disables it. The feature gate itself must be enabled for the
# whole cluster. The resulting node setting is saved to node_preemption.json.
if [ $POL = Upre ]; then PP='{"spec":{"podPreemptionPolicy":null}}'; else PP='{"spec":{"podPreemptionPolicy":{"disableResizePreemption":["fairvpa-experiment"]}}}'; fi
kubectl patch node mylab99-worker3 --type merge -p "$PP" >/dev/null
kubectl get node mylab99-worker3 -o jsonpath='{.spec.podPreemptionPolicy}' > $OUT/node_preemption.json; echo >> $OUT/node_preemption.json
log "worker3 podPreemptionPolicy: $(cat $OUT/node_preemption.json)"

# Stage 7: create the services. For each service letter s of the scenario: read its scenario variables, create
# its Deployment and Service from the template, create its VPA object, and append its entries to
#   TARGETS    targets of the load generator        SCHEDARGS  schedule, cost and call arguments of arbiter_b.py
#   ENVS       SCHED_<X> variables of the load generator pod     SCJSON  per-service part of scenario.json
TARGETS=""; SCHEDARGS=(); ENVS=""; SCJSON=""
for s in $SVCS; do
  # Scenario variables of service s: schedule SC_S, memory ballast BAL (MiB), CPU cost COST (ms per request),
  # lognormal sigma of the cost SIG, non-CPU wait SLP (ms per request), memory per request MKB (kB), downstream
  # service DWN, latency objective SLO (ms).
  S=${s^^}; eval "SC_S=\$SCHED_$S"; eval "BAL=\${BALLAST_$S:-0}"
  eval "COST=\${COST_$S:-10} SIG=\${SIGMA_$S:-0} SLP=\${SLEEP_$S:-0} MKB=\${MEMKB_$S:-0} DWN=\${DOWN_$S:-} SLO=\${SLO_$S:-500}"
  # Rec and stock-VPA arms use manifests/svc.v3.tmpl.yaml: priority class, service parameters as container
  # environment, memory limit MEMLIM and, in the cap regime, a CPU limit of 250m (equal to the initial request).
  if [ -n "$V3" ]; then
    PC=fairvpa-same; [[ " ${LOWPRIO:-} " == *" $s "* ]] && PC=fairvpa-low
    EL="{name: COST_MS, value: \"$COST\"}, {name: BALLAST_MI, value: \"$BAL\"}, {name: COST_SIGMA, value: \"$SIG\"}, {name: SLEEP_MS, value: \"$SLP\"}, {name: MEM_PER_REQ_KB, value: \"$MKB\"}"
    [ -n "$DWN" ] && EL+=", {name: DOWNSTREAM, value: \"http://svc-$DWN.$NS:8080/work\"}"
    CAPX="s/^NOOP//"; [ $CPU_REGIME = cap ] && CAPX="s/limits: {memory: MEMLIM}/limits: {cpu: 250m, memory: MEMLIM}/"  # limit = initial request
    # NOPROXY=1: the services run without the Linkerd sidecar (default: sidecar injected).
    PROXYX="s/^NOOP//"; [ "${NOPROXY:-0}" = 1 ] && PROXYX="s/linkerd.io\/inject: enabled/linkerd.io\/inject: disabled/"
    sed -e "$CAPX" -e "$PROXYX" -e "s/NAME/$s/g" -e "s|ENVLIST|$EL|" -e "s/MEMLIM/$MEMLIM/" -e "s/priorityClassName: fairvpa-same/priorityClassName: $PC/" manifests/svc.v3.tmpl.yaml | kubectl apply -f -
  else
    sed "s/NAME/$s/g" manifests/svc.tmpl.yaml | kubectl apply -f -
  fi
  # VPA object of service s. Rec arms add the "recommenders" field, so that the fair-recommender serves it.
  cat <<V | kubectl apply -f -
apiVersion: autoscaling.k8s.io/v1
kind: VerticalPodAutoscaler
metadata: {name: vpa-$s, namespace: $NS}
spec:
  targetRef: {apiVersion: apps/v1, kind: Deployment, name: svc-$s}
$REC
  updatePolicy: {updateMode: "$MODE"}
  resourcePolicy:
    containerPolicies:
$POLICIES_YAML
V
  # Entries of service s for the load generator, the observer, the recommender configuration (rec arms: its
  # schedule, cost, latency objective and downstream call) and scenario.json.
  TARGETS+="${TARGETS:+,}$S=http://svc-$s.$NS:8080/work"
  SCHEDARGS+=(--sched "svc-$s=$SC_S" --cost "svc-$s=$COST")
  [ -n "$DWN" ] && SCHEDARGS+=(--calls "svc-$s=svc-$DWN")
  CALLS=""; [ -n "$DWN" ] && CALLS=",\"calls_svc-$s\":\"svc-$DWN\""
  [ -n "$REC" ] && kubectl -n $RNS patch configmap fair-recommender-config --type merge -p "{\"data\":{\"sched_svc-$s\":\"$SC_S\",\"cost_svc-$s\":\"$COST\",\"slo_svc-$s\":\"$SLO\"$CALLS}}"
  SCJSON+="${SCJSON:+,}\"svc-$s\":{\"sched\":\"$SC_S\",\"cost_ms\":$COST,\"cost_sigma\":$SIG,\"sleep_ms\":$SLP,\"mem_per_req_kb\":$MKB,\"ballast_mi\":$BAL,\"downstream\":\"$DWN\",\"slo_ms\":$SLO}"
  ENVS+="    - {name: SCHED_$S, value: \"$SC_S\"}"$'\n'
done

# Stage 8: wait for all services, then record the starting state: the allocated resources of the node, the
# physical CPU cap of the node container (millicores), the VPA objects, and scenario.json with the parameters
# of this run.
for s in $SVCS; do kubectl -n $NS rollout status deploy/svc-$s --timeout=180s; done
kubectl describe node mylab99-worker3 | sed -n '/Allocated resources/,/Events/p' > $OUT/node_alloc_start.txt
docker inspect -f '{{.HostConfig.NanoCpus}}' mylab99-worker3 | awk '{print $1/1e6}' > $OUT/worker3_cpu_cap_m.txt  # physical cap (docker --cpus), millicores
kubectl -n $NS get vpa -o yaml > $OUT/vpa_objects.yaml
echo "{\"scenario\":\"$SC\",\"dur\":$DUR,\"arrival\":\"$ARRIVAL\",\"seed\":$REP,\"ctrl\":\"$CTRL\",\"mem_budget_mi\":\"$MEMBUDGET_MI\",\"memlim\":\"$MEMLIM\",\"latency_beta\":\"${LATBETA:-1}\",\"resources\":\"$RESOURCES\",\"lowprio\":\"${LOWPRIO:-}\",\"cpu_regime\":\"$CPU_REGIME\",\"demand_margin\":\"${DEMAND_MARGIN:-1.0}\",\"linkerd_proxy\":\"$([ "${NOPROXY:-0}" = 1 ] && echo off || echo on)\",\"budget_m_override\":\"${BUDGET_M:-}\",\"budget_mem_mi_override\":\"${BUDGET_MEM_MI:-}\",\"services\":{$SCJSON}}" > $OUT/scenario.json

# Stage 9: start the load generator pod on a node labelled fairvpa/role=loadgen. It sends open-loop load that
# follows the SCHED_<X> step schedules. TIMEOUT_MS: request timeout in ms. SEED: the repetition number.
cat <<P | kubectl apply -f -
apiVersion: v1
kind: Pod
metadata: {name: loadgen, namespace: $NS}
spec:
  nodeSelector: {fairvpa/role: loadgen}
  restartPolicy: Never
  containers:
  - name: lg
    image: docker.io/fairvpa/loadgen:v4
    imagePullPolicy: Never
    env:
    - {name: TARGETS, value: "$TARGETS"}
$ENVS    - {name: DURATION, value: "$DUR"}
    - {name: TIMEOUT_MS, value: "2000"}
    - {name: ARRIVAL, value: "$ARRIVAL"}
    - {name: SEED, value: "$REP"}
    - {name: CTRL, value: "$CTRL"}
    - {name: OUT, value: /out/latency.csv}
    volumeMounts: [{name: out, mountPath: /out}]
    resources: {requests: {cpu: 500m, memory: 256Mi}}
  volumes: [{name: out, emptyDir: {}}]
P

# Stage 10: wait for the START line of the load generator. T0 (unix seconds) is the origin of its clock.
kubectl -n $NS wait --for=condition=Ready pod/loadgen --timeout=60s
until T0=$(kubectl -n $NS logs loadgen | awk '/^START/{print $2}') && [ -n "$T0" ]; do sleep 1; done
log "loadgen START $T0"
# Rec arms: pass T0 to the recommender, which needs the clock origin to evaluate the schedules for the oracle
# demand, and save the complete configuration.
if [ -n "$REC" ]; then
  kubectl -n $RNS patch configmap fair-recommender-config --type merge -p "{\"data\":{\"t_start\":\"$T0\"}}"
  kubectl -n $RNS get configmap fair-recommender-config -o yaml > $OUT/recommender_config.yaml
fi

# Stage 11: start the observers in the background. arbiter_b.py applies a rule itself only for the arms P0 and
# P1 ... P5; for P0v, rec and stock-VPA arms it runs with the policy "obs" and only records demand, target and
# applied CPU. hostmon.py samples the CPU use of the host and of the nodes. The log of the VPA updater and the
# events of the namespace are followed as well. The observers run 5 s longer than the load.
APOL=$POL; [ $POL = P0v ] && APOL=obs; [ -n "$REC$UP" ] && APOL=obs
python3 arbiter_b.py --policy $APOL --demand $DEM --prio "${PRIO:-svc-b=2,svc-a=1}" --alpha "${ALPHA:-1.0}" --t-start $T0 --duration $((DUR+5)) "${SCHEDARGS[@]}" \
  --out $OUT/arbiter.csv 2> $OUT/arbiter.err &
APID=$!
python3 ../hostmon.py --out $OUT --duration $((DUR+5)) 2> $OUT/hostmon.err & HPID=$!
kubectl -n kube-system logs -f deploy/vpa-updater --since=1s > $OUT/vpa_updater.log 2>&1 & UPID=$!
kubectl get events -n $NS -w -o json > $OUT/events.jsonl 2>/dev/null & EPID=$!

# Stage 12: wait until the load generator prints DONE (polled every 15 s); copy its log and the per-request
# latency file.
until kubectl -n $NS logs loadgen -c lg | grep -q DONE; do sleep 15; done
kubectl -n $NS logs loadgen -c lg > $OUT/loadgen.log
kubectl -n $NS cp -c lg loadgen:/out/latency.csv $OUT/latency.csv
log "loadgen done; $(wc -l < $OUT/latency.csv) rows"

# Stage 13: export Prometheus metrics from 30 s before T0 until now, then wait for or stop the observers.
python3 ../promdump.py --out $OUT --start $((T0-30)) --end $(date +%s) > $OUT/promdump.log 2>&1 || true
wait $APID || true
wait $HPID || true
kill $UPID $EPID 2>/dev/null || true
# The recommender pod is restarted for every run, so its full log holds exactly the decisions of this run.
[ -n "$REC" ] && kubectl -n $RNS logs deploy/fair-recommender -c rec > $OUT/recommender.log

# Stage 14: final state and cleanup. Stock-VPA arms also save the log of the stock VPA recommender for the
# last DUR + 120 s. The memory placeholder is deleted if this run created one.
kubectl -n $NS get pods -o wide > $OUT/pods_end.txt
kubectl -n $NS delete pod loadgen --wait=false
[ -n "$UP" ] && kubectl -n kube-system logs deploy/vpa-recommender --since=$((DUR+120))s > $OUT/vpa_recommender.log 2>&1
[ -n "$V3" ] && [ -n "$MEMBUDGET_MI" ] && kubectl -n $NS delete pod placeholder-mem --wait=false
log "finished"
