#!/usr/bin/env python3
"""BM7 镜像同步：刷新 index → 抓取有变化的规则清单（经 GAB 解 Turnstile）→ 下载规则正文到 rules/。

用法:
  python3 /root/bm7/sync.py              # 增量同步（只抓变化/缺失的规则）
  python3 /root/bm7/sync.py --all        # 忽略缓存，全部 156 条重抓
  python3 /root/bm7/sync.py --no-gab     # 只刷新 index 和正文，不抓清单
"""
import argparse, http.cookiejar, json, os, shutil, subprocess, sys, time, urllib.error, urllib.parse, urllib.request

SITE = "https://magicrule.pages.dev"
SITEKEY = "0x4AAAAAAGWiY3lCyI6yeaNI"
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/140.0 Safari/537.36")
GAB = "http://100.110.190.59:8191"
MAC = "slc@100.110.190.59"
def _guess_repo():
    here = os.path.dirname(os.path.abspath(__file__))
    for cand in (here, os.path.dirname(here), os.path.join(here, "repo"), os.path.join(os.path.dirname(here), "repo")):
        if os.path.exists(os.path.join(cand, "config.json")):
            return cand
    return here
ROOT = os.environ.get("BM7_ROOT", "/root/bm7")
REPO = os.environ.get("BM7_REPO") or _guess_repo()
DATA = os.path.join(REPO, "data")
RULES = os.path.join(REPO, "rules")


def log(msg):
    print(f"{time.strftime('%H:%M:%S')} {msg}", flush=True)


def http_get(url, timeout=60, tries=4, binary=True):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": SITE + "/"})
            body = urllib.request.urlopen(req, timeout=timeout).read()
            return body if binary else body.decode()
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}"
            if e.code in (429, 503, 500, 502, 504):
                time.sleep(6 * (i + 1) ** 1.5)
                continue
            raise
        except Exception as e:  # noqa
            last = f"{type(e).__name__}: {e}"
            time.sleep(3 * (i + 1))
    raise RuntimeError(f"GET {url} 失败: {last}")


def ssh_mac(cmd, timeout=90):
    env = dict(os.environ, SSH_ASKPASS="/root/askpass.sh", SSH_ASKPASS_REQUIRE="force")
    return subprocess.run(
        ["ssh", "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null",
         "-o", "PreferredAuthentications=password", "-o", "PubkeyAuthentication=no",
         "-o", "ConnectTimeout=10", MAC, cmd],
        env=env, capture_output=True, text=True, timeout=timeout)


def gab_health():
    try:
        r = urllib.request.urlopen(GAB + "/health", timeout=5)
        return r.status == 200
    except Exception:
        return False


def solve_turnstile():
    """重启 GAB（复用浏览器解不出 token）后取新 token。"""
    last = ""
    for attempt in range(1, 5):
        try:
            ssh_mac("sh ~/gab-setup/restart-gab.sh", timeout=60)
        except Exception as e:  # noqa
            last = f"ssh 重启失败: {e}"
        for _ in range(20):
            if gab_health():
                break
            time.sleep(1)
        q = urllib.parse.urlencode({"url": SITE + "/", "sitekey": SITEKEY, "action": "rule_manifest"})
        try:
            r = json.load(urllib.request.urlopen(f"{GAB}/turnstile?{q}", timeout=75))
            tok = r.get("token") or r.get("turnstile_token") or ""
            if tok:
                log(f"turnstile token ok (第 {attempt} 次)")
                return tok
            last = json.dumps(r, ensure_ascii=False)[:160]
        except Exception as e:  # noqa
            last = f"{type(e).__name__}: {e}"[:160]
        log(f"turnstile 第 {attempt} 次失败: {last}")
        time.sleep(6)
    raise RuntimeError("解不出 Turnstile token: " + last)


class Session:
    def __init__(self):
        self.cj = http.cookiejar.CookieJar()
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.cj))

    def post_manifest(self, client, rid, token):
        payload = {"client": client, "id": rid}
        if token:
            payload["token"] = token
        req = urllib.request.Request(
            SITE + "/api/rule-manifest", data=json.dumps(payload).encode(), method="POST",
            headers={"Content-Type": "application/json", "Accept": "application/json",
                     "Origin": SITE, "Referer": SITE + "/", "User-Agent": UA})
        try:
            r = self.op.open(req, timeout=60)
            return r.status, r.read().decode()
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode(errors="replace")


