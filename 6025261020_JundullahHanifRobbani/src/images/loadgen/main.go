// loadgen: open-loop HTTP load generator that follows a step schedule per target.
//
// Open loop: every request is sent at its scheduled time, whether or not earlier requests have been
// answered. Each request runs in its own goroutine. The send times follow a clock that advances by one
// gap per request; when the generator is behind that clock it sends the overdue requests without waiting.
//
// Environment variables:
//   TARGETS       "NAME=url,NAME=url", for example "A=http://svc-a:8080/work,B=http://svc-b:8080/work"
//   SCHED_<NAME>  step schedule of target NAME, "t:rps,t:rps,...", for example "0:20,120:200,900:20".
//                 From t seconds after the start the rate is rps requests/s, until the next step.
//                 While the rate is 0 the target is paused.
//   DURATION      length of the run in s
//   OUT           path of the output CSV file
//   TIMEOUT_MS    client timeout per request in ms (default 10000)
//   ARRIVAL       "poisson": the gaps between requests are exponential with the scheduled mean rate.
//                 Any other value, or unset: fixed gaps of 1/rate.
//   SEED          seed of the random gaps (integer, default 1). Each target has its own random stream
//                 (seed*1000 + position of the target in TARGETS), so a run can be repeated per seed.
//   CTRL          "t1>url1|t2>url2": one GET to the url at t seconds after the start, for example a
//                 ballast resize of cpusvc. Default: none.
//
// Output file, one row per request:
//   t_send_unix  send time, unix s
//   svc          NAME of the target
//   latency_ms   time from the send until the HTTP client returned with a response or an error, in ms
//   ok           1 when the response status was 200, otherwise 0 (errors and timeouts included)
//
// Standard output:
//   START <unix s>                         start of the schedule clock
//   CTRL <unix s> <t> <url> <HTTP status>  one line per control event; status 0 when the GET failed
//   DONE <unix s>                          the output file is complete
// After DONE the process sleeps forever, which keeps the container running. The run scripts wait for
// the DONE line and then copy the output file out of the pod.
//
// Image tags. run_arm.sh refers to loadgen:v2 and e1b/run_b.sh to loadgen:v4. This file is the v4
// source. Tag v4 added ARRIVAL, SEED and CTRL; with these unset the behaviour is that of tag v3.
package main

import (
	"bufio"
	"fmt"
	"math/rand"
	"net/http"
	"os"
	"strconv"
	"strings"
	"sync"
	"time"
)

// step is one entry of a schedule: from t seconds after the start, the rate is rps requests/s.
type step struct{ t, rps float64 }

// parse converts a schedule string "t:rps,t:rps,..." into a list of steps. A field that is not a
// number is read as 0.
func parse(s string) []step {
	var out []step
	for _, p := range strings.Split(s, ",") {
		kv := strings.Split(p, ":")
		t, _ := strconv.ParseFloat(kv[0], 64)
		r, _ := strconv.ParseFloat(kv[1], 64)
		out = append(out, step{t, r})
	}
	return out
}

// rateAt returns the scheduled rate in requests/s at t seconds after the start: the rate of the last
// step whose start time has been reached, and 0 before the first step. The steps must be in ascending
// time order.
func rateAt(sc []step, t float64) float64 {
	r := 0.0
	for _, s := range sc {
		if t >= s.t {
			r = s.rps
		}
	}
	return r
}

