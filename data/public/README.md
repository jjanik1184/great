# Public extract: contrasting geographies

This folder stores a retrieved public-data extract for Nigeria, Sub-Saharan Africa, and Japan.

- Retrieval timestamp (UTC): `2026-12-28T11:39:22+00:00`
- Baseline year used for study CSVs: `2024`
- World Bank indicator codes, source URLs, and conversion notes are in `metadata.json`.
- UN WPP 2024 Low / Medium / High totals are used only to derive implied annual growth rates.
- If a Low or High total is unpublished for the baseline year, the shared Medium estimate is used as the starting population.
- Shared economic, intensity, and policy rates in `assumptions.csv` are scenario parameters, not agency forecasts.

Re-fetch with:

```bash
python -m popenv fetch --preset contrast --output-dir data/public
```
