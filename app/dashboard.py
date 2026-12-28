"""Lightweight Streamlit dashboard for scenario exploration.

Install optional extras first:

    python -m pip install -e ".[explore]"
    streamlit run app/dashboard.py
"""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from popenv.data import PopulationScenario, load_study
from popenv.model import project_region_scenario, rows_for

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DIRS = {
    "Illustrative sample": ROOT / "data" / "sample",
    "Public contrast extract": ROOT / "data" / "public",
}


def main() -> None:
    st.set_page_config(
        page_title="GREAT — Global Resources, Ecology & Anthropogenic Trends",
        layout="wide",
    )
    st.title("GREAT (Global Resources, Ecology & Anthropogenic Trends)")
    st.caption(
        "Explore IPAT projections with population-growth, clean-energy, efficiency, "
        "and urbanization levers. The underlying package is popenv. "
        "Sample numbers are illustrative unless you load a public extract."
    )

    dataset_label = st.sidebar.selectbox("Dataset", list(DEFAULT_DIRS))
    data_dir = DEFAULT_DIRS[dataset_label]
    if not data_dir.is_dir():
        st.error(f"Data directory not found: {data_dir}")
        st.stop()

    study = load_study(data_dir)
    if study.illustrative_only:
        st.warning(
            "This dataset is marked illustrative_example. The figures are invented "
            "and are not agency statistics."
        )
    else:
        st.info(f"Loaded inputs from `{data_dir}`. Confirm metadata before citing results.")

    region_names = {region.region_id: region.region_name for region in study.regions}
    selected_ids = st.sidebar.multiselect(
        "Regions",
        options=list(region_names),
        default=list(region_names),
        format_func=lambda region_id: region_names[region_id],
    )
    scenario_name = st.sidebar.selectbox("Population scenario", ["low", "medium", "high"], index=1)
    override_growth = st.sidebar.checkbox("Override population growth for selected regions", value=False)
    growth_override = st.sidebar.slider(
        "Annual population growth rate",
        min_value=-0.02,
        max_value=0.04,
        value=0.007,
        step=0.001,
        format="%.3f",
        disabled=not override_growth,
    )
    clean_energy = st.sidebar.slider(
        "Clean-energy transition rate",
        min_value=0.0,
        max_value=0.03,
        value=float(study.assumptions.clean_energy_transition_rate),
        step=0.001,
        format="%.3f",
    )
    efficiency = st.sidebar.slider(
        "Technology efficiency improvement",
        min_value=0.0,
        max_value=0.03,
        value=float(study.assumptions.technology_efficiency_annual_improvement),
        step=0.001,
        format="%.3f",
    )
    urbanization = st.sidebar.slider(
        "Urbanization shift (share per year)",
        min_value=-0.01,
        max_value=0.02,
        value=float(study.assumptions.urbanization_annual_shift),
        step=0.001,
        format="%.3f",
    )

    if not selected_ids:
        st.warning("Select at least one region.")
        st.stop()

    assumptions = study.assumptions.replaced(
        clean_energy_transition_rate=clean_energy,
        technology_efficiency_annual_improvement=efficiency,
        urbanization_annual_shift=urbanization,
    )
    rows = []
    for region in study.regions:
        if region.region_id not in selected_ids:
            continue
        loaded = study.scenario_for(region.region_id, scenario_name)
        scenario = PopulationScenario(
            name=scenario_name,
            annual_population_growth_rate=(
                growth_override if override_growth else loaded.annual_population_growth_rate
            ),
            description="Dashboard override" if override_growth else loaded.description,
            region_id=region.region_id,
        )
        rows.extend(project_region_scenario(region, scenario, assumptions))

    end_year = max(row.year for row in rows)
    horizon = [row for row in rows if row.year == end_year]
    totals = {
        "population": sum(row.population for row in horizon),
        "co2_tonnes": sum(row.co2_tonnes for row in horizon),
        "energy_kwh": sum(row.energy_kwh for row in horizon),
        "water_m3": sum(row.water_m3 for row in horizon),
    }

    metric_row_1 = st.columns(2)
    metric_row_2 = st.columns(2)
    metric_row_1[0].metric("Horizon population", f"{totals['population']:,.0f}")
    metric_row_1[1].metric("Horizon CO2 (t)", f"{totals['co2_tonnes']:,.0f}")
    metric_row_2[0].metric("Horizon energy (billion kWh)", f"{totals['energy_kwh'] / 1_000_000_000:,.1f}")
    metric_row_2[1].metric("Horizon water (billion m³)", f"{totals['water_m3'] / 1_000_000_000:,.2f}")

    chart_fields = {
        "Population": "population",
        "CO2 emissions": "co2_tonnes",
        "Energy demand": "energy_kwh",
        "Water use": "water_m3",
    }
    years = sorted({row.year for row in rows})
    for title, field in chart_fields.items():
        series = {
            region_names[region_id]: [
                rows_for(rows, region_id=region_id, year=year)[0].as_dict()[field] for year in years
            ]
            for region_id in selected_ids
        }
        st.subheader(title)
        st.line_chart({"year": [str(year) for year in years], **series}, x="year")

    st.subheader("Horizon detail")
    st.dataframe(
        [
            {
                "region": row.region_name,
                "year": row.year,
                "population": row.population,
                "co2_tonnes": row.co2_tonnes,
                "energy_kwh": row.energy_kwh,
                "water_m3": row.water_m3,
                "land_use_pressure": row.land_use_pressure,
                "urban_share": row.urban_share,
            }
            for row in horizon
        ],
        use_container_width=True,
    )


if __name__ == "__main__":
    main()
