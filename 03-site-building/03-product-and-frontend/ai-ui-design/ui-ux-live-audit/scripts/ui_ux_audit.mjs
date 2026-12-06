#!/usr/bin/env node
/**
 * Reusable dual-viewport (1440x900 desktop + 390x844 mobile) UI/UX live auditor
 * using Playwright computed styles + above-the-fold screenshots.
 *
 * Usage:
 *   node ui_ux_audit.mjs --targets targets.json --out ./audit-out
 *
 * Env:
 *   PLAYWRIGHT_PKG_JSON            Optional path to a package.json where playwright is installed
 *   AGENT_BROWSER_EXECUTABLE_PATH  Optional Chromium executable path
 */
import { createRequire } from 'module';
import fs from 'fs';
import path from 'path';

function parseArgs(argv) {
  const args = { targets: '', out: './ui-ux-audit-out', playwrightPkg: process.env.PLAYWRIGHT_PKG_JSON || '' };
  for (let i = 2; i < argv.length; i++) {
    if (argv[i] === '--targets' && argv[i + 1]) args.targets = argv[++i];
    else if (argv[i] === '--out' && argv[i + 1]) args.out = argv[++i];
    else if (argv[i] === '--playwright-pkg' && argv[i + 1]) args.playwrightPkg = argv[++i];
  }
  if (!args.targets) {
    console.error('Usage: node ui_ux_audit.mjs --targets <targets.json> [--out <dir>] [--playwright-pkg <package.json>]');
    process.exit(2);
  }
  return args;
}

async function loadChromium(playwrightPkg) {
  if (playwrightPkg) {
    const req = createRequire(path.resolve(playwrightPkg));
    return req('playwright').chromium;
  }
  try {
    const mod = await import('playwright');
    return mod.chromium;
  } catch (e) {
    console.error('Could not import playwright. Install playwright or pass --playwright-pkg / PLAYWRIGHT_PKG_JSON.');
    process.exit(1);
  }
}

