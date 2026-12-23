# When Does Edge Rendering Stop Paying Off? A Model-Validated Break-Even Analysis of Data-Dependent SSR from Indonesia

| | |
| --- | --- |
| **Name** | Helmi Taqiyudin |
| **NRP** | 6025261027 |
| **Course** | Komputasi Berbasis Jaringan (Network Centric Computing), 2026 |
| **Department** | Informatics, Institut Teknologi Sepuluh Nopember |

## Abstract

Edge platforms render a page in the data center nearest the user, but a page that runs *n*
dependent database queries then pays the trip to a distant database *n* times. We ask at which
query count *n\** edge rendering stops being faster. Our model says *n\** ≈ *h*, where *h* is the
number of round trips from the user that travel all the way to the database region when the page
renders next to the database. We deployed one Next.js application in four ways (a Cloudflare
Worker at the edge, the same Worker placed near the database, a Vercel Function and a VPS), each
with a Postgres database in Singapore and in US East, and measured 33,585 time-to-first-byte
(TTFB) samples from a home and a campus network in Indonesia. With the database in US East, the
measured *n\** on new connections from home is 1.13, 0.81 and 2.73 (predicted 1, 1 and 3), and
0.93–1.16 on reused connections (predicted 1). All nine estimates from the three runs lie within
0.4 queries of *h*, and an equivalence test with a margin of ±0.5 queries passes for all nine.
With the database in Singapore, the edge is slower than the Function and the VPS on new
connections even with no query, and on reused connections its lead of 2–8 ms is gone before the
first query. For a distant database, the rule is to render at the edge only when the page needs
fewer than *h* dependent queries.

## Keywords

Edge computing, serverless computing, server-side rendering, network latency, performance evaluation

## License Scope

See [`LICENSE`](LICENSE). The license applies to this folder only, not to the rest of the repository.

| Part | License |
| --- | --- |
| `src/` (test app, deployment files, measurement and analysis scripts) | MIT |
| `paper/` (text, figures, PDF, DOCX) | CC BY 4.0 |
| `results/` (summary tables and figures) | CC BY 4.0 |
| Raw measurements (external, see [`datasets.md`](datasets.md)) | CC BY 4.0 |

`paper/IEEEtran.cls` and `paper/IEEEtran.bst` are the unmodified IEEE template files and keep
their own license (LaTeX Project Public License).

## Directory Structure

```text
6025261027_HelmiTaqiyudin/
├── README.md            this file
├── .gitignore           keeps LaTeX build files (aux, log, bbl) out of the repository
├── LICENSE              MIT (code) + CC BY 4.0 (paper, results, data)
├── datasets.md          where the raw measurements and the test database come from
├── paper/
│   ├── article.tex      paper source (IEEE conference template)
│   ├── article.bib      references
│   ├── article.pdf      compiled paper (pdflatex, bibtex, pdflatex, pdflatex)
│   ├── article.docx     Word version
│   ├── fig-*.png        figures (method flow, TTFB curves)
│   └── IEEEtran.cls/.bst
├── src/                 the full experiment
│   ├── app/             Next.js pages: /q/[n] (core test page), /s/[n] (streaming), /meta
│   ├── lib/             the n-query chain and the database connection modes
│   ├── db/              schema, deterministic seed (1,000 rows per table), seed script
│   ├── deploy/          Vercel region configs; VPS Dockerfile, nginx, compose, setup scripts
│   ├── bench/           run.mjs (TTFB client), analyse.mjs, tost.mjs, lcp.mjs, dashboard
│   ├── wrangler.jsonc   Cloudflare Workers environments (edge-sg/us, placed-sg/us)
│   └── package.json     pinned versions
└── results/
    ├── README.md        result tables and short explanation
    ├── analysis-*.txt   output of bench/analyse.mjs for each run
    ├── tost.txt         output of bench/tost.mjs (equivalence test)
    └── fig-*.png        TTFB curves
```

## How the Experiment Works

One Next.js page `/q/n` runs *n* primary-key lookups in a chain (user → order → item → product →
seller → review), so query *k* needs the result of query *k−1* and they cannot be batched. The
same code is deployed eight times: four setups × two database regions.

| Setup | Platform | Where the page renders | *h* (new conn.) | *h* (reused conn.) |
| --- | --- | --- | --- | --- |
| Edge | Cloudflare Workers (OpenNext) + Hyperdrive | PoP that receives the request | 0 | 0 |
| Edge near DB | Same Worker + `placement.region` | Next to the database | 1 | 1 |
| Function | Vercel Functions (`sin1` / `iad1`) | Database region | 1 | 1 |
| VPS | Node + nginx in Docker on Vultr | Database region | 3 | 1 |

