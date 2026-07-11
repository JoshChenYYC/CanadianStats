import math
import os
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

BACKEND_ROOT = Path(__file__).resolve().parents[2]
os.chdir(BACKEND_ROOT)

from app.api.endpoints.score import get_ready_score_service
from app.main import app
from app.models.score import ScoreRequest
from app.services.score_service import PROVINCES, REQUIRED_INCOME_AGE_BANDS, ScoreService


def build_score_service() -> ScoreService:
    service = ScoreService.__new__(ScoreService)
    service.sources_root = Path("sources")
    service.income_benchmarks = {
        province: {age_band: 50_000.0 for age_band in REQUIRED_INCOME_AGE_BANDS} for province in PROVINCES
    }
    service.rent_benchmarks = {province: 1_500.0 for province in PROVINCES}
    service.metro_rent_benchmarks = {
        province: {} for province in PROVINCES
    }
    service.metro_rent_benchmarks["Ontario"] = {"TORONTO": 1_780.0}
    service.income_percentile_benchmarks = {
        age_band: {
            province: {
                "geography": province,
                "median": 50_000.0,
                "average": 55_000.0,
                "percentiles": {
                    "p10": 10_000.0,
                    "p25": 25_000.0,
                    "p50": 50_000.0,
                    "p75": 75_000.0,
                    "p90": 90_000.0,
                    "p95": 95_000.0,
                    "p96": 96_000.0,
                    "p97": 97_000.0,
                    "p98": 98_000.0,
                    "p99": 99_000.0,
                },
            }
            for province in PROVINCES
        }
        for age_band in ["20 to 24 years", "25 to 29 years", "30 to 34 years", "35 to 39 years", "40 to 44 years"]
    }
    service.resilience_benchmarks = {province: 50.0 for province in PROVINCES}
    service.artifact_schema_version = 1
    service.source_metadata = [
        {
            "key": "test",
            "label": "Test source",
            "year": 2024,
            "role": "Test benchmarks",
            "path": "test.json",
            "confidence": "High",
            "official_url": "https://example.com/source",
            "sha256": "0" * 64,
        }
    ]
    return service


class ScoreServiceEdgeCaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.service = build_score_service()

    def assert_response_numbers_are_finite(self, value: object) -> None:
        if isinstance(value, float):
            self.assertTrue(math.isfinite(value), f"Expected finite float, got {value!r}")
            return

        if isinstance(value, dict):
            for child in value.values():
                self.assert_response_numbers_are_finite(child)
            return

        if isinstance(value, list):
            for child in value:
                self.assert_response_numbers_are_finite(child)

    def assert_response_text_has_no_non_finite_tokens(self, response_text: str) -> None:
        lowered = response_text.lower()
        for token in (": nan", ": inf", ": -inf", ": infinity"):
            self.assertNotIn(token, lowered)

    def test_zero_income_zero_rent_zero_savings_stays_finite(self) -> None:
        request = ScoreRequest(
            age=20,
            province="Ontario",
            annual_income=0,
            monthly_rent=0,
            savings=0,
            total_debt=0,
        )

        response = self.service.calculate_score(request)

        self.assertEqual(response.highlights.age_band, "15 to 24 years")
        self.assertEqual(response.highlights.income_percentile_age_band, "20 to 24 years")
        self.assertEqual(response.highlights.rent_burden, 0)
        self.assertEqual(response.highlights.liquid_months_of_rent, 0)
        self.assert_response_numbers_are_finite(response.model_dump())
        self.assert_response_text_has_no_non_finite_tokens(str(response.model_dump()))

    def test_zero_rent_with_large_savings_caps_rent_runway_summary(self) -> None:
        request = ScoreRequest(
            age=40,
            province="British Columbia",
            annual_income=1_000_000_000,
            monthly_rent=0,
            savings=1_000_000_000,
            total_debt=0,
        )

        response = self.service.calculate_score(request)
        cushion_metric = next(metric for metric in response.metrics if metric.label == "Cushion")
        rent_metric = next(metric for metric in response.metrics if metric.label == "Rent Pain")

        self.assertEqual(response.highlights.age_band, "35 to 44 years")
        self.assertEqual(response.highlights.liquid_months_of_rent, 6.0)
        self.assertEqual(rent_metric.status, "No Rent")
        self.assertIn("probably live with your parents", rent_metric.summary)
        self.assertIn("at least 6.0 months of rent saved", cushion_metric.summary)
        self.assertIn("$1,000,000,000 left after debt", cushion_metric.summary)
        self.assert_response_numbers_are_finite(response.model_dump())
        self.assert_response_text_has_no_non_finite_tokens(str(response.model_dump()))

    def test_tiny_income_huge_rent_and_debt_stay_bounded(self) -> None:
        request = ScoreRequest(
            age=35,
            province="Quebec",
            annual_income=1,
            monthly_rent=100_000,
            savings=0,
            total_debt=1_000_000_000,
        )

        response = self.service.calculate_score(request)

        self.assertEqual(response.highlights.rent_burden, 100_000)
        self.assertEqual(response.highlights.net_liquid_position, -1_000_000_000)
        self.assertGreaterEqual(response.financial_score, 0)
        self.assertEqual(response.cooked_tier, "Deep Fried")
        cushion_metric = next(metric for metric in response.metrics if metric.label == "Cushion")
        self.assertIn("after debt you're at -$1,000,000,000", cushion_metric.summary)
        for metric in response.metrics:
            self.assertGreaterEqual(metric.score, 0)
            self.assertLessEqual(metric.score, 100)
        self.assert_response_numbers_are_finite(response.model_dump())
        self.assert_response_text_has_no_non_finite_tokens(str(response.model_dump()))

    def test_metro_area_rent_benchmark_overrides_province_fallback(self) -> None:
        request = ScoreRequest(
            age=27,
            province="Ontario",
            metro_area="TORONTO",
            annual_income=60_000,
            monthly_rent=1_800,
            savings=10_000,
            total_debt=0,
        )

        response = self.service.calculate_score(request)

        self.assertEqual(response.highlights.rent_benchmark, 1_780)
        self.assertEqual(response.highlights.rent_benchmark_label, "TORONTO")
        rent_metric = next(metric for metric in response.metrics if metric.label == "Rent Pain")
        self.assertEqual(rent_metric.kind, "score")

    def test_unknown_metro_area_for_province_is_rejected(self) -> None:
        request = ScoreRequest(
            age=27,
            province="Ontario",
            metro_area="VANCOUVER",
            annual_income=60_000,
            monthly_rent=1_800,
            savings=10_000,
            total_debt=0,
        )

        with self.assertRaisesRegex(ValueError, "Unsupported metro area for Ontario"):
            self.service.calculate_score(request)

    def test_large_negative_net_liquid_position_pulls_cushion_down(self) -> None:
        base_request = {
            "age": 27,
            "province": "Ontario",
            "annual_income": 62_000,
            "monthly_rent": 1_850,
            "savings": 8_000,
        }

        low_debt_response = self.service.calculate_score(ScoreRequest(total_debt=9_000, **base_request))
        high_debt_response = self.service.calculate_score(ScoreRequest(total_debt=50_000, **base_request))

        low_debt_cushion = next(metric for metric in low_debt_response.metrics if metric.label == "Cushion")
        high_debt_cushion = next(metric for metric in high_debt_response.metrics if metric.label == "Cushion")

        self.assertGreater(low_debt_cushion.score, high_debt_cushion.score)
        self.assertGreater(low_debt_response.financial_score, high_debt_response.financial_score)

    def test_income_metric_uses_interpolated_census_percentile(self) -> None:
        request = ScoreRequest(
            age=27,
            province="Ontario",
            annual_income=37_500,
            monthly_rent=1_500,
            savings=10_000,
            total_debt=0,
        )

        response = self.service.calculate_score(request)
        income_metric = next(metric for metric in response.metrics if metric.label == "Income")

        self.assertEqual(income_metric.kind, "percentile")
        self.assertEqual(income_metric.display_label, "income percentile")
        self.assertAlmostEqual(income_metric.score, 37.5)
        self.assertIn("ages 25 to 29", income_metric.summary)

    def test_rent_score_drops_above_thirty_percent_affordability_line(self) -> None:
        affordable_response = self.service.calculate_score(
            ScoreRequest(
                age=27,
                province="Ontario",
                annual_income=90_000,
                monthly_rent=1_500,
                savings=8_000,
                total_debt=0,
            )
        )
        stretched_response = self.service.calculate_score(
            ScoreRequest(
                age=27,
                province="Ontario",
                annual_income=48_000,
                monthly_rent=1_500,
                savings=8_000,
                total_debt=0,
            )
        )

        affordable_rent = next(metric for metric in affordable_response.metrics if metric.label == "Rent Pain")
        stretched_rent = next(metric for metric in stretched_response.metrics if metric.label == "Rent Pain")

        self.assertGreater(affordable_rent.score, stretched_rent.score)
        self.assertIn("30% affordability line", stretched_rent.summary)

    def test_age_band_boundaries_are_inclusive_for_supported_request_ages(self) -> None:
        expected_age_bands = {
            20: "15 to 24 years",
            24: "15 to 24 years",
            25: "25 to 34 years",
            34: "25 to 34 years",
            35: "35 to 44 years",
            40: "35 to 44 years",
        }

        for age, expected_age_band in expected_age_bands.items():
            with self.subTest(age=age):
                self.assertEqual(self.service._get_age_band(age), expected_age_band)

    def test_safe_float_rejects_non_finite_benchmark_values(self) -> None:
        for raw_value in ("NaN", "nan", "inf", "-Infinity"):
            with self.subTest(raw_value=raw_value):
                self.assertIsNone(self.service._safe_float(raw_value))

    def test_validate_benchmarks_rejects_resilience_percentages_above_100(self) -> None:
        self.service.resilience_benchmarks["Ontario"] = 100.01

        with self.assertRaisesRegex(ValueError, "resilience out-of-range percentage values"):
            self.service._validate_benchmarks()

    def test_get_benchmarks_returns_ordered_finite_public_values(self) -> None:
        response = self.service.get_benchmarks()
        payload = response.model_dump()

        self.assertEqual(response.age_bands, list(REQUIRED_INCOME_AGE_BANDS))
        self.assertEqual([province.province for province in response.provinces], PROVINCES)
        self.assertEqual(response.benchmark_years, {"income": 2024, "rent": 2025, "asset_resilience": 2023})
        self.assertGreaterEqual(len(response.sources), 1)
        self.assertGreater(len(response.caveats), 0)

        ontario = next(province for province in response.provinces if province.province == "Ontario")
        self.assertEqual(ontario.code, "ON")
        self.assertEqual(ontario.income_medians["25 to 34 years"], 50_000)
        self.assertEqual(ontario.rent_median_one_bedroom, 1_500)
        self.assertEqual(ontario.metro_rent_medians["TORONTO"], 1_780)
        self.assertEqual(ontario.asset_resilience_rate, 50.0)
        self.assertEqual(ontario.metro_count, 1)
        self.assert_response_numbers_are_finite(payload)

    def test_benchmarks_endpoint_returns_public_dashboard_payload(self) -> None:
        app.dependency_overrides[get_ready_score_service] = lambda: self.service

        try:
            response = TestClient(app).get("/api/score/benchmarks")
        finally:
            app.dependency_overrides.pop(get_ready_score_service, None)

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["age_bands"], list(REQUIRED_INCOME_AGE_BANDS))
        self.assertEqual(payload["provinces"][0]["province"], "Newfoundland and Labrador")
        self.assertEqual(payload["provinces"][-1]["province"], "British Columbia")
        self.assertEqual(payload["provinces"][5]["code"], "ON")
        self.assertEqual(payload["provinces"][5]["metro_count"], 1)
        self.assertEqual(payload["provinces"][5]["metro_rent_medians"]["TORONTO"], 1_780)
        self.assertIn("sources", payload)
        self.assertIn("caveats", payload)

    def test_score_response_uses_financial_score_contract(self) -> None:
        response = self.service.calculate_score(
            ScoreRequest(
                age=30,
                province="Ontario",
                annual_income=75_000,
                monthly_rent=1_800,
                savings=12_000,
                total_debt=5_000,
            )
        )
        payload = response.model_dump()

        self.assertIn("financial_score", payload)
        self.assertNotIn("percentile_estimate", payload)
        self.assertNotIn("overall_score", payload)
        self.assertNotIn("confidence", payload)
        self.assertGreaterEqual(response.financial_score, 0)
        self.assertLessEqual(response.financial_score, 100)

    def test_income_percentile_matches_cutpoints_and_tail_caps(self) -> None:
        percentiles = self.service.income_percentile_benchmarks["25 to 29 years"]["Ontario"]["percentiles"]
        expected = {"p10": 10, "p25": 25, "p50": 50, "p75": 75, "p90": 90, "p95": 95, "p96": 96, "p97": 97, "p98": 98, "p99": 99}

        self.assertEqual(self.service._calculate_income_percentile(annual_income=0, percentiles=percentiles), 1)
        for key, percentile in expected.items():
            with self.subTest(key=key):
                self.assertAlmostEqual(
                    self.service._calculate_income_percentile(
                        annual_income=float(percentiles[key]),
                        percentiles=percentiles,
                    ),
                    percentile,
                )
        self.assertEqual(
            self.service._calculate_income_percentile(annual_income=1_000_000, percentiles=percentiles),
            99,
        )


if __name__ == "__main__":
    unittest.main()
