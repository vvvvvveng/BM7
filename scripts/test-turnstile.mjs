// 可行性测试：用真实浏览器尝试通过 MagicRule 的 Cloudflare Turnstile，拿一份规则清单
import { chromium } from "playwright";
import fs from "node:fs";

const CLIENT = "Surge";
const RULE_ID = "80294b1d-d7b7-48c1-a745-7eedcfbb22f4"; // 115
const PAGE_URL = `https://magicrule.pages.dev/#/c/${CLIENT}/r/${RULE_ID}`;
const SHOT_DIR = "shots";
fs.mkdirSync(SHOT_DIR, { recursive: true });

const log = (...a) => console.log(new Date().toISOString().slice(11, 19), ...a);

async function tryOnce(mode, browser) {
  const ctx = await browser.newContext({
    viewport: { width: 1280, height: 900 },
    locale: "zh-CN",
    timezoneId: "Asia/Shanghai",
  });
  await ctx.addInitScript(() => {
    try {
      Object.defineProperty(navigator, "webdriver", { get: () => undefined });
      localStorage.setItem("mbx-agreement", "2");
    } catch (e) {}
  });
  const page = await ctx.newPage();
  let resp = null;
  page.on("response", async (r) => {
    if (r.url().includes("/api/rule-manifest")) {
      let body = "";
      try {
        body = await r.text();
      } catch (e) {}
      resp = { status: r.status(), body };
      log("MANIFEST RESPONSE", r.status(), body.slice(0, 200));
    }
  });
  page.on("response", (r) => {
    if (r.status() >= 400) log("HTTP", r.status(), r.url().slice(0, 120));
  });
  page.on("requestfailed", (r) => log("REQFAIL", r.url().slice(0, 120), r.failure() && r.failure().errorText));
  page.on("console", (m) => {
    const t = m.text();
    if (/turnstile|error|失败/i.test(t)) log("console:", t.slice(0, 200));
  });

  await page.goto(PAGE_URL, { waitUntil: "domcontentloaded", timeout: 60000 });
  log("page loaded:", await page.title());
  await page.waitForTimeout(2500);

  // 关掉站点公告 / 使用协议之类的弹层
  for (let i = 0; i < 4; i++) {
    const btn = page.getByRole("button", { name: /我知道了|我已阅读并同意/ }).first();
    if (await btn.count().catch(() => 0)) {
      await btn.click({ timeout: 3000 }).catch(() => {});
      log("dismissed dialog", i);
      await page.waitForTimeout(800);
    } else break;
  }

  const deadline = Date.now() + 110000;
  let clicks = 0;
  let ticks = 0;
  while (Date.now() < deadline && !resp) {
    ticks++;
    const iframe = page.locator('iframe[src*="challenges.cloudflare.com"]').first();
    const has = await iframe.count().catch(() => 0);
    if (has) {
      const box = await iframe.boundingBox().catch(() => null);
      if (box) {
        await page.mouse.click(box.x + 30, box.y + box.height / 2).catch(() => {});
        clicks++;
        log("clicked turnstile", clicks, JSON.stringify(box));
      }
    }
    if (ticks % 6 === 1) {
      const info = await page
        .evaluate(() => ({
          frames: [...document.querySelectorAll("iframe")].map((f) => f.src.slice(0, 80)),
          text: document.body.innerText.replace(/\s+/g, " ").slice(0, 200),
        }))
        .catch(() => null);
      log("state:", JSON.stringify(info));
    }
    await page.waitForTimeout(2500);
  }
  await page.screenshot({ path: `${SHOT_DIR}/${mode}.png` }).catch(() => {});
  log(mode, "clicks:", clicks, "resp:", resp ? resp.status : "none");

  if (resp && resp.status === 200) {
    const r2 = await page.evaluate(async () => {
      const r = await fetch("/api/rule-manifest", {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify({ client: "Surge", id: "fae507d8-1af1-428b-a41f-378f026b2724" }),
      });
      const t = await r.text();
      return { status: r.status, body: t.slice(0, 200) };
    });
    log("SECOND CALL (no token):", JSON.stringify(r2));
    const cookies = await ctx.cookies();
    log("cookies:", cookies.map((c) => c.name).join(","));
  }
  await ctx.close();
  return resp;
}

const mode = process.env.BROWSER_MODE || "chromium";
let browser;
try {
  browser =
    mode === "chrome"
      ? await chromium.launch({ channel: "chrome", headless: false, args: ["--no-sandbox"] })
      : await chromium.launch({
          headless: false,
          args: ["--no-sandbox", "--disable-blink-features=AutomationControlled"],
        });
  log("launched", mode);
  const r = await tryOnce(mode, browser);
  console.log("RESULT", JSON.stringify({ mode, ok: !!r && r.status === 200, status: r ? r.status : 0 }));
} catch (e) {
  console.log("ERROR", e && e.message);
  process.exitCode = 1;
} finally {
  if (browser) await browser.close().catch(() => {});
}
