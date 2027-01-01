// 可行性测试：用真实浏览器尝试通过 MagicRule 的 Cloudflare Turnstile，拿一份规则清单
import { chromium } from "playwright";
import fs from "node:fs";

const CLIENT = "Surge";
const RULE_ID = "80294b1d-d7b7-48c1-a745-7eedcfbb22f4"; // 115
const PAGE_URL = `https://magicrule.pages.dev/#/c/${CLIENT}/r/${RULE_ID}`;
const SHOT_DIR = "shots";
fs.mkdirSync(SHOT_DIR, { recursive: true });

const log = (...a) => console.log(new Date().toISOString().slice(11, 19), ...a);

async function launch(name, opts) {
  const browser = await chromium.launch(opts);
  log("launched", name);
  return browser;
}

async function tryOnce(browserType, browser) {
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
  page.on("console", (m) => {
    const t = m.text();
    if (/turnstile|error|失败/i.test(t)) log("console:", t.slice(0, 200));
  });

  await page.goto(PAGE_URL, { waitUntil: "domcontentloaded", timeout: 60000 });
  log("page loaded:", await page.title());

  const deadline = Date.now() + 100000;
  let clicks = 0;
  while (Date.now() < deadline && !resp) {
    // 找 Turnstile iframe 并点一下
    const iframe = page.locator('iframe[src*="challenges.cloudflare.com"]').first();
    if (await iframe.count()) {
      const box = await iframe.boundingBox().catch(() => null);
      if (box) {
        await page.mouse.click(box.x + 30, box.y + box.height / 2).catch(() => {});
        clicks++;
        log("clicked turnstile", clicks, JSON.stringify(box));
      }
    }
    await page.waitForTimeout(2500);
  }
  await page.screenshot({ path: `${SHOT_DIR}/${browserType}.png` }).catch(() => {});
  log(browserType, "clicks:", clicks, "resp:", resp ? resp.status : "none");

  if (resp && resp.status === 200) {
    // 再测：不带 token 直接请求下一条规则，看会话是否被服务端记住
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
  if (mode === "chrome") {
    browser = await launch(mode, { channel: "chrome", headless: false, args: ["--no-sandbox"] });
  } else {
    browser = await launch(mode, {
      headless: false,
      args: ["--no-sandbox", "--disable-blink-features=AutomationControlled"],
    });
  }
  const r = await tryOnce(mode, browser);
  console.log("RESULT", JSON.stringify({ mode, ok: !!r && r.status === 200, status: r ? r.status : 0 }));
} catch (e) {
  console.log("ERROR", e && e.message);
  process.exitCode = 1;
} finally {
  if (browser) await browser.close().catch(() => {});
}
