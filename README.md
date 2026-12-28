# GREAT

**GREAT (Global Resources, Ecology & Anthropogenic Trends)** is the population-growth and environmental-impact study in this repository. The Python package and CLI remain `popenv`, so existing commands such as `python -m popenv run` continue to work.

This repository holds two independent projects:

1. **GREAT** — a reproducible workflow that joins population-growth scenarios with environmental indicators.
2. **Growth Bots for X + YouTube** — copy-paste Grok Bot teams for social-channel growth (preserved below).

---

# GREAT (Global Resources, Ecology & Anthropogenic Trends)

GREAT bridges **population growth projections** and **environmental impact indicators** in an open, reproducible Python workflow. It loads CSV baselines, applies low / medium / high population scenarios, optional policy levers, and optional sensitivity bands, then writes tables, a Markdown report, and optional charts.

The installable package is `popenv`. After `python -m pip install -e .`, the same pipeline is available as `python -m popenv` or the `popenv` console script.

The accounting frame is the IPAT identity:

```
Impact = Population × Affluence × Technology
```

Tracked indicators are CO2 emissions, energy demand, water use, and land-use pressure. The analytical details, equations, assumptions, and limitations are in [`docs/methodology.md`](docs/methodology.md).

## Illustrative sample data

`data/sample/` contains **example data for running and testing the pipeline**. Those numbers are invented. They are not United Nations World Population Prospects figures, World Bank Open Data figures, Our World in Data figures, or any other agency statistics. Sample rows are marked `illustrative_example`, and the CLI repeats that notice when it runs.

Use the sample folder to verify the install. Substitute documented public extracts before interpreting any result as a real-world finding.

## Public data extract

`data/public/` stores a retrieved extract for three contrasting geographies:

- Nigeria — high-growth country
- Sub-Saharan Africa — high-growth region
- Japan — aging and stabilizing country

Baseline indicators come from World Bank Open Data. Population scenario rates are implied compound rates from UN World Population Prospects 2024 Low / Medium / High totals. Our World in Data CO2 and energy extracts are stored for cross-checking. Source URLs, indicator codes, retrieval timestamp, and unit conversions are in [`data/public/metadata.json`](data/public/metadata.json). Walkthroughs are in [`docs/case-studies/`](docs/case-studies/).

Shared affluence, intensity, and policy rates in that folder are scenario parameters, not agency forecasts. Nigeria is included in the Sub-Saharan Africa aggregate; do not add those two extracts together.

## Repository structure

```
.
├── README.md
├── LICENSE
├── CONTRIBUTING.md
├── docs/
│   ├── methodology.md
│   └── case-studies/
├── data/
│   ├── sample/                 # Illustrative CSVs and a data notice
│   └── public/                 # Retrieved World Bank / UN WPP / OWID extract
├── src/popenv/                 # Analysis toolkit
│   ├── data.py                 # CSV loading and validation
│   ├── fetchers.py             # World Bank, OWID, and UN WPP importers
│   ├── model.py                # Scenario projections and policy levers
│   ├── report.py               # CSV and Markdown outputs
│   ├── charts.py               # matplotlib figures when available
│   └── cli.py                  # Command-line entry point
├── notebooks/explore_scenarios.ipynb
├── app/dashboard.py            # Streamlit explorer
├── tests/
├── pyproject.toml
├── requirements.txt
├── bots/                       # Existing X growth-bot materials
├── youtube/                    # Existing YouTube growth-bot materials
├── config/                     # Existing bot profile config
└── voice/                      # Existing voice notes
```

Generated pipeline files are written to `outputs/` and are gitignored.

## Install

