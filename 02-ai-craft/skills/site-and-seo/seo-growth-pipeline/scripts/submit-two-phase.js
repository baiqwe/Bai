/**
 * Phase 2: Submit to known-working backlink platforms.
 * Uses fresh page per platform to avoid navigation conflicts.
 *
 * Usage:
 *   node submit-two-phase.js
 *
 * Requires:
 *   /opt/data/.backlink-bot/results/working_platforms.json  (output from probe phase)
 *   Chromium at /opt/data/playwright-browsers/chromium-1228/chrome-linux64/chrome
 *
 * Output:
 *   /opt/data/.backlink-bot/logs/submit3-<date>.log
 *   /opt/data/.backlink-bot/results/report-<date>.json
 */
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const CHROMIUM_PATH = '/opt/data/playwright-browsers/chromium-1228/chrome-linux64/chrome';
const LOG_DIR = '/opt/data/.backlink-bot/logs';
const RESULTS_DIR = '/opt/data/.backlink-bot/results';
const WORKING_PLATFORMS = '/opt/data/.backlink-bot/results/working_platforms.json';

// EDIT THESE:
const WEBSITES = ['animeify.co','gptimage2.online','imaveo.com','makebw.com','randomobject.co','seedance2video.cc','wingdingstranslator.org'];
const PER_SITE_TARGET = 7;

fs.mkdirSync(LOG_DIR, {recursive:true});
fs.mkdirSync(RESULTS_DIR, {recursive:true});

const ts = () => new Date().toISOString().slice(0,19).replace(/:/g,'-');
const logFile = path.join(LOG_DIR, `submit-${ts()}.log`);
const logStream = fs.createWriteStream(logFile, {flags:'a'});
const log = msg => { const l=`[${new Date().toISOString()}] ${msg}`; logStream.write(l+'\n'); process.stdout.write(l+'\n'); };

const platforms = JSON.parse(fs.readFileSync(WORKING_PLATFORMS,'utf-8'));
log(`Loaded ${platforms.length} working platforms`);

(async () => {
  const browser = await chromium.launch({ executablePath: CHROMIUM_PATH, headless: true, args: ['--no-sandbox','--disable-dev-shm-usage'] });

  let dedup = {submissions:[]};
  try { dedup = JSON.parse(fs.readFileSync(path.join(RESULTS_DIR,'dedup.json'),'utf-8')); } catch(e) {}

  function alreadyDone(website, pn) {
    return dedup.submissions.some(s => s.website===website && s.platform===pn && s.status==='success');
  }

  const allResults = [];
  let totalSuccess = 0, totalFail = 0;

  for (const website of WEBSITES) {
    log(`\n── ${website} ──`);
    let siteOk = 0, siteFail = 0;

    for (const platform of platforms) {
      if (siteOk >= PER_SITE_TARGET) { log(`  ✓ Hit target ${PER_SITE_TARGET}, skipping`); break; }
      if (alreadyDone(website, platform.name)) continue;

      const page = await browser.newPage({ viewport:{width:1280,height:800}, userAgent:'Mozilla/5.0' });

      let result = { platform:platform.name, website, dr:platform.dr, success:false, status:'', message:'' };
      try {
        await page.goto(platform.submitPath, { waitUntil:'domcontentloaded', timeout:15000 });
        await page.waitForTimeout(1500);

        const finders = [
          () => page.$('input[type="url"]'),
          () => page.$('input[name*="url" i]'), () => page.$('input[name*="website" i]'),
          () => page.$('input[name*="site" i]'), () => page.$('input[name*="domain" i]'),
          () => page.$('input[placeholder*="url" i]'), () => page.$('input[placeholder*="website" i]'),
          () => page.$('textarea[placeholder*="url" i]'),
          () => page.$('form input[type="text"]:not([type="hidden"])'),
        ];
        let urlInput = null;
        for (const f of finders) { urlInput = await f(); if (urlInput) break; }

        if (!urlInput) {
          result.status = 'no_url_input';
        } else {
          const fullUrl = `https://${website}`;
          await urlInput.click();
          await urlInput.fill(fullUrl);

          // Fill extra fields
          for (const inp of await page.$$('input[type="text"][placeholder*="title" i], input[type="text"][placeholder*="name" i], input[type="text"][placeholder*="desc" i], input[type="text"][placeholder*="tag" i], textarea')) {
            if (inp === urlInput) continue;
            const ph = ((await inp.getAttribute('placeholder'))||'').toLowerCase();
            if (ph.includes('title')||ph.includes('name')) await inp.fill(website.replace(/\.(co|com|org|online|cc)$/,'') + ' - AI Tool');
            else if (ph.includes('desc')) await inp.fill(`Powerful AI tool at ${fullUrl} for creative projects.`);
            else if (ph.includes('tag')||ph.includes('category')) await inp.fill('AI, tools, web');
          }

          const btn = await page.$('button[type="submit"], input[type="submit"], button:has-text("Submit"), button:has-text("submit"), button:has-text("Add"), button:has-text("Save")');
          if (btn) {
            await btn.click();
            await page.waitForTimeout(3000);
            const text = await page.textContent('body').catch(()=>'') || '';
            const ok = /thank|success|submitted|added|saved|done|queued|pending|received/i.test(text);
            result.success = ok;
            result.status = ok ? 'success' : 'submitted';
            result.message = ok ? 'Success' : 'Filled+submitted, result unclear';
          } else {
            result.status = 'no_submit_btn';
          }
        }
      } catch(e) {
        result.status = 'error';
        result.message = e.message.slice(0,100);
      }

      await page.close();
      allResults.push(result);
      result.timestamp = new Date().toISOString();

      if (result.success) {
        siteOk++; totalSuccess++;
        dedup.submissions.push({website, platform:platform.name, status:'success', time:result.timestamp});
        log(`  ✓ ${platform.name} (DR:${platform.dr}) → SUCCESS (${siteOk}/${PER_SITE_TARGET})`);
      } else {
        siteFail++; totalFail++;
        log(`  ✗ ${platform.name} → ${result.status}: ${(result.message||'').slice(0,60)}`);
      }
    }
    log(`  ${website}: ${siteOk} success, ${siteFail} fail`);
  }

  await browser.close();
  fs.writeFileSync(path.join(RESULTS_DIR,'dedup.json'), JSON.stringify(dedup));

  const report = { time:new Date().toISOString(), totalSuccess, totalFail, results:allResults };
  fs.writeFileSync(path.join(RESULTS_DIR, `report-${ts()}.json`), JSON.stringify(report, null, 2));

  log(`\nDone! Total success: ${totalSuccess} | Fail: ${totalFail}`);
  logStream.end();
})().catch(e => { log(`FATAL: ${e.message}`); process.exit(1); });

