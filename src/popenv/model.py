"""Scenario projection math for population and environmental indicators."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Iterable, Sequence

from popenv.data import (
    DEFAULT_URBAN_SHARE,
    Assumptions,
    PopulationScenario,
    RegionBaseline,
    StudyInputs,
)
from popenv.errors import ValidationError

HECTARES_PER_KM2 = 100.0
SENSITIVITY_BOUNDS = ("low", "central", "high")

# Documented screening elasticities: a +0.10 change in urban share scales the intensity.
URBAN_LAND_ELASTICITY = -0.40
URBAN_ENERGY_ELASTICITY = 0.15
URBAN_WATER_ELASTICITY = 0.10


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
    bound: str = "central"
    urban_share: float | None = None
    clean_energy_transition_rate: float = 0.0
    technology_efficiency_annual_improvement: float = 0.0
    urbanization_annual_shift: float = 0.0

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


def _clamp(value: float, lower: float, upper: float) -> float:
    return max(lower, min(upper, value))


def urban_share_at(region: RegionBaseline, assumptions: Assumptions, years: int) -> float:
    baseline = region.urban_share if region.urban_share is not None else DEFAULT_URBAN_SHARE
    return _clamp(baseline + assumptions.urbanization_annual_shift * years, 0.0, 1.0)


def project_region_scenario(
    region: RegionBaseline,
    scenario: PopulationScenario,
    assumptions: Assumptions,
    *,
    bound: str = "central",
) -> list[ProjectionRow]:
    """Project one region under one population scenario."""
    if assumptions.clean_energy_transition_rate < 0 or assumptions.clean_energy_transition_rate >= 1:
        raise ValidationError("clean_energy_transition_rate must be at least 0 and less than 1")
    if (
        assumptions.technology_efficiency_annual_improvement < 0
        or assumptions.technology_efficiency_annual_improvement >= 1
    ):
        raise ValidationError(
            "technology_efficiency_annual_improvement must be at least 0 and less than 1"
        )

    rows: list[ProjectionRow] = []
    baseline_urban = region.urban_share if region.urban_share is not None else DEFAULT_URBAN_SHARE
    for years in range(assumptions.horizon_years + 1):
        population = compound_growth(
            region.population, scenario.annual_population_growth_rate, years
        )
        gdp_per_capita = compound_growth(
            region.gdp_per_capita, assumptions.gdp_per_capita_annual_growth, years
        )
        gdp = population * gdp_per_capita
        urban_share = urban_share_at(region, assumptions, years)
        urban_delta = urban_share - baseline_urban
        efficiency_factor = (1.0 - assumptions.technology_efficiency_annual_improvement) ** years
        clean_factor = (1.0 - assumptions.clean_energy_transition_rate) ** years
        land_urban_factor = max(0.0, 1.0 + URBAN_LAND_ELASTICITY * urban_delta)
        energy_urban_factor = max(0.0, 1.0 + URBAN_ENERGY_ELASTICITY * urban_delta)
        water_urban_factor = max(0.0, 1.0 + URBAN_WATER_ELASTICITY * urban_delta)

        co2_intensity = (
            compound_growth(
                region.co2_tonnes_per_gdp, assumptions.co2_intensity_annual_change, years
            )
            * clean_factor
        )
        energy_per_capita = (
            compound_growth(
                region.energy_kwh_per_capita,
                assumptions.energy_per_capita_annual_change,
                years,
            )
            * efficiency_factor
            * energy_urban_factor
        )
        water_per_capita = (
            compound_growth(
                region.water_m3_per_capita,
                assumptions.water_per_capita_annual_change,
                years,
            )
            * efficiency_factor
            * water_urban_factor
        )
        land_per_capita = (
            compound_growth(
                region.land_ha_per_capita,
                assumptions.land_per_capita_annual_change,
                years,
            )
            * efficiency_factor
            * land_urban_factor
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
                bound=bound,
                urban_share=urban_share,
                clean_energy_transition_rate=assumptions.clean_energy_transition_rate,
                technology_efficiency_annual_improvement=(
                    assumptions.technology_efficiency_annual_improvement
                ),
                urbanization_annual_shift=assumptions.urbanization_annual_shift,
            )
        )
    return rows


def apply_bound(assumptions: Assumptions, inputs: StudyInputs, bound: str) -> Assumptions:
    if inputs.sensitivity is None or bound == "central":
        if bound == "central":
            return assumptions
        raise ValidationError("Sensitivity bounds are not loaded")
    updates = inputs.sensitivity.bound_map(bound)
    return assumptions.replaced(**updates)


def project_study(inputs: StudyInputs, *, include_sensitivity: bool = False) -> list[ProjectionRow]:
    """Project every region under every loaded scenario."""
    bounds = SENSITIVITY_BOUNDS if include_sensitivity and inputs.sensitivity else ("central",)
    rows: list[ProjectionRow] = []
    for bound in bounds:
        assumptions = apply_bound(inputs.assumptions, inputs, bound)
        for scenario_name in inputs.scenario_names:
            for region in inputs.regions:
                scenario = inputs.scenario_for(region.region_id, scenario_name)
                rows.extend(
                    project_region_scenario(region, scenario, assumptions, bound=bound)
                )
    return rows


def rows_for(
    rows: Sequence[ProjectionRow],
    *,
    scenario: str | None = None,
    region_id: str | None = None,
    year: int | None = None,
    bound: str | None = None,
) -> list[ProjectionRow]:
    selected = list(rows)
    if scenario is not None:
        selected = [row for row in selected if row.scenario == scenario]
    if region_id is not None:
        selected = [row for row in selected if row.region_id == region_id]
    if year is not None:
        selected = [row for row in selected if row.year == year]
    if bound is not None:
        selected = [row for row in selected if row.bound == bound]
    return selected


def horizon_year(rows: Sequence[ProjectionRow]) -> int:
    if not rows:
        raise ValidationError("No projection rows available")
    return max(row.year for row in rows)


def central_rows(rows: Sequence[ProjectionRow]) -> list[ProjectionRow]:
    selected = [row for row in rows if row.bound == "central"]
    return selected or list(rows)


def aggregate_by_scenario_year(
    rows: Sequence[ProjectionRow],
    *,
    bound: str | None = "central",
) -> dict[tuple[str, int], dict[str, float]]:
    """Sum extensive indicators by scenario and year."""
    selected = rows_for(rows, bound=bound) if bound is not None else list(rows)
    if bound == "central" and not selected:
        selected = list(rows)
    totals: dict[tuple[str, int], dict[str, float]] = {}
    for row in selected:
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


def aggregate_by_scenario_year_bound(
    rows: Sequence[ProjectionRow],
) -> dict[tuple[str, str, int], dict[str, float]]:
    """Sum extensive indicators by bound, scenario, and year."""
    totals: dict[tuple[str, str, int], dict[str, float]] = {}
    for row in rows:
        key = (row.bound, row.scenario, row.year)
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