Python 3.10 or newer is required. GREAT is the project name; `popenv` is the Python package and CLI.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -e .
```

`matplotlib` is listed in `requirements.txt` and `pyproject.toml` so charts can be produced. If it is not installed, the CLI still writes CSV and Markdown outputs and notes that charts were skipped.

Optional exploration tools stay out of the base install:

```bash
python -m pip install -e ".[explore]"
```

That extra installs Streamlit, Jupyter, and pandas.

## Run the pipeline

From the repository root, using the illustrative sample:

```bash
python -m popenv validate --data-dir data/sample
python -m popenv run --data-dir data/sample --output-dir outputs
```

The public extract uses the same commands with `--data-dir data/public`.

After an editable install, the same commands work as `popenv validate` and `popenv run`.

Useful flags:

| Flag | Meaning |
| --- | --- |
| `--data-dir` | Folder with `regions.csv`, `population_scenarios.csv`, and `assumptions.csv` |
| `--output-dir` | Destination for `projections.csv`, `summary.md`, and `charts/` |
| `--no-charts` | Write tables only |
| `--sensitivity` | Require and write low / central / high bands |
| `--no-sensitivity` | Skip bands even if `sensitivity.csv` is present |

A successful run prints a horizon summary and writes:

- `outputs/projections.csv` — one row per region, scenario, bound, and year
- `outputs/summary.md` — aggregate and regional comparison tables
- `outputs/charts/*.png` — scenario charts when matplotlib is available

## Fetch public data

```bash
python -m popenv fetch --preset contrast --output-dir data/public
python -m popenv fetch --source worldbank --countries NGA,JPN,SSF --output-dir data/public/worldbank
python -m popenv fetch --source owid --countries NGA,JPN --output-dir data/public/owid
python -m popenv fetch --source un-wpp --countries NGA,JPN,SSF --output-dir data/public/un-wpp
```

`--source un-wpp` accepts `--un-wpp-csv` as a local path or the published WPP 2024 CSV.GZ URL. Fetchers record exact source URLs, indicator codes, and the retrieval date in `metadata.json`.

World Bank indicators used by the contrast preset:

| Code | Series |
| --- | --- |
| `SP.POP.TOTL` | Population, total |
| `NY.GDP.PCAP.CD` | GDP per capita (current US$) |
| `EN.GHG.CO2.MT.CE.AR5` | CO2 emissions excluding LULUCF (Mt CO2e) |
| `EG.USE.PCAP.KG.OE` | Energy use (kg oil equivalent per capita) |
| `ER.H2O.FWTL.K3` | Annual freshwater withdrawals (billion m³) |
| `AG.LND.TOTL.K2` | Land area (km²) |
| `AG.LND.AGRI.K2` | Agricultural land (km²) |
| `SP.URB.TOTL.IN.ZS` | Urban population (% of total) |

## Policy levers and sensitivity

Optional assumption parameters:

- `clean_energy_transition_rate` — extra annual reduction in CO2 intensity
- `technology_efficiency_annual_improvement` — extra annual reduction in energy, water, and land intensity
- `urbanization_annual_shift` — annual change in urban population share

If `sensitivity.csv` is present, `popenv run` writes low, central, and high combined parameter bounds and shades those bands on the charts.

## Notebook and dashboard

```bash
python -m pip install -e ".[explore]"
jupyter notebook notebooks/explore_scenarios.ipynb
streamlit run app/dashboard.py
```

The notebook walks through loading data, running scenarios, and plotting comparisons. The dashboard lets you select regions and adjust population growth, clean-energy transition, efficiency, and urbanization sliders.

## Tests and CI

```bash
python -m pytest
```

The tests cover CSV validation, compound-growth arithmetic, the IPAT identity, scenario ordering, policy levers, sensitivity bounds, mocked public-data fetchers, and CLI outputs. GitHub Actions runs `pytest`, `popenv validate`, and `popenv run` on pushes to `master` and on pull requests.

## Input schema

Each study directory needs three CSV files. Lines that are blank or start with `#` are ignored. `sensitivity.csv` is optional.

**`regions.csv`** — one baseline row per region:

`region_id`, `region_name`, `base_year`, `population`, `gdp_per_capita`, `co2_tonnes_per_gdp`, `energy_kwh_per_capita`, `water_m3_per_capita`, `land_ha_per_capita`, `land_area_km2`

Optional: `data_status`, `urban_share`.

**`population_scenarios.csv`** — must include `low`, `medium`, and `high`:

`scenario`, `annual_population_growth_rate`, optional `description`, optional `region_id`

**`assumptions.csv`** — shared paths:

`gdp_per_capita_annual_growth`, `co2_intensity_annual_change`, `energy_per_capita_annual_change`, `water_per_capita_annual_change`, `land_per_capita_annual_change`, `horizon_years`

Optional: `clean_energy_transition_rate`, `technology_efficiency_annual_improvement`, `urbanization_annual_shift`.

## Plug in real public datasets

Keep agency extracts in a separate folder, for example `data/public/` or `data/processed/`, and point `--data-dir` at that folder. Do not overwrite the illustrative sample.

1. Fetch or download UN World Population Prospects, World Bank Open Data, and Our World in Data series.
2. Align geography names and years, write the study CSVs in the schema above, and run `popenv validate` before `popenv run`.
3. Store a short provenance note beside the processed CSVs: source URL, download date, indicator codes, units, and any conversion factors.

Intensity-change and policy assumptions should come from a documented historical trend or an explicit scenario, not from the illustrative sample rates.

## Method in brief

For each region and scenario, population compounds at the scenario growth rate. Affluence and technology intensities follow the shared assumption rates, then optional policy levers. CO2 is `P × A × T`. Energy, water, and land demand equal population times the projected per-capita intensity. Land-use pressure is land demand divided by land area. See [`docs/methodology.md`](docs/methodology.md) for the full framework.

## License

MIT. See [`LICENSE`](LICENSE). Contribution notes are in [`CONTRIBUTING.md`](CONTRIBUTING.md).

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
