"""Fetch and import public population and environmental datasets."""

from __future__ import annotations

import csv
import gzip
import io
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Mapping, Sequence
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from popenv.errors import FetchError, ValidationError

USER_AGENT = "popenv-study/0.2 (public research workflow)"
WORLD_BANK_BASE = "https://api.worldbank.org/v2"
OWID_CO2_URL = "https://raw.githubusercontent.com/owid/co2-data/master/owid-co2-data.csv"
OWID_ENERGY_URL = "https://raw.githubusercontent.com/owid/energy-data/master/owid-energy-data.csv"
OWID_POPULATION_URL = (
    "https://ourworldindata.org/grapher/population.csv"
    "?v=1&csvType=full&useColumnShortNames=false"
)
UN_WPP_CSV_GZ_URL = (
    "https://population.un.org/wpp/assets/Excel%20Files/"
    "1_Indicator%20(Standard)/CSV_FILES/WPP2024_TotalPopulationBySex.csv.gz"
)

KWH_PER_KG_OIL_EQ = 11.63
TONNES_PER_MEGATONNE = 1_000_000.0
CUBIC_METRES_PER_BILLION = 1_000_000_000.0
HECTARES_PER_KM2 = 100.0

WORLD_BANK_INDICATORS: dict[str, dict[str, str]] = {
    "SP.POP.TOTL": {
        "name": "Population, total",
        "unit": "persons",
    },
    "NY.GDP.PCAP.CD": {
        "name": "GDP per capita (current US$)",
        "unit": "current US$ per person",
    },
    "EN.GHG.CO2.MT.CE.AR5": {
        "name": "Carbon dioxide (CO2) emissions (total) excluding LULUCF",
        "unit": "Mt CO2e",
    },
    "EG.USE.PCAP.KG.OE": {
        "name": "Energy use (kg of oil equivalent per capita)",
        "unit": "kg oil equivalent per person",
    },
    "ER.H2O.FWTL.K3": {
        "name": "Annual freshwater withdrawals, total",
        "unit": "billion cubic metres",
    },
    "AG.LND.TOTL.K2": {
        "name": "Land area",
        "unit": "sq. km",
    },
    "AG.LND.AGRI.K2": {
        "name": "Agricultural land",
        "unit": "sq. km",
    },
    "SP.URB.TOTL.IN.ZS": {
        "name": "Urban population (% of total population)",
        "unit": "percent",
    },
}

CONTRAST_GEOGRAPHIES = (
    {"code": "NGA", "name": "Nigeria", "role": "high-growth country"},
    {"code": "SSF", "name": "Sub-Saharan Africa", "role": "high-growth region"},
    {"code": "JPN", "name": "Japan", "role": "aging and stabilizing country"},
)

UrlOpen = Callable[..., object]


@dataclass
class Observation:
    geography: str
    geography_name: str
    year: int
    indicator: str
    value: float
    source: str
    source_url: str


@dataclass
class FetchResult:
    observations: list[Observation]
    metadata: dict[str, object] = field(default_factory=dict)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def http_get(url: str, *, opener: UrlOpen | None = None, timeout: int = 60) -> bytes:
    """Download a URL and return the response body."""
    request = Request(url, headers={"User-Agent": USER_AGENT})
    open_url = opener or urlopen
    try:
        with open_url(request, timeout=timeout) as response:  # type: ignore[operator]
            payload = response.read()
    except HTTPError as exc:
        raise FetchError(f"HTTP {exc.code} while fetching {url}") from exc
    except URLError as exc:
        raise FetchError(f"Network error while fetching {url}: {exc.reason}") from exc
    except TimeoutError as exc:
        raise FetchError(f"Timed out while fetching {url}") from exc
    if not payload:
        raise FetchError(f"Empty response from {url}")
    return payload


def world_bank_url(
    countries: Sequence[str],
    indicator: str,
    *,
    start_year: int,
    end_year: int,
    page: int = 1,
    per_page: int = 20000,
) -> str:
    codes = ";".join(code.strip().upper() for code in countries)
    return (
        f"{WORLD_BANK_BASE}/country/{codes}/indicator/{indicator}"
        f"?format=json&date={start_year}:{end_year}&per_page={per_page}&page={page}"
    )


