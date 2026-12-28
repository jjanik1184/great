from __future__ import annotations

from pathlib import Path

import pytest

from popenv.data import load_assumptions, load_regions, load_scenarios, load_study
from popenv.errors import ValidationError
from tests.conftest import SAMPLE_DIR


def test_sample_study_loads_and_is_marked_illustrative() -> None:
    study = load_study(SAMPLE_DIR)
    assert len(study.regions) == 3
    assert [scenario.name for scenario in study.scenarios] == ["low", "medium", "high"]
    assert study.assumptions.horizon_years == 30
    assert study.assumptions.clean_energy_transition_rate == 0.008
    assert study.sensitivity is not None
    assert study.illustrative_only is True
    assert all(region.data_status == "illustrative_example" for region in study.regions)


def test_comment_lines_are_ignored() -> None:
    regions = load_regions(SAMPLE_DIR / "regions.csv")
    assert regions[0].region_id == "ILL-N"


def test_missing_column_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "regions.csv"
    path.write_text("region_id,region_name\nA,Example\n", encoding="utf-8")
    with pytest.raises(ValidationError, match="missing required column"):
        load_regions(path)


def test_negative_population_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "regions.csv"
    path.write_text(
        "\n".join(
            [
                "region_id,region_name,base_year,population,gdp_per_capita,co2_tonnes_per_gdp,energy_kwh_per_capita,water_m3_per_capita,land_ha_per_capita,land_area_km2",
                "A,Example,2020,-10,1000,0.1,10,10,0.1,100",
            ]
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValidationError, match="population must be greater than 0"):
        load_regions(path)


def test_duplicate_region_id_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "regions.csv"
    header = (
        "region_id,region_name,base_year,population,gdp_per_capita,"
        "co2_tonnes_per_gdp,energy_kwh_per_capita,water_m3_per_capita,"
        "land_ha_per_capita,land_area_km2"
    )
    row = "A,Example,2020,100,1000,0.1,10,10,0.1,100"
    path.write_text("\n".join([header, row, row]), encoding="utf-8")
    with pytest.raises(ValidationError, match="duplicate region_id"):
        load_regions(path)


def test_missing_required_scenario_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "population_scenarios.csv"
    path.write_text(
        "scenario,annual_population_growth_rate\nlow,0.01\nmedium,0.02\n",
        encoding="utf-8",
    )
    with pytest.raises(ValidationError, match="missing required scenario"):
        load_scenarios(path)


def test_growth_rate_must_keep_compound_factor_positive(tmp_path: Path) -> None:
    path = tmp_path / "population_scenarios.csv"
    path.write_text(
        "\n".join(
            [
                "scenario,annual_population_growth_rate",
                "low,-1.0",
                "medium,0.01",
                "high,0.02",
            ]
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValidationError, match="greater than -1"):
        load_scenarios(path)


def test_missing_assumption_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "assumptions.csv"
    path.write_text("parameter,value\nhorizon_years,10\n", encoding="utf-8")
    with pytest.raises(ValidationError, match="missing required parameter"):
        load_assumptions(path)


def test_missing_data_directory_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValidationError, match="Data directory does not exist"):
        load_study(tmp_path / "absent")


def test_region_specific_scenarios_load(tmp_path: Path) -> None:
    path = tmp_path / "population_scenarios.csv"
    path.write_text(
        "\n".join(
            [
                "region_id,scenario,annual_population_growth_rate",
                "NGA,low,0.01",
                "NGA,medium,0.02",
                "NGA,high,0.03",
                "JPN,low,-0.01",
                "JPN,medium,-0.005",
                "JPN,high,0.0",
            ]
        ),
        encoding="utf-8",
    )
    scenarios = load_scenarios(path)
    assert len(scenarios) == 6
    japan_medium = next(
        item for item in scenarios if item.region_id == "JPN" and item.name == "medium"
    )
    assert japan_medium.annual_population_growth_rate == pytest.approx(-0.005)
