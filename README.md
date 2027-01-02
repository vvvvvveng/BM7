# BM7

magicrule（<https://magicrule.pages.dev>）规则集的 GitHub 镜像。

## 目录

| 路径 | 内容 |
|---|---|
| `config.json` | 要同步的客户端（Surge / QuantumultX / Loon / Egern / Stash / Mihomo）和规则名列表 |
| `data/index/<Client>.json` | 站点规则目录（每个客户端一份，含全部规则的 id、名称、类型统计、更新时间） |
| `data/manifests/<Client>/<uuid>.json` | 单条规则的清单（artifact 列表与下载地址、类型统计、总行数、更新时间） |
| `data/artifacts/<文件>` | 规则正文（`.list` / `.yaml` / `.mrs` / `.srs` 等，共 283 个） |
| `scripts/sync_via_gab.py` | 抓取脚本：经 GoAndBypassCloudflare 解 Turnstile → `POST /api/rule-manifest` |
| `scripts/fetch_artifacts.py` | 按清单里的地址下载规则正文 |

## 当前进度

- 6 个客户端 × 26 条规则 = **156 条清单**，全部抓取完成。
- **283 个规则正文文件**全部下载完成（约 65 MB）。
- `data/index`：6 个客户端全部抓取完成。

## 说明

- `/api/rule-manifest` 需要 Cloudflare Turnstile token（sitekey `0x4AAAAAAGWiY3lCyI6yeaNI`，**action 必须是 `rule_manifest`**，否则服务端 siteverify 报 `verification_failed`）。token 由 GoAndBypassCloudflare 的 Chromium 路径解出（约 7 秒），之后 14 分钟内可用会话 cookie 复用；复用浏览器解不出来，每次解 token 前要重启一次 GAB 进程。
- 站点有 Cloudflare Pages 免费额度限制：额度用尽时整站（含静态文件）返回 **Error 1046 / HTTP 429**，UTC 0 点重置（北京时间 08:00）。下载太快也会短时返回 503，串行 + 间隔 1 秒多即可。
