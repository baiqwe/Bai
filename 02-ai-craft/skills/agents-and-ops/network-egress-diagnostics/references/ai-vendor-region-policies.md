# AI vendor region policies — knowledge bank

Date-stamped. **Re-verify before relying on any of this** — these pages get revised and the
clauses below changed materially in the 2026 revision.

## Anthropic — Supported Regions Policy

- URL: `https://www.anthropic.com/legal/supported-regions`
- **Effective: 2026-11-12** (verified 2026-11-27)
- Covers: Claude.ai, Claude Code, Cowork, the API/developer platform, **and** models offered
  through cloud platforms and authorized resellers (so Bedrock/Vertex are in scope of the policy,
  not outside it).

### The three exclusion clauses (verbatim)

> Any country or region not listed is unsupported. This includes:
>
> 1. Use by persons while **physically located** in an unsupported region, including users and
>    personnel of otherwise supported entities.
> 2. Use by **entities incorporated or headquartered** in an unsupported region and their users or
>    personnel, **regardless of whether such individuals are physically located in a supported region**.
> 3. Use by entities that are **majority-owned or controlled, directly or indirectly**, by persons
>    or entities in unsupported regions, including use by their users or personnel, regardless of
>    whether such individuals are physically located in a supported region.

Clauses 2 and 3 are the strict ones: a supported-country IP and a foreign card do **not** cure a
China-domiciled individual or entity. This is stronger than the older IP-only framing — don't
recycle 2024-era advice about "just use a proxy".

### List status, verified by regex against the live page text

| entity | in the supported list? |
|---|---|
| China (mainland) | **No** |
| Hong Kong | **No** |
| Macau / Macao | **No** |
| Taiwan | **Yes** — listed separately |
| South Korea, Singapore, Japan, Vietnam, Thailand, Malaysia, Philippines, Indonesia, India | **Yes** |

Note `Ukraine` is listed with a territorial carve-out (Crimea, Donetsk, Kherson, Luhansk,
Zaporizhzhia excluded) — the list is not a clean country-level boolean.

### Re-verification recipe

```bash
# 1. fetch the page in a browser (curl is fine but the body is JS-rendered)
#    browser_navigate -> https://www.anthropic.com/legal/supported-regions
# 2. then in browser_console:
```

```js
(() => {
  const t = document.body.innerText;
  return {
    effective: (t.match(/Effective\s*\n?\s*([A-Z][a-z]{2} \d{1,2}, \d{4})/) || [])[1],
    hasChina: /(^|\n)China(\n|$)/.test(t),
    hasHK:    /Hong Kong/.test(t),
    hasMacau: /Macau|Macao/.test(t),
    hasTaiwan:/Taiwan/.test(t),
    clauses: t.slice(t.indexOf('Any country'), t.indexOf('Any country') + 900)
  };
})()
```

## Risk ranking for "will I get banned?"

Enforcement signals, most to least decisive (general across vendors, consistent with observed bans):

1. **Payment-card issuing country** — a mainland-CN card is the single strongest trigger.
2. **Phone country code** — `+86` verification.
3. **Account entity jurisdiction** — see clauses 2 & 3 above.
4. **Egress IP** — geo + reputation. Matters, but is the *weakest* of the four on its own.

So a risk answer built on "your IP is Korean" is answering the wrong question. Ask about the card
and the phone first.

## Legitimate alternatives to quote back

- **Cloud marketplace access** — AWS Bedrock / GCP Vertex AI, with a properly domiciled account in
  a supported region. Same model weights, cloud billing, no claude.ai bot-challenge fight. Best
  technical path but the entity clauses above still apply.
- **Authorized resellers** — named in the policy as in-scope; check the reseller's own region rules.
- Avoid recommending free proxy pools, account sharing, or multi-region IP hopping — these are
  exactly the patterns the risk engines are built to catch, and they convert "probabilistic risk"
  into "near-certain loss".

Never state or imply a guarantee. Say: technically this is a ToS violation, enforcement is
probabilistic, and here is the honest cost/benefit.

## Other vendors

- **OpenAI** — also does not serve mainland China / HK. Its ChatGPT-plan-based Codex OAuth and API
  key systems are separate risk surfaces from Anthropic's; a ban on one does not affect the other.
- **Google (Gemini)** — separate policy and separate detection stack again.
- Practical takeaway for multi-vendor setups: each vendor's account is an independent asset with
  independent risk. Don't assume a working setup on vendor A predicts anything about vendor B.