def artifact_rel(client, rule, a):
    ext = (a.get("ext") or os.path.splitext(urllib.parse.urlparse(a["url"]).path)[1].lstrip(".") or "txt")
    key = a.get("key") or "rules"
    return os.path.join(client, rule, f"{key}.{ext}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--no-gab", action="store_true")
    ap.add_argument("--no-artifacts", action="store_true")
    a = ap.parse_args()

    cfg = json.load(open(os.path.join(REPO, "config.json")))
    clients, rules = cfg["clients"], cfg["rules"]
    os.makedirs(os.path.join(DATA, "index"), exist_ok=True)
    os.makedirs(os.path.join(DATA, "manifests"), exist_ok=True)

    # 1) 刷新 index（静态文件，直接 GET）
    idx_changed = 0
    indexes = {}
    for c in clients:
        body = http_get(f"{SITE}/data/index/{c}.json")
        p = os.path.join(DATA, "index", f"{c}.json")
        old = open(p, "rb").read() if os.path.exists(p) else b""
        if body != old:
            open(p, "wb").write(body)
            idx_changed += 1
        indexes[c] = json.loads(body)
        log(f"index {c}: {len(indexes[c].get('rules', []))} 条, generated_at={indexes[c].get('generated_at')}")

    # 2) 对比清单，找出缺失或过期的
    todo, fresh = [], 0
    for c in clients:
        by_name = {r.get("name"): r for r in indexes[c].get("rules", [])}
        for rn in rules:
            it = by_name.get(rn)
            if not it:
                log(f"⚠️ {c}/{rn} 不在 index 里，跳过")
                continue
            p = os.path.join(DATA, "manifests", c, it["id"] + ".json")
            cur = None
            if os.path.exists(p):
                try:
                    cur = json.load(open(p))
                except Exception:  # noqa
                    cur = None
            if a.all or not cur or cur.get("rule_updated_at") != it.get("rule_updated_at"):
                todo.append({"client": c, "id": it["id"], "name": rn,
                             "updated_at": it.get("rule_updated_at")})
            else:
                fresh += 1
    log(f"清单：共 {fresh + len(todo)} 条，已是最新 {fresh} 条，待抓 {len(todo)} 条")

    # 3) 抓清单（Turnstile token 通过 Mac 上的 GAB 解）
    ok = fail = 0
    if todo and not a.no_gab:
        sess = Session()
        token = None
        session = False
        i = 0
        fails = 0
        while i < len(todo):
            t = todo[i]
            if not session and not token:
                try:
                    token = solve_turnstile()
                except Exception as e:  # noqa
                    log(f"✗ 解 token 失败，放弃抓清单: {e}")
                    break
            st, body = sess.post_manifest(t["client"], t["id"], None if session else token)
            if st == 200:
                d = os.path.join(DATA, "manifests", t["client"])
                os.makedirs(d, exist_ok=True)
                open(os.path.join(d, t["id"] + ".json"), "w").write(body)
                ok += 1; i += 1
                session = True; token = None
                log(f"[{ok}/{len(todo)}] {t['client']}/{t['name']} ok")
            elif st in (401, 403):
                log(f"{t['client']}/{t['name']} -> {st} 会话失效，重新验证")
                session = False; token = None
                fails += 1
            else:
                log(f"{t['client']}/{t['name']} -> {st} {body[:160]}")
                fails += 1
                time.sleep(1)
            if fails > 30:
                log("✗ 失败次数过多，停止")
                break
    elif todo:
        log(f"--no-gab：跳过 {len(todo)} 条清单")

    # 4) 下载正文到 rules/<Client>/<Rule>/<key>.<ext>
    if not a.no_artifacts:
        want = {}
        for c in clients:
            for p in sorted(os.listdir(os.path.join(DATA, "manifests", c))) if os.path.isdir(os.path.join(DATA, "manifests", c)) else []:
                if not p.endswith(".json"):
                    continue
                m = json.load(open(os.path.join(DATA, "manifests", c, p)))
                for art in m.get("artifacts", []):
                    if art.get("empty"):
                        continue
                    rel = artifact_rel(m["client"], m["rule"], art)
                    want[rel] = art["url"]
        have = set()
        for dirpath, _, files in os.walk(RULES):
            for f in files:
                have.add(os.path.relpath(os.path.join(dirpath, f), RULES))
        dl = 0
        legacy = os.path.join(DATA, "artifacts")
        reused = 0
        for rel, url in sorted(want.items()):
            p = os.path.join(RULES, rel)
            if os.path.exists(p) and os.path.getsize(p) > 0 and rel in have:
                continue
            os.makedirs(os.path.dirname(p), exist_ok=True)
            old = os.path.join(legacy, os.path.basename(urllib.parse.urlparse(url).path))
            if os.path.exists(old) and os.path.getsize(old) > 0:
                shutil.copyfile(old, p); reused += 1
                continue
            body = http_get(url, tries=6)
            open(p, "wb").write(body)
            dl += 1
            time.sleep(1.0)
        # 清理不再需要的旧文件
        removed = 0
        for rel in sorted(have - set(want)):
            os.remove(os.path.join(RULES, rel)); removed += 1
        for dirpath, dirnames, files in os.walk(RULES, topdown=False):
            if dirpath != RULES and not os.listdir(dirpath):
                os.rmdir(dirpath)
        log(f"正文：共 {len(want)} 个，本地复用 {reused} 个，本次下载 {dl} 个，清理旧文件 {removed} 个")

    log(f"完成：index 变更 {idx_changed}，清单 ok={ok} fail={fail}")
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
