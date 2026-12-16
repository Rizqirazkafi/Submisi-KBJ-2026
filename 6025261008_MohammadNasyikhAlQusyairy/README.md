# Testing DPoP Replay-State Exposure in Redis under Selected Failures

## Author Information

- **Full Name:** Mohammad Nasyikh Al-Qusyairy
- **NRP:** 6025261008
- **Course / Program:** Network Centric Computation (Komputasi Berbasis Jaringan), Master of Informatics, Department of Informatics, Institut Teknologi Sepuluh Nopember (ITS), Surabaya, Indonesia

## Title

Testing DPoP Replay-State Exposure in Redis under Selected Failures

## Abstract

DPoP servers reject replayed proofs by remembering their `jti` values. This study tests whether that replay-state, once acknowledged by Redis 7.4.12, survives a process crash (F1), loss of unsynchronized writes emulated with LazyFS (F2), and primary/replica failover (F3) under no persistence (D1), AOF `everysec` (D2), and AOF `always` (D3); how the proof validity period bounds the resulting replay window; and whether ledger-based restoration behind a fail-closed gate prevents replay. The analysis covers 1230 trials in one testbed. Under F1, only D1 lost state (40/40 exact replays accepted). Under F2, D2 accepted the replay in 9/10, 5/10, and 3/10 trials at 100, 500, and 750 ms, and in none from 1000 ms. A post hoc rule linked these losses to the Redis start time; fixed before a further 60-trial cohort, it matched all 60 outcomes (16 losses and 14 survivals among the 30 undelayed trials), and no loss occurred (0/30) when the first write was delayed by 1100 ms. A promoted replica that had not received the write led to acceptance in 40/40 trials for every configuration, including D3. After state loss, the replay was accepted while the proof was unexpired and rejected afterwards. In D1, the ledger and gate reduced acceptance from 80/80 to 0/80. These results apply to the tested conditions and do not estimate production risk.

## Keywords

DPoP, Redis, replay-state, durability, fault injection, asynchronous replication, fail-closed recovery.

## License Scope

Any license applied to this submission applies only to the author's files (`6025261008_MohammadNasyikhAlQusyairy/`) and not to the rest of the `Submisi-KBJ-2026` repository (see [`INSTRUCTION.md`](./INSTRUCTION.md)):

- **Source code, experiment configs, and scripts** (`src/`, `scripts/`, `tests/`, `configs/`, `package.json`, `tsconfig.json`, `requirements-analysis.txt`): Open-source software license (to be specified in `LICENSE`).
- **Paper, analysis notebooks, and result outputs** (`paper/`, `analysis/`, `README.md`): Creative Commons license (to be specified in `LICENSE`).

## Directory Structure

```text
.
├── README.md                     # Author details, abstract, keywords, license scope, setup, and versions
├── INSTRUCTION.md                # Course submission structure and guidelines
├── package.json                  # Node.js / TypeScript dependencies and experiment scripts
├── pnpm-lock.yaml                # Locked dependency graph for pnpm
├── pnpm-workspace.yaml           # pnpm workspace configuration
├── tsconfig.json                 # TypeScript compiler configuration
├── requirements-analysis.txt     # Python dependencies for statistical analysis and plotting
├── configs/                      # Experiment cohort JSON configurations (F1, F2, F3, temporal, ledger)
├── paper/
│   ├── main.tex                  # MDPI LaTeX manuscript source
│   ├── Definitions/              # MDPI class, bibliography styles, and template assets
│   └── out/                      # Compiled PDF (main.pdf) and LaTeX build artifacts
├── src/
│   ├── DPoPDurabilityExperiment.ts # Main experiment orchestrator
│   ├── constants/                # Pinned Docker/LazyFS constants, trial, and RQ2 parameters
│   ├── experiment/               # Run workspace and RQ2 protocol matrix
│   ├── instruments/              # Docker, Redis, LazyFS, Ledger, RecoveryGate, and ResourceServer harnesses
│   ├── procedures/               # Fault injection and recovery procedures (F1, F2, F3, gate, cleanup)
│   ├── treatments/               # Experimental treatment definitions
│   ├── types/                    # TypeScript type definitions
│   └── utils/                    # Config loading, DPoP signing, ledger, oracle, and trial execution helpers
├── scripts/
│   ├── main.ts                   # Full experiment runner
│   ├── smoke.ts                  # Smoke test runner for F2 LazyFS and failover paths
│   └── treatment.ts              # Single-treatment runner
├── tests/                        # Node.js test suite (*.test.ts) and config fixtures
└── analysis/
    ├── dpop_replay_analysis.ipynb # Main statistical analysis and figure generation notebook
    ├── f2-start-phase.ipynb       # Start-phase cohort analysis notebook
    └── outputs/                   # Generated CSV tables and result figures
```

## Running the Experiments

### Prerequisites: LazyFS Setup (Required for F2)

