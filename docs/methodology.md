# Methodology

This note describes the analytical framework used by the Population Growth & Environmental Impact Study pipeline. The goal is a transparent, reproducible bridge between demographic trajectories and a small set of environmental pressure indicators.

The sample inputs shipped in `data/sample/` are **illustrative example data**. They exist so the pipeline can be run and tested without downloading external files. They are not United Nations, World Bank, Our World in Data, or other agency figures.

## Purpose of the framework

Population projections and environmental accounts are often published separately. This study joins them in one workflow:

1. Load a baseline table of population and indicator intensities.
2. Apply low, medium, and high population-growth scenarios.
3. Hold a documented affluence path and technology (intensity) path fixed across those scenarios, unless the user supplies different assumptions.
4. Project four environmental indicators over a multi-decade horizon.
5. Write tables, a Markdown summary, and optional charts.

The comparison isolates the contribution of population growth under shared economic and technology assumptions. Users who want joint demographic–economic scenarios can edit the assumptions file or extend the model.

## IPAT identity

The accounting identity used throughout is:

```
Impact = Population × Affluence × Technology
```

or, in symbols,

```
I = P × A × T
```

| Term | Meaning in this pipeline | Operational measure |
| --- | --- | --- |
| **P** | Population | Persons in the region |
| **A** | Affluence | GDP per capita (currency units per person per year) |
| **T** | Technology | Impact per unit of GDP (indicator intensity) |

IPAT is an identity, not a causal model. It organizes the arithmetic so that a change in impact can be traced to population, affluence, or intensity. It does not estimate behavioral responses, prices, trade, or policy.

### How each indicator uses IPAT

**CO2 emissions** are computed directly from the identity:

```
T_CO2 = CO2 / GDP
I_CO2 = P × A × T_CO2
```

Baseline `co2_tonnes_per_gdp` is the technology term. Total GDP is `P × A`.

**Energy demand**, **water use**, and **land-use demand** are stored as per-capita intensities. They still satisfy IPAT because

```
T = (impact per person) / A
I = P × (impact per person) = P × A × T
```

The pipeline reports both the per-capita path and the implied technology intensity (`per_capita / A`) so the identity can be checked.

**Land-use pressure** is a second land metric:

```
land-use pressure = land-use demand (hectares) / land area (hectares)
```

Land area is converted from square kilometres with `1 km² = 100 ha`. Pressure can exceed 1 when illustrative demand exceeds the region's land area; that is a modelling signal, not a physical land-cover map.

## Demographic growth scenarios

Three named population trajectories are required:

| Scenario | Role |
| --- | --- |
| `low` | Lower annual population growth |
| `medium` | Central annual population growth |
| `high` | Higher annual population growth |

Each scenario supplies a constant annual growth rate `g_P`. Population in year `t` years after the baseline is

```
P(t) = P(0) × (1 + g_P) ^ t
```

The same rate is applied to every region in a given scenario. That is a simplifying assumption. Real UN World Population Prospects variants differ by country, age structure, fertility, mortality, and migration. Those details can be introduced later by replacing the constant-rate projector with a cohort or country-specific path, while keeping the same indicator accounting.

Affluence and technology paths are **shared** across the three population scenarios in the default configuration:

```
A(t)     = A(0) × (1 + g_A) ^ t
T_CO2(t) = T_CO2(0) × (1 + g_T,CO2) ^ t
e(t)     = e(0) × (1 + g_e) ^ t     # energy per capita
w(t)     = w(0) × (1 + g_w) ^ t     # water per capita
l(t)     = l(0) × (1 + g_l) ^ t     # land per capita
```

A negative intensity rate represents improvement (less impact per person or per unit of GDP). Rates must be greater than `-1` so that the compound factor stays positive.

The projection horizon is a whole number of years after each region's `base_year`. Output includes the baseline year (`t = 0`) through `base_year + horizon_years`.

## Indicator definitions