// main starts one sender per target, waits until the run length is reached, flushes the output file
// and then idles.
func main() {
	// run length in s
	dur, _ := strconv.ParseFloat(os.Getenv("DURATION"), 64)
	// output file, with the CSV header as its first line
	f, err := os.Create(os.Getenv("OUT"))
	if err != nil {
		panic(err)
	}
	w := bufio.NewWriter(f)
	fmt.Fprintln(w, "t_send_unix,svc,latency_ms,ok")
	// mu serialises the writes of the request goroutines to the output file
	var mu sync.Mutex
	timeout := 10 * time.Second // E1 default; E1b sets TIMEOUT_MS=2000
	if v, err := strconv.Atoi(os.Getenv("TIMEOUT_MS")); err == nil {
		timeout = time.Duration(v) * time.Millisecond
	}
	// One HTTP client shared by all requests: up to 2000 idle connections kept per host and no limit on
	// the number of connections per host (MaxConnsPerHost 0).
	client := &http.Client{Timeout: timeout, Transport: &http.Transport{MaxIdleConnsPerHost: 2000, MaxConnsPerHost: 0}}
	// arrival process and seed of the random gaps
	poisson := os.Getenv("ARRIVAL") == "poisson"
	seed := int64(1)
	if v, err := strconv.ParseInt(os.Getenv("SEED"), 10, 64); err == nil {
		seed = v
	}
	// t0 is the origin of the schedule clock; the START line reports it in unix s
	t0 := time.Now()
	fmt.Println("START", t0.Unix())
	// Control events: one goroutine per event sleeps until t0 + t, sends one GET and prints a CTRL line.
	if c := os.Getenv("CTRL"); c != "" {
		for _, ev := range strings.Split(c, "|") {
			kv := strings.SplitN(ev, ">", 2)
			at, _ := strconv.ParseFloat(kv[0], 64)
			u := kv[1]
			go func() {
				time.Sleep(time.Until(t0.Add(time.Duration(at * float64(time.Second)))))
				code := 0
				if resp, err := http.Get(u); err == nil {
					code = resp.StatusCode
					resp.Body.Close()
				}
				fmt.Println("CTRL", time.Now().Unix(), at, u, code)
			}()
		}
	}
	// One sender goroutine per target. ti numbers the targets from 1 and selects the random stream.
	var wg sync.WaitGroup
	ti := int64(0)
	for _, tg := range strings.Split(os.Getenv("TARGETS"), ",") {
		kv := strings.SplitN(tg, "=", 2)
		name, url := kv[0], kv[1]
		sc := parse(os.Getenv("SCHED_" + name))
		ti++
		rng := rand.New(rand.NewSource(seed*1000 + ti)) // per-target stream, reproducible per seed
		wg.Add(1)
		go func() {
			defer wg.Done()
			// next is the scheduled send time of the next request
			next := time.Now()
			for {
				// stop when the run length is reached
				el := time.Since(t0).Seconds()
				if el >= dur {
					return
				}
				// rate 0: wait 100 ms, check the schedule again and restart the send clock from now
				r := rateAt(sc, el)
				if r <= 0 {
					time.Sleep(100 * time.Millisecond)
					next = time.Now()
					continue
				}
				// gap to the next request in s: fixed 1/r, or exponential with mean 1/r
				gap := 1.0 / r
				if poisson {
					gap = rng.ExpFloat64() / r
				}
				// Advance the send clock by the gap and sleep until then. If that time has already passed, the
				// request is sent at once.
				next = next.Add(time.Duration(gap * float64(time.Second)))
				if d := time.Until(next); d > 0 {
					time.Sleep(d)
				}
				// Send without waiting for the response (open loop). The goroutine records the send time, the
				// latency and the outcome of its request.
				go func() {
					s := time.Now()
					resp, err := client.Get(url)
					ok := 0
					if err == nil {
						if resp.StatusCode == 200 {
							ok = 1
						}
						resp.Body.Close()
					}
					lat := time.Since(s).Seconds() * 1000
					mu.Lock()
					fmt.Fprintf(w, "%.3f,%s,%.2f,%d\n", float64(s.UnixNano())/1e9, name, lat, ok)
					mu.Unlock()
				}()
			}
		}()
	}
	// Wait until all senders have stopped, and then one timeout plus 1 s, so that every request still in
	// flight has finished or timed out. Then flush and close the output file.
	wg.Wait()
	time.Sleep(timeout + time.Second)
	mu.Lock()
	w.Flush()
	f.Close()
	mu.Unlock()
	// Report completion, then keep the process alive so that the container does not exit.
	fmt.Println("DONE", time.Now().Unix())
	for {
		time.Sleep(time.Hour)
	}
}
