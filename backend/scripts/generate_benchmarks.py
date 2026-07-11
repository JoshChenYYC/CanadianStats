"""Generate the deterministic runtime benchmark artifact from official raw sources."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent
sys.path.insert(0, str(BACKEND_ROOT))

from app.services.score_service import (  # noqa: E402
    INCOME_PERCENTILE_SOURCE_DIR,
    INCOME_SOURCE_PATH,
    RENT_SOURCE_PATH,
    RESILIENCE_SOURCE_PATH,
    ScoreService,
)

DEFAULT_OUTPUT = BACKEND_ROOT / "data" / "benchmarks.v1.json"

SOURCE_DEFINITIONS = [
    {
        "key": "income",
        "label": "Statistics Canada Income Explorer percentile cutpoints",
        "year": 2020,
        "role": "Primary income percentile benchmark",
        "path": INCOME_PERCENTILE_SOURCE_DIR.as_posix(),
        "confidence": "High",
        "official_url": "https://www12.statcan.gc.ca/census-recensement/2021/dp-pd/dv-vd/inc-rev/index-en.html",
    },
    {
        "key": "income_chart",
        "label": "Statistics Canada income by age and province",
        "year": 2024,
        "role": "Supplemental median-income chart benchmark",
        "path": INCOME_SOURCE_PATH.as_posix(),
        "confidence": "High",
        "official_url": "https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1110023901",
    },
    {
        "key": "rent",
        "label": "CMHC percentile rents for urban centres",
        "year": 2025,
        "role": "Province and metro median 1-bedroom rent benchmark",
        "path": RENT_SOURCE_PATH.as_posix(),
        "confidence": "Medium",
        "official_url": "https://www.cmhc-schl.gc.ca/professionals/housing-markets-data-and-research/housing-data/data-tables/rental-market/percentile-rents-urban-centres",
    },
    {
        "key": "asset_resilience",
        "label": "Statistics Canada asset resilience",
        "year": 2023,
        "role": "Provincial dashboard context; not a personal score input",
        "path": RESILIENCE_SOURCE_PATH.as_posix(),
        "confidence": "Medium",
        "official_url": "https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1110008301",
    },
]


def hash_path(path: Path) -> str:
    digest = hashlib.sha256()
    files = sorted(candidate for candidate in path.rglob("*") if candidate.is_file()) if path.is_dir() else [path]
    for file_path in files:
        digest.update(file_path.relative_to(path if path.is_dir() else path.parent).as_posix().encode("utf-8"))
        with file_path.open("rb") as source:
            for chunk in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(chunk)
    return digest.hexdigest()


def build_payload(sources_root: Path) -> dict[str, object]:
    service = ScoreService.from_raw_sources(sources_root)
    sources = []
    for definition in SOURCE_DEFINITIONS:
        source = dict(definition)
        source["sha256"] = hash_path(sources_root / str(definition["path"]))
        sources.append(source)

    return {
        "schema_version": 1,
        "benchmark_years": {"income_percentile": 2020, "income_chart": 2024, "rent": 2025, "asset_resilience": 2023},
        "sources": sources,
        "income_medians": service.income_benchmarks,
        "income_percentiles": service.income_percentile_benchmarks,
        "province_rents": service.rent_benchmarks,
        "metro_rents": service.metro_rent_benchmarks,
        "asset_resilience": service.resilience_benchmarks,
    }


def serialize(payload: dict[str, object]) -> str:
    return json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sources-dir", type=Path, default=REPO_ROOT / "sources")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--check", action="store_true", help="Fail if the committed artifact differs from regenerated data")
    args = parser.parse_args()

    rendered = serialize(build_payload(args.sources_dir.resolve()))
    if args.check:
        if not args.output.is_file() or args.output.read_text(encoding="utf-8") != rendered:
            print(f"Benchmark artifact is stale: {args.output}", file=sys.stderr)
            return 1
        print(f"Benchmark artifact is current: {args.output}")
        return 0

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(rendered, encoding="utf-8")
    print(f"Wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
