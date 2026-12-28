# Nigeria

This case study uses the retrieved public extract for **Nigeria**, the high-growth country in the contrast set.

## Provenance

- Retrieval timestamp (UTC): `2026-12-28T11:39:22+00:00`
- Baseline year: `2024`
- Baseline indicators: World Bank Open Data (`data/public/world_bank_observations.csv`)
- Population scenarios: implied CAGRs from UN WPP 2024 Low / Medium / High totals (`data/public/un_wpp_population.csv`)
- Cross-check series: Our World in Data CO2 and energy extracts in `data/public/`
- Full source URLs, indicator codes, and conversions: `data/public/metadata.json`

Indicator years used for the baseline row:

- `AG.LND.AGRI.K2`: 2024
- `AG.LND.TOTL.K2`: 2024
- `EG.USE.PCAP.KG.OE`: 2024
- `EN.GHG.CO2.MT.CE.AR5`: 2024
- `ER.H2O.FWTL.K3`: 2022
- `NY.GDP.PCAP.CD`: 2024
- `SP.POP.TOTL`: 2024
- `SP.URB.TOTL.IN.ZS`: 2024

Water withdrawals (`ER.H2O.FWTL.K3`) are taken from 2022, the latest World Bank year available for these geographies at retrieval. Sub-Saharan Africa land series use 2023 where 2024 values were unpublished.

## Baseline snapshot

These baseline values are derived from the cited World Bank series. They are not illustrative sample numbers.

- Population (`SP.POP.TOTL`): 232,679,478
- GDP per capita (`NY.GDP.PCAP.CD`): 1,084.16 current US$
- CO2 intensity: 0.00052291 tonnes per US$ of GDP
- Energy use: 3,690.4 kWh per person (from `EG.USE.PCAP.KG.OE` × 11.63)
- Freshwater withdrawals: 53.6 m³ per person
- Agricultural land: 0.302 ha per person
- Land area (`AG.LND.TOTL.K2`): 910,770.0 km²
- Urban share (`SP.URB.TOTL.IN.ZS`): 62.98%
- Baseline CO2: 131,910,100 tonnes

## UN WPP implied growth rates, 2024–2054

| Scenario | Implied annual growth rate |
| --- | ---: |
| low | 1.305% |
| medium | 1.614% |
| high | 1.907% |

The rates are compound annual growth rates implied by published WPP totals over the 30-year horizon. They are not a substitute for the full WPP age-structure projection.

## Horizon projections under shared scenario parameters

The run uses the public-extract assumptions: 1.5% annual GDP-per-capita growth, a −1.0% annual CO2-intensity path, and the documented policy levers in `data/public/assumptions.csv`. Those rates are scenario parameters, not World Bank or UN forecasts.

| Scenario | Population | CO2 (tonnes) | Energy (kWh) | Water (m³) | Land-use pressure |
| --- | ---: | ---: | ---: | ---: | ---: |
| low | 343,317,477 | 176,849,221 | 1,045,086,601,677 | 16,026,010,889 | 0.932 |
| medium | 376,177,420 | 193,775,989 | 1,145,114,969,104 | 17,559,908,370 | 1.021 |
| high | 410,074,135 | 211,236,818 | 1,248,299,355,253 | 19,142,202,214 | 1.113 |

## Sensitivity band on the medium population path

Low and high bounds apply the combined parameter sets in `data/public/sensitivity.csv`.

- Medium / low-bound CO2 in 2054: 152,558,482 tonnes
- Medium / high-bound CO2 in 2054: 237,972,716 tonnes

## How to reproduce

```bash
python -m popenv fetch --preset contrast --output-dir data/public
python -m popenv run --data-dir data/public --output-dir outputs/public
```

See `docs/methodology.md` for IPAT equations, policy-lever definitions, and limitations.
