# Sub-Saharan Africa

This case study uses the retrieved public extract for **Sub-Saharan Africa**, the high-growth region in the contrast set.

Nigeria is included in this World Bank aggregate. Do not add the Nigeria case study to this regional total.

## Provenance

- Retrieval timestamp (UTC): `2026-12-28T11:39:22+00:00`
- Baseline year: `2024`
- Baseline indicators: World Bank Open Data (`data/public/world_bank_observations.csv`)
- Population scenarios: implied CAGRs from UN WPP 2024 Low / Medium / High totals (`data/public/un_wpp_population.csv`)
- Cross-check series: Our World in Data CO2 and energy extracts in `data/public/`
- Full source URLs, indicator codes, and conversions: `data/public/metadata.json`

Indicator years used for the baseline row:

- `AG.LND.AGRI.K2`: 2023
- `AG.LND.TOTL.K2`: 2023
- `EG.USE.PCAP.KG.OE`: 2024
- `EN.GHG.CO2.MT.CE.AR5`: 2024
- `ER.H2O.FWTL.K3`: 2022
- `NY.GDP.PCAP.CD`: 2024
- `SP.POP.TOTL`: 2024
- `SP.URB.TOTL.IN.ZS`: 2024

Water withdrawals (`ER.H2O.FWTL.K3`) are taken from 2022, the latest World Bank year available for these geographies at retrieval. Sub-Saharan Africa land series use 2023 where 2024 values were unpublished.

## Baseline snapshot

These baseline values are derived from the cited World Bank series. They are not illustrative sample numbers.

- Population (`SP.POP.TOTL`): 1,289,936,286
- GDP per capita (`NY.GDP.PCAP.CD`): 1,584.45 current US$
- CO2 intensity: 0.00043856 tonnes per US$ of GDP
- Energy use: 5,541.6 kWh per person (from `EG.USE.PCAP.KG.OE` × 11.63)
- Freshwater withdrawals: 102.7 m³ per person
- Agricultural land: 0.828 ha per person
- Land area (`AG.LND.TOTL.K2`): 23,902,664.3 km²
- Urban share (`SP.URB.TOTL.IN.ZS`): 44.15%
- Baseline CO2: 896,340,300 tonnes

## UN WPP implied growth rates, 2024–2054

| Scenario | Implied annual growth rate |
| --- | ---: |
| low | 1.651% |
| medium | 1.960% |
| high | 2.253% |

The rates are compound annual growth rates implied by published WPP totals over the 30-year horizon. They are not a substitute for the full WPP age-structure projection.

## Horizon projections under shared scenario parameters

The run uses the public-extract assumptions: 1.5% annual GDP-per-capita growth, a −1.0% annual CO2-intensity path, and the documented policy levers in `data/public/assumptions.csv`. Those rates are scenario parameters, not World Bank or UN forecasts.

| Scenario | Population | CO2 (tonnes) | Energy (kWh) | Water (m³) | Land-use pressure |
| --- | ---: | ---: | ---: | ---: | ---: |
| low | 2,108,372,375 | 1,331,187,560 | 9,637,497,930,635 | 188,654,084,212 | 0.598 |
| medium | 2,309,408,871 | 1,458,118,308 | 10,556,447,939,034 | 206,642,536,559 | 0.656 |
| high | 2,516,886,697 | 1,589,115,993 | 11,504,841,658,675 | 225,207,349,744 | 0.714 |

## Sensitivity band on the medium population path

Low and high bounds apply the combined parameter sets in `data/public/sensitivity.csv`.

- Medium / low-bound CO2 in 2054: 1,147,966,351 tonnes
- Medium / high-bound CO2 in 2054: 1,790,688,184 tonnes

## How to reproduce

```bash
python -m popenv fetch --preset contrast --output-dir data/public
python -m popenv run --data-dir data/public --output-dir outputs/public
```

See `docs/methodology.md` for IPAT equations, policy-lever definitions, and limitations.
