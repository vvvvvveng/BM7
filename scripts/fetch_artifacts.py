#!/usr/bin/env python3
"""下载 manifests 里引用的全部 artifact 文件到 <sync>/artifacts/"""
import os, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor

SYNC = sys.argv[1] if len(sys.argv) > 1 else "/root/bm7sync"
OUT = os.path.join(SYNC, "artifacts")
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0 Safari/537.36"

items = []
for line in open(os.path.join(SYNC, "artifacts.txt")):
    line = line.rstrip("\n")
    if line:
        n, u = line.split("\t")
        items.append((n, u))

os.makedirs(OUT, exist_ok=True)


def fetch(item):
    name, url = item
    dst = os.path.join(OUT, name)
    if os.path.exists(dst) and os.path.getsize(dst) > 0:
        return (name, "skip", 0)
    for attempt in range(5):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": "https://magicrule.pages.dev/"})
            data = urllib.request.urlopen(req, timeout=120).read()
            if data[:15].lower().startswith(b"<!doctype html"):
                raise RuntimeError("got html (rate limited?)")
            with open(dst, "wb") as f:
                f.write(data)
            time.sleep(1.2)
            return (name, "ok", len(data))
        except Exception as e:
            err = str(e)[:80]
            time.sleep(5 * (attempt + 1))
    return (name, "fail:" + err, 0)


ok = skip = fail = total = 0
with ThreadPoolExecutor(max_workers=1) as ex:
    for i, (name, st, size) in enumerate(ex.map(fetch, items), 1):
        if st == "ok":
            ok += 1
            total += size
        elif st == "skip":
            skip += 1
        else:
            fail += 1
            print("FAIL", name, st, flush=True)
        if i % 25 == 0:
            print(f"{i}/{len(items)} ok={ok} skip={skip} fail={fail} {total/1e6:.1f}MB", flush=True)
print(f"done ok={ok} skip={skip} fail={fail} total={total/1e6:.1f}MB")
