import csv
import importlib.util
import os
import sys
import types
import unicodedata
import zipfile
from pathlib import Path
from typing import Dict, List
from xml.etree import ElementTree as ET


INCOME_SOURCE_PATH = Path("2024") / "statcan-income-by-age-province-11100239" / "11100239.csv"
RESILIENCE_SOURCE_PATH = Path("2023") / "statcan-asset-resilience-by-province-11100083" / "11100083.csv"
RENT_SOURCE_PATH = Path("2025") / "cmhc-percentile-rents-urban-centres-2025.xlsx"
RENT_WORKSHEET_NAME = "Pooled CA"
RENT_ONE_BEDROOM_HEADER_COLUMN = 26
RENT_ONE_BEDROOM_MEDIAN_COLUMN = 28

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

REQUIRED_INCOME_AGE_BANDS = ("15 to 24 years", "25 to 34 years", "35 to 44 years")


class VerificationError(RuntimeError):
    pass


class LightweightModel:
    def __init__(self, **kwargs: object) -> None:
        self.__dict__.update(kwargs)


def main() -> int:
    repo_root = Path(__file__).resolve().parents[2]
    backend_root = repo_root / "backend"
    sources_root = resolve_sources_root(repo_root)

    income = verify_income(sources_root / INCOME_SOURCE_PATH)
    resilience = verify_resilience(sources_root / RESILIENCE_SOURCE_PATH)
    rent = verify_rent(sources_root / RENT_SOURCE_PATH)
    sample_score = verify_score_service_loader(backend_root, sources_root, income, resilience, rent)

    print("Score source verification passed.")
    print(f"sources_root={sources_root}")
    print(f"income_benchmarks={sum(len(values) for values in income.values())}")
    print(f"resilience_benchmarks={len(resilience)}")
    print(f"rent_benchmarks={len(rent)}")
    print(f"sample_ontario_overall_score={sample_score:.1f}")
    return 0


def resolve_sources_root(repo_root: Path) -> Path:
    candidates = []
    configured_sources_dir = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("BENCHMARK_SOURCES_DIR", "")
    if configured_sources_dir:
        candidates.append(Path(configured_sources_dir))

    candidates.extend([repo_root / "sources", Path("/sources")])
    for candidate in candidates:
        if candidate.exists():
            return candidate

    checked = ", ".join(str(candidate) for candidate in candidates)
    raise VerificationError(f"Benchmark sources directory not found. Checked: {checked}")


def required_file(path: Path) -> Path:
    if not path.is_file():
        raise VerificationError(f"Required benchmark source not found: {path}")
    return path


