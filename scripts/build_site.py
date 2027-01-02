#!/usr/bin/env python3
"""根据 data/index + data/manifests + rules/ 生成规则目录网页 index.html。"""
import json, os, time, urllib.parse

import os as _os
def _guess_root():
    here = _os.path.dirname(_os.path.abspath(__file__))
    for cand in (here, _os.path.dirname(here), _os.path.join(here, "repo"), _os.path.join(_os.path.dirname(here), "repo")):
        if _os.path.exists(_os.path.join(cand, "config.json")):
            return cand
    return here
ROOT = _os.environ.get("BM7_REPO") or _guess_root()
DATA = os.path.join(ROOT, "data")
RULES = os.path.join(ROOT, "rules")
OUT = os.path.join(ROOT, "index.html")

CLIENT_LABEL = {
    "Surge": "Surge", "QuantumultX": "Quantumult X", "Loon": "Loon",
    "Egern": "Egern", "Stash": "Stash", "Mihomo": "Mihomo",
}


def human(n):
    return f"{n:,}"


def build_data():
    cfg = json.load(open(os.path.join(ROOT, "config.json")))
    out = {"clients": [], "updated": "", "total_rules": 0, "total_lines": 0, "total_size": 0}
    for c in cfg["clients"]:
        idx = json.load(open(os.path.join(DATA, "index", c + ".json")))
        gen = idx.get("generated_at") or ""
        if gen and gen > out["updated"]:
            out["updated"] = gen
        by_name = {r.get("name"): r for r in idx.get("rules", [])}
        rules = []
        for rn in cfg["rules"]:
            it = by_name.get(rn)
            if not it:
                continue
            rid = it["id"]
            mp = os.path.join(DATA, "manifests", c, rid + ".json")
            if not os.path.exists(mp):
                continue
            m = json.load(open(mp))
            arts = []
            for a in m.get("artifacts", []):
                if a.get("empty"):
                    continue
                ext = a.get("ext") or os.path.splitext(urllib.parse.urlparse(a["url"]).path)[1].lstrip(".")
                key = a.get("key") or "rules"
                rel = f"rules/{c}/{rn}/{key}.{ext}"
                fp = os.path.join(ROOT, rel)
                if not os.path.exists(fp):
                    continue
                arts.append({
                    "key": key,
                    "label": a.get("label") or key,
                    "ext": ext,
                    "size": os.path.getsize(fp),
                    "path": rel,
                    "recommended": bool(a.get("recommended")),
                    "binary": bool(a.get("binary")),
                })
            if not arts:
                continue
            rules.append({
                "name": rn,
                "cn": it.get("chinese_name") or rn,
                "icon": it.get("icon_url") or "",
                "desc": (it.get("description") or "").strip(),
                "updated": it.get("rule_updated_at") or "",
                "lines": it.get("total_line_count") or 0,
                "types": it.get("type_counts") or {},
                "artifacts": arts,
            })
            out["total_rules"] += 1
            out["total_lines"] += it.get("total_line_count") or 0
            out["total_size"] += sum(a["size"] for a in arts)
        out["clients"].append({"id": c, "label": CLIENT_LABEL.get(c, c), "rules": rules})
    return out


HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="color-scheme" content="light">
<meta name="theme-color" content="#ffffff">
<title>MagicRule 规则集</title>
<style>
  * { box-sizing: border-box; }
  html { background: #f6f8fa; color-scheme: light; }
  body { margin: 0; font-family: -apple-system, "PingFang SC", "Helvetica Neue", sans-serif;
         background: #f6f8fa; color: #1f2328; -webkit-text-size-adjust: 100%; }
  header { position: relative; padding: 84px 20px 22px; text-align: center; }
  header h1 { margin: 0 0 8px; font-size: 26px; letter-spacing: .3px; color: #1f2328; }
  header .subtitle { position: absolute; top: 54px; right: 22px; margin: 0; color: #656d76; font-size: 11px; }
  header .subtitle a { color: #656d76; text-decoration: none; border-bottom: 1px dotted #d0d7de; }
  header .subtitle a:hover { color: #1f2328; }
  .btn-group { position: absolute; top: 50px; left: 22px; display: flex; gap: 10px; }
  .btn { display: inline-flex; align-items: center; gap: 6px; padding: 6px 13px;
         color: #1f2328; font-size: 12px; font-weight: 500; text-decoration: none;
         background: #ffffff; border: 1px solid #d0d7de;
         border-radius: 8px; box-shadow: 0 1px 0 rgba(31,35,40,.04);
         transition: background .15s, border-color .15s; }
  .btn:hover { background: #f3f4f6; border-color: #afb8c1; }
  .wrap { max-width: 760px; margin: 0 auto; padding: 0 16px; }
  .stats { margin: 0 0 12px; color: #656d76; font-size: 12px; line-height: 1.7; }
  .stats b { color: #1f2328; font-weight: 600; }
  .tabs { display: flex; gap: 8px; overflow-x: auto; padding-bottom: 4px; scrollbar-width: none; }
  .tabs::-webkit-scrollbar { display: none; }
  .tab { flex: 0 0 auto; padding: 7px 14px; font-size: 13px; font-weight: 600; color: #1f2328;
         background: #ffffff; border: 1px solid #d0d7de; border-radius: 999px; cursor: pointer;
         transition: all .15s; -webkit-tap-highlight-color: transparent; }
  .tab:hover { border-color: #afb8c1; background: #f3f4f6; }
  .tab.active { color: #ffffff; background: #1f883d; border-color: #1f883d; }
  .toolbar { margin-top: 12px; display: flex; gap: 8px; }
  .search { flex: 1; min-width: 0; padding: 9px 14px; background: #ffffff; color: #1f2328;
            border: 1px solid #d0d7de; border-radius: 10px; font-size: 16px; outline: none;
            transition: border-color .15s, box-shadow .15s; }
  .search:focus { border-color: #1f883d; box-shadow: 0 0 0 3px rgba(31,136,61,.15); }
  .search::placeholder { color: #8c959f; }
  .sort { padding: 9px 12px; background: #ffffff; color: #1f2328;
          border: 1px solid #d0d7de; border-radius: 10px; font-size: 13px; outline: none; cursor: pointer; }
  .sort:focus { border-color: #1f883d; }
  .list { max-width: 760px; margin: 0 auto; padding: 14px 16px 50px; display: flex; flex-direction: column; gap: 10px; }
  .row { display: flex; gap: 12px; padding: 12px 14px; background: #ffffff;
         border: 1px solid #d0d7de; border-radius: 14px; cursor: pointer;
         transition: border-color .15s, box-shadow .15s, transform .12s;
         -webkit-tap-highlight-color: transparent; }
  .row:hover { border-color: #1f883d; box-shadow: 0 2px 10px rgba(31,35,40,.08); }
  .row:active { transform: scale(.992); }
  .icon { flex: 0 0 auto; width: 46px; height: 46px; border-radius: 11px; overflow: hidden;
          background: #eff1f3; display: flex; align-items: center; justify-content: center;
          font-weight: 700; font-size: 18px; color: #ffffff; }
  .icon img { width: 100%; height: 100%; object-fit: cover; display: block; }
  .row-main { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 6px; }
  .row-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
  .names { min-width: 0; display: flex; align-items: baseline; gap: 6px; flex-wrap: wrap; }
  .cn { font-size: 15px; font-weight: 700; color: #1f2328; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .en { font-size: 11px; color: #8c959f; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
  .time { flex: 0 0 auto; font-size: 11px; color: #8c959f; white-space: nowrap; }
  .desc { font-size: 12px; color: #656d76; line-height: 1.5;
          display: -webkit-box; -webkit-line-clamp: 1; -webkit-box-orient: vertical; overflow: hidden; }
  .meta { display: flex; flex-wrap: wrap; gap: 5px; align-items: center; }
  .tag { padding: 1px 7px; font-size: 10px; color: #57606a; background: #eff1f3;
         border-radius: 5px; white-space: nowrap; }
  .tag b { color: #1f2328; font-weight: 600; }
  .lines { padding: 1px 7px; font-size: 10px; color: #1a7f37; background: #dafbe1;
           border-radius: 5px; white-space: nowrap; font-weight: 600; }
  .chips { display: flex; gap: 6px; flex-wrap: wrap; }
  .chip { display: inline-flex; align-items: center; gap: 4px; padding: 3px 9px; font-size: 11px;
          color: #1a7f37; background: #f0fdf4; border: 1px solid #b6e3c2;
          border-radius: 999px; cursor: pointer; transition: background .15s;
          -webkit-tap-highlight-color: transparent; }
  .chip:hover { background: #dafbe1; }
  .chip.plain { color: #57606a; background: #f6f8fa; border-color: #d0d7de; }
  .modal { position: fixed; inset: 0; background: rgba(31,35,40,.45); display: none;
           align-items: center; justify-content: center; z-index: 120; padding: 18px; }
  .modal.open { display: flex; }
  .modal-box { width: 100%; max-width: 520px; max-height: 84vh; overflow-y: auto;
               background: #ffffff; border: 1px solid #d0d7de; border-radius: 14px;
               padding: 18px 18px 16px; display: flex; flex-direction: column; gap: 12px;
               box-shadow: 0 12px 40px rgba(31,35,40,.22); }
  .modal-title { font-size: 17px; font-weight: 700; display: flex; align-items: center; gap: 10px; }
  .modal-title .icon { width: 38px; height: 38px; border-radius: 9px; font-size: 15px; }
  .modal-sub { color: #656d76; font-size: 12px; }
  .modal-desc { color: #1f2328; font-size: 13px; line-height: 1.65; white-space: pre-wrap; }
  .kv { display: flex; flex-wrap: wrap; gap: 6px; }
  .art { display: flex; align-items: center; gap: 10px; padding: 10px 12px; background: #f6f8fa;
         border: 1px solid #d0d7de; border-radius: 10px; }
  .art-main { flex: 1; min-width: 0; }
  .art-label { font-size: 13px; font-weight: 600; color: #1f2328; }
  .art-label .badge { margin-left: 6px; padding: 1px 6px; font-size: 10px; color: #1a7f37;
                      background: #dafbe1; border-radius: 5px; font-weight: 600; }
  .art-path { font-size: 11px; color: #8c959f; font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
              overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .art-btns { display: flex; gap: 6px; flex: 0 0 auto; }
  .mini { padding: 5px 10px; font-size: 12px; font-weight: 600; color: #1f2328; cursor: pointer;
          background: #ffffff; border: 1px solid #d0d7de; border-radius: 7px; text-decoration: none;
          transition: background .15s; -webkit-tap-highlight-color: transparent; }
  .mini:hover { background: #f3f4f6; }
  .mini.copy { color: #1a7f37; border-color: #b6e3c2; background: #f0fdf4; }
  .mini.copy:hover { background: #dafbe1; }
  .modal-close { align-self: flex-end; padding: 6px 16px; border: none; border-radius: 8px;
                 background: #eff1f3; color: #1f2328; font-size: 13px; cursor: pointer; }
  .modal-close:hover { background: #e1e4e8; }
  .toast { position: fixed; left: 50%; bottom: 34px; transform: translateX(-50%) translateY(16px);
           padding: 9px 18px; background: rgba(31,35,40,.92); color: #ffffff; font-size: 13px;
           border-radius: 999px; opacity: 0; pointer-events: none;
           transition: opacity .2s, transform .2s; z-index: 200; }
  .toast.show { opacity: 1; transform: translateX(-50%) translateY(0); }
  footer { text-align: center; color: #8c959f; font-size: 11px; line-height: 1.9; padding: 0 20px 44px; }
  footer a { color: #656d76; text-decoration: none; border-bottom: 1px dotted #d0d7de; }
  @media (max-width: 480px) {
    header { padding: 78px 16px 18px; }
    header h1 { font-size: 22px; }
    header .subtitle { top: 50px; right: 16px; font-size: 10px; }
    .btn-group { top: 46px; left: 16px; }
    .wrap { padding: 0 12px; }
    .list { padding: 12px 12px 40px; gap: 8px; }
    .row { padding: 11px 12px; gap: 10px; }
    .icon { width: 42px; height: 42px; border-radius: 10px; }
  }
</style>
</head>
<body>
<header>
  <h1>🛡 MagicRule 规则集</h1>
  <p class="subtitle">数据来源 <a href="https://magicrule.pages.dev" target="_blank" rel="noopener">magicrule.pages.dev</a></p>
  <div class="btn-group">
    <a class="btn" href="https://magicrule.pages.dev" target="_blank" rel="noopener">原站 ↗</a>
  </div>
</header>

<div class="wrap">
  <p class="stats" id="stats"></p>
  <div class="tabs" id="tabs"></div>
  <div class="toolbar">
    <input id="search" class="search" type="search" placeholder="🔍 搜索规则名称…">
    <select id="sort" class="sort">
      <option value="default">默认</option>
      <option value="recent">最近更新</option>
      <option value="lines">行数最多</option>
    </select>
  </div>
</div>

<div class="list" id="list"></div>

<footer id="foot"></footer>

<div class="modal" id="modal">
  <div class="modal-box" id="modalBox"></div>
</div>
<div class="toast" id="toast"></div>

<script>
const DATA = __DATA__;

const state = { client: DATA.clients[0].id, q: "", sort: "default" };
const FALLBACK_COLORS = ["#2f81f7", "#1f883d", "#8250df", "#bf3989", "#bc4c00", "#0969da", "#1a7f37", "#cf222e", "#6e7781"];

function esc(s) {
  return String(s == null ? "" : s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
function fmtSize(n) {
  if (n >= 1048576) return (n / 1048576).toFixed(1) + " MB";
  if (n >= 1024) return (n / 1024).toFixed(1) + " KB";
  return n + " B";
}
function fmtTime(s) {
  if (!s) return "";
  const d = new Date(s);
  if (isNaN(d)) return s;
  const p = n => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`;
}
function absUrl(rel) { return new URL(rel, location.href).href; }
function colorOf(name) {
  let h = 0;
  for (const ch of String(name)) h = (h * 31 + ch.codePointAt(0)) >>> 0;
  return FALLBACK_COLORS[h % FALLBACK_COLORS.length];
}
function iconHtml(r, cls) {
  const letter = esc((r.cn || r.name || "?").trim().charAt(0).toUpperCase());
  const style = `background:${colorOf(r.name)}`;
  if (r.icon) {
    return `<div class="icon" style="${style}"><img src="${esc(r.icon)}" alt="${esc(r.cn || r.name)}" loading="lazy" onerror="this.style.display='none';this.parentNode.textContent='${letter}'"></div>`;
  }
  return `<div class="icon" style="${style}">${letter}</div>`;
}

function toast(msg) {
  const t = document.getElementById("toast");
  t.textContent = msg; t.classList.add("show");
  clearTimeout(t._timer);
  t._timer = setTimeout(() => t.classList.remove("show"), 1600);
}
async function copy(text) {
  try {
    if (navigator.clipboard && window.isSecureContext) { await navigator.clipboard.writeText(text); }
    else {
      const ta = document.createElement("textarea");
      ta.value = text; ta.style.position = "fixed"; ta.style.opacity = "0";
      document.body.appendChild(ta); ta.select();
      document.execCommand("copy"); document.body.removeChild(ta);
    }
    toast("已复制链接");
  } catch (e) { toast("复制失败，请长按链接手动复制"); }
}

function renderTabs() {
  document.getElementById("tabs").innerHTML = DATA.clients.map(c =>
    `<button class="tab${c.id === state.client ? " active" : ""}" data-client="${esc(c.id)}">${esc(c.label)}</button>`
  ).join("");
  document.querySelectorAll(".tab").forEach(el => el.onclick = () => {
    state.client = el.dataset.client; renderTabs(); render();
  });
}

function currentRules() {
  const c = DATA.clients.find(x => x.id === state.client);
  let list = (c ? c.rules : []).slice();
  const q = state.q.trim().toLowerCase();
  if (q) list = list.filter(r => (r.name + " " + r.cn).toLowerCase().includes(q));
  if (state.sort === "recent") list.sort((a, b) => (b.updated || "").localeCompare(a.updated || ""));
  if (state.sort === "lines") list.sort((a, b) => b.lines - a.lines);
  return list;
}

function render() {
  const list = currentRules();
  const el = document.getElementById("list");
  if (!list.length) { el.innerHTML = `<p style="color:#656d76;font-size:13px;text-align:center;padding:24px 0">没有匹配的规则</p>`; return; }
  el.innerHTML = list.map(r => {
    const types = Object.entries(r.types).sort((a, b) => b[1] - a[1]).slice(0, 3);
    return `<div class="row" data-name="${esc(r.name)}">
      ${iconHtml(r)}
      <div class="row-main">
        <div class="row-head">
          <div class="names"><span class="cn">${esc(r.cn)}</span><span class="en">${esc(r.name)}</span></div>
          <span class="time">🕒 ${fmtTime(r.updated).slice(5)}</span>
        </div>
        ${r.desc ? `<div class="desc">${esc(r.desc)}</div>` : ""}
        <div class="meta">
          <span class="lines">${r.lines.toLocaleString()} 行</span>
          ${types.map(([k, v]) => `<span class="tag">${esc(k)} <b>${v}</b></span>`).join("")}
        </div>
        <div class="chips">
          ${r.artifacts.map(a => `<span class="chip${a.recommended ? "" : " plain"}" data-copy="${esc(a.path)}">${esc(a.label)} ⧉</span>`).join("")}
        </div>
      </div>
    </div>`;
  }).join("");

  el.querySelectorAll(".chip").forEach(ch => ch.onclick = ev => {
    ev.stopPropagation(); copy(absUrl(ch.dataset.copy));
  });
  el.querySelectorAll(".row").forEach(row => row.onclick = () => openModal(row.dataset.name));
}

function openModal(name) {
  const c = DATA.clients.find(x => x.id === state.client);
  const r = c.rules.find(x => x.name === name);
  if (!r) return;
  const box = document.getElementById("modalBox");
  box.innerHTML = `
    <div class="modal-title">${iconHtml(r)}<span>${esc(r.cn)} <span style="color:#8c959f;font-weight:500;font-size:13px">${esc(r.name)}</span></span></div>
    <div class="modal-sub">更新于 ${fmtTime(r.updated)} · ${r.lines.toLocaleString()} 行 · ${esc(c.label)}</div>
    ${r.desc ? `<div class="modal-desc">${esc(r.desc)}</div>` : ""}
    <div class="kv">${Object.entries(r.types).sort((a, b) => b[1] - a[1]).map(([k, v]) => `<span class="tag">${esc(k)} <b>${v}</b></span>`).join("")}</div>
    ${r.artifacts.map(a => `
      <div class="art">
        <div class="art-main">
          <div class="art-label">${esc(a.label)}${a.recommended ? '<span class="badge">推荐</span>' : ""} <span style="color:#8c959f;font-weight:400;font-size:11px">${fmtSize(a.size)}</span></div>
          <div class="art-path">${esc(a.path)}</div>
        </div>
        <div class="art-btns">
          <button class="mini copy" data-copy="${esc(a.path)}">复制</button>
          <a class="mini" href="${esc(a.path)}" target="_blank" rel="noopener">打开</a>
        </div>
      </div>`).join("")}
    <button class="modal-close" id="modalClose">关闭</button>`;
  box.querySelectorAll("[data-copy]").forEach(b => b.onclick = () => copy(absUrl(b.dataset.copy)));
  document.getElementById("modalClose").onclick = closeModal;
  document.getElementById("modal").classList.add("open");
}
function closeModal() { document.getElementById("modal").classList.remove("open"); }
document.getElementById("modal").addEventListener("click", e => { if (e.target.id === "modal") closeModal(); });

document.getElementById("search").addEventListener("input", e => { state.q = e.target.value; render(); });
document.getElementById("sort").addEventListener("change", e => { state.sort = e.target.value; render(); });

document.getElementById("stats").innerHTML =
  `共 <b>${DATA.clients.length}</b> 个客户端 · <b>${DATA.total_rules}</b> 条规则 · <b>${DATA.total_lines.toLocaleString()}</b> 行 · <b>${fmtSize(DATA.total_size)}</b>` +
  (DATA.updated ? ` · 站点数据生成于 ${fmtTime(DATA.updated)}` : "");
document.getElementById("foot").innerHTML =
  `规则内容取自 <a href="https://magicrule.pages.dev" target="_blank" rel="noopener">magicrule.pages.dev</a>，每日自动同步。<br>` +
  `点一行查看全部文件，点标签或「复制」获取链接。`;

renderTabs(); render();
</script>
</body>
</html>
"""


def main():
    data = build_data()
    data["total_size"] = round(data["total_size"])
    html = HTML.replace("__DATA__", json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    open(OUT, "w", encoding="utf-8").write(html)
    print(f"index.html 生成完成: {len(html)/1024:.0f} KB, {data['total_rules']} 条规则, 更新于 {data['updated']}")


if __name__ == "__main__":
    main()