const AUDIT_FN = () => {
  function parseColor(str) {
    if (!str) return null;
    const m = str.match(/rgba?\(\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)(?:[,/\s]+([\d.]+))?\s*\)/);
    if (!m) return null;
    return [parseFloat(m[1]), parseFloat(m[2]), parseFloat(m[3]), m[4] !== undefined ? parseFloat(m[4]) : 1];
  }
  function blend(fg, bg) {
    const a = fg[3] + bg[3] * (1 - fg[3]);
    if (a === 0) return [255, 255, 255, 0];
    return [
      (fg[0] * fg[3] + bg[0] * bg[3] * (1 - fg[3])) / a,
      (fg[1] * fg[3] + bg[1] * bg[3] * (1 - fg[3])) / a,
      (fg[2] * fg[3] + bg[2] * bg[3] * (1 - fg[3])) / a,
      a
    ];
  }
  function getEffectiveBg(el) {
    const chain = [];
    let cur = el;
    while (cur && cur.nodeType === 1) {
      const bg = parseColor(getComputedStyle(cur).backgroundColor);
      if (bg && bg[3] > 0) chain.unshift(bg);
      cur = cur.parentElement;
    }
    let res = [255, 255, 255, 1];
    const bodyBg = parseColor(getComputedStyle(document.body).backgroundColor);
    if (!bodyBg || bodyBg[3] === 0) {
      const htmlBg = parseColor(getComputedStyle(document.documentElement).backgroundColor);
      if (htmlBg && htmlBg[3] > 0) res = htmlBg;
    }
    for (const c of chain) res = blend(c, res);
    return res;
  }
  function lum([r, g, b]) {
    const f = (v) => {
      v /= 255;
      return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);
    };
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
  }
  function contrastRatio(c1, c2) {
    const l1 = lum(c1), l2 = lum(c2);
    return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
  }
  function isVisible(el) {
    const s = getComputedStyle(el);
    if (s.display === 'none' || s.visibility === 'hidden' || parseFloat(s.opacity) < 0.05) return false;
    const r = el.getBoundingClientRect();
    return r.width > 1 && r.height > 1;
  }
  function shortSel(el) {
    let s = el.tagName.toLowerCase();
    if (el.id) s += `#${el.id}`;
    else if (el.className && typeof el.className === 'string') {
      const cls = el.className.trim().split(/\s+/).slice(0, 2).join('.');
      if (cls) s += `.${cls}`;
    }
    return s;
  }

  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const scrollWidth = document.documentElement.scrollWidth;
  const hasHorizontalOverflow = scrollWidth > vw + 1;
  const overflowingEls = [];
  if (hasHorizontalOverflow) {
    for (const el of document.querySelectorAll('*')) {
      const r = el.getBoundingClientRect();
      if (r.right > vw + 2 && isVisible(el)) {
        overflowingEls.push({
          sel: shortSel(el),
          right: Math.round(r.right),
          width: Math.round(r.width),
          text: (el.innerText || '').slice(0, 40).trim()
        });
        if (overflowingEls.length >= 8) break;
      }
    }
  }

  const lowContrast = [];
  const tinyText = [];
  const wideLines = [];
  const radii = new Set();
  const gradients = [];

  for (const el of document.querySelectorAll('h1,h2,h3,h4,p,span,a,button,label,th,td,li,summary,small,figcaption')) {
    if (!isVisible(el)) continue;
    const directText = Array.from(el.childNodes).filter(n => n.nodeType === 3).map(n => n.textContent.trim()).join('');
    const cs = getComputedStyle(el);
    if (cs.borderRadius && cs.borderRadius !== '0px') radii.add(cs.borderRadius);
    if (cs.backgroundImage && cs.backgroundImage.includes('gradient') && gradients.length < 8) {
      gradients.push({ sel: shortSel(el), bg: cs.backgroundImage.slice(0, 90) });
    }
    if (!directText) continue;
    const fs = parseFloat(cs.fontSize);
    const fw = parseInt(cs.fontWeight, 10) || 400;
    if (fs < 12 && tinyText.length < 10) {
      tinyText.push({ sel: shortSel(el), fs, text: directText.slice(0, 40) });
    }
    if (el.tagName === 'P') {
      const r = el.getBoundingClientRect();
      if (r.width > 780 && directText.length > 90 && wideLines.length < 6) {
        wideLines.push({ sel: shortSel(el), width: Math.round(r.width), fs, text: directText.slice(0, 45) });
      }
    }
    const fgRaw = parseColor(cs.color);
    if (fgRaw) {
      const bg = getEffectiveBg(el);
      const fg = blend(fgRaw, bg);
      const cr = contrastRatio(fg, bg);
      const isLarge = fs >= 24 || (fs >= 18.66 && fw >= 700);
      const minCr = isLarge ? 3.0 : 4.5;
      if (cr < minCr && lowContrast.length < 15) {
        lowContrast.push({
          sel: shortSel(el),
          cr: Number(cr.toFixed(2)),
          minCr,
          fs,
          color: cs.color,
          bg: `rgb(${Math.round(bg[0])},${Math.round(bg[1])},${Math.round(bg[2])})`,
          text: directText.slice(0, 45)
        });
      }
    }
  }

  const smallTargets = [];
  const iosZoomInputs = [];
  const unlabeledControls = [];
  for (const el of document.querySelectorAll('button, a[href], input, select, textarea, summary, [role="button"], [role="tab"]')) {
    if (!isVisible(el)) continue;
    const r = el.getBoundingClientRect();
    const cs = getComputedStyle(el);
    const inInlineP = el.tagName === 'A' && el.closest('p, li') && !el.className;
    if (!inInlineP && (r.height < 42 || r.width < 42) && smallTargets.length < 20) {
      smallTargets.push({
        sel: shortSel(el),
        w: Math.round(r.width),
        h: Math.round(r.height),
        top: Math.round(r.top),
        text: (el.innerText || el.getAttribute('aria-label') || el.getAttribute('placeholder') || el.value || '').trim().slice(0, 35)
      });
    }
    if (['INPUT', 'SELECT', 'TEXTAREA'].includes(el.tagName) && !['hidden', 'checkbox', 'radio', 'range', 'color', 'file'].includes(el.type)) {
      const fs = parseFloat(cs.fontSize);
      if (fs < 16 && iosZoomInputs.length < 10) {
        iosZoomInputs.push({
          sel: shortSel(el),
          fs,
          type: el.type || el.tagName.toLowerCase(),
          placeholder: (el.getAttribute('placeholder') || '').slice(0, 30)
        });
      }
    }
    if (['BUTTON', 'A'].includes(el.tagName)) {
      const label = (el.innerText || el.getAttribute('aria-label') || el.getAttribute('title') || '').trim();
      if (!label && unlabeledControls.length < 8) {
        unlabeledControls.push({ sel: shortSel(el), html: el.outerHTML.slice(0, 90) });
      }
    }
  }

  const h1 = document.querySelector('h1');
  const h1Rect = h1 ? h1.getBoundingClientRect() : null;
  const header = document.querySelector('header, nav, .topbar, .bar');
  const headerRect = header ? header.getBoundingClientRect() : null;
  const toolCandidates = document.querySelectorAll('[data-gf-tool], canvas, textarea, input[type="file"], input[type="text"], .tool, #studio, .home-pattern-workbench, .dp-stage-wrap, main button');
  let firstInteractiveTop = null;
  let toolBox = null;
  const gfTool = document.querySelector('[data-gf-tool], .dp-stage-wrap, #studio, .home-pattern-workbench');
  if (gfTool) {
    const r = gfTool.getBoundingClientRect();
    toolBox = { sel: shortSel(gfTool), top: Math.round(r.top), bottom: Math.round(r.bottom), height: Math.round(r.height) };
  }
  for (const el of toolCandidates) {
    if (!isVisible(el) || el.closest('header, nav, footer')) continue;
    const r = el.getBoundingClientRect();
    if (firstInteractiveTop === null || r.top < firstInteractiveTop.top) {
      firstInteractiveTop = { sel: shortSel(el), top: Math.round(r.top), bottom: Math.round(r.bottom), h: Math.round(r.height) };
    }
  }

  const brokenImages = [];
  for (const img of document.querySelectorAll('img')) {
    if (isVisible(img) && (!img.complete || img.naturalWidth === 0)) {
      brokenImages.push({ src: img.getAttribute('src'), alt: img.getAttribute('alt') });
    }
  }

  const bodyCs = getComputedStyle(document.body);
  const h1Cs = h1 ? getComputedStyle(h1) : null;
  const loadedFonts = Array.from(document.fonts || []).map(f => `${f.family}:${f.weight}:${f.status}`);

  return {
    vw, vh, scrollWidth,
    pageHeight: document.documentElement.scrollHeight,
    hasHorizontalOverflow,
    overflowingEls,
    headerHeight: headerRect ? Math.round(headerRect.height) : null,
    headerSticky: header ? getComputedStyle(header).position : null,
    h1: h1 ? {
      text: h1.innerText.trim().slice(0, 80),
      top: Math.round(h1Rect.top),
      bottom: Math.round(h1Rect.bottom),
      fs: h1Cs.fontSize,
      lh: h1Cs.lineHeight,
      ff: h1Cs.fontFamily.slice(0, 60)
    } : null,
    bodyFont: { fs: bodyCs.fontSize, lh: bodyCs.lineHeight, ff: bodyCs.fontFamily.slice(0, 60), bg: bodyCs.backgroundColor, color: bodyCs.color },
    toolBox,
    firstInteractiveTop,
    distinctRadiiCount: radii.size,
    distinctRadii: Array.from(radii).slice(0, 12),
    gradientsCount: gradients.length,
    gradients,
    lowContrast,
    tinyText,
    wideLines,
    smallTargets,
    iosZoomInputs,
    unlabeledControls,
    brokenImages,
    loadedFontsCount: loadedFonts.filter(x => x.endsWith(':loaded')).length
  };
};

