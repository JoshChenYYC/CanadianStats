"""Validate that the committed runtime artifact is complete and loadable."""

from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from app.services.score_service import PROVINCES, REQUIRED_INCOME_AGE_BANDS, ScoreService  # noqa: E402


def main() -> int:
    artifact_path = BACKEND_ROOT / "data" / "benchmarks.v1.json"
    payload = json.loads(artifact_path.read_text(encoding="utf-8"))
    service = ScoreService()

    if payload.get("schema_version") != 1:
        raise ValueError("Expected benchmark schema version 1")
    if list(service.income_benchmarks) != sorted(PROVINCES):
        raise ValueError("Income artifact must contain all provinces in deterministic order")
    for province in PROVINCES:
        if set(service.income_benchmarks[province]) != set(REQUIRED_INCOME_AGE_BANDS):
            raise ValueError(f"Income age bands are incomplete for {province}")
        if province not in service.rent_benchmarks or province not in service.resilience_benchmarks:
            raise ValueError(f"Rent or resilience benchmark missing for {province}")

    for age_band, provinces in service.income_percentile_benchmarks.items():
        for province, values in provinces.items():
            cutpoints = values["percentiles"]
            ordered = [cutpoints[key] for key in ("p10", "p25", "p50", "p75", "p90", "p95", "p96", "p97", "p98", "p99")]
            if any(not math.isfinite(float(value)) for value in ordered) or ordered != sorted(ordered):
                raise ValueError(f"Invalid percentile cutpoints for {age_band}, {province}")

    if len(service.source_metadata) != 4:
        raise ValueError("Artifact must describe exactly four active sources")
    for source in service.source_metadata:
        if not re.fullmatch(r"[0-9a-f]{64}", source["sha256"]):
            raise ValueError(f"Invalid SHA-256 for {source['key']}")
        if not str(source["official_url"]).startswith("https://"):
            raise ValueError(f"Invalid official URL for {source['key']}")

    print(f"Validated {artifact_path} ({artifact_path.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
