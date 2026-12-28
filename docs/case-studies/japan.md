# Japan

This case study uses the retrieved public extract for **Japan**, the aging and stabilizing country in the contrast set.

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

- Population (`SP.POP.TOTL`): 123,975,371
- GDP per capita (`NY.GDP.PCAP.CD`): 33,797.10 current US$
- CO2 intensity: 0.00023204 tonnes per US$ of GDP
- Energy use: 34,939.2 kWh per person (from `EG.USE.PCAP.KG.OE` × 11.63)
- Freshwater withdrawals: 642.9 m³ per person
- Agricultural land: 0.037 ha per person
- Land area (`AG.LND.TOTL.K2`): 364,500.0 km²
- Urban share (`SP.URB.TOTL.IN.ZS`): 92.19%
- Baseline CO2: 972,267,000 tonnes

## UN WPP implied growth rates, 2024–2054

| Scenario | Implied annual growth rate |
| --- | ---: |
| low | -0.895% |
| medium | -0.629% |
| high | -0.383% |

The rates are compound annual growth rates implied by published WPP totals over the 30-year horizon. They are not a substitute for the full WPP age-structure projection.

## Horizon projections under shared scenario parameters

The run uses the public-extract assumptions: 1.5% annual GDP-per-capita growth, a −1.0% annual CO2-intensity path, and the documented policy levers in `data/public/assumptions.csv`. Those rates are scenario parameters, not World Bank or UN forecasts.

| Scenario | Population | CO2 (tonnes) | Energy (kWh) | Water (m³) | Land-use pressure |
| --- | ---: | ---: | ---: | ---: | ---: |
| low | 94,660,909 | 674,540,560 | 2,711,290,657,635 | 52,776,811,890 | 0.080 |
| medium | 102,599,681 | 731,111,154 | 2,938,674,054,289 | 57,202,958,795 | 0.087 |
| high | 110,481,701 | 787,277,337 | 3,164,431,934,638 | 61,597,464,102 | 0.093 |

## Sensitivity band on the medium population path

Low and high bounds apply the combined parameter sets in `data/public/sensitivity.csv`.

- Medium / low-bound CO2 in 2054: 575,598,701 tonnes
- Medium / high-bound CO2 in 2054: 897,864,116 tonnes

## How to reproduce

```bash
python -m popenv fetch --preset contrast --output-dir data/public
python -m popenv run --data-dir data/public --output-dir outputs/public
```

See `docs/methodology.md` for IPAT equations, policy-lever definitions, and limitations.
