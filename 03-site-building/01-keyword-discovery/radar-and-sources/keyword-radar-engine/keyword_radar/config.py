"""Configuration and JSON seed loading."""

from dataclasses import dataclass
import json
import os
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parent.parent


@dataclass
class RadarConfig:
    db_path: Path
    seeds_path: Path
    output_dir: Path
    serper_api_key: str
    serpapi_key: str
    dataforseo_login: str
    dataforseo_password: str
    http_timeout: int = 15
    user_agent: str = "KeywordRadar/1.0"
    google_ads_client_id: str = ""
    google_ads_client_secret: str = ""
    google_ads_refresh_token: str = ""
    google_ads_oauth_json: Path | None = None
    google_ads_customer_id: str = ""
    google_ads_login_customer_id: str = ""
    google_ads_developer_token: str = ""
    ahrefs_api_key: str = ""
    google_sheets_id: str = ""
    google_sheets_token_path: Path | None = None


def _read_oauth_web_credentials(oauth_path: Path | None) -> tuple[str, str]:
    if oauth_path is None or not oauth_path.exists():
        return "", ""
    try:
        payload = json.loads(oauth_path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return "", ""
    if not isinstance(payload, dict):
        return "", ""
    web = payload.get("web") if isinstance(payload.get("web"), dict) else payload
    if not isinstance(web, dict):
        return "", ""
    return str(web.get("client_id") or "").strip(), str(web.get("client_secret") or "").strip()


def _read_token_file(token_path: Path | None) -> dict[str, str]:
    """Read Google Ads refresh_token (and optional metadata) from JSON, key=value, or raw token text."""
    out: dict[str, str] = {}
    if token_path is None or not token_path.exists():
        return out
    try:
        text = token_path.read_text(encoding="utf-8-sig").strip()
    except OSError:
        return out
    if not text:
        return out

    if text.startswith("{"):
        try:
            data = json.loads(text)
        except ValueError:
            data = None
        if isinstance(data, dict):
            for key in ("refresh_token", "GOOGLE_ADS_REFRESH_TOKEN", "token"):
                val = data.get(key)
                if isinstance(val, str) and val.strip():
                    out["refresh_token"] = val.strip()
                    break
            for src, dst in (
                ("customer_id", "customer_id"),
                ("GOOGLE_ADS_CUSTOMER_ID", "customer_id"),
                ("login_customer_id", "login_customer_id"),
                ("GOOGLE_ADS_LOGIN_CUSTOMER_ID", "login_customer_id"),
                ("developer_token", "developer_token"),
                ("GOOGLE_ADS_DEVELOPER_TOKEN", "developer_token"),
            ):
                val = data.get(src)
                if isinstance(val, str) and val.strip() and dst not in out:
                    out[dst] = val.strip()
            return out

    lines = [ln.strip() for ln in text.splitlines() if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) == 1 and "=" not in lines[0] and ":" not in lines[0]:
        out["refresh_token"] = lines[0].strip("\"' ")
        return out

    for ln in lines:
        if "=" in ln:
            k, v = ln.split("=", 1)
        elif ":" in ln:
            k, v = ln.split(":", 1)
        else:
            continue
        key_norm = k.strip().lower().removeprefix("google_ads_")
        val = v.strip().strip("\"' ")
        if key_norm in ("refresh_token", "token") and val and "refresh_token" not in out:
            out["refresh_token"] = val
        elif key_norm in ("customer_id", "login_customer_id", "developer_token") and val:
            out[key_norm] = val
    return out


def _find_first_existing(candidates: list[Path]) -> Path | None:
    for c in candidates:
        if c.exists() and c.is_file():
            return c
    return None


def load_config(
    env_path: str | Path | None = None, seeds_path: str | Path | None = None
) -> RadarConfig:
    path = Path(env_path) if env_path is not None else _ROOT / "config/.env"
    settings = {}
    if path.exists() or env_path is not None:
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip().removeprefix("export ").lstrip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]
            elif " #" in value:
                value = value.split(" #", 1)[0].rstrip()
            settings[key.strip()] = value
    settings.update(os.environ)

    def configured_path(key: str, default: str) -> Path:
        raw = Path(settings.get(key) or default).expanduser()
        return raw if raw.is_absolute() else _ROOT / raw

    config_dirs = [path.parent] if path.parent != (_ROOT / "config") else []
    config_dirs.append(_ROOT / "config")

    env_base_dirs = [path.parent.parent, path.parent, _ROOT] if env_path is not None else [_ROOT]

    def _resolve_relative(raw_rel: str) -> Path | None:
        cand = Path(raw_rel).expanduser()
        if cand.is_absolute():
            return cand if cand.exists() else None
        return _find_first_existing([base / cand for base in env_base_dirs])

    raw_oauth = settings.get("GOOGLE_ADS_OAUTH_JSON", "").strip()
    if raw_oauth:
        oauth_path: Path | None = _resolve_relative(raw_oauth) or (_ROOT / raw_oauth)
    else:
        oauth_candidates: list[Path] = []
        for cdir in config_dirs:
            oauth_candidates.append(cdir / "google_ads_oauth.json")
            if cdir.exists():
                oauth_candidates.extend(sorted(cdir.glob("client_secret*.json")))
        oauth_path = _find_first_existing(oauth_candidates)

    raw_token_file = settings.get("GOOGLE_ADS_TOKEN_FILE", "").strip()
    if raw_token_file:
        token_path: Path | None = _resolve_relative(raw_token_file) or (_ROOT / raw_token_file)
    else:
        tok_candidates: list[Path] = []
        for cdir in config_dirs:
            tok_candidates.extend([cdir / "google_ads.token", cdir / "google_ads_token.json"])
            if cdir.exists():
                tok_candidates.extend(sorted(cdir.glob("*.token")))
        token_path = _find_first_existing(tok_candidates)

    json_cid, json_csec = _read_oauth_web_credentials(oauth_path)
    tok_data = _read_token_file(token_path)
    ads_cid = settings.get("GOOGLE_ADS_CLIENT_ID", "").strip() or json_cid
    ads_csec = settings.get("GOOGLE_ADS_CLIENT_SECRET", "").strip() or json_csec
    ads_refresh = settings.get("GOOGLE_ADS_REFRESH_TOKEN", "").strip() or tok_data.get("refresh_token", "")
    ads_cid_num = (settings.get("GOOGLE_ADS_CUSTOMER_ID", "").strip() or tok_data.get("customer_id", "")).replace("-", "")
    ads_login_cid = (settings.get("GOOGLE_ADS_LOGIN_CUSTOMER_ID", "").strip() or tok_data.get("login_customer_id", "")).replace("-", "")
    ads_dev_token = settings.get("GOOGLE_ADS_DEVELOPER_TOKEN", "").strip() or tok_data.get("developer_token", "")

    raw_sheets_tok = settings.get("GOOGLE_SHEETS_TOKEN_FILE", "").strip()
    if raw_sheets_tok:
        sh_cand = Path(raw_sheets_tok).expanduser()
        sheets_token_path: Path | None = sh_cand if sh_cand.is_absolute() else _ROOT / sh_cand
    else:
        sheets_token_path = _find_first_existing([
            _ROOT / "config" / "google_sheets_token.json",
            Path("/opt/data/home/.orca/bots/bot/config/google_sheets_token.json"),
        ])

    return RadarConfig(
        db_path=configured_path("RADAR_DB_PATH", "data/keyword_radar.sqlite3"),
        seeds_path=Path(seeds_path).expanduser() if seeds_path is not None
        else configured_path("RADAR_SEEDS_PATH", "config/seeds.json"),
        output_dir=configured_path("RADAR_OUTPUT_DIR", "output"),
        serper_api_key=settings.get("SERPER_API_KEY", ""),
        serpapi_key=settings.get("SERPAPI_KEY", ""),
        dataforseo_login=settings.get("DATAFORSEO_LOGIN", ""),
        dataforseo_password=settings.get("DATAFORSEO_PASSWORD", ""),
        http_timeout=int(settings.get("RADAR_HTTP_TIMEOUT", "15")),
        user_agent=settings.get("RADAR_USER_AGENT", "KeywordRadar/1.0"),
        google_ads_client_id=ads_cid,
        google_ads_client_secret=ads_csec,
        google_ads_refresh_token=ads_refresh,
        google_ads_oauth_json=oauth_path,
        google_ads_customer_id=ads_cid_num,
        google_ads_login_customer_id=ads_login_cid,
        google_ads_developer_token=ads_dev_token,
        ahrefs_api_key=settings.get("AHREFS_API_KEY", "").strip(),
        google_sheets_id=settings.get("GOOGLE_SHEETS_ID", "").strip(),
        google_sheets_token_path=sheets_token_path,
    )


def load_seeds(seeds_path: str | Path) -> dict[str, Any]:
    path = Path(seeds_path)
    with path.open(encoding="utf-8-sig") as stream:
        seeds = json.load(stream)
    if not isinstance(seeds, dict):
        raise ValueError(f"Expected a JSON object in {path}")
    return seeds
