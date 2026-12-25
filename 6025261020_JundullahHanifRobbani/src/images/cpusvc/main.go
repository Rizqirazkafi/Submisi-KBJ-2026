// cpusvc: synthetic HTTP service used as the tenant workload.
//
// Each request to /work consumes a configured amount of CPU time (COST_MS, default 10 ms) on the thread that
// serves it. The work is metered with the CPU clock of the thread, not with wall-clock time. A request
// that is throttled or descheduled therefore takes longer, but it consumes the same CPU time.
//
// Endpoints, on port PORT (default 8080):
//   /work     do the CPU work and the optional steps listed below, then answer "ok <number>" (HTTP 200)
//   /healthz  answer "ok"; the manifests use it as the readiness probe
//   /ballast  report the size of the memory ballast in MiB; /ballast?mi=N first resizes it to N MiB
//
// Environment variables:
//   COST_MS         mean CPU time per request in ms (float, default 10)
//   COST_SIGMA      sigma of a lognormal distribution of the CPU time per request (default 0: every
//                   request costs COST_MS). The mean stays COST_MS.
//   SLEEP_MS        wait per request after the CPU work, in ms (default 0). It adds latency that more
//                   CPU does not remove.
//   MEM_PER_REQ_KB  memory allocated, touched and held for the life of each request, in KiB (default 0)
//   DOWNSTREAM      URL called once per request after the CPU work (default: none). If the call fails
//                   or does not return HTTP 200, the request is answered with HTTP 502.
//   BALLAST_MI      memory allocated and touched at start and then held, in MiB (default 0). It makes a
//                   service memory-heavy without changing its CPU behaviour.
//   PORT            listening port (default 8080)
//
// Image tags. The manifests refer to cpusvc:v1 (manifests/10-services.yaml and the svc.tmpl.yaml
// templates) and to cpusvc:v3 (e1b/manifests/svc.v3.tmpl.yaml). This file is the v3 source. Tag v2 added
// BALLAST_MI; tag v3 added COST_SIGMA, SLEEP_MS, MEM_PER_REQ_KB, DOWNSTREAM and the /ballast endpoint.
// All of these are off by default, and the request path is then the CPU work alone.
// The scenarios H0, H1, H2, V90 and V100 in e1b/scenarios.sh use COST_MS=10 for every tenant and
// BALLAST_MI=900 for tenant b, and leave the other variables at their defaults.
package main

import (
	"fmt"
	"math"
	"math/rand"
	"net/http"
	"os"
	"runtime"
	"runtime/debug"
	"strconv"
	"sync"
	"time"

	"golang.org/x/sys/unix"
)

// threadCPU returns the CPU time that the calling OS thread has consumed so far
// (clock CLOCK_THREAD_CPUTIME_ID).
func threadCPU() time.Duration {
	var ts unix.Timespec
	unix.ClockGettime(unix.CLOCK_THREAD_CPUTIME_ID, &ts)
	return time.Duration(ts.Nano())
}

// ballast is the memory block that the process holds (see setBallast).
// bmu guards ballast.
var (
	ballast []byte
	bmu     sync.Mutex
)

// setBallast replaces the ballast by a new block of mi MiB. One byte in every 4096-byte page is
// written, so that the whole block is backed by physical memory. With mi <= 0 the old ballast is
// released and no new block is allocated.
func setBallast(mi int) {
	bmu.Lock()
	defer bmu.Unlock()
	ballast = nil
	debug.FreeOSMemory() // return the old ballast to the OS before allocating the new one
	if mi > 0 {
		ballast = make([]byte, mi<<20)
		// write one byte per page
		for i := 0; i < len(ballast); i += 4096 {
			ballast[i] = 1
		}
	}
}

// envF returns the environment variable k as a float, or the default d when the variable is unset or
// is not a number.
func envF(k string, d float64) float64 {
	if v, err := strconv.ParseFloat(os.Getenv(k), 64); err == nil {
		return v
	}
	return d
}