Before running F2 (write-loss) experiments or smoke tests, clone and build LazyFS and configure its repository path in [`src/constants/lazyfs.ts`](./src/constants/lazyfs.ts) (or via the `LAZYFS_SOURCE` environment variable):

1. Clone the [LazyFS repository](https://github.com/dsrhaslab/lazyfs) and check out the pinned commit (`045a0b3a1126725e693934e29d3ba15e08cc39ec`), then build the binary so it exists at `<LAZYFS_SOURCE>/lazyfs/build/lazyfs`.
2. Set the LazyFS repository path using one of the following options:
   - **Environment variable (recommended):**
     ```bash
     export LAZYFS_SOURCE=/path/to/lazyfs
     ```
   - **Default path in [`src/constants/lazyfs.ts`](./src/constants/lazyfs.ts):** If `LAZYFS_SOURCE` is not set, `LAZYFS_PATH` defaults to `~/.local/src/lazyfs`. You can also edit `LAZYFS_PATH` directly in [`src/constants/lazyfs.ts`](./src/constants/lazyfs.ts).
3. Ensure host FUSE prerequisites are available (`fusermount3`, `mountpoint`, and read/write access to `/dev/fuse`).

### Recommended Workflow (Run All -> Notebooks)

It is recommended to run the full experiment suite first, then execute the analysis notebooks once all trials complete. Only run an individual treatment if any cohort or data is missing:

1. **Install dependencies and verify the setup (optional):**
   ```bash
   npm install        # or: pnpm install
   npm test           # or: pnpm test
   npm run smoke      # or: pnpm smoke
   ```
2. **Run all experiments:**
   ```bash
   npm start          # or: pnpm start
   ```
3. **Run the Python analysis notebooks after `npm start` finishes:**
   ```bash
   python -m venv .venv
   source .venv/bin/activate
   pip install -r requirements-analysis.txt

   # Open JupyterLab and run the analysis notebooks
   jupyter lab analysis/dpop_replay_analysis.ipynb
   # Also run analysis/f2-start-phase.ipynb for the F2 start-phase cohort
   ```
4. **If any treatment is missing or needs to be re-run individually:**
   ```bash
   npm run treatment  # or: pnpm treatment
   ```

## Runtime, Framework, and Library Versions

Versions recorded in the manuscript and workspace configuration (`linux-x64`, kernel `7.0.0-48-generic`, 8 CPUs, ~16 GB RAM):

### Experiment & Fault-Injection Stack

| Component | Package / Runtime | Version / Pin | Role |
|---|---|---|---|
| Runtime | Node.js | `v24.15.0` (`engines: >=22`) | Experiment runner, resource server, and test suite |
| Package Manager | `pnpm` | Workspace (`pnpm-lock.yaml`) | Dependency management and script execution |
| Language / Runner | `typescript` / `tsx` | `^5.8.3` / `^4.19.0` | TypeScript compilation and direct `.ts` execution |
| Container Engine | Docker Engine | `29.10.2` (API `1.57`) | Isolated Redis and fault-injection containers |
| Target Store | Redis | `7.4.12` (`sha256:7b1753b4c5ad8458906c272a8132b8c15f5557b000379eb115fb239706a384b7`) | DPoP `jti` replay-state store |
| Fault Injection FS | LazyFS | Commit `045a0b3a1126725e693934e29d3ba15e08cc39ec` | FUSE page-cache fault injection for F2 |
| Redis Client | `redis` | `^5.8.2` | Replay-state reads/writes (`SET key 1 NX PX`) |
| Docker SDK | `dockerode` / `@types/dockerode` | `^4.0.7` / `^3.3.38` | Programmatic container lifecycle and `SIGKILL` injection |
| Cryptography / JWT | `jose` | `^6.1.3` | ES256 DPoP proof generation and verification |
| CSV Processing | `csv-parse` / `csv-stringify` | `^6.1.0` / `^6.6.0` | Trial output serialization |
| Node Types | `@types/node` | `^22.15.0` | Node.js standard library type definitions |

### Statistical Analysis & Plotting Stack (`requirements-analysis.txt`)

| Component | Package | Version Constraint | Role |
|---|---|---|---|
| Numerical Computing | `numpy` | `>=1.24` | Array operations and bootstrap resampling |
| Data Manipulation | `pandas` | `>=2.0` | Trial dataset aggregation and CSV tables |
| Statistics | `scipy` / `statsmodels` | `>=1.10` / `>=0.14` | Clopper-Pearson CIs, Fisher exact tests, Holm correction |
| Visualization | `matplotlib` / `seaborn` | `>=3.7` / `>=0.13` | Result figures |
| Notebooks | `jupyterlab` / `ipykernel` / `nbformat` / `nbclient` | `>=4.0` / `>=6.25` / `>=5.9` / `>=0.8` | Reproducible analysis notebooks |