(async () => {
  const args = parseArgs(process.argv);
  const pages = JSON.parse(fs.readFileSync(path.resolve(args.targets), 'utf8'));
  const outRoot = path.resolve(args.out);
  const shotDir = path.join(outRoot, 'screenshots');
  fs.mkdirSync(shotDir, { recursive: true });

  const chromium = await loadChromium(args.playwrightPkg);
  const browser = await chromium.launch({
    executablePath: process.env.AGENT_BROWSER_EXECUTABLE_PATH || undefined,
    headless: true
  });

  const results = [];
  for (const item of pages) {
    console.error(`Auditing ${item.site} ${item.path}...`);
    const entry = { site: item.site, slug: item.slug, path: item.path, desktop: null, mobile: null, consoleErrors: [] };

    for (const mode of ['desktop', 'mobile']) {
      const ctx = await browser.newContext(
        mode === 'desktop'
          ? { viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 }
          : { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
      );
      const page = await ctx.newPage();
      page.on('pageerror', err => entry.consoleErrors.push(`[${mode}:pageerror] ${err.message}`));
      page.on('console', msg => {
        if (msg.type() === 'error') entry.consoleErrors.push(`[${mode}:console] ${msg.text()}`);
      });

      try {
        await page.goto(item.url, { waitUntil: 'networkidle', timeout: 25000 });
      } catch {
        try {
          await page.goto(item.url, { waitUntil: 'load', timeout: 15000 });
        } catch (e2) {
          entry.consoleErrors.push(`[${mode}:nav] ${e2.message}`);
        }
      }
      await page.waitForTimeout(800);

      if (item.path === '/' || mode === 'desktop') {
        await page.screenshot({ path: path.join(shotDir, `${item.slug}-${mode}.png`), fullPage: false });
      }
      if (item.path === '/' && mode === 'desktop') {
        await page.evaluate(() => window.scrollTo(0, 780));
        await page.waitForTimeout(250);
        await page.screenshot({ path: path.join(shotDir, `${item.slug}-desktop-mid.png`), fullPage: false });
        await page.evaluate(() => window.scrollTo(0, 0));
        await page.waitForTimeout(150);
      }

      entry[mode] = await page.evaluate(AUDIT_FN);
      await ctx.close();
    }
    results.push(entry);
  }

  await browser.close();
  const outJson = path.join(outRoot, 'ui_ux_audit_results.json');
  fs.writeFileSync(outJson, JSON.stringify(results, null, 2));
  console.log(`Saved ${results.length} audit entries to ${outJson}`);
})();