def fetch_world_bank(
    countries: Sequence[str],
    *,
    indicators: Sequence[str] | None = None,
    start_year: int = 2010,
    end_year: int = 2024,
    opener: UrlOpen | None = None,
) -> FetchResult:
    """Fetch World Bank indicator series for the requested geographies."""
    if not countries:
        raise ValidationError("At least one country or region code is required")
    selected = list(indicators or WORLD_BANK_INDICATORS)
    unknown = [code for code in selected if code not in WORLD_BANK_INDICATORS]
    if unknown:
        raise ValidationError(f"Unsupported World Bank indicator(s): {', '.join(unknown)}")

    observations: list[Observation] = []
    urls: list[str] = []
    for indicator in selected:
        page = 1
        pages = 1
        while page <= pages:
            url = world_bank_url(
                countries, indicator, start_year=start_year, end_year=end_year, page=page
            )
            urls.append(url)
            payload = json.loads(http_get(url, opener=opener).decode("utf-8"))
            if not isinstance(payload, list) or not payload:
                raise FetchError(f"Unexpected World Bank payload for {indicator}")
            header = payload[0] if isinstance(payload[0], dict) else {}
            if "message" in header:
                raise FetchError(f"World Bank error for {indicator}: {header['message']}")
            pages = int(header.get("pages") or 1)
            rows = payload[1] if len(payload) > 1 else None
            if rows is None:
                page += 1
                continue
            for row in rows:
                if row.get("value") is None:
                    continue
                observations.append(
                    Observation(
                        geography=str(row.get("countryiso3code") or "").upper(),
                        geography_name=str((row.get("country") or {}).get("value") or ""),
                        year=int(row["date"]),
                        indicator=indicator,
                        value=float(row["value"]),
                        source="World Bank Open Data",
                        source_url=url,
                    )
                )
            page += 1

    return FetchResult(
        observations=observations,
        metadata={
            "source": "World Bank Open Data",
            "retrieved_at": utc_now_iso(),
            "countries": [code.upper() for code in countries],
            "indicators": selected,
            "indicator_details": {code: WORLD_BANK_INDICATORS[code] for code in selected},
            "start_year": start_year,
            "end_year": end_year,
            "urls": urls,
        },
    )


def fetch_owid_csv(
    url: str,
    *,
    countries: Sequence[str] | None = None,
    iso_field: str = "iso_code",
    opener: UrlOpen | None = None,
) -> FetchResult:
    """Download an Our World in Data CSV and optionally filter by ISO code."""
    text = http_get(url, opener=opener).decode("utf-8")
    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None:
        raise FetchError(f"OWID CSV at {url} is missing a header")
    wanted = {code.strip().upper() for code in countries} if countries else None
    rows: list[dict[str, str]] = []
    for raw in reader:
        iso = (raw.get(iso_field) or raw.get("Code") or "").strip().upper()
        if wanted is not None and iso not in wanted:
            continue
        rows.append({key: (value or "").strip() for key, value in raw.items() if key})
    return FetchResult(
        observations=[],
        metadata={
            "source": "Our World in Data",
            "retrieved_at": utc_now_iso(),
            "url": url,
            "countries": sorted(wanted) if wanted else [],
            "row_count": len(rows),
            "columns": list(reader.fieldnames),
            "rows": rows,
        },
    )


