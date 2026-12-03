# Running a Hermes bot on an external ACP agent (the `copilot-acp` shim)

How to make a profile's "brain" an external coding-agent CLI that speaks the Zed **Agent
Client Protocol (ACP)** over stdio — e.g. Google Antigravity (`agy acp`), or any other ACP
server — instead of an OpenAI-compatible HTTP provider. Verified end-to-end with `agy`.

## How the shim works (so you can debug it)

`agent/copilot_acp_client.py` is an OpenAI-client-shaped facade. Per turn it:
1. spawns `[HERMES_COPILOT_ACP_COMMAND] + HERMES_COPILOT_ACP_ARGS` (via `_resolve_command` /
   `_resolve_args`; defaults `copilot` / `--acp --stdio`, overridable by `COPILOT_CLI_PATH`),
2. sends `initialize` (protocolVersion=1, fs read/write caps, clientInfo=hermes-agent),
3. `session/new` `{cwd, mcpServers:[]}` → reads `sessionId`,
4. `session/prompt` `{sessionId, prompt:[{type:text,text:<whole transcript>}]}`,
5. streams `session/update` notifications: `agent_message_chunk` → assistant text,
   `agent_thought_chunk` → reasoning,
6. auto-**denies** `session/request_permission`; serves `fs/read_text_file` /
   `fs/write_text_file` only within the session `cwd`.

Routing activates when `agent.provider == "copilot-acp"` **or** `base_url` starts with
`acp://copilot` (see `agent/agent_runtime_helpers.py`). The `copilot-acp` provider overlay in
`hermes_cli/providers.py` supplies `base_url_override="acp://copilot"`,
`auth_type="external_process"` — no API key needed.

## Step-by-step (agy as the worked example)

```bash
# 0. (once) install + log in the CLI.  See autonomous-ai-agents/references/antigravity.md
# 1. prove ACP compatibility BEFORE wiring anything:
python3 scripts/probe-acp-cli.py \
    --cmd "$HOME/.local/bin/agy" \
    --acp-args "acp --stdio --gemini-dir $HOME/.gemini" \
    --cwd /some/workdir
#    -> "RESULT: ACP-COMPATIBLE ✓" with the model's text, or a precise failure.

# 2. create a profile (inherit skills/personality/SOUL from a known-good one):
hermes profile create antigravity --clone-from default \
    --description "Antigravity (agy) via ACP: Gemini 4 / Claude Opus 4.6 / GPT-OSS"

# 3. repoint the model to the shim:
hermes -p antigravity config set model.provider copilot-acp
hermes -p antigravity config set model.default gemini-4-hydrogen-high   # a model *hint*

# 4. in profiles/<name>/.env add (the subprocess command/args):
#    HERMES_COPILOT_ACP_COMMAND=/abs/path/to/agy
#    HERMES_COPILOT_ACP_ARGS="acp --stdio --gemini-dir /abs/path/to/.gemini"
#    (keep a real provider's API key in .env too, as a fallback / for auxiliary calls.)

# 5. CLI smoke test (exercises the real shim, no Telegram needed):
hermes -p antigravity -z "reply in one line: who are you"
#    Success => the profile is ACP-powered.  "no final response produced" => debug (below).

# 6. wire the bot: set TELEGRAM_BOT_TOKEN / TELEGRAM_ALLOWED_USERS / TELEGRAM_HOME_CHANNEL
#    in the profile .env (reuse an idle bot's token by copying those 3 keys), then start:
hermes -p antigravity gateway run     # profile gateways run under s6-supervise here
```

## Debugging "no final response was produced"

`-z` swallows the real error. Bisect in this order:
1. `scripts/probe-acp-cli.py ...` — standalone (real HOME). If it fails → CLI not ready
   (not logged in / wrong args / protocol mismatch).
2. If the probe passes but the bot fails, instantiate the shim directly with the *profile's*
   `HERMES_HOME` to reproduce and see the exception:
   ```python
   import sys; sys.path.insert(0, "/opt/hermes")
   import os; os.environ["HERMES_HOME"]="/opt/data/profiles/<name>"; os.environ["HOME"]="/opt/data/home"
   from agent.copilot_acp_client import CopilotACPClient
   c = CopilotACPClient(acp_command="/abs/agy",
                        acp_args=["acp","--stdio","--gemini-dir","/abs/.gemini"],
                        acp_cwd="/work")
   print(c._create_chat_completion(model="gemini-4-hydrogen-high",
         messages=[{"role":"user","content":"hi"}], timeout=120).choices[0].message.content)
   ```
   The classic error is `session/new failed: Authentication required` — see next.

## The subprocess-HOME gotcha (the one that bites)

`_build_subprocess_env()` → `apply_subprocess_home_env()` sets the child's `HOME` to
`{HERMES_HOME}/home` in containers (mode `auto`). A CLI whose OAuth token lives under the
*default* profile's home (`/opt/data/home/.gemini/...`) then looks in
`/opt/data/profiles/<name>/home/.gemini/...` → token missing → `Authentication required`.
`HERMES_COPILOT_ACP_ARGS`. Don't try to fix it by copying token files around if a flag exists.

## Caveats to set expectations

- Permissions are denied and shell execution is blocked through ACP — the bot is great for
  chat + file read/write in `cwd`, not for autonomous command running.
- Whole-transcript replay each turn means no reliance on the CLI's own session store.
- `hermes status` shows the provider as **"GitHub Copilot ACP"** — cosmetic; the backend is
  your CLI.
- If you *reuse* an idle bot's token for this profile, keep the old profile's gateway **stopped**
  or two gateways will poll the same bot and steal each other's messages.

