# V2EX Cookie Injection (Netscape Format) — Working Example

Injected **2026-06-16** via Hermes `browser_console` on remote server. User **<V2EX_USERNAME>** exported cookies from their local browser.

## Cookie Block Provided by User

```netscape
# Netscape HTTP Cookie File
# https://curl.haxx.se/rfc/cookie_spec.html
# This is a generated file! Do not edit.

.v2ex.com TRUE / FALSE 1816185721 _ga <REDACTED_COOKIE>
www.v2ex.com FALSE / FALSE 1781680928 PB3_SESSION "<REDACTED_SESSION_COOKIE>"
.v2ex.com TRUE / FALSE 1789024928 A2 "<REDACTED_AUTH_COOKIE>"
www.v2ex.com FALSE / FALSE 0 V2EX_LANG zhcn
.v2ex.com TRUE / TRUE 1810629147 __gads <REDACTED_COOKIE>
.v2ex.com TRUE / TRUE 1810629147 __gpi <REDACTED_COOKIE>
.v2ex.com TRUE / TRUE 1792485147 __eoi <REDACTED_COOKIE>
www.v2ex.com FALSE / FALSE 1782459156 V2EX_TAB "<REDACTED_COOKIE>"
.v2ex.com TRUE / FALSE 1815836621 _ga_5RR9SH3ZV1 <REDACTED_COOKIE>
.v2ex.com TRUE / FALSE 1814972623 FCCDCF <REDACTED_COOKIE>
.v2ex.com TRUE / FALSE 1812812630 FCNEC <REDACTED_COOKIE>
.v2ex.com TRUE / FALSE 1781712121 _gid <REDACTED_COOKIE>
.v2ex.com TRUE / FALSE 1781625781 _gat 1
```

## Netscape Cookie Format

```
domain  include_subdomains(TRUE/FALSE)  path  secure(TRUE/FALSE)  expiry(unix_timestamp)  name  value
```

Key fields:
| Field | Example | Meaning |
|-------|---------|---------|
| domain | `.v2ex.com` | Leading `.` means wildcard for all subdomains |
| include_subdomains | `TRUE` | Cookie sent to subdomains |
| secure | `TRUE` | Cookie only sent over HTTPS |
| expiry | `0` | Session cookie (no persistence) |
| expiry | `1781680928` | Fixed expiry timestamp |

## Injection JavaScript

```javascript
// Delete existing cookies for the domain first
});

function setCookie(name, value, domain, path, secure, expiry) {
}

// Example: inject the critical auth cookies
```

## Critical Auth Cookies for V2EX

| Cookie | Domain | Purpose |
|--------|--------|---------|
| `PB3_SESSION` | `www.v2ex.com` | Session token (primary auth) |
| `A2` | `.v2ex.com` | Auth token (subdomain-wide) |
| `V2EX_LANG` | `www.v2ex.com` | Language preference (`zhcn`) |

Without `PB3_SESSION` + `A2`, the user shows as logged-out (only "Sign Up" / "Sign In" links visible).

## Verification

After injection → navigate again to `https://www.v2ex.com`:
- **Logged in:** Top nav shows `首页 | <username> | 记事本 | Planet | 设置 | 登出`
- **Logged out:** Top nav shows `Home | Sign Up | Sign In`

User **<V2EX_USERNAME>** confirmed working as of 2026-06-16.

