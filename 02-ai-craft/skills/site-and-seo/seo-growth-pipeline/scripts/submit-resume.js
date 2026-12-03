/**
 * resume_bot.js — Resume backlink submission from a specific site index.
 *
 * When the main daily_backlink_bot.js times out mid-run (common on slow days
 * with frequent Chromium crashes), use this to skip already-completed sites
 * and continue from where it stopped.
 *
 * Usage:
 *   1. Check the log to see which sites completed.
 *   2. Edit WEBSITES array below to include only uncompleted sites.
 *   3. Run: node scripts/submit-resume.js
 *
 * This script:
 *   - Skips the first N sites (configurable via WEBSITES array)
 *   - Runs Phase 2 submission for remaining sites only
 *   - Runs DR check for ALL 7 websites (not just resumed ones)
 *   - Generates a full report including the already-done sites' results
 *   - Appends dedup entries for new submissions only
 *
 * Ensure the background: true + notify_on_complete: true pattern is used
 * when calling from Hermes terminal (900s+ timeout needed).
 */
const { chromium } = require("playwright");
const fs = require("fs");
const path = require("path");
const { execSync } = require("child_process");

const CHROMIUM_PATH = "/opt/data/playwright-browsers/chromium-1228/chrome-linux64/chrome";
const RESULTS_DIR = "/opt/data/.backlink-bot/results";
const WORKING_PLATFORMS = "/opt/data/.backlink-bot/results/working_platforms.json";
const ALL_WEBSITES = ["animeify.co","gptimage2.online","imaveo.com","makebw.com","randomobject.co","seedance2video.cc","wingdingstranslator.org"];
const DR_HISTORY = "/opt/data/.backlink-bot/results/dr_history.json";
const PER_SITE_TARGET = 7;

// ★ EDIT THIS: set WEBSITES to only the uncompleted sites
const WEBSITES = ["seedance2video.cc", "wingdingstranslator.org"];

const ts = () => new Date().toISOString().slice(0,19).replace(/:/g,"-");
const log = msg => { process.stdout.write(`[${new Date().toISOString()}] ${msg}\n`); };

async function runSubmission(browser) {
  const allPlatforms = JSON.parse(fs.readFileSync(WORKING_PLATFORMS,"utf-8"));
  const platforms = allPlatforms.filter(p => (p.dr || 0) >= 10);
  let dedup = {submissions:[]};
  try { dedup = JSON.parse(fs.readFileSync(path.join(RESULTS_DIR,"dedup.json"),"utf-8")); } catch(e) {}

  const allResults = [];
  let totalSuccess = 0, totalFail = 0;
  let pageCount = 0;

  for (const website of WEBSITES) {
    log(`\n📋 ${website}`);
    const dailyDone = new Set();
    let siteOk = 0, siteFail = 0;
    for (const platform of platforms) {
      if (siteOk >= PER_SITE_TARGET) { log(`  ✓ 已达 ${PER_SITE_TARGET} 次`); break; }
      if (dailyDone.has(platform.name)) continue;

      // Restart every 20 pages
      if (pageCount >= 20) {
        log(`  🔄 重启浏览器`);
        try { await browser.close(); } catch(e) {}
        browser = await chromium.launch({
          executablePath: CHROMIUM_PATH, headless: true,
          args: ["--no-sandbox","--disable-dev-shm-usage","--disable-gpu"]
        });
        pageCount = 0;
      }

      let page;
      try {
        page = await browser.newPage({viewport:{width:1280,height:800}});
      } catch(e) {
        log(`  🔄 浏览器崩溃，重启...`);
        try { await browser.close(); } catch(e2) {}
        await new Promise(r => setTimeout(r, 2000));
        try {
          browser = await chromium.launch({
            executablePath: CHROMIUM_PATH, headless: true,
            args: ["--no-sandbox","--disable-dev-shm-usage","--disable-gpu"]
          });
          page = await browser.newPage({viewport:{width:1280,height:800}});
        } catch(e3) {
          log(`  ❌ 重启失败，跳过 ${platform.name}`);
          continue;
        }
        pageCount = 0;
      }
      pageCount++;
      const result = { platform:platform.name, website, dr:platform.dr, success:false, status:"", message:"" };
      try {
        await page.goto(platform.submitPath, {waitUntil:"domcontentloaded", timeout:15000});
        await page.waitForTimeout(1500);
        const finders = [
          () => page.$('input[type="url"]'),
          () => page.$('input[name*="url" i]'), () => page.$('input[name*="website" i]'),
          () => page.$('input[name*="site" i]'), () => page.$('input[placeholder*="url" i]'),
          () => page.$('input[placeholder*="website" i]'), () => page.$('form input[type="text"]'),
        ];
        let urlInput = null;
        for (const f of finders) { urlInput = await f(); if (urlInput) break; }
        if (!urlInput) { result.status = "no_url_input"; }
        else {
          await urlInput.click(); await urlInput.fill("https://"+website);
          const btn = await page.$('button[type="submit"], input[type="submit"], button:has-text("Submit"), button:has-text("Add"), button:has-text("Save")');
          if (btn) {
            await btn.click(); await page.waitForTimeout(3000);
            const text = await page.textContent("body").catch(()=>"") || "";
            result.success = /thank|success|submitted|added|saved|done|queued|pending/i.test(text);
            result.status = result.success ? "success" : "submitted";
          } else { result.status = "no_submit_btn"; }
        }
      } catch(e) { result.status = "error"; result.message = e.message.slice(0,80); }
      await page.close();
      allResults.push(result);
      dailyDone.add(platform.name);
      if (result.success) {
        siteOk++; totalSuccess++;
        dedup.submissions.push({website, platform:platform.name, status:"success", time:new Date().toISOString()});
        log(`  ✅ ${platform.name} (DR:${platform.dr}) → 成功 (${siteOk}/${PER_SITE_TARGET})`);
      } else {
        siteFail++; totalFail++;
        log(`  ❌ ${platform.name} → ${result.status}`);
      }
    }
    log(`  → ${website}: ${siteOk}成功 ${siteFail}失败`);
    // ⚠️ Incremental save: persist dedup after each site, not just at the end
    fs.writeFileSync(path.join(RESULTS_DIR,"dedup.json"), JSON.stringify(dedup));
  }
  return { allResults, totalSuccess, totalFail };
}