Databases: Neon Postgres in `aws-ap-southeast-1` (Singapore) and `aws-us-east-1` (Virginia).
The client in Indonesia measures TTFB for *n* ∈ {0, 1, 2, 3, 4, 6}, and *n\** is where the median
TTFB curve of Edge crosses the curve of each other setup.

## Running the Experiments

There are two levels. **Level A** recomputes every number in the paper from the raw data and
needs only Node.js. **Level B** rebuilds the whole experiment on the cloud platforms.

### Level A: reproduce the paper's results (Node.js only, about 5 minutes)

1. Install Node.js 24 or newer (the analysis uses only built-in modules; no `npm install`).
2. Download the raw measurements (`edge-breakeven-raw-results.zip`) from the link in
   [`datasets.md`](datasets.md) and unzip it inside `src/`, so you get `src/results/main/`,
   `src/results/campus/` and `src/results/pilot/`.
3. From `src/`, run the analysis for each of the three runs:

   ```bash
   cd src
   # home network, new connection per request
   node bench/analyse.mjs results/main/2026-11-17T16-16-44-737Z-cold-q.jsonl
   # home network, reused HTTP/2 connection
   node bench/analyse.mjs results/main/2026-11-17T18-55-49-946Z-warm-q.jsonl
   # campus network, new connection per request
   node bench/analyse.mjs results/campus/2026-11-18T06-33-39-964Z-cold-q.jsonl
   ```

   Each prints the entry PoP per setup, the handshake times, the median TTFB table and the
   break-even *n\** with a 95% bootstrap interval.
4. Run the equivalence test (TOST, margin ±0.5 queries) on the same files:

   ```bash
   node bench/tost.mjs results/main/2026-11-17T16-16-44-737Z-cold-q.jsonl
   node bench/tost.mjs results/main/2026-11-17T18-55-49-946Z-warm-q.jsonl
   node bench/tost.mjs results/campus/2026-11-18T06-33-39-964Z-cold-q.jsonl
   ```

5. Compare the output with [`results/`](results/). The bootstrap uses a fixed seed, so the
   numbers match exactly.

### Level B: rebuild the experiment from scratch

You need accounts on Neon, Cloudflare (Workers Paid plan: the free plan allows only 10 ms CPU per
request), Vercel (Hobby is enough) and a VPS provider (we used Vultr), plus a domain for the VPS.
Run the commands from a copy of `src/`.

**0. Prepare the folder.** The deploy scripts read the git commit, so `src/` must be its own git
repository.

```bash
cp -r src ~/edge-breakeven && cd ~/edge-breakeven
git init && git add -A && git commit -m "initial"
npm ci
```

**1. Databases (Neon).** Create two Neon projects, one in `aws-ap-southeast-1` and one in
`aws-us-east-1`, and turn off scale-to-zero on both. Put their connection strings in two git-ignored
files:

```bash
# .env.local     -> Singapore
# .env.us.local  -> US East
DATABASE_URL=postgres://...-pooler.../neondb?sslmode=require      # pooled
DATABASE_URL_UNPOOLED=postgres://.../neondb?sslmode=require       # direct
```

Create the schema and the deterministic test data (same rows in both regions):

```bash
npm run db:seed                              # Singapore, reads .env.local
node --env-file=.env.us.local db/seed.mjs    # US East
```

**2. Hyperdrive.** Per region, create one configuration with caching off (used in the paper) and
one with caching on, then replace the placeholders `<HYPERDRIVE_ID_SG>`, `<HYPERDRIVE_CACHED_ID_SG>`,
`<HYPERDRIVE_ID_US>` and `<HYPERDRIVE_CACHED_ID_US>` in `wrangler.jsonc` with the returned ids:

```bash
npx wrangler login
npx wrangler hyperdrive create eb-sg --connection-string="<DATABASE_URL_UNPOOLED of SG>" --caching-disabled
npx wrangler hyperdrive create eb-sg-cached --connection-string="<DATABASE_URL_UNPOOLED of SG>"
npx wrangler hyperdrive create eb-us --connection-string="<DATABASE_URL_UNPOOLED of US>" --caching-disabled
npx wrangler hyperdrive create eb-us-cached --connection-string="<DATABASE_URL_UNPOOLED of US>"
```

**3. Cloudflare Workers (Edge and Edge near DB).**

