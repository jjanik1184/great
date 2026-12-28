# great

This repository holds two independent projects:

1. **Population Growth & Environmental Impact Study** — a reproducible workflow that joins population-growth scenarios with environmental indicators.
2. **Growth Bots for X + YouTube** — copy-paste Grok Bot teams for social-channel growth (preserved below).

---

# Population Growth & Environmental Impact Study

This project bridges **population growth projections** and **environmental impact indicators** in an open, reproducible Python workflow. It loads CSV baselines, applies low / medium / high population scenarios, and writes tables, a Markdown report, and optional charts.

The accounting frame is the IPAT identity:

```
Impact = Population × Affluence × Technology
```

Tracked indicators are CO2 emissions, energy demand, water use, and land-use pressure. The analytical details, equations, assumptions, and limitations are in [`docs/methodology.md`](docs/methodology.md).

## Illustrative sample data

`data/sample/` contains **example data for running and testing the pipeline**. Those numbers are invented. They are not United Nations World Population Prospects figures, World Bank Open Data figures, Our World in Data figures, or any other agency statistics. Sample rows are marked `illustrative_example`, and the CLI repeats that notice when it runs.

Use the sample folder to verify the install. Substitute documented public extracts before interpreting any result as a real-world finding.

## Repository structure

```
.
├── README.md
├── docs/
│   └── methodology.md          # IPAT framework, indicators, assumptions, limitations
├── data/
│   └── sample/                 # Illustrative CSVs and a data notice
│       ├── README.md
│       ├── regions.csv
│       ├── population_scenarios.csv
│       └── assumptions.csv
├── src/popenv/                 # Analysis toolkit
│   ├── data.py                 # CSV loading and validation
│   ├── model.py                # Scenario projections
│   ├── report.py               # CSV and Markdown outputs
│   ├── charts.py               # matplotlib figures when available
│   └── cli.py                  # Command-line entry point
├── tests/                      # Validation, projection math, CLI outputs
├── pyproject.toml
├── requirements.txt
├── bots/                       # Existing X growth-bot materials
├── youtube/                    # Existing YouTube growth-bot materials
├── config/                     # Existing bot profile config
└── voice/                      # Existing voice notes
```

Generated pipeline files are written to `outputs/` and are gitignored.

## Install

Python 3.10 or newer is required.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -e .
```

`matplotlib` is listed in `requirements.txt` and `pyproject.toml` so charts can be produced. If it is not installed, the CLI still writes CSV and Markdown outputs and notes that charts were skipped.

## Run the pipeline

From the repository root, using the illustrative sample:

```bash
python -m popenv validate --data-dir data/sample
python -m popenv run --data-dir data/sample --output-dir outputs
```

After an editable install, the same commands work as `popenv validate` and `popenv run`.

Useful flags:

| Flag | Meaning |
| --- | --- |
| `--data-dir` | Folder with `regions.csv`, `population_scenarios.csv`, and `assumptions.csv` |
| `--output-dir` | Destination for `projections.csv`, `summary.md`, and `charts/` |
| `--no-charts` | Write tables only |

A successful run prints a horizon summary and writes:

- `outputs/projections.csv` — one row per region, scenario, and year
- `outputs/summary.md` — aggregate and regional comparison tables
- `outputs/charts/*.png` — scenario charts when matplotlib is available

## Tests

```bash
python -m pytest
```

The tests cover CSV validation, compound-growth arithmetic, the IPAT identity, scenario ordering, and CLI outputs.

## Input schema

Each study directory needs three CSV files. Lines that are blank or start with `#` are ignored.

**`regions.csv`** — one baseline row per region:

`region_id`, `region_name`, `base_year`, `population`, `gdp_per_capita`, `co2_tonnes_per_gdp`, `energy_kwh_per_capita`, `water_m3_per_capita`, `land_ha_per_capita`, `land_area_km2`

Optional: `data_status`.

**`population_scenarios.csv`** — must include `low`, `medium`, and `high`:

`scenario`, `annual_population_growth_rate`, optional `description`

**`assumptions.csv`** — shared paths:

`gdp_per_capita_annual_growth`, `co2_intensity_annual_change`, `energy_per_capita_annual_change`, `water_per_capita_annual_change`, `land_per_capita_annual_change`, `horizon_years`

## Plug in real public datasets

Keep agency extracts in a separate folder, for example `data/processed/`, and point `--data-dir` at that folder. Do not overwrite the illustrative sample.

1. **UN World Population Prospects**  
   Download the published population totals or variant series. Use a baseline year total as `population`. Convert a low, medium, and high trajectory into `annual_population_growth_rate` values, or later replace the constant-rate projector with the published path. Record the WPP revision year.

2. **World Bank Open Data**  
   Download GDP per capita for the same geography and baseline year. Convert units if needed so `gdp_per_capita` matches the currency used to form CO2 intensity.

3. **Our World in Data**  
   Download CO2, energy, and related environmental series. Derive:
   - `co2_tonnes_per_gdp` = CO2 / GDP
   - `energy_kwh_per_capita`, `water_m3_per_capita`, and `land_ha_per_capita` from totals divided by population
   - `land_area_km2` from a documented land-area source

4. Align geography names and years, write the three CSVs in the schema above, and run `popenv validate` before `popenv run`.

5. Store a short provenance note beside the processed CSVs: source URL, download date, indicator codes, units, and any conversion factors.

Intensity-change assumptions should come from a documented historical trend or an explicit scenario, not from the illustrative sample rates.

## Method in brief

For each region and scenario, population compounds at the scenario growth rate. Affluence and technology intensities follow the shared assumption rates. CO2 is `P × A × T`. Energy, water, and land demand equal population times the projected per-capita intensity. Land-use pressure is land demand divided by land area. See [`docs/methodology.md`](docs/methodology.md) for the full framework.

---

# Growth Bots for X + YouTube

Copy-paste **Grok Bot** teams that run daily/weekly growth machines for your social channels.  
Not a guarantee of millions — a system for the inputs you control.

| Surface | Folder | Team |
| --- | --- | --- |
| **X** | `bots/` | Growth Lead · Reply Hunter · Viral Writer · Scout |
| **YouTube** | `youtube/` | YT Growth Lead · Packaging · Scriptwriter · YT Scout |

## Start here

1. **X:** read `bots/GROWTH.md` → `bots/SETUP.md`  
2. **YouTube:** read `youtube/GROWTH.md` → `youtube/SETUP.md`  
3. Create Bots in the [Grok Bot app](https://x.ai/bot) by pasting each profile  
4. Fill `config/profile.json` (X) and `config/youtube.json` (YouTube)

## Shared idea

- Sharp **wedge / channel promise** first  
- Specialist Bots, one job each  
- Drafts free · **publishes need your approval**  
- Routines only after one good manual cycle  

Optional: when a YouTube video ships, ask the X War Room for a launch thread + reply angles.
