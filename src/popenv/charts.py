"""Optional matplotlib charts for scenario comparisons."""

from __future__ import annotations

from pathlib import Path
from typing import Sequence

from popenv.model import (
    ProjectionRow,
    aggregate_by_scenario_year,
    aggregate_by_scenario_year_bound,
    central_rows,
    scenario_order,
)

CHART_SPECS = (
    ("population", "Population", "Persons"),
    ("co2_tonnes", "CO2 emissions", "Tonnes CO2 per year"),
    ("energy_kwh", "Energy demand", "kWh per year"),
    ("water_m3", "Water use", "Cubic metres per year"),
    ("land_use_ha", "Land-use demand", "Hectares"),
    ("land_use_pressure", "Land-use pressure", "Demand / land area"),
)


def matplotlib_available() -> bool:
    try:
        import matplotlib  # noqa: F401
    except ImportError:
        return False
    return True


def write_charts(rows: Sequence[ProjectionRow], output_dir: str | Path) -> list[Path]:
    """Write aggregate scenario charts. Returns an empty list if matplotlib is missing."""
    if not matplotlib_available():
        return []

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    plotted = central_rows(rows)
    totals = aggregate_by_scenario_year(plotted)
    scenarios = scenario_order({row.scenario for row in plotted})
    years = sorted({row.year for row in plotted})
    bounds = {row.bound for row in rows}
    band_totals = (
        aggregate_by_scenario_year_bound(rows) if {"low", "high"} <= bounds else None
    )
    written: list[Path] = []

    for field, title, ylabel in CHART_SPECS:
        figure, axis = plt.subplots(figsize=(8, 4.5))
        for scenario in scenarios:
            series = [totals[(scenario, year)][field] for year in years]
            axis.plot(years, series, marker="o", markersize=3, label=scenario)
            if band_totals is not None:
                low = [band_totals[("low", scenario, year)][field] for year in years]
                high = [band_totals[("high", scenario, year)][field] for year in years]
                lower = [min(a, b) for a, b in zip(low, high)]
                upper = [max(a, b) for a, b in zip(low, high)]
                axis.fill_between(years, lower, upper, alpha=0.12)
        axis.set_title(f"{title} by population scenario")
        axis.set_xlabel("Year")
        axis.set_ylabel(ylabel)
        axis.legend(title="Scenario")
        axis.grid(True, alpha=0.3)
        figure.tight_layout()
        path = directory / f"{field}.png"
        figure.savefig(path, dpi=120)
        plt.close(figure)
        written.append(path)

    return written