```bash
npm run cf:build
# wrangler refuses Hyperdrive bindings without a local connection string; any value works here
export CLOUDFLARE_HYPERDRIVE_LOCAL_CONNECTION_STRING_HYPERDRIVE=postgres://local:local@127.0.0.1:5432/local
export CLOUDFLARE_HYPERDRIVE_LOCAL_CONNECTION_STRING_HYPERDRIVE_CACHED=$CLOUDFLARE_HYPERDRIVE_LOCAL_CONNECTION_STRING_HYPERDRIVE
npx wrangler deploy --env edge-sg
npx wrangler deploy --env placed-sg
npx wrangler deploy --env edge-us
npx wrangler deploy --env placed-us
```

Check that responses from the `placed-*` Workers carry the header `cf-placement: remote-...`.
A `local-...` value means the placement hint did not apply.

**4. Vercel Functions (Function).** Create two projects, `eb-function-sg` (region `sin1`) and
`eb-function-us` (region `iad1`). In each, add the production environment variables
`PLATFORM=R`, `DB_REGION=sg` or `us`, `DB_MODE=pool` and `DATABASE_URL` (the pooled string of the
matching region). Then:

```bash
npx vercel@65.14.0 project create eb-function-sg
npx vercel@65.14.0 link --yes --project eb-function-sg
npx vercel@65.14.0 deploy --prod --local-config deploy/vercel.sg.json --build-env GIT_SHA=$(git rev-parse --short HEAD)
# repeat with eb-function-us and deploy/vercel.us.json
```

`vercel link` appends a `VERCEL_OIDC_TOKEN` to `.env.local`; the app does not need it, so remove it.

**5. VPS.** Create one Ubuntu server per region (we used Vultr `vc2-1c-2gb` in Singapore and New
York) with your SSH key. Add a DNS A record for each hostname with any proxy turned off. Then:

```bash
bash deploy/vps/deploy.sh <server-ip> <hostname> sg
bash deploy/vps/deploy.sh <server-ip> <hostname> us
```

The script uploads the committed code, writes the database URL on the server, and installs
Docker, a firewall, a Let's Encrypt certificate, nginx (HTTP/2, TLS 1.3, no session resumption)
and the app (`deploy/vps/docker-compose.yml`).

**6. Measure.** Copy `bench/targets.example.json` to `bench/targets.json` and fill in the eight
URLs. Then run, from the network you want to test:

```bash
# new connection for every request (TCP + TLS each time)
node bench/run.mjs --targets bench/targets.json --mode cold --samples 300 --network broadband --family 4 --warmup 5
# one reused HTTP/2 connection per target
node bench/run.mjs --targets bench/targets.json --mode warm --samples 300 --network broadband --family 4 --warmup 5
```

Results are written to `results/` as one JSON line per request, plus a `.meta.json` with each
deployment's `/meta` response. A run of 300 samples per cell takes about 2.5 hours.
`npm run dashboard` opens the same client with a local web UI at `http://127.0.0.1:4173`.

**7. Analyse.** Same as Level A, steps 3 and 4, on your own files.

**8. Clean up.** Delete the VPS servers (billed by the hour), the Workers, the Vercel projects
and the Neon projects.

### Optional: run the app locally with Docker

```bash
docker run -d --rm --name eb-pg -e POSTGRES_PASSWORD=bench -e POSTGRES_DB=bench -p 127.0.0.1:5432:5432 postgres:17-alpine
DATABASE_URL=postgres://postgres:bench@127.0.0.1:5432/bench npm run db:seed
DATABASE_URL=postgres://postgres:bench@127.0.0.1:5432/bench DB_MODE=pool npm run dev
# open http://localhost:3000/q/3
```

## Runtime & Dependency Versions

| Component | Version |
| --- | --- |
| Node.js (deployed app: Vercel, VPS image) | 24.x (`node:24-slim`) |
| Node.js (measurement client) | 26.7.0 |
| Next.js | 16.4.4 |
| React / React DOM | 19.3.1 |
| @opennextjs/cloudflare | 1.20.15 |
| Wrangler | 4.156.2 |
| Workers compatibility date | 2026-10-01 (`nodejs_compat`) |
| pg (node-postgres) | 8.23.1 |
| @neondatabase/serverless | 1.2.0 |
| @vercel/functions | 3.10.6 |
| Vercel CLI | 65.14.0 |
| TypeScript | 5.9.3 |
| nginx (VPS) | 1.29 |
| PostgreSQL (local development) | 17 (`postgres:17-alpine`) |
| Database | Neon Postgres, `aws-ap-southeast-1` and `aws-us-east-1` |
| Paper | LaTeX, IEEEtran conference template |

All npm versions are pinned in `src/package.json` and `src/package-lock.json`.
