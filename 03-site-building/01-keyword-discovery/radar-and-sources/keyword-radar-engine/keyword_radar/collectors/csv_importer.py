"""Import keyword ideas and metrics from SEO CSV exports."""

import csv
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
import re

from ..models import RawSignal, SerpSnapshot, SiteType

_KEYWORD = ("keyword", "query", "term", "search term")
_VOLUME = ("volume", "search volume", "avg. monthly searches", "monthly searches")
_KD = ("kd", "keyword difficulty", "difficulty", "competition (indexed value)")
_CPC = ("cpc", "cpc (usd)", "top of page bid (high range)")
_NAVIGATIONAL = re.compile(r"\b(?:log[ -]?in|sign[ -]?in|official website|customer service)\b")
_MULTIPLIERS = {"": 1, "K": 1_000, "M": 1_000_000}


def _number(row: dict[str, str], columns: tuple[str, ...]) -> Decimal | None:
    for column in columns:
        text = row.get(column, "").strip().removeprefix("$").strip().replace(",", "")
        match = re.fullmatch(r"([0-9]+(?:\.[0-9]+)?|\.[0-9]+)\s*([KM]?)%?", text, re.IGNORECASE)
        if match:
            return Decimal(match[1]) * _MULTIPLIERS[match[2].upper()]
    return None


class CsvKeywordImporter:
    def import_file(
        self, csv_path: str | Path, site_type: SiteType | None = None, min_volume: int = 0,
        max_kd: float = 100.0, min_cpc: float = 0.0, exclude_navigational: bool = True,
        exclude_brands: set[str] | None = None,
    ) -> list[tuple[RawSignal, SerpSnapshot | None]]:
        brands = {" ".join(brand.casefold().split()) for brand in exclude_brands or () if brand.strip()}
        discovered_at = datetime.now(UTC).isoformat()
        imported = []
        with Path(csv_path).open(encoding="utf-8-sig", newline="") as file:
            for raw_row in csv.DictReader(file):
                row = {key.strip().casefold(): value or "" for key, value in raw_row.items() if key is not None}
                keyword = next((row[key].strip() for key in _KEYWORD if row.get(key, "").strip()), "")
                if not keyword:
                    continue
                normalized = " ".join(keyword.casefold().split())
                if exclude_navigational and (
                    _NAVIGATIONAL.search(normalized)
                    or any(normalized == brand or normalized.startswith(brand + " ") for brand in brands)
                ):
                    continue
                volume = _number(row, _VOLUME)
                difficulty = _number(row, _KD)
                cpc = _number(row, _CPC)
                vol = int(volume) if volume is not None else None
                kd = float(difficulty) if difficulty is not None else None
                cpc_usd = float(cpc) if cpc is not None else None
                if (vol or 0) < min_volume or (kd is not None and kd > max_kd) or (cpc_usd or 0) < min_cpc:
                    continue
                source_url = row.get("source_url") or row.get("landing page") or row.get("url", "")
                evidence = {k: row[k] for k in ("demand_evidence", "missing_feature_gap") if row.get(k)}
                source = "community_pain_point" if row.get("demand_evidence") else "csv_import"
                if source == "csv_import" and row.get("landing page"):
                    source = "competitor_landing_page"
                imported.append((
                    RawSignal(
                        keyword=keyword, source=source, source_url=source_url, site_type_hint=site_type,
                        discovered_at=discovered_at, raw_meta={"volume": vol, "kd": kd, "cpc": cpc_usd, **evidence},
                    ),
                    SerpSnapshot(
                        keyword=keyword, search_volume_us=vol, keyword_difficulty=kd,
                        cpc_usd=cpc_usd, provider="csv_import", fetched_at=discovered_at,
                    ) if source != "community_pain_point" or any(
                        value is not None for value in (vol, kd, cpc_usd)
                    ) else None,
                ))
        return imported
