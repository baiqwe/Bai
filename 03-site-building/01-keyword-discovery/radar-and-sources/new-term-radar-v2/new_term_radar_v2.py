#!/usr/bin/env python3
"""
New-Term Monitoring Radar V2 (Unified Engine Wrapper)

Delegates daily runs to the unified `keyword_radar.unified_runner.run_unified_system`
while preserving backward-compatible CLI flags (`--no-sync`, `--skip-blogs`) and
bot-side state/report directories.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys

BOT_HOME = Path.home() / ".orca/bots/bot"
STATE_PATH = BOT_HOME / "data" / "new_term_radar_v2" / "state.json"
REPORT_DIR = BOT_HOME / "reports" / "new_term_radar_v2"

_POINTER = BOT_HOME / "config/radar-root"
_CANDIDATE_REPOS = [
    Path(__file__).resolve().parents[1],
    Path(_POINTER.read_text().strip()) if _POINTER.exists() else None,
]
_CANDIDATE_ENVS = [
    Path(os.environ["KEYWORD_RADAR_ENV"])
    if os.environ.get("KEYWORD_RADAR_ENV")
    else None,
    Path(_POINTER.with_name("radar-env").read_text().strip())
    if _POINTER.with_name("radar-env").exists()
    else None,
]


def _resolve_repo() -> Path:
    for p in _CANDIDATE_REPOS:
        if p and (p / "keyword_radar" / "unified_runner.py").exists():
            return p
    raise RuntimeError("Could not locate unified keyword_radar repository.")


def _resolve_env(repo: Path) -> Path | None:
    for p in _CANDIDATE_ENVS:
        if p and p.exists():
            return p
    fallback = repo / "config" / ".env"
    return fallback if fallback.exists() else None


def attach_stream(bot, repo):
    """Optional observer, only for the existing incremental run."""
    try:
        import hashlib
        import importlib.util
        import json
        import re
        marker=bot/"config/radar-stream"
        if not marker.is_file() or marker.is_symlink():
            return
        tag=marker.read_text().strip()
        if not re.fullmatch("[0-9a-f]{16}",tag) or (bot/"config/radar-discovery").read_text().strip()!=tag:
            return
        folder=repo.parents[1]/"discovery-releases"/tag
        raw=(folder/"manifest.json").read_bytes()
        if hashlib.sha256(raw).hexdigest()[:16]!=tag:
            return
        manifest=json.loads(raw)
        path=folder/"tap.py"
        if (manifest["base"]!=str(repo) or path.is_symlink() or
            hashlib.sha256(path.read_bytes()).hexdigest()!=manifest["files"]["tap.py"]):
            return
        spec=importlib.util.spec_from_file_location("_radar_public_tap",path)
        tap=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tap)
        tap.install(bot,marker,tag)
    except Exception:
        return


def attach_daily(bot, repo):
    """Optional observer, only for the existing daily run."""
    try:
        import hashlib
        import importlib.util
        import json
        import re
        marker=bot/"config/radar-stream"
        if not marker.is_file() or marker.is_symlink():
            return
        tag=marker.read_text().strip()
        if not re.fullmatch("[0-9a-f]{16}",tag) or (bot/"config/radar-discovery").read_text().strip()!=tag:
            return
        folder=repo.parents[1]/"discovery-releases"/tag
        raw=(folder/"manifest.json").read_bytes()
        if hashlib.sha256(raw).hexdigest()[:16]!=tag:
            return
        manifest=json.loads(raw)
        path=folder/"relay.py"
        if (manifest["base"]!=str(repo) or path.is_symlink() or
            hashlib.sha256(path.read_bytes()).hexdigest()!=manifest["files"]["relay.py"]):
            return
        spec=importlib.util.spec_from_file_location("_radar_public_tap",path)
        tap=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tap)
        tap.install_daily(bot,marker,tag)
    except Exception:
        return


def main() -> int:
    ap = argparse.ArgumentParser(description="Unified New-Term Monitoring Radar V2")
    ap.add_argument("--no-sync", action="store_true", help="Skip Google Sheets sync.")
    ap.add_argument(
        "--skip-blogs", action="store_true", help="Skip backlink_pool channel."
    )
    ap.add_argument(
        "--channels", nargs="*", default=None, help="Run only specified channels."
    )
    ap.add_argument(
        "--skip-channels", nargs="*", default=None, help="Skip specified channels."
    )
    ap.add_argument(
        "--serp-top",
        type=int,
        default=5,
        help="Top N candidates for SerpAPI+DR final audit.",
    )
    ap.add_argument(
        "--emd-top", type=int, default=40, help="Top N candidates for 6-TLD EMD check."
    )
    ap.add_argument(
        "--libraries-only",
        action="store_true",
        help="Refresh public libraries without billing or changing Sheets",
    )
    ap.add_argument("--replay", help="Replay existing UTC date from archives")
    args = ap.parse_args()

    repo = _resolve_repo()
    if str(repo) not in sys.path:
        sys.path.insert(0, str(repo))

    from ops.libraries import main as sync, settings
    from ops.source_control import Sources

    if args.libraries_only:
        from ops.cycle_runner import main as cycle

        attach_stream(BOT_HOME, repo)
        cycle()
        return 0
    from ops.cycle_runner import lock
    from ops.capacity import monitor, preflight

    with lock():
        preflight()
        try:
            if args.replay:
                sync(["--replay", args.replay])
                return 0
            import time
            started = time.time()
            attach_daily(BOT_HOME, repo)
            result = _daily(args, repo, sync, settings, Sources, monitor)
        finally:
            monitor.check(force=True)

    if result == 0:
        after_success(BOT_HOME, repo, started)
    return result


def after_success(bot, repo, started):
    """Run outside cycle.lock. None of the sidecar's failures affect the parent."""
    try:
        import os
        import subprocess
        import sys
        from pathlib import Path
        from ops import resources

        marker = bot / "config/radar-discovery"
        if not marker.is_file() or marker.is_symlink():
            return
        name = marker.read_text().strip()
        if len(name) != 16 or set(name) - set("0123456789abcdef"):
            return
        runner = repo.parents[1] / "discovery-releases" / name / "run.py"
        if not runner.is_file() or resources.check(repo, 128 << 20):
            return
        if (resources.available() or 0) < 1152 << 20:
            return
        subprocess.run(
            ["/usr/bin/ionice", "-c3", "/usr/bin/nice", "-n", "19",
             sys.executable, "-I", "-B", str(runner), "--after", str(started)],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            env={"HOME": os.fspath(Path.home()), "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"},
            timeout=30, close_fds=True, check=False,
        )
    except Exception:
        return


