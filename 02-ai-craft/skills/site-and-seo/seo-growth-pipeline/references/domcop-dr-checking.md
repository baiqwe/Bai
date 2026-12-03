# DomCop DR Monitoring via Curl

## Problem

Ahrefs' free Website Authority Checker does not expose DR data without an authenticated session. The page at `https://ahrefs.com/website-authority-checker/` returns only informational content about what Domain Rating is — not the actual DR value — when visited by an automated agent or unauthenticated user.

## Solution: DomCop OpenPageRank API


### Curl Command

```bash
curl -s "https://www.domcop.com/openpagerank/?…"
```

### Data Extraction

Two values available in the HTML:

1. **Google PageRank** (0-10): `PageRank of <span id="one_page_rank">N</span>`
2. **Open PageRank** (0-10, sometimes null): `Open PageRank: N.NN`

### Conversion to DR-like Scale

```javascript
const pr = parseInt(html.match(/PageRank of[^0-9]*([0-9]+)/i)[1]);  // 0-10
const opr = parseFloat(html.match(/Open PageRank[^0-9]*([0-9.]+)/i)?.[1]) || 0;
const dr = Math.min(100, Math.round(pr * 10 + opr));
```

### Full Node.js Function

```javascript
async function checkDR(websites) {
  const { execSync } = require('child_process');
  const results = [];
  for (const website of websites) {
    try {
      const cmd = `curl -s "https://www.domcop.com/openpagerank/?…"`;
      const html = execSync(cmd, {timeout:10000}).toString();
      const pr = parseInt(html.match(/PageRank of[^0-9]*([0-9]+)/i)?.[1]) || 0;
      const opr = parseFloat(html.match(/Open PageRank[^0-9]*([0-9.]+)/i)?.[1]) || 0;
      const dr = Math.min(100, Math.round(pr * 10 + opr));
      results.push({website, dr, pr, opr, source: "domcop"});
    } catch(e) {
      results.push({website, dr: 0, error: e.message});
    }
  }
  return results;
}
```

## Performance

- 7 domains checked in ~3-5s total (curl only, no browser)
- No API key needed
- No rate limiting observed

## Limitations

- Returns Google PageRank, not Ahrefs Domain Rating
- PR is 0-10 scale; conversion to 0-100 is approximate
- New domains (< 1 year) often show PR=0
- For real Ahrefs DR, user needs a paid Ahrefs API key or Ahrefs Webmaster Tools login

