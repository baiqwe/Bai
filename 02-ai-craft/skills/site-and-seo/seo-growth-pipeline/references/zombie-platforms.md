# 🧟 Zombie Platforms — Form Found, Submission Never Verified

Some platforms consistently return "submitted" in the log (form detected + URL filled) but never pass the post-submission verification that counts as a `success` entry in `dedup.json`. These are **zombie platforms** — they appear alive but never actually produce results.

## Identified Zombie Platforms (2026-06-20)

Confirmed across 4+ sites in a single run (72 total attempts, 0 successes):

| Platform | Hit Count | Log Status | Verdict |
|----------|:---------:|:----------:|:--------|
| activesearchresults.com | 4/4 sites | submitted | 🧟 Zombie |
| fivetaco.com | 4/4 sites | submitted | 🧟 Zombie |
| navs.site | 4/4 sites | submitted | 🧟 Zombie |
| 9sites.net | 4/4 sites | submitted | 🧟 Zombie |
| devpages.io | 4/4 sites | submitted | 🧟 Zombie |
| saasboilerplates.dev | 4/4 sites | submitted | 🧟 Zombie |
| startupspotlight.co | 4/4 sites | submitted | 🧟 Zombie |
| startupproject.org | 4/4 sites | submitted | 🧟 Zombie |

## Why They Fail

The script's verification checks whether the submitted URL appears anywhere in the page after form submission. These platforms likely:

1. **Require moderation/approval** — the URL is submitted to a queue and never echoed back
2. **Use non-standard submission** — form submit doesn't navigate to a page with the URL visible
3. **Have captchas or hidden fields** — the form "submits" but the payload is rejected silently
4. **Show confirmation on a different page** — or via JavaScript that Playwright doesn't capture

## Impact

Each zombie platform consumes ~33s per website attempt:
- 15s page load
- 1.5s wait for form
- 3s URL fill
- 3s post-submit verification
- Overhead

With 8 zombies × 7 websites = **~15 minutes of wasted runtime per day**.

## Triage Strategy

### Quick Fix: Skip Zombies
Add to `KNOWN_CRASH_PLATFORMS`-style filter in `daily_backlink_bot.js`:

```javascript
const KNOWN_ZOMBIE_PLATFORMS = new Set([
  'activesearchresults.com', 'fivetaco.com', 'navs.site',
  '9sites.net', 'devpages.io', 'saasboilerplates.dev',
  'startupspotlight.co', 'startupproject.org',
]);

// In the loop:
if (KNOWN_ZOMBIE_PLATFORMS.has(platform.name)) {
  log(`  🧟 ${platform.name} → known zombie, skip`);
  siteFail++; continue;
}
```

This reduces runtime by ~4.5 minutes per run (8 zombies × ~33s).

### Deep Fix: Investigate Each Platform
For each zombie, manually inspect the submission flow via `node -e` or the browser tool:

```bash
node -e "
const { chromium } = require('playwright');
(async () => {
  const browser = await chromium.launch({executablePath:'/opt/data/playwright-browsers/chromium-1228/chrome-linux64/chrome', headless:true, args:['--no-sandbox']});
  const page = await browser.newPage();
  await page.goto('https://<zombie>.com/submit');
  await new Promise(r => setTimeout(r, 30000)); // manual inspect
  await browser.close();
})();
"
```

Look for:
- Is there a captcha?
- Does the submit button actually trigger navigation?
- Does the page show a success message in a different element?
- Can the form accept the URL with a different submit method?

## Maintenance

**Re-test after Chromium updates** — zombie status may change when the browser binary is updated.

**Watch for false positives** — a platform that was zombie in one run might work in another (rare, but possible if verification timing changed). Check logs periodically.

