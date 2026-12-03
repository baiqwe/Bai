# Scraping Next.js Paginated Apps with Playwright

Many modern websites are built with Next.js + React Server Components (RSC). The HTML shell loads first, then data hydrates client-side. This means:

- **URL-based pagination may load the same DOM** — the data is fetched after hydration via `fetch()` calls
- **Each page's URL may not change** — pagination is often button-driven (`<button aria-label="Go to next page">`)
- **The JSON-LD schema** sometimes lives in the SSR HTML and can be extracted with `grep -oP` for quick partial data

## Pattern: Button-Driven Pagination

```javascript
const { chromium } = require('playwright');
const page = await browser.newPage();
await page.goto('https://example.com/resources', { waitUntil: 'networkidle' });
await page.waitForTimeout(2000);  // let hydration finish

const allItems = new Map();

for (let p = 1; p <= 19; p++) {
  // Extract
  const items = await page.evaluate(() => {
    return Array.from(document.querySelectorAll('article')).map(a => ({
      name: a.querySelector('h3')?.textContent.trim() || '',
      dr: a.textContent.match(/DR[:\s]*(\d+)/i)?.[1] || null,
    }));
  });
  items.forEach(i => i.name && allItems.set(i.name, i));

  // Advance
  const nextBtn = await page.$('button[aria-label="Go to next page"]');
  if (!nextBtn || await nextBtn.evaluate(el => el.disabled)) break;
  await nextBtn.click();
  await page.waitForTimeout(2000);
}
```

## Key Tips

| Situation | Approach |
|-----------|----------|
| Client-rendered data changes per page | Click buttons, not URL params |
| Same 20 items on every page | Data isn't hydrating — increase `waitForTimeout` or check for loading spinners |
| Need total count | Look for `"numberOfItems":N` in JSON-LD schema in raw HTML |
| Need to intercept API | Use `page.on('response', ...)` with content-type filtering for JSON |
| Anti-bot detection | Set `userAgent` in `browser.newContext()` and realistic `viewport` |

## Quick Test: Is It SSR or CSR?

```bash
# Check raw HTML for real data
curl -s "https://example.com/resources" | grep -oP '"name":"[^"]+"' | head -5

# If this returns nothing useful but the browser shows data → CSR
```

