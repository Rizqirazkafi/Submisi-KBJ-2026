# Results

All numbers here come from running `src/bench/analyse.mjs` and `src/bench/tost.mjs` on the raw
measurements (see [`../datasets.md`](../datasets.md)). The full outputs are in this folder:

| File | Run |
| --- | --- |
| `analysis-home-new.txt` | Home broadband, new connection per request (14,399 measured requests) |
| `analysis-home-reused.txt` | Home broadband, one reused HTTP/2 connection per target (14,386) |
| `analysis-campus-new.txt` | Campus network, new connection per request (4,800) |
| `tost.txt` | Equivalence test (TOST) for all three runs |

**Setups.** Edge = Cloudflare Worker at the PoP nearest the user. Edge near DB = the same Worker
moved next to the database with placement. Function = Vercel Function in the database region.
VPS = Node + nginx on a server in the database region. *h* = round trips from the user that reach
the database region when the page renders next to the database. The model predicts *n\** ≈ *h*.

## 1. Database in US East: the break-even matches the model

Break-even *n\** of Edge against each setup (95% bootstrap interval, 2,000 resamples):

| Run | vs Edge near DB (*h* = 1) | vs Function (*h* = 1) | vs VPS (*h* = 3 new, 1 reused) |
| --- | --- | --- | --- |
| Home, new connections | 1.13 [1.08, 1.17] | 0.81 [0.78, 0.83] | 2.73 [2.71, 2.76] |
| Home, reused connections | 1.16 [1.14, 1.17] | 0.93 [0.92, 0.94] | 0.93 [0.93, 0.94] |
| Campus, new connections | 1.13 [1.05, 1.22] | 0.73 [0.66, 0.78] | 2.63 [2.51, 2.71] |

All nine estimates lie within 0.4 queries of *h*. The TOST equivalence test with a margin of
±0.5 queries passes for all nine (`tost.txt`).

![Median TTFB, US East database, home, new connections](fig-us-new.png)

*Median TTFB by query count, database in US East, home network, new connections.* Edge starts
fastest (137 ms at *n* = 0) but each query adds one Indonesia–Virginia round trip (about 240 ms),
so it passes Function at *n* ≈ 0.8, Edge near DB at *n* ≈ 1.1 and VPS at *n* ≈ 2.7. The other
three lines stay almost flat because their queries stay inside the database region.

![Median TTFB, US East database, home, reused connections](fig-us-reused.png)

*Same, on a reused connection.* The handshakes are gone, so the VPS keeps only one long round
trip (*h* = 1) and its break-even falls from 2.73 to 0.93.

## 2. Database in Singapore: the edge has nothing to gain

Median TTFB (ms) at *n* = 0, home network:

| Setup | New connection | Reused connection |
| --- | --- | --- |
| Edge | 137 | 41 |
| Edge near DB | 147 | 46 |
| Function | 115 | 49 |
| VPS | 107 | 43 |

![Median TTFB, Singapore database, home, new connections](fig-sg-new.png)

*Database in Singapore, home, new connections.* Users in Indonesia already enter Cloudflare at
SIN, so the "edge" and the database region are the same city. Edge is slower than Function and
VPS at every *n*. On reused connections its lead of 2–8 ms is gone before the first query
(*n\** = 0.29 vs VPS, 0.92 vs Function).

## 3. Checks behind the numbers

- **Entry point:** 100% of Cloudflare requests entered at SIN and 100% of Vercel requests at
  `sin1` in the home runs (`analysis-home-*.txt`, first table).
- **Handshakes:** TLS ends near the user on Edge, Edge near DB and Function, and in the database
  region on the VPS (TCP ≈ 252 ms and TLS ≈ 253 ms to the US East VPS), which gives the *h* values above.
- **No caching, no TLS resumption:** every response was `no-store`, and every new connection did
  a full TLS 1.3 handshake over HTTP/2.

## Rule of thumb

With a distant database, render at the edge only when the page needs fewer than *h* dependent
queries. With the database already close to the users, render next to the database.
