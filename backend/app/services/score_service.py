import csv
import json
import math
import unicodedata
import zipfile
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from typing import Dict, List
from xml.etree import ElementTree as ET

from app.core.config import settings
from app.models.score import (
    ScoreBenchmarkProvince,
    ScoreBenchmarksResponse,
    ScoreHighlights,
    ScoreMetric,
    ScoreRequest,
    ScoreResponse,
    ScoreSource,
    ScoreSourcesResponse,
)


INCOME_SOURCE_PATH = Path("2024") / "statcan-income-by-age-province-11100239" / "11100239.csv"
INCOME_PERCENTILE_SOURCE_DIR = Path("2021") / "statcan-income-explorer-98-505-X2021002"
RESILIENCE_SOURCE_PATH = Path("2023") / "statcan-asset-resilience-by-province-11100083" / "11100083.csv"
RENT_SOURCE_PATH = Path("2025") / "cmhc-percentile-rents-urban-centres-2025.xlsx"
RENT_WORKSHEET_NAME = "Pooled CA"
RENT_METRO_WORKSHEET_NAME = "Met Areas"
RENT_ONE_BEDROOM_HEADER_COLUMN = 26
RENT_ONE_BEDROOM_MEDIAN_COLUMN = 28
METRO_ONE_BEDROOM_HEADER_COLUMN = 12
METRO_ONE_BEDROOM_MEDIAN_COLUMN = 14
MAX_LIQUID_MONTHS_OF_RENT = 6.0

XLSX_MAIN_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
XLSX_OFFICE_REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
XLSX_PACKAGE_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
XLSX_NS = {
    "a": XLSX_MAIN_NS,
    "r": XLSX_OFFICE_REL_NS,
    "rel": XLSX_PACKAGE_REL_NS,
}

PROVINCES = [
    "Newfoundland and Labrador",
    "Prince Edward Island",
    "Nova Scotia",
    "New Brunswick",
    "Quebec",
    "Ontario",
    "Manitoba",
    "Saskatchewan",
    "Alberta",
    "British Columbia",
]

AGE_BANDS = {
    range(20, 25): "15 to 24 years",
    range(25, 35): "25 to 34 years",
    range(35, 41): "35 to 44 years",
}
REQUIRED_INCOME_AGE_BANDS = tuple(dict.fromkeys(AGE_BANDS.values()))
INCOME_PERCENTILE_BANDS = {
    range(20, 25): ("20 to 24 years", "income-canada-age-20-24.json"),
    range(25, 30): ("25 to 29 years", "income-canada-age-25-29.json"),
    range(30, 35): ("30 to 34 years", "income-canada-age-30-34.json"),
    range(35, 40): ("35 to 39 years", "income-canada-age-35-39.json"),
    range(40, 41): ("40 to 44 years", "income-canada-age-40-44.json"),
}
PROVINCE_CODES = {
    "Newfoundland and Labrador": "NL",
    "Prince Edward Island": "PE",
    "Nova Scotia": "NS",
    "New Brunswick": "NB",
    "Quebec": "QC",
    "Ontario": "ON",
    "Manitoba": "MB",
    "Saskatchewan": "SK",
    "Alberta": "AB",
    "British Columbia": "BC",
}
INCOME_PERCENTILE_YEAR = 2020
INCOME_PERCENTILE_SOURCE_LABEL = "Employment income"
BENCHMARK_CAVEATS = [
    "Income medians are individual employment income, not household income or take-home pay.",
    "Rent uses CMHC 2025 median 1-bedroom benchmarks and may not match a specific building, lease, or neighbourhood.",
    "Asset resilience is a provincial context percentage, not a direct savings-dollar threshold.",
    "Source years differ because the strongest available datasets are not all published on the same cycle.",
]


class BenchmarkLoadError(RuntimeError):
    """Raised when benchmark source files cannot be loaded safely."""


