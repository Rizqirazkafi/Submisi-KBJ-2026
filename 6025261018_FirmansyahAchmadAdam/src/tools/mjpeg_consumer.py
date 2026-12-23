
# Menarik MJPEG dari edge, potong per frame, lalu POST ke /infer cloud
import argparse
import requests
import time
from requests.sessions import Session

def iter_mjpeg(url):
    b = b""
    boundary = b"--frame"
    with requests.get(url, stream=True, timeout=10) as r:
        r.raise_for_status()
        for chunk in r.iter_content(chunk_size=1024):
            if not chunk:
                continue
            b += chunk
            while True:
                start = b.find(b"\xff\xd8")
                end = b.find(b"\xff\xd9")
                if start != -1 and end != -1 and end > start:
                    jpg = b[start:end+2]
                    b = b[end+2:]
                    yield jpg
                else:
                    break

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mjpeg_url", required=True)
    ap.add_argument("--infer_url", required=True)
    ap.add_argument("--max_fps", type=float, default=10.0)
    args = ap.parse_args()

    sess = Session()
    min_interval = 1.0/args.max_fps
    last_send = 0.0

    print(f"[MJPEGConsumer] {args.mjpeg_url} → {args.infer_url}")
    for jpg in iter_mjpeg(args.mjpeg_url):
        now = time.time()
        if now - last_send < min_interval:
            continue
        last_send = now
        try:
            t0 = time.time()
            resp = sess.post(args.infer_url,
                             files={"file": ("frame.jpg", jpg, "image/jpeg")},
                             data={"mode": "mjpeg_stream", "client_send_ts": f"{t0:.6f}"},
                             timeout=10)
            t1 = time.time()
            rtt_ms = (t1 - t0)*1000.0
            if resp.ok:
                print(f"[OK] mjpeg rtt={rtt_ms:.1f} ms | size={len(jpg)/1024:.1f} KB | {resp.json()}")
            else:
                print("[ERR]", resp.status_code, resp.text[:200])
        except Exception as e:
            print("[EXC]", e)
            time.sleep(0.5)

if __name__ == "__main__":
    main()