def import_un_wpp_csv(
    source: str | Path,
    *,
    countries: Sequence[str] | None = None,
    variants: Sequence[str] = ("Low", "Medium", "High"),
    opener: UrlOpen | None = None,
) -> FetchResult:
    """Import a UN World Population Prospects TotalPopulationBySex CSV or CSV.GZ.

    `source` may be a local path or an HTTP(S) URL. Population values in the
    published file are thousands of persons; this importer converts them to persons.
    """
    raw = _read_un_wpp_bytes(source, opener=opener)
    text = _decode_maybe_gzip(raw)
    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None:
        raise FetchError("UN WPP CSV is missing a header")
    fieldnames = [name.lstrip("\ufeff") for name in reader.fieldnames]
    reader.fieldnames = fieldnames
    required = {"Location", "Variant", "Time", "PopTotal"}
    missing = [name for name in required if name not in fieldnames]
    if missing:
        raise FetchError(f"UN WPP CSV missing column(s): {', '.join(missing)}")

    wanted_iso = {code.strip().upper() for code in countries} if countries else None
    wanted_names = {code.strip().lower() for code in countries} if countries else None
    wanted_variants = {variant.strip().lower() for variant in variants}
    observations: list[Observation] = []
    source_label = str(source)

    for row in reader:
        variant = (row.get("Variant") or "").strip()
        if variant.lower() not in wanted_variants:
            continue
        iso = (row.get("ISO3_code") or "").strip().upper()
        location = (row.get("Location") or "").strip()
        if wanted_iso is not None:
            if iso not in wanted_iso and location.lower() not in (wanted_names or set()):
                continue
        pop_thousands = row.get("PopTotal")
        if pop_thousands is None or str(pop_thousands).strip() == "":
            continue
        year = int(float(row["Time"]))
        geography = iso or location
        observations.append(
            Observation(
                geography=geography,
                geography_name=location,
                year=year,
                indicator=f"WPP_{variant.upper()}_POP",
                value=float(pop_thousands) * 1000.0,
                source="UN World Population Prospects 2024",
                source_url=source_label,
            )
        )

    return FetchResult(
        observations=observations,
        metadata={
            "source": "UN World Population Prospects 2024",
            "retrieved_at": utc_now_iso(),
            "url": source_label,
            "countries": list(countries or []),
            "variants": list(variants),
            "population_unit_in_source": "thousands of persons",
            "population_unit_imported": "persons",
            "row_count": len(observations),
        },
    )


def write_observations_csv(observations: Sequence[Observation], path: str | Path) -> Path:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "geography",
                "geography_name",
                "year",
                "indicator",
                "value",
                "source",
                "source_url",
            ],
        )
        writer.writeheader()
        for item in observations:
            writer.writerow(
                {
                    "geography": item.geography,
                    "geography_name": item.geography_name,
                    "year": item.year,
                    "indicator": item.indicator,
                    "value": item.value,
                    "source": item.source,
                    "source_url": item.source_url,
                }
            )
    return output


def write_rows_csv(rows: Sequence[Mapping[str, object]], path: str | Path) -> Path:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        output.write_text("", encoding="utf-8")
        return output
    fieldnames = list(rows[0].keys())
    with output.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)
    return output


