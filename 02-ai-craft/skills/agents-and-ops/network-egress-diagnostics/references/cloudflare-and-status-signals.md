# Cloudflare challenge & HTTP status signals — field notes

Condensed from a real diagnosis: a Tencent Cloud Seoul CVM asking "what IP am I on, will
Claude ban me as a Chinese account?" (2026-11).

## The measured facts

| probe | result |
|---|---|
| `ipinfo.io/json` | `43.128.141.122`, Seoul, `KR`, `AS132203 Tencent Building` |
| `cdn-cgi/trace` | `loc=KR`, `colo=ICN`, `warp=off`, `gateway=off` |
| RDAP APNIC | `country: KR`, `name: ACEVILLEPTELTD-SG`, contact `qcloud_net_duty@tencent.com` |
| `GET https://claude.ai` (curl, browser UA) | `403`, `cf-mitigated: challenge`, body `Just a moment...` |
| `GET https://api.anthropic.com/v1/models` | `401` |
| `GET https://anthropic.com` | `301` |
| Browser → `claude.ai/login` | Turnstile checkbox; clicked; title still `Just a moment...` at +10s and +20s, widget swapped to a `Troubleshoot` link |

**Conclusion drawn:** web app unusable from this exit (CF reputation), API path fine at the
network layer. Two different answers for one vendor — hence the "probe API and web separately" rule.

## Reading the RDAP registrant

The registrant name was a Singapore shell entity. The actual operator was only visible in the
technical contact email:

```
name:  ACEVILLEPTELTD-SG          <- tells you almost nothing
email: qcloud_net_duty@tencent.com <- this is Tencent Cloud
       abuse@tencent.com
```

`qcloud` = Tencent Cloud. Same pattern applies to other clouds under nominee entities — always
grep the RDAP JSON for email addresses and match against known cloud abuse domains.

## Cloudflare 403 taxonomy

| body / header | error code | cause | fixable by changing IP? |
|---|---|---|---|
| `Just a moment...` + `cf-mitigated: challenge` | managed challenge | bot score / IP reputation | yes — residential exit usually clears it |
| `error code: 1020` | firewall rule | ASN or IP range explicitly blocked | yes — different ASN |
| `error code: 1010` | browser integrity | UA / TLS / header fingerprint | maybe — real browser or patched fingerprint |
| `error code: 1015` | rate limited | too many requests | no — wait |
| `error code: 1009` | country blocked | geo block | yes — supported-country exit |
| 200 + "not available in your country" | none | app-level geo gate behind the edge | no — app-level only |

## The Turnstile loop

A challenge that looks like it's progressing but isn't:

```
snapshot @ t+0   : checkbox "Verify you are human"  [unchecked]
click
snapshot @ t+10  : checkbox gone, link "Troubleshoot" appears   <- failure signature
snapshot @ t+20  : title "Just a moment...", url unchanged, new Ray ID
```

If `document.title` is still `Just a moment...` after ~10s **and** a `Troubleshoot` link has
replaced the checkbox, the challenge will never clear for that IP. Don't keep clicking — report
the verdict and move on. A fresh Ray ID on each attempt confirms re-challenge rather than progress.

Passing challenge looks like: title changes to the real page title, URL proceeds to the target path.

## JS-rendered policy pages

`browser_navigate` to a legal/policy page may return a snapshot with only nav chrome and no body
text. The content is client-rendered. Reliable extraction:

```js
(() => { const t = document.body.innerText;
         const i = t.toLowerCase().indexOf('supported region');
         return t.slice(Math.max(0, i - 100), i + 3000); })()
```

Programmatic negative checks beat eyeballing a long list:

```js
({ hasChina: /(^|\n)China(\n|$)/.test(document.body.innerText),
   hasHK:    /Hong Kong/.test(document.body.innerText),
   hasMacau: /Macau|Macao/.test(document.body.innerText) })
```

