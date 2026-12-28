"""Scenario projection math for population and environmental indicators."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Iterable, Sequence

from popenv.data import Assumptions, PopulationScenario, RegionBaseline, StudyInputs
from popenv.errors import ValidationError

HECTARES_PER_KM2 = 100.0


@dataclass(frozen=True)
class ProjectionRow:
    region_id: str
    region_name: str
    scenario: str
    year: int
    years_from_baseline: int
    population: float
    gdp_per_capita: float
    gdp: float
    co2_tonnes_per_gdp: float
    co2_tonnes: float
    energy_kwh_per_capita: float
    energy_kwh: float
    water_m3_per_capita: float
    water_m3: float
    land_ha_per_capita: float
    land_use_ha: float
    land_area_km2: float
    land_use_pressure: float
    annual_population_growth_rate: float
    data_status: str | None = None

    def as_dict(self) -> dict[str, object]:
        return asdict(self)

    @property
    def energy_intensity_per_gdp(self) -> float:
        return self.energy_kwh_per_capita / self.gdp_per_capita

    @property
    def water_intensity_per_gdp(self) -> float:
        return self.water_m3_per_capita / self.gdp_per_capita

    @property
    def land_intensity_per_gdp(self) -> float:
        return self.land_ha_per_capita / self.gdp_per_capita


def compound_growth(base_value: float, annual_rate: float, years: int) -> float:
    """Return `base_value * (1 + annual_rate) ** years`."""
    if years < 0:
        raise ValidationError("years must be 0 or greater")
    if annual_rate <= -1:
        raise ValidationError("annual_rate must be greater than -1")
    return base_value * ((1.0 + annual_rate) ** years)


def project_region_scenario(
    region: RegionBaseline,
    scenario: PopulationScenario,
    assumptions: Assumptions,
) -> list[ProjectionRow]:
    """Project one region under one population scenario."""
    rows: list[ProjectionRow] = []
    for years in range(assumptions.horizon_years + 1):
        population = compound_growth(
            region.population, scenario.annual_population_growth_rate, years
        )
        gdp_per_capita = compound_growth(
            region.gdp_per_capita, assumptions.gdp_per_capita_annual_growth, years
        )
        gdp = population * gdp_per_capita
        co2_intensity = compound_growth(
            region.co2_tonnes_per_gdp, assumptions.co2_intensity_annual_change, years
        )
        energy_per_capita = compound_growth(
            region.energy_kwh_per_capita,
            assumptions.energy_per_capita_annual_change,
            years,
        )
        water_per_capita = compound_growth(
            region.water_m3_per_capita,
            assumptions.water_per_capita_annual_change,
            years,
        )
        land_per_capita = compound_growth(
            region.land_ha_per_capita,
            assumptions.land_per_capita_annual_change,
            years,
        )
        land_use_ha = population * land_per_capita
        land_area_ha = region.land_area_km2 * HECTARES_PER_KM2
        rows.append(
            ProjectionRow(
                region_id=region.region_id,
                region_name=region.region_name,
                scenario=scenario.name,
                year=region.base_year + years,
                years_from_baseline=years,
                population=population,
                gdp_per_capita=gdp_per_capita,
                gdp=gdp,
                co2_tonnes_per_gdp=co2_intensity,
                co2_tonnes=population * gdp_per_capita * co2_intensity,
                energy_kwh_per_capita=energy_per_capita,
                energy_kwh=population * energy_per_capita,
                water_m3_per_capita=water_per_capita,
                water_m3=population * water_per_capita,
                land_ha_per_capita=land_per_capita,
                land_use_ha=land_use_ha,
                land_area_km2=region.land_area_km2,
                land_use_pressure=land_use_ha / land_area_ha,
                annual_population_growth_rate=scenario.annual_population_growth_rate,
                data_status=region.data_status,
            )
        )
    return rows


def project_study(inputs: StudyInputs) -> list[ProjectionRow]:
    """Project every region under every loaded scenario."""
    rows: list[ProjectionRow] = []
    for scenario in inputs.scenarios:
        for region in inputs.regions:
            rows.extend(project_region_scenario(region, scenario, inputs.assumptions))
    return rows


def rows_for(
    rows: Sequence[ProjectionRow],
    *,
    scenario: str | None = None,
    region_id: str | None = None,
    year: int | None = None,
) -> list[ProjectionRow]:
    selected = list(rows)
    if scenario is not None:
        selected = [row for row in selected if row.scenario == scenario]
    if region_id is not None:
        selected = [row for row in selected if row.region_id == region_id]
    if year is not None:
        selected = [row for row in selected if row.year == year]
    return selected


def horizon_year(rows: Sequence[ProjectionRow]) -> int:
    if not rows:
        raise ValidationError("No projection rows available")
    return max(row.year for row in rows)


def aggregate_by_scenario_year(
    rows: Sequence[ProjectionRow],
) -> dict[tuple[str, int], dict[str, float]]:
    """Sum extensive indicators by scenario and year."""
    totals: dict[tuple[str, int], dict[str, float]] = {}
    for row in rows:
        key = (row.scenario, row.year)
        bucket = totals.setdefault(
            key,
            {
                "population": 0.0,
                "gdp": 0.0,
                "co2_tonnes": 0.0,
                "energy_kwh": 0.0,
                "water_m3": 0.0,
                "land_use_ha": 0.0,
                "land_area_km2": 0.0,
            },
        )
        bucket["population"] += row.population
        bucket["gdp"] += row.gdp
        bucket["co2_tonnes"] += row.co2_tonnes
        bucket["energy_kwh"] += row.energy_kwh
        bucket["water_m3"] += row.water_m3
        bucket["land_use_ha"] += row.land_use_ha
        bucket["land_area_km2"] += row.land_area_km2
    for bucket in totals.values():
        land_area_ha = bucket["land_area_km2"] * HECTARES_PER_KM2
        bucket["land_use_pressure"] = (
            bucket["land_use_ha"] / land_area_ha if land_area_ha else 0.0
        )
        bucket["gdp_per_capita"] = (
            bucket["gdp"] / bucket["population"] if bucket["population"] else 0.0
        )
    return totals


def check_ipat_identity(row: ProjectionRow, *, rel_tol: float = 1e-9) -> bool:
    """Return True when reported CO2 equals P × A × T within tolerance."""
    expected = row.population * row.gdp_per_capita * row.co2_tonnes_per_gdp
    if expected == 0:
        return abs(row.co2_tonnes) <= rel_tol
    return abs(row.co2_tonnes - expected) / abs(expected) <= rel_tol


def scenario_order(names: Iterable[str]) -> list[str]:
    preferred = ["low", "medium", "high"]
    remaining = [name for name in names if name not in preferred]
    return [name for name in preferred if name in set(names)] + sorted(remaining)
