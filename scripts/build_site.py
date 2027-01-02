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
<meta name="color-scheme" content="dark">
<meta name="theme-color" content="#0d1117">
<title>MagicRule 规则集</title>
<style>
  * { box-sizing: border-box; }
  html { background: #0d1117; color-scheme: dark; }
  body { margin: 0; font-family: -apple-system, "PingFang SC", "Helvetica Neue", sans-serif;
         background: #0d1117; color: #e6edf3; -webkit-text-size-adjust: 100%; }
  header { position: relative; padding: 104px 20px 26px; text-align: center; }
  header h1 { margin: 0 0 8px; font-size: 27px; letter-spacing: .3px; }
  header .subtitle { position: absolute; top: 60px; right: 22px; margin: 0; color: #6e7681; font-size: 11px; }
  header .subtitle a { color: #6e7681; text-decoration: none; border-bottom: 1px dotted #30363d; }
  header .subtitle a:hover { color: #c9d1d9; }
  .btn-group { position: absolute; top: 56px; left: 22px; display: flex; gap: 10px; }
  .btn { display: inline-flex; align-items: center; gap: 6px; padding: 6px 13px;
         color: #c9d1d9; font-size: 12px; font-weight: 500; text-decoration: none;
         background: rgba(255,255,255,.05); border: 1px solid rgba(255,255,255,.14);
         border-radius: 8px; backdrop-filter: blur(8px);
         transition: background .15s, border-color .15s, color .15s; }
  .btn:hover { background: rgba(255,255,255,.12); border-color: rgba(255,255,255,.28); color: #fff; }
  .wrap { max-width: 1080px; margin: 0 auto; padding: 0 20px; }
  .stats { margin: 0 0 14px; color: #6e7681; font-size: 12px; line-height: 1.7; }
  .stats b { color: #8b949e; font-weight: 600; }
  .tabs { display: flex; gap: 8px; overflow-x: auto; padding-bottom: 4px; scrollbar-width: none; }
  .tabs::-webkit-scrollbar { display: none; }
  .tab { flex: 0 0 auto; padding: 7px 14px; font-size: 13px; font-weight: 600; color: #8b949e;
         background: #161b22; border: 1px solid #30363d; border-radius: 999px; cursor: pointer;
         transition: all .15s; -webkit-tap-highlight-color: transparent; }
  .tab:hover { color: #c9d1d9; border-color: #3d444d; }
  .tab.active { color: #0d1117; background: #3fb950; border-color: #3fb950; }
  .toolbar { margin-top: 12px; display: flex; gap: 10px; }
  .search { flex: 1; min-width: 0; padding: 9px 14px; background: #161b22; color: #e6edf3;
            border: 1px solid #30363d; border-radius: 8px; font-size: 16px; outline: none;
            transition: border-color .15s, box-shadow .15s; }
  .search:focus { border-color: #3fb950; box-shadow: 0 0 0 3px rgba(63,185,80,.15); }
  .search::placeholder { color: #8b949e; }
  .sort { padding: 9px 12px; background: #161b22; color: #e6edf3;
          border: 1px solid #30363d; border-radius: 8px; font-size: 13px; outline: none; cursor: pointer; }
  .sort:focus { border-color: #3fb950; }
  .gallery { max-width: 1080px; margin: 0 auto; padding: 18px 20px 60px;
             display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 16px; }
  .card { position: relative; display: flex; flex-direction: column; gap: 10px;
          background: #161b22; border: 1px solid #30363d; border-radius: 12px;
          padding: 16px 16px 14px; cursor: pointer; transition: transform .15s, border-color .15s;
          -webkit-tap-highlight-color: transparent; }
  .card:hover { transform: translateY(-3px); border-color: #3fb950; }
  .card:active { transform: scale(.985); }
  .card-top { display: flex; align-items: baseline; justify-content: space-between; gap: 10px; }
  .cn { font-size: 16px; font-weight: 700; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .en { font-size: 11px; color: #6e7681; font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
        overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .desc { font-size: 12px; color: #8b949e; line-height: 1.5; min-height: 0;
          display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
  .types { display: flex; flex-wrap: wrap; gap: 5px; }
  .tag { padding: 1px 7px; font-size: 10px; color: #8b949e; background: rgba(110,118,129,.14);
         border: 1px solid rgba(110,118,129,.24); border-radius: 5px; white-space: nowrap; }
  .tag b { color: #c9d1d9; font-weight: 600; }
  .card-foot { display: flex; align-items: center; justify-content: space-between; gap: 8px;
               margin-top: auto; padding-top: 2px; }
  .lines { font-size: 11px; color: #6e7681; }
  .lines b { color: #3fb950; font-weight: 700; font-size: 12px; }
  .time { font-size: 10px; color: #6e7681; white-space: nowrap; }
  .chips { display: flex; gap: 6px; flex-wrap: wrap; }
  .chip { display: inline-flex; align-items: center; gap: 4px; padding: 3px 9px; font-size: 11px;
          color: #c9d1d9; background: rgba(63,185,80,.08); border: 1px solid rgba(63,185,80,.28);
          border-radius: 999px; cursor: pointer; transition: background .15s;
          -webkit-tap-highlight-color: transparent; }
  .chip:hover { background: rgba(63,185,80,.2); }
  .chip.recommended { color: #3fb950; border-color: rgba(63,185,80,.5); }
  .modal { position: fixed; inset: 0; background: rgba(0,0,0,.72); display: none;
           align-items: center; justify-content: center; z-index: 120; padding: 18px;
           backdrop-filter: blur(3px); }
  .modal.open { display: flex; }
  .modal-box { width: 100%; max-width: 560px; max-height: 84vh; overflow-y: auto;
               background: #161b22; border: 1px solid #30363d; border-radius: 14px;
               padding: 18px 18px 16px; display: flex; flex-direction: column; gap: 12px;
               box-shadow: 0 10px 40px rgba(0,0,0,.6); }
  .modal-title { font-size: 17px; font-weight: 700; display: flex; justify-content: space-between;
                 align-items: center; gap: 10px; }
  .modal-sub { color: #6e7681; font-size: 12px; margin-top: -6px; }
  .modal-desc { color: #c9d1d9; font-size: 13px; line-height: 1.65; white-space: pre-wrap; }
  .kv { display: flex; flex-wrap: wrap; gap: 6px; }
  .art { display: flex; align-items: center; gap: 10px; padding: 10px 12px; background: #0d1117;
         border: 1px solid #30363d; border-radius: 10px; }
  .art-main { flex: 1; min-width: 0; }
  .art-label { font-size: 13px; font-weight: 600; }
  .art-label .badge { margin-left: 6px; padding: 1px 6px; font-size: 10px; color: #3fb950;
                      border: 1px solid rgba(63,185,80,.4); border-radius: 5px; font-weight: 600; }
  .art-path { font-size: 11px; color: #6e7681; font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
              overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .art-btns { display: flex; gap: 6px; flex: 0 0 auto; }
  .mini { padding: 5px 10px; font-size: 12px; font-weight: 600; color: #c9d1d9; cursor: pointer;
          background: rgba(255,255,255,.07); border: 1px solid rgba(255,255,255,.14);
          border-radius: 7px; text-decoration: none; transition: background .15s;
          -webkit-tap-highlight-color: transparent; }
  .mini:hover { background: rgba(255,255,255,.15); color: #fff; }
  .mini.copy { color: #3fb950; border-color: rgba(63,185,80,.4); background: rgba(63,185,80,.1); }
  .modal-close { align-self: flex-end; padding: 6px 16px; border: none; border-radius: 8px;
                 background: rgba(255,255,255,.1); color: #e6edf3; font-size: 13px; cursor: pointer; }
  .modal-close:hover { background: rgba(255,255,255,.2); }
  .toast { position: fixed; left: 50%; bottom: 34px; transform: translateX(-50%) translateY(16px);
           padding: 9px 18px; background: rgba(22,27,34,.96); color: #e6edf3; font-size: 13px;
           border: 1px solid #30363d; border-radius: 999px; opacity: 0; pointer-events: none;
           transition: opacity .2s, transform .2s; z-index: 200; }
  .toast.show { opacity: 1; transform: translateX(-50%) translateY(0); }
  footer { text-align: center; color: #484f58; font-size: 11px; line-height: 1.9; padding: 0 20px 44px; }
  footer a { color: #6e7681; text-decoration: none; border-bottom: 1px dotted #30363d; }
  @media (max-width: 480px) {
    header { padding: 96px 16px 22px; }
    header h1 { font-size: 23px; }
    header .subtitle { top: 58px; right: 16px; font-size: 10px; }
    .btn-group { top: 54px; left: 16px; }
    .gallery { padding: 14px 16px 50px; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 12px; }
    .card { padding: 13px 13px 11px; }
    .cn { font-size: 15px; }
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

<div class="gallery" id="gallery"></div>

<footer id="foot"></footer>

<div class="modal" id="modal">
  <div class="modal-box" id="modalBox"></div>
</div>
<div class="toast" id="toast"></div>

<script>
const DATA = __DATA__;

const state = { client: DATA.clients[0].id, q: "", sort: "default" };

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
  const g = document.getElementById("gallery");
  if (!list.length) { g.innerHTML = `<p style="grid-column:1/-1;color:#6e7681;font-size:13px">没有匹配的规则</p>`; return; }
  g.innerHTML = list.map(r => {
    const main = r.artifacts.find(a => a.recommended) || r.artifacts[0];
    const types = Object.entries(r.types).sort((a, b) => b[1] - a[1]).slice(0, 3);
    return `<div class="card" data-name="${esc(r.name)}">
      <div class="card-top"><div class="cn">${esc(r.cn)}</div><div class="en">${esc(r.name)}</div></div>
      ${r.desc ? `<div class="desc">${esc(r.desc)}</div>` : ""}
      <div class="types">${types.map(([k, v]) => `<span class="tag">${esc(k)} <b>${v}</b></span>`).join("")}</div>
      <div class="card-foot">
        <span class="lines"><b>${r.lines.toLocaleString()}</b> 行</span>
        <span class="time">🕒 ${fmtTime(r.updated).slice(5)}</span>
      </div>
      <div class="chips">
        ${r.artifacts.map(a => `<span class="chip${a.recommended ? " recommended" : ""}" data-copy="${esc(a.path)}">${esc(a.label)} ⧉</span>`).join("")}
      </div>
    </div>`;
  }).join("");

  g.querySelectorAll(".chip").forEach(ch => ch.onclick = ev => {
    ev.stopPropagation(); copy(absUrl(ch.dataset.copy));
  });
  g.querySelectorAll(".card").forEach(card => card.onclick = () => openModal(card.dataset.name));
}

function openModal(name) {
  const c = DATA.clients.find(x => x.id === state.client);
  const r = c.rules.find(x => x.name === name);
  if (!r) return;
  const box = document.getElementById("modalBox");
  box.innerHTML = `
    <div class="modal-title"><span>${esc(r.cn)} <span style="color:#6e7681;font-weight:500;font-size:13px">${esc(r.name)}</span></span></div>
    <div class="modal-sub">更新于 ${fmtTime(r.updated)} · ${r.lines.toLocaleString()} 行 · ${esc(c.label)}</div>
    ${r.desc ? `<div class="modal-desc">${esc(r.desc)}</div>` : ""}
    <div class="kv">${Object.entries(r.types).sort((a, b) => b[1] - a[1]).map(([k, v]) => `<span class="tag">${esc(k)} <b>${v}</b></span>`).join("")}</div>
    ${r.artifacts.map(a => `
      <div class="art">
        <div class="art-main">
          <div class="art-label">${esc(a.label)}${a.recommended ? '<span class="badge">推荐</span>' : ""} <span style="color:#6e7681;font-weight:400;font-size:11px">${fmtSize(a.size)}</span></div>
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
  `点卡片查看全部文件，点标签或「复制」获取链接。`;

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
