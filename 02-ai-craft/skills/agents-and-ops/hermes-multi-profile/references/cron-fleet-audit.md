# Auditing a Running Cron Fleet (what are these bots actually doing?)

Use when the user asks "summarize every scheme the bots are running", "what automations do I have", or "why is job X not delivering". The goal is a per-bot inventory **plus** an honest account of each job's implementation — not just a name list.

## 1. Enumerate jobs across all profiles

Each profile stores its jobs at `/opt/data/profiles/<name>/cron/jobs.json` (or `~/.hermes/profiles/<name>/cron/`). Loop them and dump the fields that matter:

```python
import json, glob
for f in sorted(glob.glob('/opt/data/profiles/*/cron/jobs.json')):
    prof = f.split('/profiles/')[1].split('/')[0]
    for j in json.load(open(f)).get('jobs', []):
        print(prof, j.get('id'), j.get('name'), j.get('schedule'))
        print('  enabled=', j.get('enabled'), 'no_agent=', j.get('no_agent'),
              'script=', j.get('script'), 'skills=', j.get('skills'),
              'toolsets=', j.get('enabled_toolsets'), 'deliver=', j.get('deliver'))
        print('  last_status=', j.get('last_status'))
        print('  prompt=', (j.get('prompt') or '')[:3000])
```

`prompt` is the real spec for agent-mode jobs; for `no_agent=true` jobs the prompt is usually empty and `script` is the whole job. Don't stop at the names — the prompt is where the data sources and method live.

## 2. Resolve and read each script

`script` is often relative (e.g. `sitemap_monitor/sitemap_monitor.py`, `daily_backlink.sh`) and resolves under the profile's scripts dir, **not** cwd. A path that looks missing may exist in several places:

```bash
find /opt/data -name "sitemap_monitor*.py" -not -path "*/node_modules/*"
```


## 3. `last_status: error` does NOT mean the job failed

This is the single most misleading field. Jobs routinely show `error` while their report was fully generated and written to disk. The error is at the *LLM analysis / delivery* step, after the work is done.

Check the real cause in the cron session dumps:

```python
import json, glob
for f in sorted(glob.glob('profiles/<p>/sessions/request_dump_cron_*.json'))[-1:]:
    d = json.load(open(f))
    print(d.get('reason'), (d.get('error') or {}).get('message'))
```

Observed causes, all of which leave the report intact on disk:

| error | meaning | verdict |
|---|---|---|
| `402 Insufficient Balance` | provider account out of credit | pipeline fine, billing problem |
| `503 Service is too busy` | upstream overload, retries exhausted | transient; rerun |
| `max_retries_exhausted` / `Broken pipe` | network/read failure | transient |
| `Script timed out after 120s` | `no_agent` script exceeded default timeout | **real bug** — long jobs need a larger timeout |
| full report text as the error message | agent hit tool-call/context limit on its final turn | work done, delivery clipped |

Then confirm actual execution by mtime of the newest output file:

```bash
ls -lt /opt/data/profiles/*/cron/output/*/ | head
```

If a report file from today exists and is complete, say "ran successfully, delivery step failed" — never "this job is broken".

## 4. Report shape

1. **Table grouped by bot**: `# | bot | scheme | time (UTC) | status` — one line per job.
2. **Per-scheme implementation block**: data source → technique → word/seed library → anti-blocking method → output path → today's numbers. Group schemes that share a technique (e.g. "three Sitemap monitors, same diff logic, different site counts") instead of repeating the same paragraph.
3. **Problems table** with impact and a concrete recommendation each. Flag specifically:
   - duplicate coverage (multiple jobs doing the same crawl on different site lists → wasted tokens),
   - missing API keys silently disabling signals (check `run_daily.sh`-style skip lists for `if [ -z "$KEY" ]` branches),
   - timeout failures on legitimate long jobs,
   - dead/empty directories from abandoned experiments.
4. **Offer next actions**, not just findings.

## Pitfalls

- **Don't infer implementation from the job name.** Two jobs called "Sitemap Monitor" can be different code with different site counts.
- **`enabled: true` ≠ running.** Verify the gateway process exists (`ps aux | grep "hermes -p <profile>"`) and that there is today's output.
- **Count discrepancies are usually dedupe, not API drift.** If a computed subset is smaller than the API's `total`, suspect your merge/join before blaming the source.