def verify_income(path: Path) -> Dict[str, Dict[str, float]]:
    required_file(path)
    required_columns = {
        "REF_DATE",
        "GEO",
        "Age group",
        "Gender",
        "Income source",
        "Statistics",
        "VALUE",
    }
    expected_pairs = {(province, age_band) for province in PROVINCES for age_band in REQUIRED_INCOME_AGE_BANDS}
    found: Dict[str, Dict[str, float]] = {province: {} for province in PROVINCES}

    with path.open(newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        require_csv_columns(path, reader.fieldnames, required_columns)
        for row in reader:
            province = row.get("GEO", "")
            age_band = row.get("Age group", "")
            if (
                row.get("REF_DATE") == "2024"
                and province in PROVINCES
                and age_band in REQUIRED_INCOME_AGE_BANDS
                and row.get("Gender") == "Total - Gender"
                and row.get("Income source") == "Employment income"
                and row.get("Statistics") == "Median income (excluding zeros)"
            ):
                found[province][age_band] = require_positive_float(
                    path, row.get("VALUE", ""), f"income {province} {age_band}"
                )
                if all(pair[1] in found[pair[0]] for pair in expected_pairs):
                    break

    missing = sorted(pair for pair in expected_pairs if pair[1] not in found[pair[0]])
    if missing:
        raise VerificationError(f"Income benchmarks missing province/age pairs: {missing}")
    return found


def verify_resilience(path: Path) -> Dict[str, float]:
    required_file(path)
    required_columns = {
        "REF_DATE",
        "GEO",
        "Age group and family type",
        "Income measure",
        "Statistics",
        "Confidence intervals",
        "VALUE",
    }
    found: Dict[str, float] = {}

    with path.open(newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        require_csv_columns(path, reader.fieldnames, required_columns)
        for row in reader:
            province = row.get("GEO", "")
            if (
                row.get("REF_DATE") == "2023"
                and province in PROVINCES
                and row.get("Age group and family type") == "Persons 18 to 64 years old"
                and row.get("Income measure") == "National after-tax low income measure (LIM-AT)"
                and row.get("Statistics") == "Persons who are asset resilient for at least three months"
                and row.get("Confidence intervals") == "Estimate"
            ):
                found[province] = require_positive_float(path, row.get("VALUE", ""), f"resilience {province}")
                if len(found) == len(PROVINCES):
                    break

    missing = [province for province in PROVINCES if province not in found]
    if missing:
        raise VerificationError(f"Resilience benchmarks missing provinces: {missing}")
    return found


def verify_rent(path: Path) -> Dict[str, float]:
    required_file(path)
    rows = read_xlsx_rows(path, RENT_WORKSHEET_NAME)
    validate_rent_sheet_headers(path, rows)

    found = {}
    for row in rows:
        province = str(row.get(1, "")).strip()
        if province in PROVINCES:
            found[province] = require_positive_float(
                path,
                row.get(RENT_ONE_BEDROOM_MEDIAN_COLUMN, ""),
                f"rent median 1-bedroom {province}",
            )

    missing = [province for province in PROVINCES if province not in found]
    if missing:
        raise VerificationError(f"Rent benchmarks missing provinces: {missing}")
    return found


def verify_score_service_loader(
    backend_root: Path,
    sources_root: Path,
    expected_income: Dict[str, Dict[str, float]],
    expected_resilience: Dict[str, float],
    expected_rent: Dict[str, float],
) -> float:
    module_names = ["app", "app.core", "app.core.config", "app.models", "app.models.score"]
    saved_modules = {name: sys.modules.get(name) for name in module_names}

    try:
        app_module = types.ModuleType("app")
        app_module.__path__ = []
        core_module = types.ModuleType("app.core")
        core_module.__path__ = []
        config_module = types.ModuleType("app.core.config")
        config_module.settings = types.SimpleNamespace(BENCHMARK_SOURCES_DIR=str(sources_root))
        models_module = types.ModuleType("app.models")
        models_module.__path__ = []
        score_model_module = types.ModuleType("app.models.score")

        for model_name in [
            "ScoreHighlights",
            "ScoreMetric",
            "ScoreRequest",
            "ScoreResponse",
            "ScoreSource",
            "ScoreSourcesResponse",
        ]:
            setattr(score_model_module, model_name, LightweightModel)

        sys.modules.update(
            {
                "app": app_module,
                "app.core": core_module,
                "app.core.config": config_module,
                "app.models": models_module,
                "app.models.score": score_model_module,
            }
        )

        service_path = backend_root / "app" / "services" / "score_service.py"
        spec = importlib.util.spec_from_file_location("_score_service_verify", service_path)
        if spec is None or spec.loader is None:
            raise VerificationError(f"Unable to load ScoreService module from {service_path}")

        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        service = module.ScoreService()

        service_income = {province: dict(service.income_benchmarks[province]) for province in PROVINCES}
        service_resilience = {province: service.resilience_benchmarks[province] for province in PROVINCES}
        service_rent = {province: service.rent_benchmarks[province] for province in PROVINCES}

        if service_income != expected_income:
            raise VerificationError("ScoreService income benchmarks do not match independent source parse")
        if service_resilience != expected_resilience:
            raise VerificationError("ScoreService resilience benchmarks do not match independent source parse")
        if service_rent != expected_rent:
            raise VerificationError("ScoreService rent benchmarks do not match independent source parse")

        source_paths = {source.key: source.path for source in service.get_sources().sources}
        expected_source_paths = {
            "income": INCOME_SOURCE_PATH.as_posix(),
            "rent": RENT_SOURCE_PATH.as_posix(),
            "asset_resilience": RESILIENCE_SOURCE_PATH.as_posix(),
        }
        if source_paths != expected_source_paths:
            raise VerificationError(f"ScoreService source metadata mismatch: {source_paths}")

        request = module.ScoreRequest(
            age=30,
            province="Ontario",
            annual_income=75000,
            monthly_rent=1500,
            savings=10000,
            total_debt=5000,
        )
        response = service.calculate_score(request)
        if not 1 <= response.percentile_estimate <= 99:
            raise VerificationError(f"Score percentile outside expected bounds: {response.percentile_estimate}")
        if not 0 <= response.overall_score <= 100:
            raise VerificationError(f"Overall score outside expected bounds: {response.overall_score}")
        return response.overall_score
    finally:
        for name, module in saved_modules.items():
            if module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = module


def require_csv_columns(path: Path, fieldnames: List[str] | None, required_columns: set[str]) -> None:
    missing_columns = sorted(required_columns - set(fieldnames or []))
    if missing_columns:
        raise VerificationError(f"CSV source {path} is missing required columns: {missing_columns}")


def require_positive_float(path: Path, value: object, label: str) -> float:
    parsed = safe_float(value)
    if parsed is None or parsed <= 0:
        raise VerificationError(f"Invalid {label} value in {path}: {value!r}")
    return parsed


def safe_float(value: object) -> float | None:
    try:
        return float(str(value).replace(",", "").strip())
    except ValueError:
        return None


def normalize_label(value: object) -> str:
    normalized = unicodedata.normalize("NFKD", str(value))
    ascii_value = normalized.encode("ascii", "ignore").decode("ascii")
    return " ".join(ascii_value.lower().split())


def read_xlsx_rows(path: Path, sheet_name: str) -> List[Dict[int, str]]:
    rows: List[Dict[int, str]] = []
    with zipfile.ZipFile(path) as workbook:
        shared_strings = read_xlsx_shared_strings(workbook)
        sheet_path = resolve_xlsx_sheet_path(workbook, sheet_name)
        sheet_root = ET.fromstring(workbook.read(sheet_path))

        for row in sheet_root.findall(".//a:sheetData/a:row", XLSX_NS):
            values: Dict[int, str] = {}
            for cell in row.findall("a:c", XLSX_NS):
                ref = cell.attrib.get("r", "")
                column = "".join(char for char in ref if char.isalpha())
                if not column:
                    raise VerificationError(f"XLSX cell reference is missing a column in {path}")
                value = xlsx_cell_value(cell, shared_strings)
                if value is not None:
                    values[column_to_index(column)] = value
            rows.append(values)
    return rows


def read_xlsx_shared_strings(workbook: zipfile.ZipFile) -> List[str]:
    shared_strings = []
    if "xl/sharedStrings.xml" not in workbook.namelist():
        return shared_strings

    shared_root = ET.fromstring(workbook.read("xl/sharedStrings.xml"))
    for item in shared_root.findall("a:si", XLSX_NS):
        shared_strings.append("".join(node.text or "" for node in item.iterfind(".//a:t", XLSX_NS)))
    return shared_strings


def resolve_xlsx_sheet_path(workbook: zipfile.ZipFile, sheet_name: str) -> str:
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
            raise VerificationError(f"Worksheet {sheet_name!r} is missing a workbook relationship")

        if target.startswith("/"):
            sheet_path = target.lstrip("/")
        elif target.startswith("xl/"):
            sheet_path = target
        else:
            sheet_path = f"xl/{target}"

        if sheet_path not in workbook.namelist():
            raise VerificationError(f"Worksheet {sheet_name!r} target not found in workbook: {sheet_path}")
        return sheet_path

    available = ", ".join(name for name in available_sheets if name)
    raise VerificationError(f"Worksheet {sheet_name!r} not found. Available worksheets: {available}")


def xlsx_cell_value(cell: ET.Element, shared_strings: List[str]) -> str | None:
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
            raise VerificationError(f"Invalid XLSX shared string reference: {value!r}") from exc
    return value


def column_to_index(column: str) -> int:
    total = 0
    for char in column:
        total = (total * 26) + (ord(char.upper()) - 64)
    return total


def validate_rent_sheet_headers(path: Path, rows: List[Dict[int, str]]) -> None:
    has_one_bedroom_header = any(
        normalize_label(row.get(RENT_ONE_BEDROOM_HEADER_COLUMN, "")) == "1 bedroom" for row in rows
    )
    has_median_header = any(
        normalize_label(row.get(RENT_ONE_BEDROOM_MEDIAN_COLUMN, "")) == "50th percentile (median)" for row in rows
    )

    if not has_one_bedroom_header or not has_median_header:
        raise VerificationError(
            f"CMHC rent sheet {RENT_WORKSHEET_NAME!r} in {path} is missing expected "
            "1-bedroom median percentile headers"
        )


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except VerificationError as exc:
        print(f"Score source verification failed: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
