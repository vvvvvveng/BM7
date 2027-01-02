#!/usr/bin/env python3
"""通过 GoAndBypassCloudflare(/turnstile) 自动过 Turnstile → 抓 magicrule 规则清单。
用法: sync_via_gab.py [--gab http://100.110.190.59:8191] [--sync /var/minis/mounts/Scripting/bm7-sync]
"""
import json, os, ssl, sys, time, urllib.parse, urllib.request, http.cookiejar, argparse, subprocess

SITE = "https://magicrule.pages.dev"
SITEKEY = "0x4AAAAAAGWiY3lCyI6yeaNI"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0 Safari/537.36"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gab", default="http://100.110.190.59:8191")
    ap.add_argument("--sync", default="/var/minis/mounts/Scripting/bm7-sync")
    ap.add_argument("--only-missing", action="store_true", default=True)
    a = ap.parse_args()
    cfg = json.load(open(os.path.join(a.sync, "config.json")))
    clients, rules = cfg["clients"], cfg["rules"]

    # 1) index 拿每条规则的 uuid
    tasks = []
    idxdir = os.path.join(a.sync, "index"); os.makedirs(idxdir, exist_ok=True)
    for c in clients:
        p = os.path.join(idxdir, c + ".json")
        if not os.path.exists(p):
            req = urllib.request.Request(f"{SITE}/data/index/{c}.json", headers={"User-Agent": UA})
            open(p, "wb").write(urllib.request.urlopen(req, timeout=60).read())
        idx = json.load(open(p))
        items = idx if isinstance(idx, list) else (idx.get("rules") or idx.get("items") or [])
        for r in rules:
            for it in items:
                if (it.get("name") or "") == r:
                    tasks.append({"client": c, "id": it.get("id") or it.get("uuid"), "name": r})
    todo = [t for t in tasks if not os.path.exists(os.path.join(a.sync, "manifests", t["client"], t["id"] + ".json"))]
    print(f"共 {len(tasks)} 条，待抓 {len(todo)} 条", flush=True)

    cj = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))

    def solve():
        q = urllib.parse.urlencode({"url": SITE + "/", "sitekey": SITEKEY, "action": "rule_manifest"})
        last = ""
        for attempt in range(1, 9):
            # 复用的浏览器解不出 Turnstile（实测每次都失败），重启 GAB 用全新实例（约 7 秒出 token）
            subprocess.call(["/bin/sh", os.path.expanduser("~/gab-setup/restart-gab.sh")],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                r = json.load(urllib.request.urlopen(f"{a.gab}/turnstile?{q}", timeout=180))
                tok = r.get("token") or r.get("turnstile_token") or ""
                if tok:
                    print(f"turnstile token ok (attempt {attempt})", flush=True)
                    return tok
                last = json.dumps(r)[:160]
            except Exception as e:
                last = str(e)[:160]
            print(f"turnstile attempt {attempt} failed: {last}", flush=True)
            time.sleep(8)
        raise RuntimeError("no token after retries: " + last)

    def post_manifest(t, tok):
        payload = {"client": t["client"], "id": t["id"]}
        if tok: payload["token"] = tok
        body = json.dumps(payload).encode()
        req = urllib.request.Request(f"{SITE}/api/rule-manifest", data=body, method="POST",
            headers={"Content-Type": "application/json", "Accept": "application/json",
                     "Origin": SITE, "Referer": SITE + "/", "User-Agent": UA})
        try:
            r = op.open(req, timeout=60)
            return r.status, r.read().decode()
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode()

    ok = fail = 0
    tok = None
    session = False
    i = 0
    while i < len(todo):
        t = todo[i]
        if not session and not tok: tok = solve()
        st, body = post_manifest(t, None if session else tok)
        if st == 200:
            d = os.path.join(a.sync, "manifests", t["client"]); os.makedirs(d, exist_ok=True)
            open(os.path.join(d, t["id"] + ".json"), "w").write(body)
            ok += 1; i += 1
            session = True; tok = None
            print(f"[{ok}/{len(todo)}] {t['client']}/{t['name']} ok", flush=True)
        elif st in (401, 403):
            print(f"{t['client']}/{t['name']} -> {st} 重新验证", flush=True)
            session = False; tok = None; fail += 1
            if fail > 40: print("失败太多，退出"); break
            time.sleep(1)
        else:
            print(f"{t['client']}/{t['name']} -> {st} {body[:160]}", flush=True)
            fail += 1
            if fail > 40: print("失败太多，退出"); break
            time.sleep(1)
    print(f"完成 ok={ok} fail={fail}")

if __name__ == "__main__":
    main()
