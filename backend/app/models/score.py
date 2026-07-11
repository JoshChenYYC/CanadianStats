from typing import Dict, List, Literal

from pydantic import BaseModel, Field


ProvinceName = Literal[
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


class ScoreRequest(BaseModel):
    age: int = Field(ge=20, le=40)
    province: ProvinceName
    metro_area: str | None = None
    annual_income: float = Field(ge=0, allow_inf_nan=False)
    monthly_rent: float = Field(ge=0, allow_inf_nan=False)
    savings: float = Field(ge=0, allow_inf_nan=False)
    total_debt: float = Field(ge=0, allow_inf_nan=False)


class ScoreMetric(BaseModel):
    label: str
    score: float
    status: str
    summary: str
    kind: Literal["percentile", "score"]
    display_label: str


class ScoreHighlights(BaseModel):
    age_band: str
    income_benchmark: float
    income_percentile_age_band: str
    income_percentile_geography: str
    income_percentile_income_source: str
    income_percentile_year: int
    rent_benchmark: float
    rent_benchmark_label: str
    province_resilience_rate: float
    rent_burden: float
    liquid_months_of_rent: float
    net_liquid_position: float


class ScoreResponse(BaseModel):
    financial_score: float = Field(ge=0, le=100, allow_inf_nan=False)
    cooked_tier: str
    roast_line: str
    metrics: List[ScoreMetric]
    highlights: ScoreHighlights
    notes: List[str]
    benchmark_years: Dict[str, int]


class ScoreSource(BaseModel):
    key: str
    label: str
    year: int
    role: str
    path: str
    confidence: Literal["High", "Medium", "Low"]
    official_url: str
    sha256: str


class ScoreSourcesResponse(BaseModel):
    schema_version: int
    sources: List[ScoreSource]


class ScoreBenchmarkProvince(BaseModel):
    province: ProvinceName
    code: str
    income_medians: Dict[str, float]
    rent_median_one_bedroom: float
    metro_rent_medians: Dict[str, float]
    asset_resilience_rate: float
    metro_count: int


class ScoreBenchmarksResponse(BaseModel):
    age_bands: List[str]
    benchmark_years: Dict[str, int]
    provinces: List[ScoreBenchmarkProvince]
    sources: List[ScoreSource]
    caveats: List[str]


class ScoreRentLocationsResponse(BaseModel):
    locations_by_province: Dict[str, List[str]]
