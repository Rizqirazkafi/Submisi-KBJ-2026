import argparse, glob, io, os, time, random, sys
import requests
from PIL import Image

def load_images(dir_path):
    files = glob.glob(os.path.join(dir_path, "*.jpg")) + glob.glob(os.path.join(dir_path, "*.png"))
    if not files:
        raise SystemExit("Folder test_images kosong; isi dengan beberapa JPG/PNG.")
    files.sort()
    random.shuffle(files)
    return files

def send_snapshot(url, img_bytes, resolution, t_send, timeout):
    files = {"file": ("frame.jpg", img_bytes, "image/jpeg")}
    data = {
        "mode": "snapshot",
        "resolution": resolution,
        "t_send_client": t_send,
    }
    return requests.post(url, files=files, data=data, timeout=timeout)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--server_url", required=True, help="contoh: http://127.0.0.1:8000/infer")
    ap.add_argument("--resolution", default="640p")
    ap.add_argument("--interval", type=float, default=1.0, help="detik antar kirim")
    ap.add_argument("--dir", default="test_images", help="folder gambar")
    ap.add_argument("--count", type=int, default=0, help="jumlah kirim; 0 = tak hingga")
    ap.add_argument("--timeout", type=float, default=30.0)
    ap.add_argument("--show-json", action="store_true")
    args = ap.parse_args()

    files = load_images(args.dir)
    total = args.count if args.count > 0 else float("inf")
    sent = 0

    print(f"Target: {args.server_url}")
    print(f"Mode: snapshot; Res: {args.resolution}; Interval: {args.interval}s; Images: {len(files)}; Count: {args.count or 'infinite'}")

    try:
        i = 0
        while sent < total:
            path = files[i % len(files)]
            with open(path, "rb") as f:
                img_bytes = f.read()

            # validasi cepat
            Image.open(io.BytesIO(img_bytes)).load()

            t_send = time.perf_counter()
            try:
                r = send_snapshot(args.server_url, img_bytes, args.resolution, t_send, args.timeout)
            except requests.exceptions.RequestException as e:
                print(f"[{time.strftime('%H:%M:%S')}] {os.path.basename(path)} -> ERR: {e}")
                time.sleep(args.interval)
                i += 1
                continue

            ok = r.ok
            payload = None
            try:
                payload = r.json()
                ok = payload.get("ok", ok)
            except Exception:
                pass

            line = f"[{time.strftime('%H:%M:%S')}] {os.path.basename(path)} -> {r.status_code}, ok={ok}"
            if payload and "result" in payload and "infer_ms" in payload["result"]:
                line += f", infer_ms={payload['result']['infer_ms']:.2f}"
            print(line)
            if getattr(args, "show_json", False) and payload is not None:
                print(payload)

            sent += 1
            i += 1
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\nDihentikan oleh pengguna.")
        sys.exit(0)
        
if __name__ == "__main__":
    main()
