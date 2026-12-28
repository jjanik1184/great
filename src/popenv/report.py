"""Write CSV projections and a Markdown summary report."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Sequence

from popenv.data import StudyInputs
from popenv.model import (
    ProjectionRow,
    aggregate_by_scenario_year,
    aggregate_by_scenario_year_bound,
    central_rows,
    horizon_year,
    scenario_order,
)

CSV_FIELDS = (
    "region_id",
    "region_name",
    "scenario",
    "year",
    "years_from_baseline",
    "population",
    "gdp_per_capita",
    "gdp",
    "co2_tonnes_per_gdp",
    "co2_tonnes",
    "energy_kwh_per_capita",
    "energy_kwh",
    "water_m3_per_capita",
    "water_m3",
    "land_ha_per_capita",
    "land_use_ha",
    "land_area_km2",
    "land_use_pressure",
    "annual_population_growth_rate",
    "data_status",
    "bound",
    "urban_share",
    "clean_energy_transition_rate",
    "technology_efficiency_annual_improvement",
    "urbanization_annual_shift",
)


def write_projections_csv(rows: Sequence[ProjectionRow], path: str | Path) -> Path:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for row in rows:
            payload = row.as_dict()
            writer.writerow({field: payload.get(field, "") for field in CSV_FIELDS})
    return output


def write_summary_markdown(
    inputs: StudyInputs,
    rows: Sequence[ProjectionRow],
    path: str | Path,
    *,
    chart_paths: Sequence[Path] | None = None,
) -> Path:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        render_summary_markdown(inputs, rows, chart_paths=chart_paths),
        encoding="utf-8",
    )
    return output


def render_summary_markdown(
    inputs: StudyInputs,
    rows: Sequence[ProjectionRow],
    *,
    chart_paths: Sequence[Path] | None = None,
) -> str:
    plotted = central_rows(rows)
    end_year = horizon_year(plotted)
    start_year = min(row.year for row in plotted)
    totals = aggregate_by_scenario_year(plotted)
    scenarios = scenario_order({row.scenario for row in plotted})
    bounds = sorted({row.bound for row in rows})
    lines: list[str] = [
        "# Population Growth & Environmental Impact Summary",
        "",
        _provenance_paragraph(inputs),
        "",
        "## Run coverage",
        "",
        f"- Regions: {len(inputs.regions)}",
        f"- Scenarios: {', '.join(scenarios)}",
        f"- Years: {start_year}–{end_year} ({inputs.assumptions.horizon_years}-year horizon)",
        f"- Shared affluence growth: {_pct(inputs.assumptions.gdp_per_capita_annual_growth)} per year",
        f"- Shared CO2 intensity change: {_pct(inputs.assumptions.co2_intensity_annual_change)} per year",
        f"- Clean-energy transition rate: {_pct(inputs.assumptions.clean_energy_transition_rate)} per year",
        f"- Technology efficiency improvement: {_pct(inputs.assumptions.technology_efficiency_annual_improvement)} per year",
        f"- Urbanization shift: {_pct(inputs.assumptions.urbanization_annual_shift)} of population share per year",
        f"- Sensitivity bounds: {', '.join(bounds)}",
        "",
        "## Aggregate comparison at the horizon year",
        "",
        "Totals sum extensive indicators across regions. Intensities are not averaged here.",
        "",
        "| Scenario | Population | CO2 (tonnes) | Energy (kWh) | Water (m³) | Land use (ha) | Land-use pressure |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]

    for scenario in scenarios:
        bucket = totals[(scenario, end_year)]
        lines.append(
            "| {scenario} | {population} | {co2} | {energy} | {water} | {land} | {pressure} |".format(
                scenario=scenario,
                population=_num(bucket["population"], 0),
                co2=_num(bucket["co2_tonnes"], 0),
                energy=_num(bucket["energy_kwh"], 0),
                water=_num(bucket["water_m3"], 0),
                land=_num(bucket["land_use_ha"], 0),
                pressure=_num(bucket["land_use_pressure"], 3),
            )
        )

    lines.extend(
        [
            "",
            "## Change from baseline to horizon",
            "",
            "| Scenario | Population change | CO2 change | Energy change | Water change | Land-use change |",
            "| --- | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    baseline_totals = {scenario: totals[(scenario, start_year)] for scenario in scenarios}
    for scenario in scenarios:
        start = baseline_totals[scenario]
        end = totals[(scenario, end_year)]
        lines.append(
            "| {scenario} | {population} | {co2} | {energy} | {water} | {land} |".format(
                scenario=scenario,
                population=_pct_change(start["population"], end["population"]),
                co2=_pct_change(start["co2_tonnes"], end["co2_tonnes"]),
                energy=_pct_change(start["energy_kwh"], end["energy_kwh"]),
                water=_pct_change(start["water_m3"], end["water_m3"]),
                land=_pct_change(start["land_use_ha"], end["land_use_ha"]),
            )
        )

    lines.extend(["", "## Region detail at the horizon year", ""])
    for region in inputs.regions:
        lines.extend(
            [
                f"### {region.region_name} (`{region.region_id}`)",
                "",
                "| Scenario | Population | CO2 (tonnes) | Energy (kWh) | Water (m³) | Land-use pressure |",
                "| --- | ---: | ---: | ---: | ---: | ---: |",
            ]
        )
        for scenario in scenarios:
            match = next(
                row
                for row in plotted
                if row.region_id == region.region_id
                and row.scenario == scenario
                and row.year == end_year
            )
            lines.append(
                "| {scenario} | {population} | {co2} | {energy} | {water} | {pressure} |".format(
                    scenario=scenario,
                    population=_num(match.population, 0),
                    co2=_num(match.co2_tonnes, 0),
                    energy=_num(match.energy_kwh, 0),
                    water=_num(match.water_m3, 0),
                    pressure=_num(match.land_use_pressure, 3),
                )
            )
        lines.append("")

    if inputs.sensitivity and {"low", "high"} <= set(bounds):
        band_totals = aggregate_by_scenario_year_bound(rows)
        lines.extend(
            [
                "## Sensitivity bands at the horizon year",
                "",
                "Each bound applies the matching low, central, or high parameter set from `sensitivity.csv`. "
                "The table uses the medium population scenario.",
                "",
                "| Bound | Population | CO2 (tonnes) | Energy (kWh) | Water (m³) | Land use (ha) |",
                "| --- | ---: | ---: | ---: | ---: | ---: |",
            ]
        )
        for bound in ("low", "central", "high"):
            bucket = band_totals[(bound, "medium", end_year)]
            lines.append(
                "| {bound} | {population} | {co2} | {energy} | {water} | {land} |".format(
                    bound=bound,
                    population=_num(bucket["population"], 0),
                    co2=_num(bucket["co2_tonnes"], 0),
                    energy=_num(bucket["energy_kwh"], 0),
                    water=_num(bucket["water_m3"], 0),
                    land=_num(bucket["land_use_ha"], 0),
                )
            )
        lines.append("")

    lines.extend(
        [
            "## Method notes",
            "",
            "- Impact accounting follows IPAT: Impact = Population × Affluence × Technology.",
            "- Population follows the scenario growth rate. Affluence and intensity paths are shared across scenarios unless the assumptions file is changed.",
            "- Clean-energy transition reduces CO2 intensity. Technology efficiency reduces energy, water, and land intensity. Urbanization shifts land, energy, and water intensity using documented elasticities.",
            "- Sensitivity bands apply combined low / central / high parameter sets. They are screening ranges, not probabilistic forecasts.",
            "- See `docs/methodology.md` for indicator definitions, equations, assumptions, and limitations.",
            "",
        ]
    )

    if chart_paths:
        lines.extend(["## Charts", ""])
        for chart in chart_paths:
            lines.append(f"- `{chart.as_posix()}`")
        lines.append("")

    return "\n".join(lines)


def format_console_summary(inputs: StudyInputs, rows: Sequence[ProjectionRow]) -> str:
    plotted = central_rows(rows)
    end_year = horizon_year(plotted)
    totals = aggregate_by_scenario_year(plotted)
    scenarios = scenario_order({row.scenario for row in plotted})
    lines = [
        _provenance_paragraph(inputs),
        "",
        f"Horizon year: {end_year}",
        f"{'Scenario':<10} {'Population':>16} {'CO2 tonnes':>16} {'Energy kWh':>16} {'Water m3':>16}",
    ]
    for scenario in scenarios:
        bucket = totals[(scenario, end_year)]
        lines.append(
            f"{scenario:<10} {bucket['population']:16,.0f} {bucket['co2_tonnes']:16,.0f} "
            f"{bucket['energy_kwh']:16,.0f} {bucket['water_m3']:16,.0f}"
        )
    return "\n".join(lines)


def _provenance_paragraph(inputs: StudyInputs) -> str:
    if inputs.illustrative_only:
        return (
            "**Data notice:** every region row is marked `illustrative_example`. "
            "These figures are invented sample values for running and testing the pipeline. "
            "They are not UN, World Bank, Our World in Data, or other agency statistics."
        )
    source = inputs.source_dir.as_posix() if inputs.source_dir else "the supplied CSV files"
    return (
        f"Inputs were loaded from `{source}`. Confirm units, indicator definitions, "
        "and source citations before interpreting the projections."
    )


def _num(value: float, digits: int) -> str:
    return f"{value:,.{digits}f}"


def _pct(rate: float) -> str:
    return f"{rate * 100:.2f}%"


def _pct_change(start: float, end: float) -> str:
    if start == 0:
        return "n/a"
    change = ((end / start) - 1.0) * 100
    if abs(change) < 0.05:
        return "0.0%"
    return f"{change:+.1f}%"
