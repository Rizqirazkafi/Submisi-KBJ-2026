# Stegiano

Reversible data hiding for Telegram animated stickers (TGS/Lottie). Hide a message in a sticker, send it through Telegram, read it back, and recover the original sticker exactly.

This README is the only document for the source code. Name, NRP, title, abstract, and license are in the [submission README](../README.md). It goes from cloning the repo to running every part of it: setup, the sender CLI (Presaka), the receiver service and Telegram bot (Grahaka), experiments, the method, and the reference for every command and setting.

## Contents

1. [Overview](#1-overview)
2. [Project structure](#2-project-structure)
3. [Setup: from clone to first run](#3-setup-from-clone-to-first-run)
4. [Tutorial: Presaka, one sticker](#4-tutorial-presaka-one-sticker)
5. [Tutorial: a real sticker through Telegram](#5-tutorial-a-real-sticker-through-telegram)
6. [Tutorial: Grahaka, the receiver](#6-tutorial-grahaka-the-receiver)
7. [Tutorial: batch experiments](#7-tutorial-batch-experiments)
8. [Tutorial: Docker](#8-tutorial-docker)
9. [Data folder rules](#9-data-folder-rules)
10. [Configuration](#10-configuration)
11. [Presaka command reference](#11-presaka-command-reference)
12. [Grahaka command reference](#12-grahaka-command-reference)
13. [Method](#13-method)
14. [Experiment design](#14-experiment-design)
15. [Analysis scripts](#15-analysis-scripts)
16. [Troubleshooting](#16-troubleshooting)
17. [Environment and versions](#17-environment-and-versions)

---

## 1. Overview

Stegiano hides a message in a Telegram animated sticker, survives upload to and download from Telegram, reads the message back, and recovers the original sticker exactly. It is reversible: after extraction every keyframe number is identical to the cover.

| Part | Folder | Role |
|---|---|---|
| `stegiano_core` | [`src/stegiano_core/`](stegiano_core/) | The library: TGS parsing, slot scanner, PEE, DE, HS, payload, verification. No CLI, web, or Telegram code |
| Presaka | [`src/presaka/`](presaka/) | The sender CLI and research tool. Embeds, extracts for testing, measures distortion, and runs experiments |
| Grahaka | [`src/grahaka/`](grahaka/) | The receiver: a FastAPI service and the @Stegiano Telegram bot. Extracts and replies. Cannot embed |
| Analysis | [`src/analysis/`](analysis/) | Two stand-alone scripts that post-process batch outputs |

### Presaka and Grahaka

| | Presaka | Grahaka |
|---|---|---|
| Role | Sender and research tool | Receiver |
| Form | Local CLI | FastAPI service and the @Stegiano bot |
| Can embed | Yes | No |
| Can extract | Yes, for testing | Yes, this is its job |
| Writes to | `data/standalone/`, `data/batch/` | `data/bot_stegiano/` |

Both use the same library, `stegiano_core`. Grahaka does not call Presaka.

### Terms

| Term | Meaning |
|---|---|
| Cover | The original sticker (`.tgs`) before anything is hidden |
| Stego | The cover with a message hidden in it. This is what is uploaded to @Stickers |
| Restored | The cover recovered exactly after extraction. This is what makes the method reversible |
| Slot | One number in the animation that can hold a bit |
| PEE, DE, HS | The three embedding methods: prediction-error expansion, difference expansion, histogram shifting |
| T | Threshold. A larger T lets more slots carry a bit, at the cost of larger changes |
| Precision (`prec`) | Number of fractional digits written on body slots. `0` keeps each number's own digits |
| Profile | `safe` changes only position, anchor, scale, rotation, skew, and path points. `all` adds opacity, color, trim, and stroke width |
| Standalone, batch, bot | The three data sources, each with its own folders under `data/` |
| Level 1–4 | The four reversibility checks: message, numbers, JSON, bytes. Level 2 is the research claim |
| Pixel and coordinate metrics | Two ways to measure distortion: PSNR/SSIM on rendered frames, or PSNR/SSIM directly on the changed numbers with peak 512 |

---

## 2. Project structure

```text
src/                        code root: run every command from here
├── README.md               this file
├── requirements.txt        Python dependencies
├── pyproject.toml          package metadata, `presaka` and `grahaka` scripts
├── Dockerfile              image that runs `grahaka serve`
├── docker-compose.yml      Grahaka on port 8000 with ./data mounted
├── .gitignore
├── config/
│   ├── presaka.toml        defaults for embed and batch runs
│   ├── pesan-pendek.txt    16-byte experiment message
│   └── pesan-panjang.txt   128-byte experiment message
├── stegiano_core/          the library
├── presaka/                sender CLI
│   └── commands/           one module per command group
├── grahaka/                receiver API and bot
├── analysis/               post-processing scripts
└── data/                   inputs and outputs, by fixed rules (section 9)
    ├── standalone/         cover/, stego/, restored/, metrics/, results/
    ├── batch/              one folder per batch run
    └── bot_stegiano/       stego/, restored/, metrics/ written by the bot
```

### `stegiano_core/`

| File | Role |
|---|---|
| `__init__.py` | Package marker and `__version__`. Call `engine.embed` / `extract`, not this module |
| `tgs_io.py` | Gzip a `.tgs` and parse JSON while leaving number literals intact |
| `quantize.py` | Fixed-point view of a JSON number. The scale is the fractional digits already in the file |
| `lottie_model.py` | Walks animated properties into temporal series and interior slots. `scan_document` is the scanner |
| `properties.py` | Which animated channels may carry a payload, and their integer bounds |
| `limits.py` | Telegram animated-sticker limits used by `validate_document` |
| `normalize.py` | Fits a Lottie document to those limits (512×512, 60 fps, duration) |
| `pee.py` | Prediction-error expansion. Small errors store a bit; the rest are shifted |
| `de_baseline.py` | Tian difference expansion on consecutive slots of one series |
| `hs_baseline.py` | Histogram shifting on anchor prediction errors. Peak and zero travel in the auxiliary block |
| `payload.py` | 128-bit header, CRC, location map, slot permutation, and optional AES-GCM |
| `engine.py` | `embed`, `extract`, `capacity`. Embeds the public header first, then the body with the method named in that header |
| `verify.py` | Compares a cover with a restored sticker across the four reversibility levels |
| `layout.py` | Folder and file-name rules under `data/`, shared by Presaka and Grahaka |
| `errors.py` | `StegianoError` and the exit codes the Presaka CLI prints |

### `presaka/`

| File | Role |
|---|---|
| `__main__.py` | `python -m presaka` calls `cli.main` |
| `__init__.py` | Package marker |
| `cli.py` | Typer root. Sets `--json`, `--verbose`, `--quiet`, then turns `StegianoError` into an exit code |
| `registry.py` | Command specs used by `presaka commands` and the help text |
| `config.py` | Reads defaults from `config/presaka.toml` |
| `source.py` | `--standalone`, `--batch`, `--bot`, and the one-file-or-whole-batch loop |
| `state.py` | Holds the global flags after the Typer callback |
| `style.py` | Terminal output |
| `evaluate.py` | Frame render, plus PSNR and SSIM on pixels and on slot coordinates |
| `report_html.py` | Static HTML pages for `metrics`: one per stego and a batch summary |
| `settings.py` | Reads and writes `stego/embed-settings.json` |
| `commands/file.py` | `inspect`, `validate`, `unpack`, `pack` |
| `commands/stego.py` | `scan`, `capacity`, `embed`, `extract`, `verify` |
| `commands/eval.py` | `render`, `metrics`, `compare`, `run` |
| `commands/dataset.py` | `dataset normalize`, `batch`, `report` |
| `commands/meta.py` | `doctor`, `commands`, `docs generate` |

### `grahaka/`

| File | Role |
|---|---|
| `__main__.py` | `python -m grahaka` calls `cli.main` |
| `__init__.py` | Package marker |
| `cli.py` | `doctor`, `serve`, `bot`, `webhook set/info/delete`, `fetch`, `commands` |
| `api.py` | FastAPI app. OpenAPI at `/docs`. Routes extract, extract-by-file-id, and the webhook |
| `bot.py` | aiogram polling adapter. Posts to the API and does not import the engine |
| `bot_logic.py` | Chooses the reply text. Extracts over HTTP when a client is passed, otherwise through the service |
| `service.py` | The only caller of `stegiano_core.engine`. Builds the JSON the API and the bot share, and saves bot stego files |
| `settings.py` | Environment variables. The bot token is never printed |
| `telegram_client.py` | Downloads a file from the Bot API. Logs pass through `redact` first |
| `store.py` | Per-chat passwords in sqlite. The secret message itself is not stored |
| `guard.py` | Per-chat rate limit |
| `redact.py` | Strips the bot token before it can reach a log line |
| `registry.py` | Command specs for `grahaka commands` |
| `style.py` | Terminal output |

### `analysis/`

| File | Role |
|---|---|
| `ablation_regions.py` | Distortion ablation by region (no padding, header only, header + AUX) against the full embed |
| `end_of_animation.py` | Per-frame exposure model explaining where in the animation distortion lands |

---

## 3. Setup: from clone to first run

### 3.1 Clone

```bash
git clone <url-of-Submisi-KBJ-2026> Submisi-KBJ-2026
cd Submisi-KBJ-2026/6025261026_FikriHaykal/src
```

**Always run commands from `src/`.** The config path (`config/presaka.toml`) and the data root (`data/`) are relative to the working directory.

### 3.2 Virtual environment and dependencies

Python 3.11 or newer.

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
export PYTHONPATH=.                # Windows PowerShell: $env:PYTHONPATH = "."
```

`requirements.txt` installs Typer and Rich (CLI), cryptography and argon2-cffi (encryption), FastAPI, uvicorn, python-multipart, aiogram, httpx, and pydantic-settings (Grahaka), rlottie-python (renderer), and Pillow, NumPy, scikit-image (which brings SciPy), and matplotlib (metrics and plots).

`PYTHONPATH=.` must be set in every new shell. Optionally, `pip install -e .` registers the `presaka` and `grahaka` scripts so you can type `presaka …` instead of `python -m presaka …`.

### 3.3 Environment file (Grahaka only)

Presaka does not need it. Grahaka reads `src/.env`. Create it:

```bash
cat > .env <<'EOF'
TELEGRAM_BOT_TOKEN=
WEBHOOK_SECRET=
WEBHOOK_PATH_SECRET=grahaka
GRAHAKA_API_URL=http://127.0.0.1:8000
GRAHAKA_ALLOWED_CHATS=
GRAHAKA_MAX_BYTES=70000
EOF
```

Fill `TELEGRAM_BOT_TOKEN` with a token from @BotFather. Only the token is required; every other variable has a default (section 10.3). `.env` is gitignored. Never commit it and never paste the token anywhere public.

### 3.4 Check the installation

```bash
python -m presaka doctor
```

Expected: the Python version, `ok` for every import, `renderer: rlottie_python`, and the folders under `data/standalone`, `data/batch`, and `data/bot_stegiano`. Missing imports exit with code 5 and the hint `pip install -r requirements.txt`.

```bash
python -m presaka commands       # every command with a one-line summary
python -m presaka --help
```

---

## 4. Tutorial: Presaka, one sticker

No sticker ships with this repository (see [`../datasets.md`](../datasets.md)). Any Telegram animated sticker works as a cover: in Telegram Desktop, open an animated sticker set, right-click a sticker, and save it as a `.tgs` file, or download one through the Bot API (`getStickerSet`, then `getFile`). Save it as `data/standalone/cover/sticker.tgs`; the examples below use that name.

Commands take a **file name, not a path**, and there is **no output flag**. Each command finds the right folder itself (section 9).

### 4.1 Look at the cover

```bash
python -m presaka inspect sticker.tgs      # size, 512×512, fps, layers, animated properties, slots
python -m presaka validate sticker.tgs     # Telegram rules: 512×512, 60 fps, ≤ 3 s, "tgs": 1, ≤ 64 KB
python -m presaka scan sticker.tgs         # every property that holds slots
python -m presaka capacity sticker.tgs     # how many bits fit, for method/T/profile
```

### 4.2 Embed, extract, verify

```bash
python -m presaka embed sticker.tgs -m "halo"      # → data/standalone/stego/sticker.stego.tgs
python -m presaka extract sticker.stego.tgs        # prints "halo", → data/standalone/restored/sticker.restored.tgs
python -m presaka verify sticker --message halo    # the four reversibility levels
```

The same chain in one command:

```bash
python -m presaka run sticker.tgs -m "halo"
```

### 4.3 Choose method, threshold, precision, profile

```bash
python -m presaka embed sticker.tgs -m "halo" --method de --T 4
python -m presaka embed sticker.tgs -m "halo" --method pee --T 1 --prec 3
python -m presaka embed sticker.tgs -m "halo" --profile all
python -m presaka embed sticker.tgs --message-file config/pesan-pendek.txt
```

`extract` and `metrics` read the profile back from `stego/embed-settings.json`, so it does not have to be repeated.

### 4.4 Encryption and slot-order key

```bash
python -m presaka embed sticker.tgs -m "rahasia" --password "pw123" --key "k1"
python -m presaka extract sticker.stego.tgs --password "pw123" --key "k1"
```

- `--password` turns on AES-256-GCM (key from Argon2id). It adds 44 bytes (16 salt + 12 nonce + 16 tag), so a small cover can run out of slots even for a short message. Share the password outside the sticker chat.
- `--key` shuffles the slot order (HMAC-SHA256 Fisher–Yates). It is separate from the password and must be passed again at extract and at metrics.
- Neither the password nor the key is ever written to disk.

Without the password, extract fails with `password_required`; with a wrong one, `password_wrong`. Without the key on a keyed stego, the CRC fails. All exit with code 4.

### 4.5 Distortion and comparison

```bash
python -m presaka metrics sticker --message halo          # → data/standalone/metrics/sticker.metrics.{json,html}
python -m presaka metrics sticker --mode coordinate        # skip rendering
python -m presaka render sticker.tgs                        # PNG per frame + preview.gif → data/standalone/results/frames/sticker/
python -m presaka compare sticker.tgs -m halo               # PEE vs DE vs HS on the same cover, nothing saved
```

The HTML page opens offline and shows coordinate and pixel PSNR/SSIM, CRC, BER, size, embed settings, and a step-by-step calculation of each number.

### 4.6 Global flags and exit codes

Global flags go **before** the subcommand:

```bash
python -m presaka --json inspect sticker.tgs
python -m presaka --quiet embed sticker.tgs -m halo
python -m presaka --verbose dataset normalize exp1
```

| Exit code | Meaning |
|---|---|
| 0 | Finished |
| 2 | Bad usage or missing input file |
| 3 | Validation or capacity failure (no stego is written) |
| 4 | Not a stego, CRC failure, or wrong password/key |
| 5 | Environment (missing package, renderer, or token) |

### 4.7 Converting by hand

`unpack` and `pack` take free paths, not `data/` rules:

```bash
python -m presaka unpack data/standalone/cover/sticker.tgs -o /tmp/sticker.json
python -m presaka pack /tmp/sticker.json -o /tmp/sticker.tgs --level 9
```

---

## 5. Tutorial: a real sticker through Telegram

1. Put a `.tgs` in `data/standalone/cover/`, then validate and embed:

   ```bash
   python -m presaka validate your.tgs
   python -m presaka embed your.tgs -m "pesan"
   ```

2. If `validate` fails (wrong size, fps, or duration), `dataset normalize` can fix it, but only inside a batch folder:

   ```bash
   mkdir -p data/batch/fix/cover && mv data/standalone/cover/your.tgs data/batch/fix/cover/
   python -m presaka dataset normalize fix
   python -m presaka embed your.tgs --batch fix -m "pesan"   # → data/batch/fix/stego/your.stego.tgs
   ```

3. Upload the `.stego.tgs` as a sticker through @Stickers.
4. Start Grahaka (section 6) and send the sticker to the bot. It replies with the message and saves the stego under `data/bot_stegiano/`.

If embed fails with a capacity error: shorten the message, raise `--T`, drop `--password`, or pick a cover with more keyframes. A stego above 64 KB is refused the same way.

---

## 6. Tutorial: Grahaka, the receiver

Grahaka runs as two processes: the API, and the bot that talks to Telegram.

### 6.1 Check

```bash
python -m grahaka doctor
```

Prints the token as `set` or `missing` (never the token itself), the API URL, the webhook path, and the whitelist size. With a token, it calls `getMe` and prints the bot username.

### 6.2 Start the API (first terminal)

```bash
python -m grahaka serve --host 127.0.0.1 --port 8000
```

- OpenAPI UI: `http://127.0.0.1:8000/docs`
- `GET /health` → `{"status":"ok","service":"grahaka"}`

Try it without Telegram:

```bash
curl -F file=@data/standalone/stego/sticker.stego.tgs http://127.0.0.1:8000/api/v1/extract
curl -F file=@data/standalone/stego/sticker.stego.tgs -F restore=true http://127.0.0.1:8000/api/v1/extract
```

### 6.3 Start the bot (second terminal)

On a laptop without a public URL, use polling:

```bash
python -m grahaka bot --mode polling
```

The polling bot downloads each sticker and `POST`s the bytes to `GRAHAKA_API_URL/api/v1/extract`.

On a public HTTPS host, use a webhook instead. The webhook is served by the `serve` process itself:

```bash
python -m grahaka webhook set https://public-host     # registers https://public-host/telegram/webhook/<WEBHOOK_PATH_SECRET>
python -m grahaka webhook info
python -m grahaka webhook delete                      # back to polling
```

### 6.4 Talking to the bot

| Send | Reply |
|---|---|
| `/start`, `/help` | Command list |
| `/status` | Says extraction goes through `POST /api/v1/extract` |
| `/key <password>` | Stores the password for this chat. Polling tries to delete that message |
| An animated sticker, or a `.tgs` document | The message, method, T, sha256, CRC, and `elapsed_ms` |
| `/info` as a reply to a sticker | Metadata without the message text |
| `/restore` as a reply to a sticker | The message plus the restored cover as a document |
| A WebP or WebM sticker | Refused by name |

A missing password, a wrong password, and a bad CRC are three different replies. An ordinary sticker (no Stegiano payload) gets a reply and is not saved.

### 6.5 What the bot stores

A sticker with a payload is saved as `data/bot_stegiano/stego/<file_unique_id>.stego.tgs`, plus `restored/<file_unique_id>.restored.tgs` when extraction succeeded. Chat passwords are kept in `data/grahaka.sqlite`. The message plaintext is never logged, but a stego saved without a password can be read again by anyone with access to the folder.

Measure the distortion of what the bot received (restored is the reference, since the bot has no cover):

```bash
python -m presaka metrics --bot
```

---

## 7. Tutorial: batch experiments

A batch is a folder `data/batch/<name>/` holding a set of covers. One run of `presaka batch` applies **one combination of settings** to every cover in it, so each combination gets its own folder.

### 7.1 Prepare a batch

```bash
mkdir -p data/batch/exp1/cover
cp /path/to/your/stickers/*.tgs data/batch/exp1/cover/
python -m presaka dataset normalize exp1        # fix covers in place if any break the Telegram rules
```

`dataset normalize` also accepts Lottie `.json`; a `.tgs` is written beside it.

### 7.2 One run

```bash
python -m presaka batch exp1 --method pee --T 1 --prec 0 --message-file config/pesan-panjang.txt
python -m presaka report exp1                   # plots → data/batch/exp1/results/figures/
```

`batch` writes:

| Output | Contents |
|---|---|
| `stego/` | One stego per cover, plus `embed-settings.json` |
| `restored/` | One restored cover per stego |
| `metrics/` | `<name>.metrics.json` and `.html` per cover, `summary.csv` and `summary.html` |
| `results/batch.csv` | One row per cover (columns in section 11) |
| `results/run.json` | The combination, message length and sha256, cover count, success and level-2 counts, time |
| `results/presaka.toml` | Copy of the config used |

Earlier outputs in the same folder are deleted first, so a failing cover leaves nothing stale. `cover/` and `results/figures/` stay. A failing cover stays in the CSV with `error` set, and the run continues.

Useful flags: `--key <key>` for a shuffled slot order, `--profile all`, `--mode coordinate` to skip rendering (much faster), `-m "text"` instead of a message file.

### 7.3 The same chain, step by step

```bash
python -m presaka embed --batch exp1 -m "halo"      # every cover → stego/
python -m presaka extract --batch exp1              # every stego → restored/
python -m presaka metrics --batch exp1              # every stego → metrics/ + summary.csv
```

Or one file of the batch:

```bash
python -m presaka validate a.tgs --batch exp1
python -m presaka embed a.tgs --batch exp1 -m "halo"
python -m presaka extract a.stego.tgs --batch exp1
python -m presaka verify a --batch exp1 --message halo
python -m presaka render a.stego.tgs --batch exp1
```

A stego embedded with `--key` needs the same `--key` on `extract` and `metrics`.

### 7.4 Speed and parallel runs

A run uses one CPU core. Pixel metrics take most of the time (rendering cover and stego with rlottie, then PSNR/SSIM per frame). Embedding and coordinate metrics take well under a second per cover.

- Run several `presaka batch` commands at once, one terminal per folder. Outputs never leave their folder, so different folders do not collide.
- Never run two commands on the same folder at once.
- For a fast first pass, add `--mode coordinate`, then fill in pixel metrics later with `python -m presaka metrics --batch <folder> --mode both` (plus `--key` for keyed runs and `--message "$(cat config/pesan-panjang.txt)"` to get BER).

---

## 8. Tutorial: Docker

```bash
# from src/, create .env first (section 3.3)
docker compose up --build
```

The image (Python 3.12-slim) runs `python -m grahaka serve --host 0.0.0.0 --port 8000` and reads `.env`. The API is on host port 8000. `./data` is mounted into the container, so saved stickers and `grahaka.sqlite` survive a restart. The polling bot still runs as a second process, on the host or with:

```bash
docker compose run --rm grahaka python -m grahaka bot --mode polling
```

Set `GRAHAKA_API_URL=http://grahaka:8000` in `.env` when the bot runs inside compose.

---

## 9. Data folder rules

Every command reads and writes under `data/` by fixed rules, defined in `stegiano_core/layout.py`. `STEGIANO_DATA_DIR` moves the whole root.

```text
data/
├── standalone/            one file at a time
│   ├── cover/             your covers
│   ├── stego/             <name>.stego.tgs, embed-settings.json
│   ├── restored/          <name>.restored.tgs
│   ├── metrics/           <name>.metrics.json, <name>.metrics.html
│   └── results/           frames/ from render
├── batch/                 one folder per batch name
│   └── <batch>/
│       ├── cover/         a.tgs, b.tgs, ...
│       ├── stego/         a.stego.tgs, ..., embed-settings.json
│       ├── restored/      a.restored.tgs, ...
│       ├── metrics/       a.metrics.json/.html, ..., summary.csv/.html
│       └── results/       batch.csv, run.json, presaka.toml, figures/, frames/
├── bot_stegiano/          written by the bot
│   ├── stego/             <id>.stego.tgs
│   ├── restored/          <id>.restored.tgs
│   └── metrics/           <id>.metrics.json, summary.csv
└── grahaka.sqlite         created by Grahaka
```

Only the empty skeleton is in this repository. No sticker, dataset, or experiment output is included; see [`../datasets.md`](../datasets.md) for the stickers used and [`../results/`](../results/) for the experiment numbers.

### Names

One base name follows a file through the chain: `a.tgs` → `a.stego.tgs` → `a.restored.tgs`, and its numbers go to `a.metrics.json`. Commands accept `a`, `a.tgs`, `a.stego.tgs`, or `a.restored.tgs` and look in the folder that fits. An existing output is overwritten.

### Choosing the source

| Flag | Reads and writes |
|---|---|
| none or `--standalone` | `data/standalone/<kind>/` |
| `--batch <name>` | `data/batch/<name>/<kind>/` |
| `--bot` (`metrics` only) | `data/bot_stegiano/<kind>/` |

`<kind>` is `cover`, `stego`, `restored`, `metrics`, or `results`. Two source flags at once exit with code 2.

### Which command takes which source

| Command | Standalone | `--batch <name>` + file | `--batch <name>`, no file | `--bot` |
|---|---|---|---|---|
| `inspect`, `validate`, `scan`, `capacity` | ✓ | ✓ | – | – |
| `embed` | ✓ | ✓ | ✓ every cover | – |
| `extract` | ✓ | ✓ | ✓ every stego | – |
| `verify`, `render`, `compare`, `run` | ✓ | ✓ | – | – |
| `metrics` | ✓ | ✓ | ✓ every stego + `summary.csv` | ✓ one file or every stego |
| `dataset normalize`, `batch`, `report` | – | batch name is the argument | | – |
| `unpack`, `pack` | free paths | | | |

In the whole-batch form a failing file is reported and the rest continue; the command exits 3 at the end if any failed.

### Bot naming

The bot names a file by the sticker's Telegram `file_unique_id`, by the file name of a `.tgs` document, or by the first 12 hex digits of the sha256 when neither is usable.

---

## 10. Configuration

| Where | Used by | Changes |
|---|---|---|
| `config/presaka.toml`, `[embed]` | `embed`, `capacity`, `compare`, `run`, `scan`, `batch` | Defaults for one embed |
| `config/presaka.toml`, `[batch]` | `batch` | The message a batch run embeds |
| `config/pesan-pendek.txt`, `config/pesan-panjang.txt` | `--message-file` | 16-byte and 128-byte experiment messages |
| `.env` | Grahaka | Token, API URL, limits |

A command-line flag always beats the toml (`--T 2` wins over `T = 1`). If `presaka.toml` is missing, the built-in defaults below are used.

### 10.1 `[embed]`

```toml
[embed]
method = "pee"
T = 1
profile = "safe"
gzip_level = 9
prec = 0
```

| Key | Flag | Default | Allowed | What it does |
|---|---|---|---|---|
| `method` | `--method` | `"pee"` | `"pee"`, `"de"`, `"hs"` | Embedding method (section 13) |
| `T` | `--T` | `1` | 0–255 | Error threshold. Larger T: more capacity, larger changes |
| `profile` | `--profile` | `"safe"` | `"safe"`, `"all"` | Which properties may change. `all` adds opacity, color, trim, and stroke width, which break easily |
| `gzip_level` | `--gzip-level` | `9` | 1–9 | Compression of the output `.tgs`. 9 is smallest, which matters for the 64 KB limit |
| `prec` | `--prec` | `0` | 0–255 | Fractional digits forced on body slots. `0` keeps each number's own digits. A value below a cover's own digit count cuts digits and fails level 2. Any value above 0 passes level 2 but not level 3, because `1` comes back as `1.000` |

`--message`, `--password`, and `--key` are deliberately not in the toml.

### 10.2 `[batch]`

```toml
[batch]
message_file = "config/pesan-panjang.txt"
```

| Key | Default if missing | What it does |
|---|---|---|
| `message_file` | none | File whose bytes are the message, read exactly, with no newline added |
| `message` | `"stegiano"` | Message text, used when there is no `message_file`. Stored in plain text, so use a placeholder |

`-m` and `--message-file` beat both keys. The old grid keys `methods`, `thresholds`, `precisions` are ignored with a warning.

### 10.3 `.env`

| Variable | Default | What it does |
|---|---|---|
| `TELEGRAM_BOT_TOKEN` (or `BOT_TOKEN`) | empty | Token from @BotFather. The bot will not start without it (exit 5) |
| `GRAHAKA_API_URL` | `http://127.0.0.1:8000` | Where the polling bot POSTs. Must match `grahaka serve` |
| `GRAHAKA_ALLOWED_CHATS` | empty | Comma-separated chat ids allowed to use the bot. Empty accepts every chat |
| `GRAHAKA_MAX_BYTES` | `70000` | Largest file accepted. Bigger returns HTTP 413 |
| `WEBHOOK_PATH_SECRET` | `grahaka` | URL segment in `/telegram/webhook/<secret>`. Webhook mode only |
| `WEBHOOK_SECRET` | empty | Checked against the `X-Telegram-Bot-Api-Secret-Token` header. Empty skips the check. Webhook mode only |

---

## 11. Presaka command reference

Run as `python -m presaka <command>`. Defaults come from `config/presaka.toml`.

### General

| Command | Purpose |
|---|---|
| `doctor` | Check Python 3.11+, the `data/` folders, imports, and whether rlottie loads |
| `commands` | List every command with a one-line summary |
| `docs generate` | Print the names of the original doc files. All of them are merged into this README |

### Files

| Command | Reads | Purpose |
|---|---|---|
| `inspect <name>` | cover, stego, or restored (by suffix) | Bytes, size, fps, in/out point, layers, animated properties, series, slots |
| `validate <name>` | cover, stego, or restored | Telegram rules: 512×512, 60 fps, ≤ 3 s, `"tgs": 1`, ≤ 64 KB. Exit 3 on failure |
| `unpack <path> -o <json>` | free path | Minified JSON so the literals can be read |
| `pack <json> -o <tgs> [--level N]` | free path | `.tgs` with gzip `mtime=0` |

Unpack then pack does not reproduce a foreign gzip byte for byte; levels 3 and 4 compare this packer with itself.

### Stego

**`scan <name>`** — list embed slots: JSON path, property, kind (`transform` or `path`), interior slot count. Flag `--profile`. Writes nothing.

**`capacity <name>`** — payload bits for a method and threshold. Flags `--method`, `--T`, `--profile`. Writes nothing. Fewer than 128 expandable header slots reports 0 bits with a `note`.

**`embed [name]`** — embed, write the stego, validate it. With `--batch` and no name, every cover.

| Flag | Default | Effect |
|---|---|---|
| `-m`, `--message` | | Message text |
| `--message-file` | | Message bytes from a file |
| `--method` | `pee` | `pee`, `de`, or `hs` |
| `--T` | `1` | Body threshold |
| `--prec` | `0` | Fractional digits on body slots |
| `--password` | empty | AES-256-GCM |
| `--key` | empty | Slot-order key, needed again at extract |
| `--profile` | `safe` | `safe` or `all` |
| `--gzip-level` | `9` | Output gzip level |

Also writes the settings used (method, T, prec, profile, gzip level, whether password/key were used, message length, time) into `stego/embed-settings.json`. Capacity or size failure: exit 3, no file written.

**`extract [name]`** — local extract for testing (production extract is Grahaka). Prints the message, writes `restored/<name>.restored.tgs`. Flags `--password`, `--key`, `--profile` (defaults to the one in `embed-settings.json`). With `--batch` and no name, every stego.

**`verify <name>`** — the four reversibility levels between `cover/<name>.tgs` and `restored/<name>.restored.tgs`. `--message` enables level 1. Run `extract` first.

### Evaluation

**`render <name>`** — one PNG per frame and `preview.gif` into `results/frames/<file name>/`. Needs a real Lottie scene and rlottie.

**`metrics [name]`** — distortion between the stego and its reference (the cover; for `--bot`, the restored file), plus sizes, CRC, and BER.

| Flag | Default | Effect |
|---|---|---|
| `--mode` | `both` | `pixel` (render, per-pixel PSNR/SSIM), `coordinate` (on slot numbers, peak 512, no renderer), or `both` |
| `--profile` | as embedded | Slots for extraction and coordinate mode |
| `--message` | | Expected message, for BER |
| `--key` | | Slot-order key used at embed |
| `--password` | | Password used at embed |

Writes `metrics/<name>.metrics.json` and `.html`; the whole-batch form adds `summary.csv` and `summary.html`; `--bot` writes JSON and CSV only. Output keys: `pixel_frames`, `pixel_identical_frames`, `pixel_values_per_frame`, `pixel_psnr_mean`, `pixel_psnr_min`, `pixel_ssim_mean`, `pixel_ssim_min`, `coord_slots`, `coord_changed`, `coord_sse`, `coord_mse`, `coord_psnr`, `coord_max_abs_error`, `coord_series`, `coord_ssim_mean`, `coord_ssim_min`, `coord_ssim_min_series`, `ber`, `crc_ok`, and `embed_*` settings. The rating on the HTML page (Baik / Cukup / Kurang) uses coordinate PSNR and SSIM min with thresholds 40/30 dB and 0.98/0.95. `pixel` without rlottie exits 5; `both` without rlottie keeps the coordinate numbers with a warning.

**`compare <name>`** — run PEE, DE, and HS on one cover at one T. Each row: bits, stego size, round trip, CRC. Flags `-m` (default `halo`), `--T`. Saves nothing.

**`run <name> -m <message>`** — validate, scan, capacity, embed, validate, extract, verify in one go. Flags `--method`, `--T`.

### Dataset

These take the batch name as their argument.

**`dataset normalize <batch>`** — rewrite every `.json`/`.tgs` in `cover/` to 512×512, 60 fps, `"tgs": 1`, duration ≤ 3 s (keyframe times included). In place.

**`batch <batch>`** — one combination on every cover: capacity, embed, extract, levels 1–4, metrics.

| Flag | Default | Effect |
|---|---|---|
| `--method`, `--T`, `--prec`, `--profile`, `--gzip-level` | `[embed]` | The combination |
| `-m`, `--message` | | Message text |
| `--message-file` | `[batch] message_file` | Message bytes from a file |
| `--key` | empty | Slot-order key. Only whether one was used is recorded |
| `--mode` | `both` | Metrics mode |
| `--ablation` | empty | Distortion-only embed with `--prec 0`: `no_padding`, `header_only`, or `header_aux`. Skips extract and levels |
| `--config` | `config/presaka.toml` | Toml to read |

Columns of `batch.csv`: file, method, T, prec, profile, key, message bytes, bytes before; slots, transform slots, path slots, class, `header_ok`, `capacity_bits`, bits per KB, bits per slot, payload bits, embedding rate; `embed_ms`, bytes after, bytes delta, `extract_ms`, `crc_ok`, BER, `level1`–`level4`; coordinate PSNR, MSE, changed, max abs error, SSIM mean and min; pixel PSNR mean and min, SSIM mean and min, identical frames; `error`.

**`report <batch>`** — plot `capacity_vs_size.png` and `capacity_by_class.png` from `results/batch.csv` into `results/figures/`.

---

## 12. Grahaka command reference

Run as `python -m grahaka <command>`.

| Command | Purpose |
|---|---|
| `doctor` | Token `set`/`missing`, API URL, webhook path, whitelist size; `getMe` when a token is set |
| `serve [--host 127.0.0.1] [--port 8000]` | Run the FastAPI app |
| `bot [--mode polling\|webhook]` | Run the Telegram bot. `webhook` mode opens no listener; `serve` is the listener |
| `webhook set <https-url>` | `setWebhook` to `<url>/telegram/webhook/<WEBHOOK_PATH_SECRET>` |
| `webhook info` | Print `getWebhookInfo` |
| `webhook delete` | Remove the webhook so polling works again |
| `fetch <file_id>` | Download one Telegram file for debugging; saved by the same rules as the bot |
| `commands` | List every command |
| `docs generate` | Print the original doc file name (merged into this README) |

### HTTP API

| Route | Input | Notes |
|---|---|---|
| `GET /health` | | `{"status":"ok","service":"grahaka"}` |
| `POST /api/v1/extract` | multipart `file`, `password`, `restore`, `metadata_only`, `save` (`"true"`/`"false"`), `name` | `save=true` stores under `data/bot_stegiano/`; only the bot sends it |
| `POST /api/v1/extract/by-file-id` | JSON `file_id`, `password`, `restore` | Downloads through the Bot API |
| `POST /telegram/webhook/{secret_path}` | Telegram update | Path must match `WEBHOOK_PATH_SECRET`; header must match `WEBHOOK_SECRET` when set |

Response JSON: `found`, `message`, `method`, `T`, `bits`, `sha256`, `md5`, `crc_ok`, `elapsed_ms`, `error`, and `restore_b64` when asked. Files over `GRAHAKA_MAX_BYTES` return HTTP 413. An ordinary sticker returns `found: false`.

Safety: whitelist with `GRAHAKA_ALLOWED_CHATS`; rate limit 5 requests per chat per 10 seconds; logs keep hash, time, status, and method only; the token is stripped from every log line.

---

## 13. Method

### 13.1 Where bits go

A `.tgs` is Lottie JSON inside gzip. Embedding changes only the number literals in keyframe values `"s"`, then synchronizes a legacy `"e"` field when it exists. Everything the scanner reads stays the same: `"a"`, the shape of `"k"`, the keyframe count, the presence of `"h"` and `"e"`, the property name, the component count, and the path-point count. Grahaka, which holds only the stego, therefore finds exactly the same slots as Presaka.

### 13.2 Numbers

JSON is parsed with `parse_int`/`parse_float` that keep the literal text as `Decimal`, never `float`. The number of fractional digits `d` is counted from the literal (exponent forms are expanded first). The scale is `10^d`, and PEE, DE, and HS run on the integer `v = value × 10^d`.

On write-back an embedded number gets exactly `d` fractional digits, no exponent, no binary round trip. A value that was not embedded is copied as its original literal, character for character.

`PREC = 0` in the header means each value keeps its own digits. `PREC > 0` forces that many digits on body slots (not header slots, because the decoder learns PREC only after reading the header).

### 13.3 Scanner

An animated property is an object with `"a": 1` and `"k"` as a list of keyframes. Properties with fewer than 3 keyframes are skipped. The first and last keyframes are anchors; the interior keyframes are slots. Hold keyframes are still used. Keyframe time `"t"` and easing are never touched.

- Paths: each point of `v`, `i`, `o`, per axis, is its own series. A point missing from any keyframe is dropped.
- Split dimensions (`"s": true`, channels `x`, `y`, `z`) count as separate properties.
- Slot order: DFS preorder in JSON key order, then interior keyframe index, then component index. Deterministic on every machine.
- `--key`: Fisher–Yates shuffle of the body-slot list driven by HMAC-SHA256 of the key; header flag b1 records it. For PEE the shuffle stays inside the odd-frame and even-frame groups; for DE pairs are formed first, then the pair list is shuffled; for HS the shuffled list is the visit order.
- Profile `safe`: position, anchor, scale, rotation, skew, path vertices and tangents. Bounds ±10^12, so the location map is practically always empty.
- Profile `all`: adds opacity (0–100), color (0–1), trim (0–100), stroke width (≥ 0). Values at a limit overflow and need the location map.

### 13.4 Regions

1. **Header region.** The smallest prefix from the ladder 160, then 360 slots that still holds 128 expandable slots at T = 1. Prediction is the anchor `floor((v0 + vLast) / 2)`, not a neighbor, so the header is independent of the body. Unused header slots are padded with 0 bits. Extract tries 160, then 360; a prefix without magic `SG` is restored and the next step is tried.
2. **AUX carriers.** `AUX_LEN × 8` slots right after the header, anchor prediction, T = 1, one bit each. Holds the zlib-compressed location map and, for HS, the peak and zero.
3. **Body.** Every remaining slot, with the method and T from the header. The AUX fit loop runs at most 4 times (the map changes the data-slot set and vice versa); no convergence means embed fails.

Embed needs at least 128 expandable header slots; otherwise it stops.

### 13.5 PEE

For an interior slot `i`, with `left` and `right` the nearest non-blocked samples:

```text
p = floor((left + right) / 2)
e = v - p
if -T <= e < T:  e' = 2e + b     (bit stored)
if e >= T:       e' = e + T      (shifted, no bit)
otherwise:       e' = e - T
v' = p + e'
```

Extract: if `-2T <= e' < 2T`, the bit is the LSB and `e = floor(e' / 2)`; otherwise shift back. The body is visited odd indices first, then even; extract undoes evens first, then odds, and rejoins bits as odd-pass then even-pass. An overflowing slot is left unchanged and marked in the location map, and its bit moves to the next slot.

### 13.6 DE and HS

- **DE** follows Tian (2003) on consecutive pairs inside one body series, with the same threshold rule as PEE so the T curves are comparable. Pairs are independent.
- **HS** uses anchor prediction. Peak and zero come from the histogram of the original errors and are stored as two big-endian 16-bit integers at the front of the AUX.

Method ids in the header: `0` PEE, `1` DE, `2` HS.

### 13.7 Payload

128-bit header, most significant bit first:

| Field | Bits | Contents |
|---|---|---|
| MAGIC | 16 | `SG` = `0x5347` |
| VER | 4 | `1` |
| METHOD | 4 | 0 PEE, 1 DE, 2 HS |
| FLAGS | 8 | b0 encrypted, b1 keyed order, b2 zlib message, b3–b7 reserved |
| T | 8 | Body threshold |
| PREC | 8 | 0 = original digits |
| MSG_LEN | 24 | Message length in bytes (ciphertext when encrypted) |
| AUX_LEN | 24 | AUX length in bytes |
| CRC32 | 32 | CRC32 of the body |

The body is AUX then the message. Encrypted: 16-byte salt, 12-byte nonce, ciphertext, 16-byte tag. Key derivation: Argon2id (`time_cost=2`, `memory_cost=65536`, `parallelism=1`, `hash_len=32`), then AES-256-GCM. The permutation key is independent of the password, so a wrong password fails the AEAD tag rather than the CRC.

Magic plus CRC32 together distinguish a stego from an ordinary sticker. No magic: `found: false`, file untouched. Magic but bad CRC: a CRC-failure reply, never an empty message.

### 13.8 Embed and extract order

- **Embed:** gunzip → parse → Telegram validation → scan → quantize → build payload → capacity check → header → carriers → PEE/DE/HS body → write numbers with correct digits → sync `"e"` → minified JSON → gzip `mtime=0` → check ≤ 64 KB. Any failure writes nothing.
- **Extract:** gunzip → scan → quantize → read every header slot → reject non-`SG` → read carriers → extract body in inverse order → check flags → decrypt → check CRC → write restored cover if asked.

### 13.9 Four reversibility levels

1. Message matches, BER 0 (needs the original message).
2. Every JSON number matches as `Decimal`. **This is the research claim.**
3. JSON bytes match this package's canonical dump.
4. `.tgs` bytes match (both gzip `mtime=0`, same level).

`1` and `1.0` are equal at level 2 and different at level 3, which is why the levels are separate.

### 13.10 Distortion metrics

**Pixel.** Both files are rendered with rlottie. PSNR and SSIM per frame on RGB, peak 255; mean and minimum over frames. Identical frames are counted separately and left out of the PSNR mean. rlottie is a research proxy and may differ from the Telegram client.

**Coordinate.** No rendering. Slots of the chosen profile are paired in order (embedding never changes the structure); values are the JSON numbers as `Decimal`.

```text
e_i  = stego_i − cover_i          over every slot
MSE  = (1/N) Σ e_i²
PSNR = 10 · log10(512² / MSE)     512 = sticker canvas size
```

SSIM is 1D along each series (one channel of one property over time), peak 512, window ≤ 7; series shorter than 3 are skipped. Identical inputs give infinite PSNR, stored as `"inf"`.

---

## 14. Experiment design

The main experiment is a set of `presaka batch` runs over one fixed set of covers. One run is one combination of settings and gets its own folder under `data/batch/`. HS is left out, and every run uses profile `safe` (the extra properties of `all` sit at hard limits and mostly overflow).

### Factors

| Factor | Values | Baseline | Flag |
|---|---|---|---|
| Method | PEE, DE | both | `--method` |
| T | 1, 2, 4, 8, 16 | 1 | `--T` |
| Precision | 0, 3, 4, 5, 6 | 0 | `--prec` |
| Message length | short 16 B, long 128 B | long | `--message-file config/pesan-pendek.txt` / `config/pesan-panjang.txt` |
| Slot-order key | none, `kunci-eksperimen` | none | `--key` |

Fixed in every run: the same covers, profile `safe`, gzip level 9, no password, no message compression, metrics mode `both`.

### Experiments

| Experiment | What changes | Runs, PEE | Runs, DE | Runs |
|---|---|---|---|---|
| E1 Reversibility | nothing; uses every run | | | 0 |
| E2 Threshold | T, long message, no key | R01–R05 | R06–R10 | 10 |
| E3 Precision | prec 3–6 at T = 1 | R11–R14 | R15–R18 | 8 |
| E4 Message length | short message × every T | R19–R23 | R24–R28 | 10 |
| E5 Key | key × every T × both messages | R29–R33, R39–R43 | R34–R38, R44–R48 | 20 |
| **Total** | | | | **48** |

### Run list

The folder name encodes the combination: `<method>_T<T>_p<prec>_<panjang|pendek>_<key|nokey>`. Every run is:

```bash
python -m presaka batch <folder> --method <m> --T <t> --prec <p> --profile safe \
    --message-file config/pesan-<panjang|pendek>.txt [--key kunci-eksperimen]
```

| ID | Folder | ID | Folder |
|---|---|---|---|
| R01 | `pee_T1_p0_panjang_nokey` | R06 | `de_T1_p0_panjang_nokey` |
| R02 | `pee_T2_p0_panjang_nokey` | R07 | `de_T2_p0_panjang_nokey` |
| R03 | `pee_T4_p0_panjang_nokey` | R08 | `de_T4_p0_panjang_nokey` |
| R04 | `pee_T8_p0_panjang_nokey` | R09 | `de_T8_p0_panjang_nokey` |
| R05 | `pee_T16_p0_panjang_nokey` | R10 | `de_T16_p0_panjang_nokey` |
| R11 | `pee_T1_p3_panjang_nokey` | R15 | `de_T1_p3_panjang_nokey` |
| R12 | `pee_T1_p4_panjang_nokey` | R16 | `de_T1_p4_panjang_nokey` |
| R13 | `pee_T1_p5_panjang_nokey` | R17 | `de_T1_p5_panjang_nokey` |
| R14 | `pee_T1_p6_panjang_nokey` | R18 | `de_T1_p6_panjang_nokey` |
| R19 | `pee_T1_p0_pendek_nokey` | R24 | `de_T1_p0_pendek_nokey` |
| R20 | `pee_T2_p0_pendek_nokey` | R25 | `de_T2_p0_pendek_nokey` |
| R21 | `pee_T4_p0_pendek_nokey` | R26 | `de_T4_p0_pendek_nokey` |
| R22 | `pee_T8_p0_pendek_nokey` | R27 | `de_T8_p0_pendek_nokey` |
| R23 | `pee_T16_p0_pendek_nokey` | R28 | `de_T16_p0_pendek_nokey` |
| R29 | `pee_T1_p0_panjang_key` | R34 | `de_T1_p0_panjang_key` |
| R30 | `pee_T2_p0_panjang_key` | R35 | `de_T2_p0_panjang_key` |
| R31 | `pee_T4_p0_panjang_key` | R36 | `de_T4_p0_panjang_key` |
| R32 | `pee_T8_p0_panjang_key` | R37 | `de_T8_p0_panjang_key` |
| R33 | `pee_T16_p0_panjang_key` | R38 | `de_T16_p0_panjang_key` |
| R39 | `pee_T1_p0_pendek_key` | R44 | `de_T1_p0_pendek_key` |
| R40 | `pee_T2_p0_pendek_key` | R45 | `de_T2_p0_pendek_key` |
| R41 | `pee_T4_p0_pendek_key` | R46 | `de_T4_p0_pendek_key` |
| R42 | `pee_T8_p0_pendek_key` | R47 | `de_T8_p0_pendek_key` |
| R43 | `pee_T16_p0_pendek_key` | R48 | `de_T16_p0_pendek_key` |

Example, R01:

```bash
mkdir -p data/batch/pee_T1_p0_panjang_nokey/cover
cp /path/to/covers/*.tgs data/batch/pee_T1_p0_panjang_nokey/cover/
python -m presaka batch pee_T1_p0_panjang_nokey --method pee --T 1 --prec 0 --profile safe --message-file config/pesan-panjang.txt
```

### Ablation runs

Distortion-only variants of the PEE and DE T = 1, long-message, no-key runs, used by `analysis/ablation_regions.py`. The folder name gets a suffix:

```bash
python -m presaka batch pee_T1_p0_panjang_nokey_nopad   --method pee --T 1 --prec 0 --message-file config/pesan-panjang.txt --ablation no_padding
python -m presaka batch pee_T1_p0_panjang_nokey_hdraux  --method pee --T 1 --prec 0 --message-file config/pesan-panjang.txt --ablation header_aux
python -m presaka batch pee_T1_p0_panjang_nokey_hdronly --method pee --T 1 --prec 0 --message-file config/pesan-panjang.txt --ablation header_only
```

and the same with `de` in place of `pee`.

---

## 15. Analysis scripts

Both read outputs of finished batch runs from `data/batch/` and write to `data/analysis/<script>/`. Run from `src/` with `PYTHONPATH=.`.

```bash
python analysis/end_of_animation.py                  # needs R01 and R06 with pixel metrics
python analysis/ablation_regions.py --render-noise   # once: measures rlottie's own render noise (slow)
python analysis/ablation_regions.py                  # needs the default and ablation runs (section 14)
```

- `end_of_animation.py` models, per frame, how much of the animation is driven by embedded slots, and relates that to per-frame PSNR. No embedding, no rendering. Writes `per_frame.csv`, `per_sticker.csv`, `per_tenth.csv`, `summary.md`.
- `ablation_regions.py` pairs each ablation run with its default run per sticker and compares changed slots, coordinate and pixel PSNR/SSIM, and file size. Writes CSV tables and `summary.md`.

---

## 16. Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `ModuleNotFoundError: stegiano_core` / `presaka` | `PYTHONPATH=.` not set, or not running from `src/` |
| `File tidak ada: data/...` (exit 2) | Commands take a file name; put the file in the folder shown in the hint |
| Exit 3 on `validate` | Cover breaks Telegram rules; move it into a batch and run `dataset normalize` |
| Exit 3 on `embed`, capacity | Shorter message, higher `--T`, no `--password`, or a cover with more keyframes |
| Exit 4 on `extract` | Not a stego, wrong/missing `--password`, or missing `--key` |
| Exit 5 on `metrics --mode pixel` / `render` | rlottie not installed; `pip install rlottie-python` |
| Render gives 0 frames | The file is not a full Lottie scene (no `v` or layer `ty`) |
| Bot does not start (exit 5) | `TELEGRAM_BOT_TOKEN` empty in `.env` |
| Polling bot gets no reply from API | `grahaka serve` not running, or `GRAHAKA_API_URL` does not match |
| Polling stops after setting a webhook | `python -m grahaka webhook delete` |
| HTTP 413 | File larger than `GRAHAKA_MAX_BYTES` |

---

## 17. Environment and versions

| Item | Version |
|---|---|
| Language | Python ≥ 3.11 (Docker image: Python 3.12-slim) |
| Dependency management | `requirements.txt`, `pyproject.toml`, `Dockerfile` + `docker-compose.yml` |
| Renderer | rlottie via `rlottie-python` |

Libraries (minimum versions from `requirements.txt`):

| Library | Version | Used for |
|---|---|---|
| typer | ≥ 0.12 | CLI |
| rich | ≥ 13 | Terminal output |
| cryptography | ≥ 42 | AES-256-GCM |
| argon2-cffi | ≥ 23 | Argon2id key derivation |
| fastapi | ≥ 0.115 | Grahaka API |
| python-multipart | ≥ 0.0.9 | Multipart uploads |
| uvicorn | ≥ 0.32 | ASGI server |
| aiogram | ≥ 3.13 | Telegram bot |
| httpx | ≥ 0.27 | HTTP client |
| pydantic-settings | ≥ 2.6 | `.env` settings |
| rlottie-python | ≥ 1.3 | Frame rendering |
| pillow | ≥ 10 | Images |
| numpy | ≥ 2 | Arrays |
| scikit-image | ≥ 0.24 | SSIM (also installs SciPy, used by `analysis/`) |
| matplotlib | ≥ 3.9 | Plots |
