# MagicRule 规则集

[magicrule.pages.dev](https://magicrule.pages.dev) 规则集的每日镜像。

- 在线目录：<https://vvvvvveng.github.io/BM7/>
- 覆盖客户端：Surge、Quantumult X、Loon、Egern、Stash、Mihomo
- 覆盖规则：26 条（去广告、Apple、Telegram、YouTube、OpenAI、GitHub……）

规则内容全部取自 magicrule.pages.dev，每日自动同步。

## 规则地址

```
https://vvvvvveng.github.io/BM7/rules/<客户端>/<规则名>/<文件名>.<扩展名>
```

示例：

| 用途 | 地址 |
|---|---|
| Surge · 去广告（完整规则） | <https://vvvvvveng.github.io/BM7/rules/Surge/Advertising/rules.list> |
| Surge · 去广告 DOMAIN-SET | <https://vvvvvveng.github.io/BM7/rules/Surge/Advertising/domain-set.list> |
| Surge · 去广告 MITM 模块 | <https://vvvvvveng.github.io/BM7/rules/Surge/Advertising/mitm.sgmodule> |
| Loon · 去广告 | <https://vvvvvveng.github.io/BM7/rules/Loon/Advertising/rules.list> |
| Quantumult X · 去广告 | <https://vvvvvveng.github.io/BM7/rules/QuantumultX/Advertising/rules.list> |
| Egern · 去广告 | <https://vvvvvveng.github.io/BM7/rules/Egern/Advertising/rules.yaml> |
| Stash · 去广告 | <https://vvvvvveng.github.io/BM7/rules/Stash/Advertising/classical.yaml> |
| Mihomo · 去广告 | <https://vvvvvveng.github.io/BM7/rules/Mihomo/Advertising/classical.yaml> |

各客户端常见的文件名（`<key>`）：

| key | 说明 |
|---|---|
| `rules` | 完整规则（推荐） |
| `domain-set` / `domain` / `domain-mrs` | 域名集合 |
| `rule-set` / `classical` / `classical-rest` | 规则集 / 传统规则 |
| `ipcidr` / `ipcidr-mrs` | IP 段 |
| `mitm` | MITM 模块 / 覆写（Surge `.sgmodule`、Loon `.plugin`、QX `.snippet`、Stash `.stoverride`、Egern `.module`） |

## 目录

| 路径 | 内容 |
|---|---|
| `rules/<客户端>/<规则>/` | 规则正文（可直接订阅） |
| `data/index/<客户端>.json` | 规则目录（id、名称、类型统计、更新时间） |
| `data/manifests/<客户端>/<uuid>.json` | 单条规则清单（文件列表、类型统计、行数、更新时间） |
| `index.html` | 在线目录网页 |
| `scripts/sync.py` | 同步脚本：刷新 index → 抓取变化的清单 → 下载正文 |
| `scripts/build_site.py` | 生成 `index.html` |
| `config.json` | 同步范围（客户端与规则名） |
