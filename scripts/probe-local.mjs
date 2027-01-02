import { chromium } from "playwright-core";
import fs from "node:fs";

const RULE_URL = process.argv[2] || "https://magicrule.pages.dev/#/c/Surge/r/80294b1d-d7b7-48c1-a745-7eedcfbb22f4";
const HEADLESS = process.env.HEADLESS === "1";
const WAIT_S = Number(process.env.WAIT_S || 45);

const browser = await chromium.launch({
  executablePath: "/usr/bin/chromium",
  headless: HEADLESS,
  args: ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu", "--window-size=1280,900"],
});
const ctx = await browser.newContext({
  viewport: { width: 1280, height: 900 },
  locale: "zh-CN",
});
const page = await ctx.newPage();
page.on("console", (m) => console.log("[console]", m.type(), m.text().slice(0, 200)));
page.on("pageerror", (e) => console.log("[pageerror]", String(e).slice(0, 200)));
page.on("response", async (r) => {
  const u = r.url();
  if (u.includes("/api/") || u.includes("turnstile") || u.includes("challenges.cloudflare")) {
    console.log("[resp]", r.status(), u.slice(0, 140));
  }
});
page.on("requestfailed", (r) => console.log("[failed]", r.url().slice(0, 140), r.failure()?.errorText));

await page.addInitScript(() => {
  window.__tap = { done: false, status: 0, body: "", url: "" };
  const orig = window.fetch;
  window.fetch = async function (...args) {
    const url = typeof args[0] === "string" ? args[0] : args[0]?.url || "";
    const res = await orig.apply(this, args);
    if (url.includes("/api/rule-manifest")) {
      try {
        const text = await res.clone().text();
        window.__tap = { done: true, status: res.status, body: text.slice(0, 400000), url };
      } catch {}
    }
    return res;
  };
});

await page.goto(RULE_URL, { waitUntil: "domcontentloaded", timeout: 60000 }).catch((e) => console.log("goto err", e.message));
console.log("loaded:", await page.title().catch(() => "?"));

const deadline = Date.now() + WAIT_S * 1000;
let clicked = 0;
let round = 0;
while (Date.now() < deadline) {
  round++;
  // agree dialog
  try {
    await page.evaluate(() => {
      const nodes = document.querySelectorAll("*");
      for (const el of nodes) if (el.scrollHeight > el.clientHeight + 20) el.scrollTop = el.scrollHeight;
      const btn = Array.from(document.querySelectorAll("button")).find(
        (b) => /同意/.test(b.textContent || "") && !b.disabled
      );
      if (btn) btn.click();
    });
  } catch {}

  const state = await page.evaluate(() => {
    const iframes = Array.from(document.querySelectorAll("iframe")).map((f) => f.src);
    const ts = iframes.filter((s) => s.includes("challenges.cloudflare.com"));
    return {
      tap: window.__tap,
      sessionUntil: Number(localStorage.getItem("mbx-manifest-session-until") || 0),
      now: Date.now(),
      tsIframes: ts,
      text: document.body.innerText.slice(0, 400),
    };
  });
  if (state.tap?.done) {
    console.log("TAP DONE status=", state.tap.status, "len=", state.tap.body.length);
    console.log("BODY HEAD:", state.tap.body.slice(0, 300));
    break;
  }
  if (state.tsIframes.length && clicked < 3 && round % 3 === 0) {
    // try to find the turnstile iframe box and click center-left
    const frames = page.frames().filter((f) => f.url().includes("challenges.cloudflare.com"));
    for (const f of frames) {
      try {
        const box = await f.locator("body").boundingBox();
        console.log("ts frame box:", JSON.stringify(box));
        if (box) {
          await page.mouse.click(box.x + 28, box.y + box.height / 2);
          clicked++;
          console.log("clicked turnstile at", box.x + 28, box.y + box.height / 2);
        }
      } catch (e) {
        console.log("frame err", e.message.slice(0, 120));
      }
    }
  }
  if (round % 5 === 0) console.log(`r${round} session=${state.sessionUntil} now=${state.now} ts=${state.tsIframes.length} text=${JSON.stringify(state.text.slice(0, 120))}`);
  await page.waitForTimeout(1000);
}

const shot = process.env.SHOT || "/root/bm7/local-shot.png";
await page.screenshot({ path: shot, fullPage: false }).catch(() => {});
console.log("shot ->", shot, fs.statSync(shot).size);
const fin = await page.evaluate(() => ({ tap: { ...window.__tap, body: String(window.__tap?.body || "").slice(0, 200) }, session: localStorage.getItem("mbx-manifest-session-until") }));
console.log("FINAL", JSON.stringify(fin));
await browser.close();
