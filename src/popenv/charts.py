"""Optional matplotlib charts for scenario comparisons."""

from __future__ import annotations

from pathlib import Path
from typing import Sequence

from popenv.model import ProjectionRow, aggregate_by_scenario_year, scenario_order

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
    totals = aggregate_by_scenario_year(rows)
    scenarios = scenario_order({row.scenario for row in rows})
    years = sorted({row.year for row in rows})
    written: list[Path] = []

    for field, title, ylabel in CHART_SPECS:
        figure, axis = plt.subplots(figsize=(8, 4.5))
        for scenario in scenarios:
            series = [totals[(scenario, year)][field] for year in years]
            axis.plot(years, series, marker="o", markersize=3, label=scenario)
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
