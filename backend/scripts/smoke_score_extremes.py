"""Smoke-test score calculations against the real benchmark source files."""

from __future__ import annotations

import math
import os
import sys
from pathlib import Path
from typing import Any

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))
os.chdir(BACKEND_ROOT)

from app.models.score import ScoreRequest  # noqa: E402
from app.services.score_service import PROVINCES, ScoreService  # noqa: E402


def assert_finite_numbers(value: Any, path: str = "response") -> None:
    if isinstance(value, float):
        if not math.isfinite(value):
            raise AssertionError(f"{path} is not finite: {value!r}")
        return

    if isinstance(value, dict):
        for key, child in value.items():
            assert_finite_numbers(child, f"{path}.{key}")
        return

    if isinstance(value, list):
        for index, child in enumerate(value):
            assert_finite_numbers(child, f"{path}[{index}]")


def assert_no_non_finite_text(response: dict[str, Any]) -> None:
    lowered = str(response).lower()
    for token in ("nan", "inf", "infinity"):
        if token in lowered:
            raise AssertionError(f"Response text contains non-finite token {token!r}")


def run_case(service: ScoreService, name: str, request: ScoreRequest) -> None:
    response = service.calculate_score(request)
    response_dict = response.model_dump()
    assert_finite_numbers(response_dict)
    assert_no_non_finite_text(response_dict)
    print(
        f"{name}: score={response.overall_score}, percentile={response.percentile_estimate}, "
        f"tier={response.cooked_tier}, rent_burden={response.highlights.rent_burden}"
    )


def main() -> None:
    service = ScoreService()

    cases = [
        (
            "zeroes_floor",
            ScoreRequest(
                age=20,
                province="Ontario",
                annual_income=0,
                monthly_rent=0,
                savings=0,
                total_debt=0,
            ),
        ),
        (
            "zero_rent_large_savings",
            ScoreRequest(
                age=40,
                province="British Columbia",
                annual_income=1_000_000_000,
                monthly_rent=0,
                savings=1_000_000_000,
                total_debt=0,
            ),
        ),
        (
            "high_burden_high_debt",
            ScoreRequest(
                age=35,
                province="Quebec",
                annual_income=1,
                monthly_rent=100_000,
                savings=0,
                total_debt=1_000_000_000,
            ),
        ),
    ]

    for province in PROVINCES:
        cases.append(
            (
                f"benchmark_coverage_{province.replace(' ', '_').lower()}",
                ScoreRequest(
                    age=25,
                    province=province,
                    annual_income=75_000,
                    monthly_rent=1_500,
                    savings=10_000,
                    total_debt=5_000,
                ),
            )
        )

    for name, request in cases:
        run_case(service, name, request)


if __name__ == "__main__":
    main()