def write_metadata(metadata: Mapping[str, object], path: str | Path) -> Path:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    serializable = dict(metadata)
    serializable.pop("rows", None)
    output.write_text(json.dumps(serializable, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return output


def latest_on_or_before(
    observations: Sequence[Observation],
    geography: str,
    indicator: str,
    year: int,
) -> Observation | None:
    matches = [
        item
        for item in observations
        if item.geography == geography and item.indicator == indicator and item.year <= year
    ]
    if not matches:
        return None
    return max(matches, key=lambda item: item.year)


def choose_baseline_year(
    observations: Sequence[Observation],
    geographies: Sequence[str],
    required: Sequence[str],
    *,
    preferred_year: int | None = None,
) -> int:
    years = sorted({item.year for item in observations}, reverse=True)
    if preferred_year is not None:
        years = [year for year in years if year <= preferred_year] + [
            year for year in years if year > preferred_year
        ]
    for year in years:
        if all(
            latest_on_or_before(observations, geography, indicator, year) is not None
            for geography in geographies
            for indicator in required
        ):
            return year
    raise FetchError("Could not find a baseline year with the required indicators")


def implied_annual_growth(start_population: float, end_population: float, years: int) -> float:
    if start_population <= 0 or end_population <= 0:
        raise FetchError("Population values must be positive to derive a growth rate")
    if years <= 0:
        raise FetchError("Horizon must be positive to derive a growth rate")
    return (end_population / start_population) ** (1.0 / years) - 1.0


def build_study_tables(
    world_bank: FetchResult,
    un_wpp: FetchResult | None,
    *,
    geographies: Sequence[Mapping[str, str]],
    horizon_years: int = 30,
        preferred_year: int | None = 2024,
) -> dict[str, object]:
    """Convert fetched public series into the study CSV schema."""
    codes = [item["code"] for item in geographies]
    required = (
        "SP.POP.TOTL",
        "NY.GDP.PCAP.CD",
        "EN.GHG.CO2.MT.CE.AR5",
        "EG.USE.PCAP.KG.OE",
        "ER.H2O.FWTL.K3",
        "AG.LND.TOTL.K2",
        "AG.LND.AGRI.K2",
    )
    baseline_year = choose_baseline_year(
        world_bank.observations, codes, required, preferred_year=preferred_year
    )
    region_rows: list[dict[str, object]] = []
    conversion_notes: list[dict[str, object]] = []

    for geography in geographies:
        code = geography["code"]
        values = {
            indicator: latest_on_or_before(
                world_bank.observations, code, indicator, baseline_year
            )
            for indicator in (*required, "SP.URB.TOTL.IN.ZS")
        }
        missing = [name for name, item in values.items() if item is None and name in required]
        if missing:
            raise FetchError(f"{code}: missing indicator(s) {', '.join(missing)}")

        population = values["SP.POP.TOTL"].value  # type: ignore[union-attr]
        gdp_per_capita = values["NY.GDP.PCAP.CD"].value  # type: ignore[union-attr]
        co2_tonnes = values["EN.GHG.CO2.MT.CE.AR5"].value * TONNES_PER_MEGATONNE  # type: ignore[union-attr]
        gdp = population * gdp_per_capita
        energy_kwh = values["EG.USE.PCAP.KG.OE"].value * KWH_PER_KG_OIL_EQ  # type: ignore[union-attr]
        water_m3 = (
            values["ER.H2O.FWTL.K3"].value * CUBIC_METRES_PER_BILLION / population  # type: ignore[union-attr]
        )
        land_ha = (
            values["AG.LND.AGRI.K2"].value * HECTARES_PER_KM2 / population  # type: ignore[union-attr]
        )
        urban = values["SP.URB.TOTL.IN.ZS"]
        region_rows.append(
            {
                "region_id": code,
                "region_name": geography.get("name") or values["SP.POP.TOTL"].geography_name,  # type: ignore[union-attr]
                "base_year": baseline_year,
                "population": round(population, 3),
                "gdp_per_capita": round(gdp_per_capita, 6),
                "co2_tonnes_per_gdp": co2_tonnes / gdp,
                "energy_kwh_per_capita": energy_kwh,
                "water_m3_per_capita": water_m3,
                "land_ha_per_capita": land_ha,
                "land_area_km2": values["AG.LND.TOTL.K2"].value,  # type: ignore[union-attr]
                "urban_share": (urban.value / 100.0) if urban is not None else "",
                "data_status": "world_bank_open_data",
            }
        )
        conversion_notes.append(
            {
                "region_id": code,
                "baseline_year": baseline_year,
                "indicator_years": {
                    name: item.year for name, item in values.items() if item is not None
                },
                "conversions": {
                    "co2_tonnes": "EN.GHG.CO2.MT.CE.AR5 × 1e6",
                    "co2_tonnes_per_gdp": "CO2 tonnes / (population × GDP per capita)",
                    "energy_kwh_per_capita": "EG.USE.PCAP.KG.OE × 11.63",
                    "water_m3_per_capita": "ER.H2O.FWTL.K3 × 1e9 / population",
                    "land_ha_per_capita": "AG.LND.AGRI.K2 × 100 / population",
                    "urban_share": "SP.URB.TOTL.IN.ZS / 100",
                },
            }
        )

    scenario_rows = _scenario_rows_from_wpp(
        un_wpp,
        geographies=geographies,
        baseline_year=baseline_year,
        horizon_years=horizon_years,
        world_bank=world_bank,
    )
    assumptions_rows = _default_public_assumptions(horizon_years)
    return {
        "baseline_year": baseline_year,
        "regions": region_rows,
        "scenarios": scenario_rows,
        "assumptions": assumptions_rows,
        "conversion_notes": conversion_notes,
    }


def fetch_contrast_dataset(
    output_dir: str | Path,
    *,
    start_year: int = 2010,
    end_year: int = 2024,
    horizon_years: int = 30,
    opener: UrlOpen | None = None,
    include_owid: bool = True,
    include_un_wpp: bool = True,
) -> dict[str, Path]:
    """Fetch the default contrasting geographies and write study inputs."""
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    codes = [item["code"] for item in CONTRAST_GEOGRAPHIES]
    written: dict[str, Path] = {}

    world_bank = fetch_world_bank(
        codes, start_year=start_year, end_year=end_year, opener=opener
    )
    written["world_bank"] = write_observations_csv(
        world_bank.observations, directory / "world_bank_observations.csv"
    )

    un_wpp = None
    if include_un_wpp:
        un_wpp = import_un_wpp_csv(
            UN_WPP_CSV_GZ_URL,
            countries=[*codes, *[item["name"] for item in CONTRAST_GEOGRAPHIES]],
            opener=opener,
        )
        written["un_wpp"] = write_observations_csv(
            un_wpp.observations, directory / "un_wpp_population.csv"
        )

    owid_meta: dict[str, object] = {}
    if include_owid:
        owid_codes = [code for code in codes if code != "SSF"]
        # OWID country files use ISO3 codes; Sub-Saharan Africa is stored separately.
        co2 = fetch_owid_csv(OWID_CO2_URL, countries=owid_codes + ["OWID_AFR"], opener=opener)
        energy = fetch_owid_csv(
            OWID_ENERGY_URL, countries=owid_codes + ["OWID_AFR"], opener=opener
        )
        written["owid_co2"] = write_rows_csv(
            _compact_owid_rows(co2.metadata.get("rows", []), keep=_OWID_CO2_COLUMNS),
            directory / "owid_co2.csv",
        )
        written["owid_energy"] = write_rows_csv(
            _compact_owid_rows(energy.metadata.get("rows", []), keep=_OWID_ENERGY_COLUMNS),
            directory / "owid_energy.csv",
        )
        owid_meta = {
            "co2_url": OWID_CO2_URL,
            "energy_url": OWID_ENERGY_URL,
            "co2_rows": co2.metadata.get("row_count"),
            "energy_rows": energy.metadata.get("row_count"),
            "retrieved_at": co2.metadata.get("retrieved_at"),
        }

    tables = build_study_tables(
        world_bank,
        un_wpp,
        geographies=CONTRAST_GEOGRAPHIES,
        horizon_years=horizon_years,
        preferred_year=2024,
    )
    written["regions"] = write_rows_csv(tables["regions"], directory / "regions.csv")  # type: ignore[arg-type]
    written["scenarios"] = write_rows_csv(
        tables["scenarios"], directory / "population_scenarios.csv"  # type: ignore[arg-type]
    )
    written["assumptions"] = write_rows_csv(
        tables["assumptions"], directory / "assumptions.csv"  # type: ignore[arg-type]
    )
    written["sensitivity"] = write_rows_csv(
        _default_public_sensitivity(), directory / "sensitivity.csv"
    )

    metadata = {
        "retrieved_at": utc_now_iso(),
        "dataset": "contrast geographies for the population-environment study",
        "geographies": list(CONTRAST_GEOGRAPHIES),
        "baseline_year": tables["baseline_year"],
        "horizon_years": horizon_years,
        "world_bank": world_bank.metadata,
        "un_wpp": None if un_wpp is None else un_wpp.metadata,
        "owid": owid_meta,
        "conversion_notes": tables["conversion_notes"],
        "notes": [
            "Region baselines are derived from World Bank Open Data indicator series.",
            "Low / medium / high population growth rates are implied CAGRs from UN WPP 2024 Low, Medium, and High variant totals when that file is imported.",
            "Shared affluence, intensity, and policy rates in assumptions.csv are explicit scenario parameters, not agency forecasts.",
            "Our World in Data extracts are stored for cross-checking CO2 and energy series.",
        ],
    }
    written["metadata"] = write_metadata(metadata, directory / "metadata.json")
    written["readme"] = _write_public_readme(directory, metadata)
    return written


_OWID_CO2_COLUMNS = (
    "country",
    "year",
    "iso_code",
    "population",
    "gdp",
    "co2",
    "co2_per_capita",
    "co2_per_gdp",
    "energy_per_capita",
)
_OWID_ENERGY_COLUMNS = (
    "country",
    "year",
    "iso_code",
    "population",
    "gdp",
    "energy_per_capita",
    "fossil_share_energy",
    "low_carbon_share_energy",
    "renewables_share_energy",
)


def _compact_owid_rows(rows: object, keep: Sequence[str]) -> list[dict[str, object]]:
    compacted: list[dict[str, object]] = []
    if not isinstance(rows, list):
        return compacted
    for row in rows:
        if not isinstance(row, dict):
            continue
        year_text = str(row.get("year") or "")
        try:
            year = int(float(year_text))
        except ValueError:
            continue
        if year < 2010:
            continue
        compacted.append({column: row.get(column, "") for column in keep})
    return compacted


def _scenario_rows_from_wpp(
    un_wpp: FetchResult | None,
    *,
    geographies: Sequence[Mapping[str, str]],
    baseline_year: int,
    horizon_years: int,
    world_bank: FetchResult,
) -> list[dict[str, object]]:
    if un_wpp is None:
        raise FetchError(
            "UN WPP import is required to derive low/medium/high population scenarios "
            "from published variant totals"
        )
    end_year = baseline_year + horizon_years
    variant_for = {"low": "LOW", "medium": "MEDIUM", "high": "HIGH"}
    labels = {
        "low": "UN WPP 2024 Low variant implied CAGR",
        "medium": "UN WPP 2024 Medium variant implied CAGR",
        "high": "UN WPP 2024 High variant implied CAGR",
    }
    rows = []
    for geography in geographies:
        code = geography["code"]
        name = geography["name"]
        for scenario, variant in variant_for.items():
            start = _wpp_population(un_wpp.observations, code, name, variant, baseline_year)
            if start is None:
                # Low and High variants begin in the first projection year; earlier
                # years share the Medium estimate.
                start = _wpp_population(un_wpp.observations, code, name, "MEDIUM", baseline_year)
            end = _wpp_population(un_wpp.observations, code, name, variant, end_year)
            if start is None or end is None:
                raise FetchError(
                    f"UN WPP is missing {variant} population for {code} in "
                    f"{baseline_year} or {end_year}"
                )
            rate = implied_annual_growth(start, end, horizon_years)
            rows.append(
                {
                    "region_id": code,
                    "scenario": scenario,
                    "annual_population_growth_rate": rate,
                    "description": f"{labels[scenario]} for {name}",
                }
            )
    return rows


def _wpp_population(
    observations: Sequence[Observation],
    code: str,
    name: str,
    variant: str,
    year: int,
) -> float | None:
    indicator = f"WPP_{variant}_POP"
    for item in observations:
        if item.year != year or item.indicator != indicator:
            continue
        if item.geography == code or item.geography_name == name:
            return item.value
    return None


def _default_public_assumptions(horizon_years: int) -> list[dict[str, object]]:
    return [
        {
            "parameter": "gdp_per_capita_annual_growth",
            "value": 0.015,
            "notes": "Scenario parameter, not an agency forecast: shared affluence growth",
        },
        {
            "parameter": "co2_intensity_annual_change",
            "value": -0.010,
            "notes": "Scenario parameter, not an agency forecast: CO2 intensity path",
        },
        {
            "parameter": "energy_per_capita_annual_change",
            "value": -0.004,
            "notes": "Scenario parameter, not an agency forecast: energy per person",
        },
        {
            "parameter": "water_per_capita_annual_change",
            "value": -0.002,
            "notes": "Scenario parameter, not an agency forecast: water per person",
        },
        {
            "parameter": "land_per_capita_annual_change",
            "value": -0.002,
            "notes": "Scenario parameter, not an agency forecast: agricultural land per person",
        },
        {
            "parameter": "horizon_years",
            "value": horizon_years,
            "notes": "Projection length in years after the baseline year",
        },
        {
            "parameter": "clean_energy_transition_rate",
            "value": 0.008,
            "notes": "Scenario policy lever: extra annual reduction in CO2 intensity",
        },
        {
            "parameter": "technology_efficiency_annual_improvement",
            "value": 0.003,
            "notes": "Scenario policy lever: extra annual reduction in energy, water, and land intensity",
        },
        {
            "parameter": "urbanization_annual_shift",
            "value": 0.004,
            "notes": "Scenario policy lever: annual change in urban population share",
        },
    ]


def _default_public_sensitivity() -> list[dict[str, object]]:
    return [
        {"parameter": "gdp_per_capita_annual_growth", "low": 0.008, "central": 0.015, "high": 0.022},
        {"parameter": "co2_intensity_annual_change", "low": -0.016, "central": -0.010, "high": -0.004},
        {"parameter": "energy_per_capita_annual_change", "low": -0.008, "central": -0.004, "high": 0.000},
        {"parameter": "water_per_capita_annual_change", "low": -0.005, "central": -0.002, "high": 0.001},
        {"parameter": "land_per_capita_annual_change", "low": -0.005, "central": -0.002, "high": 0.001},
        {"parameter": "clean_energy_transition_rate", "low": 0.003, "central": 0.008, "high": 0.014},
        {
            "parameter": "technology_efficiency_annual_improvement",
            "low": 0.001,
            "central": 0.003,
            "high": 0.006,
        },
        {"parameter": "urbanization_annual_shift", "low": 0.001, "central": 0.004, "high": 0.007},
    ]


def _write_public_readme(directory: Path, metadata: Mapping[str, object]) -> Path:
    path = directory / "README.md"
    path.write_text(
        "\n".join(
            [
                "# Public extract: contrasting geographies",
                "",
                "This folder stores a retrieved public-data extract for Nigeria, "
                "Sub-Saharan Africa, and Japan.",
                "",
                f"- Retrieval timestamp (UTC): `{metadata.get('retrieved_at')}`",
                f"- Baseline year used for study CSVs: `{metadata.get('baseline_year')}`",
                "- World Bank indicator codes, source URLs, and conversion notes are in `metadata.json`.",
                "- UN WPP 2024 Low / Medium / High totals are used only to derive implied annual growth rates.",
                "- If a Low or High total is unpublished for the baseline year, the shared Medium estimate is used as the starting population.",
                "- Shared economic, intensity, and policy rates in `assumptions.csv` are scenario parameters, not agency forecasts.",
                "",
                "Re-fetch with:",
                "",
                "```bash",
                "python -m popenv fetch --preset contrast --output-dir data/public",
                "```",
                "",
            ]
        ),
        encoding="utf-8",
    )
    return path


def _read_un_wpp_bytes(source: str | Path, *, opener: UrlOpen | None) -> bytes:
    text = str(source)
    if text.startswith("http://") or text.startswith("https://"):
        return http_get(text, opener=opener, timeout=120)
    path = Path(source)
    if not path.is_file():
        raise FetchError(f"UN WPP file does not exist: {path}")
    return path.read_bytes()


def _decode_maybe_gzip(payload: bytes) -> str:
    if payload.startswith(b"\x1f\x8b"):
        payload = gzip.decompress(payload)
    return payload.decode("utf-8-sig")