def _daily(args, repo, sync, settings, Sources, monitor):
    from ops import archive
    from ops.local_review import append_review
    from ops.libraries import now

    archive.start("daily-" + now()[:10])
    archive.archive_inputs(BOT_HOME, now()[:10])
    rules = settings()
    sources = Sources(rules)
    sources.install()
    from keyword_radar.config import load_config
    from keyword_radar.unified_runner import run_unified_system

    env_path = _resolve_env(repo)
    cfg = load_config(env_path=env_path)
    cfg.serper_api_key = cfg.dataforseo_login = cfg.dataforseo_password = (
        cfg.ahrefs_api_key
    ) = ""
    cfg.db_path = BOT_HOME / "data" / "new_term_radar_v2" / "keyword_radar.sqlite3"
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)

    skip_list = list(args.skip_channels or [])
    if args.skip_blogs and "backlink_pool" not in skip_list:
        skip_list.append("backlink_pool")

    skip_list.extend(
        k[8:]
        for k, v in rules.items()
        if k.startswith("channel:") and v.get("enabled") is False
    )
    res = run_unified_system(
        cfg,
        channels=args.channels,
        channel_options=sources.options,
        capacity_check=monitor.check,
        save_evidence=archive.daily_evidence,
        local_review=append_review,
        skip_channels=skip_list or None,
        serp_top=min(5, args.serp_top),
        emd_top=min(40, args.emd_top),
        no_sync=args.no_sync,
        output_dir=REPORT_DIR,
        state_path=STATE_PATH,
    )
    print(
        f"DONE | channels={res['channels_run']} raw={res['raw_total']} clean={res['clean_total']} "
        f"ads_vol={res['ads_with_volume']} vacuum={res['vacuum_terms']} serp={res['serp_audited']} "
        f"sheet_synced={res['sheet_sync'].get('synced')}"
    )
    print(f"MD:  {res['artifacts']['markdown']}")
    print(f"CSV: {res['artifacts']['channels_csv']}")
    sync(["--daily", res["artifacts"]["json"]], list(sources.logs.values()))
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(_resolve_repo()))
    from ops.capacity import guarded

    raise SystemExit(guarded(main))