class ScoreService:
    def __init__(self) -> None:
        try:
            self.sources_root = self._resolve_sources_root()

            self.income_benchmarks = self._load_income_benchmarks(self._required_source_path(INCOME_SOURCE_PATH))
            self.income_percentile_benchmarks = self._load_income_percentile_benchmarks(
                self.sources_root / INCOME_PERCENTILE_SOURCE_DIR
            )
            self.resilience_benchmarks = self._load_resilience_benchmarks(
                self._required_source_path(RESILIENCE_SOURCE_PATH)
            )
            self.rent_benchmarks = self._load_rent_benchmarks(self._required_source_path(RENT_SOURCE_PATH))
            self.metro_rent_benchmarks = self._load_metro_rent_benchmarks(self._required_source_path(RENT_SOURCE_PATH))
            self._validate_benchmarks()
        except (FileNotFoundError, KeyError, ValueError, zipfile.BadZipFile, ET.ParseError) as exc:
            raise BenchmarkLoadError(f"Unable to load score benchmark data: {exc}") from exc

    def calculate_score(self, request: ScoreRequest) -> ScoreResponse:
        age_band = self._get_age_band(request.age)
        income_percentile_age_band = self._get_income_percentile_age_band(request.age)
        income_benchmark = self.income_benchmarks[request.province][age_band]
        income_percentile_context = self.income_percentile_benchmarks[income_percentile_age_band][request.province]
        rent_benchmark, rent_benchmark_label = self._resolve_rent_benchmark(
            province=request.province,
            metro_area=request.metro_area,
        )
        resilience_rate = self.resilience_benchmarks[request.province]

        rent_burden = request.monthly_rent / max(request.annual_income / 12, 1)
        rent_ratio = request.monthly_rent / max(rent_benchmark, 1)
        liquid_months_of_rent = self._calculate_liquid_months_of_rent(
            savings=request.savings,
            monthly_rent=request.monthly_rent,
        )
        debt_to_income = request.total_debt / max(request.annual_income, 1)
        net_liquid_position = request.savings - request.total_debt
        net_liquid_months_of_rent = self._calculate_net_liquid_months_of_rent(
            net_liquid_position=net_liquid_position,
            monthly_rent=request.monthly_rent,
        )

        income_score = self._calculate_income_percentile(
            annual_income=request.annual_income,
            percentiles=income_percentile_context["percentiles"],
        )
        burden_score = self._calculate_rent_burden_score(rent_burden)
        market_rent_score = self._calculate_market_rent_score(rent_ratio)
        rent_score = (
            60.0
            if request.monthly_rent == 0
            else self._clamp((burden_score * 0.8) + (market_rent_score * 0.2), 0, 100)
        )
        runway_score = self._clamp(liquid_months_of_rent * 17, 0, 100)
        debt_score = self._clamp(100 - (debt_to_income * 55), 0, 100)
        net_liquid_score = self._clamp(50 + (net_liquid_months_of_rent * 12), 0, 100)
        cushion_score = self._clamp(
            (runway_score * 0.35) + (debt_score * 0.30) + (net_liquid_score * 0.35),
            0,
            100,
        )

        overall_score = round((income_score * 0.45) + (rent_score * 0.35) + (cushion_score * 0.20), 1)
        percentile_estimate = max(1, min(99, round(overall_score)))
        cooked_tier = self._tier_for_score(overall_score)
        roast_line = self._build_roast_line(
            overall_score=overall_score,
            income_score=income_score,
            rent_score=rent_score,
            cushion_score=cushion_score,
            rent_burden=rent_burden,
            debt_to_income=debt_to_income,
        )

        metrics = [
            ScoreMetric(
                label="Income",
                score=round(income_score, 1),
                status=self._status_for_score(income_score),
                summary=(
                    f"About the {round(income_score)}th percentile for {INCOME_PERCENTILE_SOURCE_LABEL.lower()} "
                    f"in {request.province}, ages {income_percentile_age_band.replace(' years', '')}, "
                    f"using {INCOME_PERCENTILE_YEAR} Census data."
                ),
                kind="percentile",
                display_label="income percentile",
            ),
            ScoreMetric(
                label="Rent Pain",
                score=round(rent_score, 1),
                status="No Rent" if request.monthly_rent == 0 else self._status_for_score(rent_score),
                summary=self._build_rent_summary(
                    monthly_rent=request.monthly_rent,
                    rent_burden=rent_burden,
                    rent_ratio=rent_ratio,
                    rent_benchmark_label=rent_benchmark_label,
                ),
                kind="score",
                display_label="pressure score",
            ),
            ScoreMetric(
                label="Cushion",
                score=round(cushion_score, 1),
                status=self._status_for_score(cushion_score),
                summary=self._build_cushion_summary(
                    liquid_months_of_rent=liquid_months_of_rent,
                    monthly_rent=request.monthly_rent,
                    net_liquid_position=net_liquid_position,
                ),
                kind="score",
                display_label="resilience score",
            ),
        ]

        notes = [
            "Overall percentile is still a blended estimate across income, rent, and cushion. Only the Income section uses direct Census percentile cutpoints.",
            f"Income uses 2021 Census Income Explorer cutpoints for {INCOME_PERCENTILE_SOURCE_LABEL.lower()}, {request.province}, ages {income_percentile_age_band.replace(' years', '')}, income year {INCOME_PERCENTILE_YEAR}.",
            f"Rent uses a 2025 CMHC median 1-bedroom benchmark for {rent_benchmark_label} when available, otherwise the province fallback.",
            f"Asset resilience context comes from 2023 Statistics Canada data; {request.province} sits at {resilience_rate:.1f}% for people aged 18 to 64 being resilient for at least three months.",
        ]

        return ScoreResponse(
            percentile_estimate=percentile_estimate,
            cooked_tier=cooked_tier,
            roast_line=roast_line,
            overall_score=overall_score,
            confidence="Medium",
            metrics=metrics,
            highlights=ScoreHighlights(
                age_band=age_band,
                income_benchmark=round(income_benchmark, 0),
                income_percentile_age_band=income_percentile_age_band,
                income_percentile_geography=request.province,
                income_percentile_income_source=INCOME_PERCENTILE_SOURCE_LABEL,
                income_percentile_year=INCOME_PERCENTILE_YEAR,
                rent_benchmark=round(rent_benchmark, 0),
                rent_benchmark_label=rent_benchmark_label,
                province_resilience_rate=round(resilience_rate, 1),
                rent_burden=round(rent_burden, 3),
                liquid_months_of_rent=round(liquid_months_of_rent, 1),
                net_liquid_position=round(net_liquid_position, 0),
            ),
            notes=notes,
            benchmark_years={"income": INCOME_PERCENTILE_YEAR, "rent": 2025, "asset_resilience": 2023},
        )

    def get_sources(self) -> ScoreSourcesResponse:
        return ScoreSourcesResponse(
            sources_root=str(self.sources_root),
            sources=[
                ScoreSource(
                    key="income",
                    label="Statistics Canada Income Explorer percentile cutpoints",
                    year=INCOME_PERCENTILE_YEAR,
                    role="Primary income percentile benchmark",
                    path=INCOME_PERCENTILE_SOURCE_DIR.as_posix(),
                    confidence="High",
                ),
                ScoreSource(
                    key="income_chart",
                    label="Statistics Canada income by age and province",
                    year=2024,
                    role="Supplemental median-income chart benchmark",
                    path=INCOME_SOURCE_PATH.as_posix(),
                    confidence="High",
                ),
                ScoreSource(
                    key="rent",
                    label="CMHC percentile rents for urban centres",
                    year=2025,
                    role="Primary province-level median 1-bedroom rent benchmark",
                    path=RENT_SOURCE_PATH.as_posix(),
                    confidence="Medium",
                ),
                ScoreSource(
                    key="asset_resilience",
                    label="Statistics Canada asset resilience",
                    year=2023,
                    role="Savings and cushion context",
                    path=RESILIENCE_SOURCE_PATH.as_posix(),
                    confidence="Medium",
                ),
            ],
        )

    def get_benchmarks(self) -> ScoreBenchmarksResponse:
        return ScoreBenchmarksResponse(
            age_bands=list(REQUIRED_INCOME_AGE_BANDS),
            benchmark_years={"income": 2024, "rent": 2025, "asset_resilience": 2023},
            provinces=[
                ScoreBenchmarkProvince(
                    province=province,
                    code=PROVINCE_CODES[province],
                    income_medians={
                        age_band: round(self.income_benchmarks[province][age_band], 0)
                        for age_band in REQUIRED_INCOME_AGE_BANDS
                    },
                    rent_median_one_bedroom=round(self.rent_benchmarks[province], 0),
                    metro_rent_medians={
                        metro_area: round(rent, 0)
                        for metro_area, rent in sorted(self.metro_rent_benchmarks.get(province, {}).items())
                    },
                    asset_resilience_rate=round(self.resilience_benchmarks[province], 1),
                    metro_count=len(self.metro_rent_benchmarks.get(province, {})),
                )
                for province in PROVINCES
            ],
            sources=self.get_sources().sources,
            caveats=BENCHMARK_CAVEATS,
        )

    def get_rent_locations(self) -> Dict[str, List[str]]:
        return {
            province: sorted(self.metro_rent_benchmarks.get(province, {}))
            for province in PROVINCES
        }

    def _load_income_percentile_benchmarks(self, path: Path) -> Dict[str, Dict[str, Dict[str, object]]]:
        benchmarks: Dict[str, Dict[str, Dict[str, object]]] = defaultdict(dict)

        for _, (age_band, filename) in INCOME_PERCENTILE_BANDS.items():
            file_path = path / filename
            if not file_path.is_file():
                raise FileNotFoundError(f"Required income percentile source not found: {file_path}")

            with file_path.open(encoding="utf-8") as file:
                payload = json.load(file)

            regions = payload.get("regions", {})
            for province, code in PROVINCE_CODES.items():
                region = regions.get(code)
                if not isinstance(region, dict):
                    raise ValueError(f"Missing income percentile region {code!r} in {file_path}")

                raw_percentiles = region.get("percentiles")
                if not isinstance(raw_percentiles, dict):
                    raise ValueError(f"Missing income percentile cutpoints for {code!r} in {file_path}")

                percentiles = {
                    key: self._safe_float(value)
                    for key, value in raw_percentiles.items()
                }

                if any(value is None for value in percentiles.values()):
                    raise ValueError(f"Invalid income percentile cutpoint in {file_path} for {code!r}")

                median = self._safe_float(region.get("median", ""))
                average = self._safe_float(region.get("average", ""))
                if median is None or average is None:
                    raise ValueError(f"Invalid income percentile summary values in {file_path} for {code!r}")

                benchmarks[age_band][province] = {
                    "geography": str(region.get("name", province)),
                    "median": median,
                    "average": average,
                    "percentiles": percentiles,
                }

        return benchmarks

    def _resolve_sources_root(self) -> Path:
        candidates = []
        if settings.BENCHMARK_SOURCES_DIR:
            candidates.append(Path(settings.BENCHMARK_SOURCES_DIR))

        project_root = Path(__file__).resolve().parents[3]
        candidates.extend([project_root / "sources", Path("/sources")])

        for candidate in candidates:
            if candidate.exists():
                return candidate

        checked = ", ".join(str(candidate) for candidate in candidates)
        raise FileNotFoundError(f"Benchmark sources directory not found. Checked: {checked}")

    def _required_source_path(self, relative_path: Path) -> Path:
        path = self.sources_root / relative_path
        if not path.is_file():
            raise FileNotFoundError(f"Required benchmark source not found: {path}")
        return path

    def _load_income_benchmarks(self, path: Path) -> Dict[str, Dict[str, float]]:
        benchmarks: Dict[str, Dict[str, float]] = defaultdict(dict)
        required_columns = {
            "REF_DATE",
            "GEO",
            "Age group",
            "Gender",
            "Income source",
            "Statistics",
            "VALUE",
        }
        with path.open(newline="", encoding="utf-8-sig") as file:
            reader = csv.DictReader(file)
            self._require_csv_columns(path, reader.fieldnames, required_columns)
            for row in reader:
                if (
                    row.get("REF_DATE") == "2024"
                    and row.get("GEO") in PROVINCES
                    and row.get("Age group") in REQUIRED_INCOME_AGE_BANDS
                    and row.get("Gender") == "Total - Gender"
                    and row.get("Income source") == "Employment income"
                    and row.get("Statistics") == "Median income (excluding zeros)"
                ):
                    value = self._safe_float(row.get("VALUE", ""))
                    if value is None:
                        raise ValueError(
                            f"Invalid income benchmark value in {path}: "
                            f"province={row.get('GEO')!r}, age_band={row.get('Age group')!r}, value={row.get('VALUE')!r}"
                        )
                    benchmarks[row["GEO"]][row["Age group"]] = value
        return benchmarks

    def _load_resilience_benchmarks(self, path: Path) -> Dict[str, float]:
        benchmarks = {}
        required_columns = {
            "REF_DATE",
            "GEO",
            "Age group and family type",
            "Income measure",
            "Statistics",
            "Confidence intervals",
            "VALUE",
        }
        with path.open(newline="", encoding="utf-8-sig") as file:
            reader = csv.DictReader(file)
            self._require_csv_columns(path, reader.fieldnames, required_columns)
            for row in reader:
                if (
                    row.get("REF_DATE") == "2023"
                    and row.get("GEO") in PROVINCES
                    and row.get("Age group and family type") == "Persons 18 to 64 years old"
                    and row.get("Income measure") == "National after-tax low income measure (LIM-AT)"
                    and row.get("Statistics") == "Persons who are asset resilient for at least three months"
                    and row.get("Confidence intervals") == "Estimate"
                ):
                    value = self._safe_float(row.get("VALUE", ""))
                    if value is None:
                        raise ValueError(
                            f"Invalid resilience benchmark value in {path}: "
                            f"province={row.get('GEO')!r}, value={row.get('VALUE')!r}"
                        )
                    benchmarks[row["GEO"]] = value
        return benchmarks

    def _load_rent_benchmarks(self, path: Path) -> Dict[str, float]:
        rows = self._read_xlsx_rows(path, RENT_WORKSHEET_NAME)
        self._validate_rent_sheet_headers(
            path=path,
            rows=rows,
            worksheet_name=RENT_WORKSHEET_NAME,
            one_bedroom_header_column=RENT_ONE_BEDROOM_HEADER_COLUMN,
            one_bedroom_median_column=RENT_ONE_BEDROOM_MEDIAN_COLUMN,
        )

        benchmarks = {}
        for row in rows:
            province = str(row.get(1, "")).strip()
            if province in PROVINCES:
                median_one_bedroom = self._safe_float(row.get(RENT_ONE_BEDROOM_MEDIAN_COLUMN, ""))
                if median_one_bedroom is None:
                    raise ValueError(
                        f"Invalid CMHC median 1-bedroom rent in {path}: "
                        f"province={province!r}, value={row.get(RENT_ONE_BEDROOM_MEDIAN_COLUMN)!r}"
                    )
                benchmarks[province] = median_one_bedroom
        return benchmarks

    def _load_metro_rent_benchmarks(self, path: Path) -> Dict[str, Dict[str, float]]:
        rows = self._read_xlsx_rows(path, RENT_METRO_WORKSHEET_NAME)
        self._validate_rent_sheet_headers(
            path=path,
            rows=rows,
            worksheet_name=RENT_METRO_WORKSHEET_NAME,
            one_bedroom_header_column=METRO_ONE_BEDROOM_HEADER_COLUMN,
            one_bedroom_median_column=METRO_ONE_BEDROOM_MEDIAN_COLUMN,
        )

        benchmarks: Dict[str, Dict[str, float]] = defaultdict(dict)
        for row in rows:
            province = str(row.get(1, "")).strip()
            metro_area = str(row.get(2, "")).strip()
            zone = str(row.get(3, "")).strip()
            if province not in PROVINCES or not metro_area:
                continue

            if zone not in {"Total", "--"}:
                continue

            median_one_bedroom = self._safe_float(row.get(METRO_ONE_BEDROOM_MEDIAN_COLUMN, ""))
            if median_one_bedroom is None or median_one_bedroom <= 0:
                continue

            benchmarks[province][metro_area] = median_one_bedroom

        return {province: dict(values) for province, values in benchmarks.items()}

    def _read_xlsx_rows(self, path: Path, sheet_name: str) -> List[Dict[int, str]]:
        rows: List[Dict[int, str]] = []
        with zipfile.ZipFile(path) as workbook:
            shared_strings = self._read_xlsx_shared_strings(workbook)
            sheet_path = self._resolve_xlsx_sheet_path(workbook, sheet_name)

            sheet_root = ET.fromstring(workbook.read(sheet_path))
            for row in sheet_root.findall(".//a:sheetData/a:row", XLSX_NS):
                values: Dict[int, str] = {}
                for cell in row.findall("a:c", XLSX_NS):
                    ref = cell.attrib.get("r", "")
                    col = "".join(char for char in ref if char.isalpha())
                    idx = self._column_to_index(col)
                    value = self._xlsx_cell_value(cell, shared_strings)
                    if value is None:
                        continue
                    values[idx] = value
                rows.append(values)
        return rows

    def _read_xlsx_shared_strings(self, workbook: zipfile.ZipFile) -> List[str]:
        shared_strings = []
        if "xl/sharedStrings.xml" not in workbook.namelist():
            return shared_strings

        shared_root = ET.fromstring(workbook.read("xl/sharedStrings.xml"))
        for item in shared_root.findall("a:si", XLSX_NS):
            text = "".join(node.text or "" for node in item.iterfind(".//a:t", XLSX_NS))
            shared_strings.append(text)
        return shared_strings

    def _resolve_xlsx_sheet_path(self, workbook: zipfile.ZipFile, sheet_name: str) -> str:
        workbook_root = ET.fromstring(workbook.read("xl/workbook.xml"))
        rels_root = ET.fromstring(workbook.read("xl/_rels/workbook.xml.rels"))
        relationships = {
            relationship.attrib["Id"]: relationship.attrib["Target"]
            for relationship in rels_root.findall("rel:Relationship", XLSX_NS)
        }

        available_sheets = []
        for sheet in workbook_root.findall("a:sheets/a:sheet", XLSX_NS):
            available_sheets.append(sheet.attrib.get("name", ""))
            if sheet.attrib.get("name") != sheet_name:
                continue

            relationship_id = sheet.attrib.get(f"{{{XLSX_OFFICE_REL_NS}}}id")
            target = relationships.get(relationship_id or "")
            if not target:
                raise ValueError(f"Worksheet {sheet_name!r} is missing a workbook relationship")

            if target.startswith("/"):
                sheet_path = target.lstrip("/")
            elif target.startswith("xl/"):
                sheet_path = target
            else:
                sheet_path = f"xl/{target}"

            if sheet_path not in workbook.namelist():
                raise FileNotFoundError(f"Worksheet {sheet_name!r} target not found in workbook: {sheet_path}")
            return sheet_path

        available = ", ".join(name for name in available_sheets if name)
        raise ValueError(f"Worksheet {sheet_name!r} not found. Available worksheets: {available}")

    def _xlsx_cell_value(self, cell: ET.Element, shared_strings: List[str]) -> str | None:
        raw_value = cell.find("a:v", XLSX_NS)
        if raw_value is None:
            inline_string = cell.find("a:is", XLSX_NS)
            if inline_string is None:
                return None
            return "".join(node.text or "" for node in inline_string.iterfind(".//a:t", XLSX_NS))

        value = raw_value.text or ""
        if cell.attrib.get("t") == "s":
            try:
                return shared_strings[int(value)]
            except (IndexError, ValueError) as exc:
                raise ValueError(f"Invalid XLSX shared string reference: {value!r}") from exc
        return value

    def _column_to_index(self, col: str) -> int:
        if not col:
            raise ValueError("XLSX cell reference is missing a column")

        total = 0
        for char in col:
            total = (total * 26) + (ord(char.upper()) - 64)
        return total

    def _safe_float(self, value: str) -> float | None:
        try:
            parsed = float(str(value).replace(",", "").strip())
        except ValueError:
            return None

        if not math.isfinite(parsed):
            return None
        return parsed

    def _normalize_label(self, value: str) -> str:
        normalized = unicodedata.normalize("NFKD", str(value))
        ascii_value = normalized.encode("ascii", "ignore").decode("ascii")
        return " ".join(ascii_value.lower().split())

    def _require_csv_columns(self, path: Path, fieldnames: List[str] | None, required_columns: set[str]) -> None:
        fieldname_set = set(fieldnames or [])
        missing_columns = sorted(required_columns - fieldname_set)
        if missing_columns:
            raise ValueError(f"CSV source {path} is missing required columns: {missing_columns}")

    def _validate_rent_sheet_headers(
        self,
        *,
        path: Path,
        rows: List[Dict[int, str]],
        worksheet_name: str,
        one_bedroom_header_column: int,
        one_bedroom_median_column: int,
    ) -> None:
        has_one_bedroom_header = any(
            self._normalize_label(row.get(one_bedroom_header_column, "")) == "1 bedroom" for row in rows
        )
        has_median_header = any(
            self._normalize_label(row.get(one_bedroom_median_column, "")) == "50th percentile (median)"
            for row in rows
        )

        if not has_one_bedroom_header or not has_median_header:
            raise ValueError(
                f"CMHC rent sheet {worksheet_name!r} in {path} is missing expected "
                "1-bedroom median percentile headers"
            )

    def _resolve_rent_benchmark(self, *, province: str, metro_area: str | None) -> tuple[float, str]:
        if metro_area:
            province_metros = self.metro_rent_benchmarks.get(province, {})
            if metro_area not in province_metros:
                raise ValueError(f"Unsupported metro area for {province}: {metro_area}")
            return province_metros[metro_area], metro_area
        return self.rent_benchmarks[province], province

    def _get_income_percentile_age_band(self, age: int) -> str:
        for age_range, (label, _) in INCOME_PERCENTILE_BANDS.items():
            if age in age_range:
                return label
        raise ValueError(f"Unsupported age for income percentile lookup: {age}")

    def _validate_benchmarks(self) -> None:
        issues = []

        missing_income = [province for province in PROVINCES if province not in self.income_benchmarks]
        if missing_income:
            issues.append(f"income provinces={missing_income}")

        missing_income_bands = []
        invalid_income_values = []
        for province in PROVINCES:
            province_benchmarks = self.income_benchmarks.get(province, {})
            missing_bands = [band for band in REQUIRED_INCOME_AGE_BANDS if band not in province_benchmarks]
            if missing_bands:
                missing_income_bands.append(f"{province}: {missing_bands}")

            invalid_bands = [band for band, value in province_benchmarks.items() if value <= 0]
            if invalid_bands:
                invalid_income_values.append(f"{province}: {invalid_bands}")

        if missing_income_bands:
            issues.append(f"income age bands={missing_income_bands}")
        if invalid_income_values:
            issues.append(f"income non-positive values={invalid_income_values}")

        missing_resilience = [province for province in PROVINCES if province not in self.resilience_benchmarks]
        invalid_resilience = [
            province
            for province, value in self.resilience_benchmarks.items()
            if province in PROVINCES and (value <= 0 or value > 100)
        ]
        if missing_resilience:
            issues.append(f"resilience provinces={missing_resilience}")
        if invalid_resilience:
            issues.append(f"resilience out-of-range percentage values={invalid_resilience}")

        missing_rent = [province for province in PROVINCES if province not in self.rent_benchmarks]
        invalid_rent = [
            province for province, value in self.rent_benchmarks.items() if province in PROVINCES and value <= 0
        ]
        if missing_rent:
            issues.append(f"rent provinces={missing_rent}")
        if invalid_rent:
            issues.append(f"rent non-positive values={invalid_rent}")

        if issues:
            raise ValueError("Missing or invalid benchmark data: " + "; ".join(issues))

    def _get_age_band(self, age: int) -> str:
        for age_range, label in AGE_BANDS.items():
            if age in age_range:
                return label
        raise ValueError(f"Unsupported age: {age}")

    def _clamp(self, value: float, minimum: float, maximum: float) -> float:
        return max(minimum, min(maximum, value))

    def _interpolate(
        self,
        *,
        value: float,
        source_min: float,
        source_max: float,
        target_min: float,
        target_max: float,
    ) -> float:
        if source_max <= source_min:
            return target_max

        ratio = (value - source_min) / (source_max - source_min)
        return target_min + (ratio * (target_max - target_min))

    def _calculate_income_percentile(self, *, annual_income: float, percentiles: Dict[str, float | None]) -> float:
        cutpoints = [
            (0.0, 0.0),
            (percentiles["p10"] or 0.0, 10.0),
            (percentiles["p25"] or 0.0, 25.0),
            (percentiles["p50"] or 0.0, 50.0),
            (percentiles["p75"] or 0.0, 75.0),
            (percentiles["p90"] or 0.0, 90.0),
            (percentiles["p95"] or 0.0, 95.0),
            (percentiles["p96"] or 0.0, 96.0),
            (percentiles["p97"] or 0.0, 97.0),
            (percentiles["p98"] or 0.0, 98.0),
            (percentiles["p99"] or 0.0, 99.0),
        ]

        if annual_income <= 0:
            return 1.0

        for (income_min, percentile_min), (income_max, percentile_max) in zip(cutpoints, cutpoints[1:]):
            if annual_income <= income_max:
                return self._clamp(
                    self._interpolate(
                        value=annual_income,
                        source_min=income_min,
                        source_max=income_max,
                        target_min=percentile_min,
                        target_max=percentile_max,
                    ),
                    1.0,
                    99.0,
                )

        return 99.0

    def _calculate_rent_burden_score(self, rent_burden: float) -> float:
        if rent_burden <= 0.2:
            return self._interpolate(value=rent_burden, source_min=0.0, source_max=0.2, target_min=100, target_max=88)
        if rent_burden <= 0.3:
            return self._interpolate(value=rent_burden, source_min=0.2, source_max=0.3, target_min=88, target_max=72)
        if rent_burden <= 0.4:
            return self._interpolate(value=rent_burden, source_min=0.3, source_max=0.4, target_min=72, target_max=48)
        if rent_burden <= 0.5:
            return self._interpolate(value=rent_burden, source_min=0.4, source_max=0.5, target_min=48, target_max=24)
        if rent_burden <= 0.7:
            return self._interpolate(value=rent_burden, source_min=0.5, source_max=0.7, target_min=24, target_max=0)
        return 0.0

    def _calculate_market_rent_score(self, rent_ratio: float) -> float:
        if rent_ratio <= 0.8:
            return 100.0
        if rent_ratio <= 1.0:
            return self._interpolate(value=rent_ratio, source_min=0.8, source_max=1.0, target_min=100, target_max=82)
        if rent_ratio <= 1.2:
            return self._interpolate(value=rent_ratio, source_min=1.0, source_max=1.2, target_min=82, target_max=64)
        if rent_ratio <= 1.5:
            return self._interpolate(value=rent_ratio, source_min=1.2, source_max=1.5, target_min=64, target_max=42)
        if rent_ratio <= 2.0:
            return self._interpolate(value=rent_ratio, source_min=1.5, source_max=2.0, target_min=42, target_max=12)
        return 0.0

    def _rent_affordability_summary(self, rent_burden: float) -> str:
        if rent_burden <= 0.3:
            return "which stays at or below the 30% affordability line"
        if rent_burden <= 0.4:
            return "which sits above the 30% affordability line"
        if rent_burden <= 0.5:
            return "which is well above the 30% affordability line"
        return "which is far above the 30% affordability line"

    def _build_rent_summary(
        self,
        *,
        monthly_rent: float,
        rent_burden: float,
        rent_ratio: float,
        rent_benchmark_label: str,
    ) -> str:
        if monthly_rent == 0:
            return "You entered $0 rent, so you probably live with your parents or have no rent burden right now."

        return (
            f"Rent eats {rent_burden:.0%} of your gross income, "
            f"{self._rent_affordability_summary(rent_burden)}, and sits at {rent_ratio:.2f}x "
            f"the {rent_benchmark_label} benchmark."
        )

    def _calculate_liquid_months_of_rent(self, *, savings: float, monthly_rent: float) -> float:
        if monthly_rent == 0:
            return MAX_LIQUID_MONTHS_OF_RENT if savings > 0 else 0.0
        return savings / monthly_rent

    def _calculate_net_liquid_months_of_rent(self, *, net_liquid_position: float, monthly_rent: float) -> float:
        if monthly_rent == 0:
            if net_liquid_position > 0:
                return MAX_LIQUID_MONTHS_OF_RENT
            if net_liquid_position < 0:
                return -MAX_LIQUID_MONTHS_OF_RENT
            return 0.0
        return net_liquid_position / monthly_rent

    def _format_liquid_months_of_rent(self, liquid_months_of_rent: float, monthly_rent: float) -> str:
        if monthly_rent == 0 and liquid_months_of_rent > 0:
            return f"You have at least {liquid_months_of_rent:.1f} months of rent saved"
        return f"You have {liquid_months_of_rent:.1f} months of rent saved"

    def _build_cushion_summary(
        self,
        *,
        liquid_months_of_rent: float,
        monthly_rent: float,
        net_liquid_position: float,
    ) -> str:
        months_summary = self._format_liquid_months_of_rent(liquid_months_of_rent, monthly_rent)
        if net_liquid_position >= 0:
            return f"{months_summary} and ${net_liquid_position:,.0f} left after debt."
        return f"{months_summary}, but after debt you're at -${abs(net_liquid_position):,.0f}."

    def _tier_for_score(self, score: float) -> str:
        if score >= 85:
            return "Top Shelf"
        if score >= 70:
            return "Thriving"
        if score >= 55:
            return "Holding On"
        if score >= 40:
            return "Medium Rare"
        if score >= 25:
            return "Crispy"
        return "Deep Fried"

    def _status_for_score(self, score: float) -> str:
        if score >= 75:
            return "Carrying"
        if score >= 55:
            return "Stable"
        if score >= 35:
            return "Shaky"
        return "Getting Cooked"

    def _build_roast_line(
        self,
        *,
        overall_score: float,
        income_score: float,
        rent_score: float,
        cushion_score: float,
        rent_burden: float,
        debt_to_income: float,
    ) -> str:
        weakest = min(
            [("income", income_score), ("rent", rent_score), ("cushion", cushion_score)],
            key=lambda item: item[1],
        )[0]

        if overall_score >= 85:
            return "Disgustingly responsible. Your group chat is going to hate this."
        if weakest == "rent" and rent_burden >= 0.4:
            return "Your paycheck clocks in, then your rent clocks it right back out."
        if weakest == "cushion" and debt_to_income >= 0.75:
            return "One medium-sized emergency and the financial vibes fully evaporate."
        if weakest == "income":
            return "This income is giving brave effort, not market domination."
        if weakest == "cushion":
            return "You are one bad month away from learning too much about interest rates."
        return "You are not doomed, but the spreadsheet is definitely judging you."


@lru_cache
def get_score_service() -> ScoreService:
    return ScoreService()
