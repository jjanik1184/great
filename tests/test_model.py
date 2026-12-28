from __future__ import annotations

import pytest

from popenv.data import load_study
from popenv.model import (
    check_ipat_identity,
    compound_growth,
    horizon_year,
    project_study,
    rows_for,
)
from tests.conftest import SAMPLE_DIR


def test_compound_growth_matches_closed_form() -> None:
    assert compound_growth(100.0, 0.10, 0) == 100.0
    assert compound_growth(100.0, 0.10, 2) == pytest.approx(121.0)
    assert compound_growth(200.0, -0.5, 1) == pytest.approx(100.0)


def test_baseline_year_reproduces_input_identity() -> None:
    study = load_study(SAMPLE_DIR)
    rows = project_study(study)
    region = study.regions[0]
    baseline = rows_for(rows, scenario="medium", region_id=region.region_id, year=region.base_year)[0]

    assert baseline.population == region.population
    assert baseline.gdp_per_capita == region.gdp_per_capita
    assert baseline.co2_tonnes == region.co2_tonnes
    assert check_ipat_identity(baseline)


def test_population_follows_scenario_growth_rate() -> None:
    study = load_study(SAMPLE_DIR)
    rows = project_study(study)
    region = study.regions[0]
    scenario = study.scenario_by_name("high")
    years = 10
    projected = rows_for(
        rows,
        scenario="high",
        region_id=region.region_id,
        year=region.base_year + years,
    )[0]
    expected = compound_growth(region.population, scenario.annual_population_growth_rate, years)
    assert projected.population == expected


def test_ipat_identity_holds_for_every_projection_row() -> None:
    rows = project_study(load_study(SAMPLE_DIR))
    assert rows
    assert all(check_ipat_identity(row) for row in rows)


def test_horizon_ordering_high_exceeds_medium_exceeds_low() -> None:
    study = load_study(SAMPLE_DIR)
    rows = project_study(study)
    end_year = horizon_year(rows)
    region_id = study.regions[0].region_id

    populations = {
        scenario: rows_for(rows, scenario=scenario, region_id=region_id, year=end_year)[0].population
        for scenario in ("low", "medium", "high")
    }
    assert populations["high"] > populations["medium"] > populations["low"]

    co2 = {
        scenario: rows_for(rows, scenario=scenario, region_id=region_id, year=end_year)[0].co2_tonnes
        for scenario in ("low", "medium", "high")
    }
    assert co2["high"] > co2["medium"] > co2["low"]


def test_shared_affluence_path_is_identical_across_scenarios() -> None:
    study = load_study(SAMPLE_DIR)
    rows = project_study(study)
    end_year = horizon_year(rows)
    region_id = study.regions[1].region_id
    affluence = {
        rows_for(rows, scenario=scenario, region_id=region_id, year=end_year)[0].gdp_per_capita
        for scenario in ("low", "medium", "high")
    }
    assert len(affluence) == 1


def test_projection_row_count_covers_regions_scenarios_and_years() -> None:
    study = load_study(SAMPLE_DIR)
    rows = project_study(study)
    expected = len(study.regions) * len(study.scenarios) * (study.assumptions.horizon_years + 1)
    assert len(rows) == expected
