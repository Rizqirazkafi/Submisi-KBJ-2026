# tools/netem_proxy.py
# Proxy HTTP untuk mensimulasikan kondisi jaringan (RQ3) tanpa akses `tc`/root.
#
# Menambahkan delay, jitter, bandwidth cap, dan packet loss di jalur
# edge -> cloud, sehingga AITS-Edge bisa diuji pada kondisi jaringan berbeda.
#
# Pakai:
#   python tools/netem_proxy.py --listen 8010 --upstream http://127.0.0.1:8000 \
#       --delay-ms 120 --jitter-ms 40 --bandwidth-kbps 512 --loss 0.02
#
# Lalu arahkan client ke proxy:
#   --server_url http://127.0.0.1:8010/infer
#
# Catatan metodologi: delay berlaku dua arah (request & response), sehingga
# RTT yang terukur di edge ~= 2 * delay-ms + waktu proses server.
#
import argparse
import asyncio
import random
import time

import httpx
import uvicorn
from fastapi import FastAPI, File, Form, UploadFile
from fastapi.responses import JSONResponse, Response

app = FastAPI()

CONFIG = {
    "upstream": "http://127.0.0.1:8000",
    "delay_ms": 0.0,
    "jitter_ms": 0.0,
    "bandwidth_kbps": 0.0,   # 0 = tanpa batas
    "loss": 0.0,
}


def _delay_seconds() -> float:
    base = CONFIG["delay_ms"] / 1000.0
    jit = CONFIG["jitter_ms"] / 1000.0
    if jit > 0:
        base += random.uniform(-jit, jit)
    return max(0.0, base)


async def _transmit_bytes(nbytes: int):
    """Tunda sesuai bandwidth cap (mensimulasikan waktu kirim payload)."""
    kbps = CONFIG["bandwidth_kbps"]
    if kbps > 0 and nbytes > 0:
        seconds = (nbytes * 8.0) / (kbps * 1000.0)
        await asyncio.sleep(seconds)


@app.get("/health")
async def health():
    return {"ok": True, "proxy": True, **{k: v for k, v in CONFIG.items() if k != "upstream"}}


@app.post("/infer")
async def infer(
    file: UploadFile = File(...),
    mode: str = Form("snapshot"),
    resolution: str = Form("unknown"),
    t_send_client: str = Form(""),
):
    raw = await file.read()

    # --- loss: putuskan request ini hilang ---
    if CONFIG["loss"] > 0 and random.random() < CONFIG["loss"]:
        await asyncio.sleep(_delay_seconds())
        return JSONResponse(status_code=504, content={"ok": False, "error": "simulated loss"})

    # --- uplink: delay + bandwidth ---
    await asyncio.sleep(_delay_seconds())
    await _transmit_bytes(len(raw))

    # --- teruskan ke cloud asli ---
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            r = await client.post(
                CONFIG["upstream"].rstrip("/") + "/infer",
                files={"file": ("frame.jpg", raw, "image/jpeg")},
                data={"mode": mode, "resolution": resolution,
                      "t_send_client": t_send_client},
            )
    except Exception as e:
        return JSONResponse(status_code=502, content={"ok": False, "error": str(e)})

    body = r.content

    # --- downlink: delay + bandwidth ---
    await asyncio.sleep(_delay_seconds())
    await _transmit_bytes(len(body))

    return Response(content=body, status_code=r.status_code,
                    media_type=r.headers.get("content-type", "application/json"))


def main():
    ap = argparse.ArgumentParser(description="Netem proxy untuk eksperimen RQ3")
    ap.add_argument("--listen", type=int, default=8010)
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--upstream", default="http://127.0.0.1:8000")
    ap.add_argument("--delay-ms", type=float, default=0.0,
                    help="delay satu arah (ms); RTT ~= 2x nilai ini")
    ap.add_argument("--jitter-ms", type=float, default=0.0)
    ap.add_argument("--bandwidth-kbps", type=float, default=0.0,
                    help="batas bandwidth (kbps); 0 = tanpa batas")
    ap.add_argument("--loss", type=float, default=0.0,
                    help="probabilitas paket hilang (0..1)")
    args = ap.parse_args()

    CONFIG.update({
        "upstream": args.upstream,
        "delay_ms": args.delay_ms,
        "jitter_ms": args.jitter_ms,
        "bandwidth_kbps": args.bandwidth_kbps,
        "loss": args.loss,
    })

    print(f"[proxy] listen {args.host}:{args.listen} -> {args.upstream}")
    print(f"[proxy] delay={args.delay_ms}ms jitter={args.jitter_ms}ms "
          f"bw={args.bandwidth_kbps}kbps loss={args.loss}")
    uvicorn.run(app, host=args.host, port=args.listen, log_level="warning")


if __name__ == "__main__":
    main()