| Indicator | Output field | Unit | Definition |
| --- | --- | --- | --- |
| Population | `population` | persons | Compound growth from the scenario rate |
| GDP per capita | `gdp_per_capita` | currency / person / year | Compound growth from the shared affluence rate |
| GDP | `gdp` | currency / year | `population × gdp_per_capita` |
| CO2 emissions | `co2_tonnes` | tonnes CO2 / year | `P × A × T_CO2` |
| CO2 intensity | `co2_tonnes_per_gdp` | tonnes CO2 / currency | Technology term for CO2 |
| Energy demand | `energy_kwh` | kWh / year | `population × energy_kwh_per_capita` |
| Water use | `water_m3` | m³ / year | `population × water_m3_per_capita` |
| Land-use demand | `land_use_ha` | hectares | `population × land_ha_per_capita` |
| Land-use pressure | `land_use_pressure` | dimensionless | `land_use_ha / (land_area_km2 × 100)` |

Currency units are whatever the input table uses. The sample file labels GDP per capita as illustrative currency units per person; it is not a claim about US dollars in any real economy.

## Input tables

The loader expects three CSV files.

### Region baseline (`regions.csv`)

One row per region at a baseline year. Required columns:

- `region_id`, `region_name`, `base_year`
- `population`, `gdp_per_capita`
- `co2_tonnes_per_gdp`
- `energy_kwh_per_capita`, `water_m3_per_capita`, `land_ha_per_capita`
- `land_area_km2`

Optional column: `data_status`. Sample rows use `illustrative_example`.

### Population scenarios (`population_scenarios.csv`)

Required columns: `scenario`, `annual_population_growth_rate`. Optional: `description`.

The file must contain `low`, `medium`, and `high`.

### Shared assumptions (`assumptions.csv`)

A two-column (plus notes) parameter table. Required parameters:

- `gdp_per_capita_annual_growth`
- `co2_intensity_annual_change`
- `energy_per_capita_annual_change`
- `water_per_capita_annual_change`
- `land_per_capita_annual_change`
- `horizon_years`

Lines that are blank or start with `#` are ignored so files can carry provenance comments.

## Validation rules

The loader rejects a study when:

- a required file or column is missing
- a numeric field cannot be parsed
- population, GDP per capita, or land area is not strictly positive
- an intensity is negative
- a growth or intensity-change rate is not greater than `-1`
- region identifiers or scenario names are duplicated
- the three required scenario names are not all present
- `horizon_years` is not a positive integer
- `base_year` is not an integer

These checks keep silent spreadsheet errors from becoming projected impacts.

## Assumptions

Default sample assumptions, all illustrative:

- Population growth is constant within a scenario and identical across sample regions.
- Affluence grows at one shared annual rate.
- Technology and per-capita intensities change at constant annual rates.
- No migration reallocation among regions is modelled beyond the regional growth rates.
- Indicators scale with the accounting identities above; there is no price feedback, trade leakage, or saturation.
- Land area is fixed.
- The baseline year is taken from the region table; all sample regions share one baseline year.

When real public data are substituted, these assumptions should be revisited. Country-specific growth rates, historical intensity trends, and published scenario variants will usually replace the constant illustrative rates.

## Limitations

- IPAT allocates impact; it does not identify causes or policy effects.
- Constant exponential rates are a teaching and screening device. They are a poor substitute for cohort-component demographic projections.
- Per-capita energy, water, and land intensities mix household, industrial, and agricultural demand. They hide distribution within a region.
- CO2 intensity of GDP depends on energy mix, industrial structure, and accounting boundaries (territorial versus consumption-based).
- Land-use pressure as demand divided by area is not a land-cover model and does not track biodiversity, soil, or urban form.
- Aggregating regions by summation is valid for extensive totals (population, CO2, energy, water, land demand). It is not valid for intensities without weighting.
- Sample numbers must never be cited as observed statistics.

## Using public datasets

The CSV schema is intentionally small so public extracts can be reshaped into it:

- **UN World Population Prospects** for baseline population and published low / medium / high trajectories. Convert published totals into annual growth rates, or replace the constant-rate projector.
- **World Bank Open Data** for GDP per capita and, where available, related development indicators.
- **Our World in Data** for CO2, energy, and related environmental series that can be converted into per-capita or per-GDP intensities.

Document the download date, indicator codes, units, and any unit conversions next to the derived CSV files. Keep illustrative sample files separate from agency extracts.

## Reproducibility

A run is fully determined by the three CSV inputs, the package version, and the CLI flags. The pipeline writes:

- `projections.csv` — one row per region, scenario, and year
- `summary.md` — horizon comparison tables and provenance notes
- `charts/` — PNG figures when matplotlib is installed

Automated tests check validation failures, compound-growth arithmetic, the IPAT identity, scenario ordering, and CLI outputs.
