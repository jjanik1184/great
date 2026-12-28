from __future__ import annotations

from pathlib import Path

import pytest

from popenv.data import load_assumptions, load_sensitivity, load_study
from popenv.errors import ValidationError
from popenv.model import (
    check_ipat_identity,
    compound_growth,
    horizon_year,
    project_study,
    rows_for,
)
from tests.conftest import SAMPLE_DIR


def test_zero_policy_levers_match_plain_compound_paths() -> None:
    study = load_study(SAMPLE_DIR)
    assumptions = study.assumptions.replaced(
        clean_energy_transition_rate=0.0,
        technology_efficiency_annual_improvement=0.0,
        urbanization_annual_shift=0.0,
    )
    study = type(study)(
        regions=study.regions,
        scenarios=study.scenarios,
        assumptions=assumptions,
        source_dir=study.source_dir,
        sensitivity=None,
    )
    rows = project_study(study)
    region = study.regions[0]
    years = 10
    row = rows_for(rows, scenario="medium", region_id=region.region_id, year=region.base_year + years)[0]
    expected_energy = compound_growth(
        region.energy_kwh_per_capita,
        assumptions.energy_per_capita_annual_change,
        years,
    )
    expected_co2_intensity = compound_growth(
        region.co2_tonnes_per_gdp,
        assumptions.co2_intensity_annual_change,
        years,
    )
    assert row.energy_kwh_per_capita == pytest.approx(expected_energy)
    assert row.co2_tonnes_per_gdp == pytest.approx(expected_co2_intensity)
    assert check_ipat_identity(row)


def test_clean_energy_transition_lowers_horizon_co2() -> None:
    study = load_study(SAMPLE_DIR)
    baseline = project_study(
        type(study)(
            regions=study.regions,
            scenarios=study.scenarios,
            assumptions=study.assumptions.replaced(clean_energy_transition_rate=0.0),
            source_dir=study.source_dir,
        )
    )
    faster = project_study(
        type(study)(
            regions=study.regions,
            scenarios=study.scenarios,
            assumptions=study.assumptions.replaced(clean_energy_transition_rate=0.02),
            source_dir=study.source_dir,
        )
    )
    end_year = horizon_year(baseline)
    region_id = study.regions[0].region_id
    base_co2 = rows_for(baseline, scenario="medium", region_id=region_id, year=end_year)[0].co2_tonnes
    fast_co2 = rows_for(faster, scenario="medium", region_id=region_id, year=end_year)[0].co2_tonnes
    assert fast_co2 < base_co2


def test_efficiency_improvement_lowers_energy_water_and_land() -> None:
    study = load_study(SAMPLE_DIR)
    slow = project_study(
        type(study)(
            regions=study.regions,
            scenarios=study.scenarios,
            assumptions=study.assumptions.replaced(technology_efficiency_annual_improvement=0.0),
            source_dir=study.source_dir,
        )
    )
    fast = project_study(
        type(study)(
            regions=study.regions,
            scenarios=study.scenarios,
            assumptions=study.assumptions.replaced(technology_efficiency_annual_improvement=0.02),
            source_dir=study.source_dir,
        )
    )
    end_year = horizon_year(slow)
    region_id = study.regions[1].region_id
    slow_row = rows_for(slow, scenario="medium", region_id=region_id, year=end_year)[0]
    fast_row = rows_for(fast, scenario="medium", region_id=region_id, year=end_year)[0]
    assert fast_row.energy_kwh < slow_row.energy_kwh
    assert fast_row.water_m3 < slow_row.water_m3
    assert fast_row.land_use_ha < slow_row.land_use_ha


def test_urbanization_shift_changes_land_and_energy_intensity() -> None:
    study = load_study(SAMPLE_DIR)
    still = project_study(
        type(study)(
            regions=study.regions,
            scenarios=study.scenarios,
            assumptions=study.assumptions.replaced(urbanization_annual_shift=0.0),
            source_dir=study.source_dir,
        )
    )
    urbanizing = project_study(
        type(study)(
            regions=study.regions,
            scenarios=study.scenarios,
            assumptions=study.assumptions.replaced(urbanization_annual_shift=0.01),
            source_dir=study.source_dir,
        )
    )
    end_year = horizon_year(still)
    region_id = study.regions[2].region_id
    still_row = rows_for(still, scenario="medium", region_id=region_id, year=end_year)[0]
    urban_row = rows_for(urbanizing, scenario="medium", region_id=region_id, year=end_year)[0]
    assert urban_row.urban_share > still_row.urban_share
    assert urban_row.land_ha_per_capita < still_row.land_ha_per_capita
    assert urban_row.energy_kwh_per_capita > still_row.energy_kwh_per_capita


def test_sensitivity_bands_write_low_central_and_high_rows() -> None:
    study = load_study(SAMPLE_DIR)
    assert study.sensitivity is not None
    rows = project_study(study, include_sensitivity=True)
    bounds = {row.bound for row in rows}
    assert bounds == {"low", "central", "high"}
    expected = (
        len(study.regions)
        * len(study.scenarios)
        * (study.assumptions.horizon_years + 1)
        * 3
    )
    assert len(rows) == expected
    end_year = horizon_year(rows)
    region_id = study.regions[0].region_id
    co2 = {
        bound: rows_for(
            rows, scenario="medium", region_id=region_id, year=end_year, bound=bound
        )[0].co2_tonnes
        for bound in ("low", "central", "high")
    }
    assert len(set(co2.values())) == 3


def test_invalid_policy_rate_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "assumptions.csv"
    path.write_text(
        "\n".join(
            [
                "parameter,value",
                "gdp_per_capita_annual_growth,0.01",
                "co2_intensity_annual_change,-0.01",
                "energy_per_capita_annual_change,-0.01",
                "water_per_capita_annual_change,-0.01",
                "land_per_capita_annual_change,-0.01",
                "horizon_years,10",
                "clean_energy_transition_rate,1.0",
            ]
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValidationError, match="less than 1"):
        load_assumptions(path)


def test_sensitivity_central_must_match_assumptions(tmp_path: Path) -> None:
    assumptions = load_assumptions(SAMPLE_DIR / "assumptions.csv")
    path = tmp_path / "sensitivity.csv"
    path.write_text(
        "parameter,low,central,high\n"
        "gdp_per_capita_annual_growth,0.01,0.99,0.03\n",
        encoding="utf-8",
    )
    with pytest.raises(ValidationError, match="must match assumptions"):
        load_sensitivity(path, assumptions)