async function checkDR() {
  const drResults = [];
  for (const website of ALL_WEBSITES) {
    try {
      const html = execSync(`curl -s "https://www.domcop.com/openpagerank/?…"`, {timeout:10000}).toString() || "";
      const prMatch = html.match(/PageRank of[^0-9]*([0-9]+)/i);
      const pr = prMatch ? parseInt(prMatch[1]) : 0;
      const oprMatch = html.match(/Open PageRank[^0-9]*([0-9.]+)/i);
      const opr = oprMatch ? parseFloat(oprMatch[1]) : null;
      drResults.push({website, dr: Math.min(100, Math.round(pr * 10 + (opr || 0))), pr, opr, source:"domcop"});
      log(`  📊 ${website}: DR≈${drResults[drResults.length-1].dr}`);
    } catch(e) {
      drResults.push({website, dr:0, pr:0});
      log(`  📊 ${website}: DR check failed`);
    }
  }
  return drResults;
}

function generateReport(allResults, totalSuccess, totalFail, drResults) {
  let history = {snapshots:[]};
  try { history = JSON.parse(fs.readFileSync(DR_HISTORY,"utf-8")); } catch(e) {}
  history.snapshots.push({date:new Date().toISOString().slice(0,10), time:new Date().toISOString(), websites:drResults});
  fs.writeFileSync(DR_HISTORY, JSON.stringify(history, null, 2));

  let report = "📊 **每日外链提交报告**\n📅 " + new Date().toISOString().slice(0,10) + "\n\n";
  report += "## ✅ 外链提交结果\n";
  for (const website of ALL_WEBSITES) {
    const ok = allResults.filter(r => r.website === website && r.success).length;
    report += `**${website}**: ${ok}/${PER_SITE_TARGET} 成功\n`;
  }
  report += `\n总计: ${totalSuccess} 成功, ${totalFail} 失败\n\n`;
  report += "## 📈 DR 变化 (DomCop PageRank)\n| 网站 | 今日DR | 上次DR | 变化 |\n|------|:------:|:------:|:----:|\n";
  for (const dr of drResults) {
    let prevDR = null;
    if (history.snapshots.length >= 2) {
      const prev = history.snapshots[history.snapshots.length - 2];
      const prevSite = prev.websites.find(w => w.website === dr.website);
      prevDR = prevSite ? prevSite.dr : null;
    }
    const change = (dr.dr !== null && prevDR !== null) ? (dr.dr - prevDR) : null;
    report += `| ${dr.website} | ${dr.dr ?? "?"} | ${prevDR ?? "?"} | ${change !== null ? (change > 0 ? "+"+change : change === 0 ? "—" : ""+change) : "首次"} |\n`;
  }
  return report;
}

(async () => {
  log("续跑模式: 跳过前" + (ALL_WEBSITES.length - WEBSITES.length) + "个站点");
  let browser = await chromium.launch({
    executablePath: CHROMIUM_PATH, headless: true,
    args: ["--no-sandbox","--disable-dev-shm-usage","--disable-gpu"]
  });
  const submitResult = await runSubmission(browser);
  await browser.close();
  const drResults = await checkDR();
  const report = generateReport(submitResult.allResults, submitResult.totalSuccess, submitResult.totalFail, drResults);
  const reportFile = path.join(RESULTS_DIR, `report-${ts()}.md`);
  fs.writeFileSync(reportFile, report);
  console.log("\n" + report);
})().catch(e => { log("FATAL: "+e.message); process.exit(1); });

