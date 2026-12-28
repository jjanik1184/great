from __future__ import annotations

import gzip
import json
from io import BytesIO
from pathlib import Path

import pytest

from popenv.errors import FetchError
from popenv.fetchers import (
    OWID_CO2_URL,
    fetch_owid_csv,
    fetch_world_bank,
    implied_annual_growth,
    import_un_wpp_csv,
    world_bank_url,
)


class FakeResponse:
    def __init__(self, payload: bytes):
        self._payload = payload

    def read(self) -> bytes:
        return self._payload

    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, *args: object) -> None:
        return None


def _world_bank_payload(indicator: str, country: str, year: str, value: float | None) -> bytes:
    body = [
        {"page": 1, "pages": 1, "per_page": 50, "total": 1},
        [
            {
                "indicator": {"id": indicator, "value": indicator},
                "country": {"id": country[:2], "value": country},
                "countryiso3code": country,
                "date": year,
                "value": value,
            }
        ],
    ]
    return json.dumps(body).encode("utf-8")


def test_world_bank_url_includes_indicator_and_codes() -> None:
    url = world_bank_url(["nga", "jpn"], "SP.POP.TOTL", start_year=2018, end_year=2022)
    assert "country/NGA;JPN/indicator/SP.POP.TOTL" in url
    assert "date=2018:2022" in url
    assert "format=json" in url


def test_fetch_world_bank_parses_mocked_json() -> None:
    def opener(request, timeout=60):  # noqa: ANN001
        url = request.full_url
        if "SP.POP.TOTL" in url:
            return FakeResponse(_world_bank_payload("SP.POP.TOTL", "JPN", "2022", 125124989))
        if "NY.GDP.PCAP.CD" in url:
            return FakeResponse(_world_bank_payload("NY.GDP.PCAP.CD", "JPN", "2022", 34000.5))
        raise AssertionError(url)

    result = fetch_world_bank(
        ["JPN"],
        indicators=["SP.POP.TOTL", "NY.GDP.PCAP.CD"],
        start_year=2022,
        end_year=2022,
        opener=opener,
    )
    values = {(item.indicator, item.year): item.value for item in result.observations}
    assert values[("SP.POP.TOTL", 2022)] == 125124989
    assert values[("NY.GDP.PCAP.CD", 2022)] == 34000.5
    assert result.metadata["source"] == "World Bank Open Data"
    assert result.metadata["urls"]


def test_fetch_world_bank_skips_null_values() -> None:
    def opener(request, timeout=60):  # noqa: ANN001
        return FakeResponse(_world_bank_payload("SP.POP.TOTL", "JPN", "2022", None))

    result = fetch_world_bank(
        ["JPN"],
        indicators=["SP.POP.TOTL"],
        start_year=2022,
        end_year=2022,
        opener=opener,
    )
    assert result.observations == []


def test_fetch_owid_csv_filters_iso_codes() -> None:
    csv_text = (
        "country,year,iso_code,population,co2\n"
        "Japan,2022,JPN,125000000,1000\n"
        "Nigeria,2022,NGA,210000000,120\n"
        "France,2022,FRA,67000000,300\n"
    )

    def opener(request, timeout=60):  # noqa: ANN001
        assert request.full_url == OWID_CO2_URL
        return FakeResponse(csv_text.encode("utf-8"))

    result = fetch_owid_csv(OWID_CO2_URL, countries=["JPN", "NGA"], opener=opener)
    rows = result.metadata["rows"]
    assert {row["iso_code"] for row in rows} == {"JPN", "NGA"}
    assert result.metadata["url"] == OWID_CO2_URL


def test_import_un_wpp_csv_from_gzip_fixture(tmp_path: Path) -> None:
    csv_text = "\n".join(
        [
            "SortOrder,LocID,Notes,ISO3_code,ISO2_code,SDMX_code,LocTypeID,LocTypeName,ParentID,Location,VarID,Variant,Time,MidPeriod,PopMale,PopFemale,PopTotal,PopDensity",
            "1,392,,JPN,JP,392,4,Country/Area,906,Japan,2,Medium,2022,2022.5,1,1,125000.0,330",
            "1,392,,JPN,JP,392,4,Country/Area,906,Japan,4,Low,2052,2052.5,1,1,100000.0,300",
            "1,566,,NGA,NG,566,4,Country/Area,910,Nigeria,3,High,2022,2022.5,1,1,220000.0,200",
            "1,250,,FRA,FR,250,4,Country/Area,908,France,2,Medium,2022,2022.5,1,1,67000.0,100",
        ]
    )
    path = tmp_path / "wpp.csv.gz"
    path.write_bytes(gzip.compress(csv_text.encode("utf-8")))

    result = import_un_wpp_csv(path, countries=["JPN", "NGA"])
    geos = {item.geography for item in result.observations}
    assert geos == {"JPN", "NGA"}
    japan = next(item for item in result.observations if item.geography == "JPN")
    assert japan.value == pytest.approx(125000.0 * 1000.0)
    assert japan.indicator == "WPP_MEDIUM_POP"
    assert result.metadata["population_unit_imported"] == "persons"


def test_import_un_wpp_rejects_missing_file(tmp_path: Path) -> None:
    with pytest.raises(FetchError, match="does not exist"):
        import_un_wpp_csv(tmp_path / "missing.csv")


def test_implied_annual_growth_matches_compound_identity() -> None:
    rate = implied_annual_growth(100.0, 121.0, 2)
    assert rate == pytest.approx(0.10)


def test_un_wpp_matches_location_name_when_iso_is_blank(tmp_path: Path) -> None:
    csv_text = "\n".join(
        [
            "ISO3_code,Location,Variant,Time,PopTotal",
            ",Sub-Saharan Africa,Medium,2022,1182163.726",
            ",Sub-Saharan Africa,Low,2052,1985215.091",
        ]
    )
    path = tmp_path / "wpp.csv"
    path.write_text(csv_text, encoding="utf-8")
    result = import_un_wpp_csv(path, countries=["Sub-Saharan Africa", "SSF"])
    names = {item.geography_name for item in result.observations}
    assert names == {"Sub-Saharan Africa"}
    assert len(result.observations) == 2