// main reads the configuration from the environment, registers the three handlers and serves HTTP
// until the process is stopped.
func main() {
	setBallast(int(envF("BALLAST_MI", 0)))
	costMs, sigma := envF("COST_MS", 10), envF("COST_SIGMA", 0)
	// SLEEP_MS as a duration
	sleep := time.Duration(envF("SLEEP_MS", 0) * float64(time.Millisecond))
	memKB := int(envF("MEM_PER_REQ_KB", 0))
	down := os.Getenv("DOWNSTREAM")
	// HTTP client for the downstream call: 2 s timeout, up to 1000 idle connections kept per host
	client := &http.Client{Timeout: 2 * time.Second, Transport: &http.Transport{MaxIdleConnsPerHost: 1000}}

	// /work: the request path of the service.
	http.HandleFunc("/work", func(w http.ResponseWriter, r *http.Request) {
		// Optional memory per request: allocate memKB KiB and write one byte per page. runtime.KeepAlive at
		// the end of the handler keeps the block reachable until the request is finished.
		var hold []byte
		if memKB > 0 {
			hold = make([]byte, memKB<<10)
			for i := 0; i < len(hold); i += 4096 {
				hold[i] = 1
			}
		}
		// CPU time of this request in ms: the fixed cost, or a draw from a lognormal distribution.
		// exp(sigma*Z - sigma^2/2) has mean 1 for a standard normal Z, so the mean cost stays costMs.
		c := costMs
		if sigma > 0 { // lognormal with mean costMs
			c = costMs * math.Exp(sigma*rand.NormFloat64()-sigma*sigma/2)
		}
		cost := time.Duration(c * float64(time.Millisecond))
		// Busy loop until this thread has consumed `cost` of CPU time. The goroutine is locked to its OS
		// thread for the duration, so that the thread CPU clock measures this request. The clock is read
		// once every 2000 iterations of the inner loop.
		runtime.LockOSThread()
		start := threadCPU()
		x := 1.0
		for threadCPU()-start < cost {
			for i := 0; i < 2000; i++ {
				x = x*1.0000001 + 1e-9
			}
		}
		runtime.UnlockOSThread()
		// Optional wait that uses no CPU.
		if sleep > 0 {
			time.Sleep(sleep)
		}
		// Optional downstream call. An error or a status other than 200 gives HTTP 502.
		if down != "" {
			resp, err := client.Get(down)
			if err != nil || resp.StatusCode != 200 {
				if err == nil {
					resp.Body.Close()
				}
				http.Error(w, "downstream failed", http.StatusBadGateway)
				runtime.KeepAlive(hold)
				return
			}
			resp.Body.Close()
		}
		// Success: HTTP 200 with the value computed by the busy loop.
		fmt.Fprintf(w, "ok %f\n", x)
		runtime.KeepAlive(hold)
	})
	// /healthz: always answers "ok".
	http.HandleFunc("/healthz", func(w http.ResponseWriter, r *http.Request) { w.Write([]byte("ok")) })
	// /ballast: with a query parameter mi=N (N >= 0) the ballast is resized to N MiB. In every case the
	// current ballast size in MiB is returned.
	http.HandleFunc("/ballast", func(w http.ResponseWriter, r *http.Request) {
		if v := r.URL.Query().Get("mi"); v != "" {
			if mi, err := strconv.Atoi(v); err == nil && mi >= 0 {
				setBallast(mi)
			}
		}
		bmu.Lock()
		fmt.Fprintf(w, "%d\n", len(ballast)>>20)
		bmu.Unlock()
	})
	port := os.Getenv("PORT") // default 8080 (cluster); set for local testing
	if port == "" {
		port = "8080"
	}
	// Serve until the process is stopped. If the listener fails, print the error and exit with status 1.
	if err := http.ListenAndServe(":"+port, nil); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
