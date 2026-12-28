"""Load and validate CSV study inputs."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Mapping, Sequence

from popenv.errors import ValidationError

REQUIRED_SCENARIOS = ("low", "medium", "high")

REGION_COLUMNS = (
    "region_id",
    "region_name",
    "base_year",
    "population",
    "gdp_per_capita",
    "co2_tonnes_per_gdp",
    "energy_kwh_per_capita",
    "water_m3_per_capita",
    "land_ha_per_capita",
    "land_area_km2",
)

SCENARIO_COLUMNS = (
    "scenario",
    "annual_population_growth_rate",
)

ASSUMPTION_PARAMETERS = (
    "gdp_per_capita_annual_growth",
    "co2_intensity_annual_change",
    "energy_per_capita_annual_change",
    "water_per_capita_annual_change",
    "land_per_capita_annual_change",
    "horizon_years",
)

DEFAULT_FILENAMES = {
    "regions": "regions.csv",
    "scenarios": "population_scenarios.csv",
    "assumptions": "assumptions.csv",
}


@dataclass(frozen=True)
class RegionBaseline:
    region_id: str
    region_name: str
    base_year: int
    population: float
    gdp_per_capita: float
    co2_tonnes_per_gdp: float
    energy_kwh_per_capita: float
    water_m3_per_capita: float
    land_ha_per_capita: float
    land_area_km2: float
    data_status: str | None = None

    @property
    def land_area_ha(self) -> float:
        return self.land_area_km2 * 100.0

    @property
    def gdp(self) -> float:
        return self.population * self.gdp_per_capita

    @property
    def co2_tonnes(self) -> float:
        return self.gdp * self.co2_tonnes_per_gdp


@dataclass(frozen=True)
class PopulationScenario:
    name: str
    annual_population_growth_rate: float
    description: str = ""


@dataclass(frozen=True)
class Assumptions:
    gdp_per_capita_annual_growth: float
    co2_intensity_annual_change: float
    energy_per_capita_annual_change: float
    water_per_capita_annual_change: float
    land_per_capita_annual_change: float
    horizon_years: int


@dataclass(frozen=True)
class StudyInputs:
    regions: tuple[RegionBaseline, ...]
    scenarios: tuple[PopulationScenario, ...]
    assumptions: Assumptions
    source_dir: Path | None = None

    @property
    def illustrative_only(self) -> bool:
        statuses = {region.data_status for region in self.regions}
        return statuses == {"illustrative_example"}

    def scenario_by_name(self, name: str) -> PopulationScenario:
        for scenario in self.scenarios:
            if scenario.name == name:
                return scenario
        raise ValidationError(f"Unknown scenario: {name}")


def load_study(
    data_dir: str | Path,
    *,
    regions_name: str = DEFAULT_FILENAMES["regions"],
    scenarios_name: str = DEFAULT_FILENAMES["scenarios"],
    assumptions_name: str = DEFAULT_FILENAMES["assumptions"],
) -> StudyInputs:
    """Load the three standard CSV files from a directory."""
    directory = Path(data_dir)
    if not directory.is_dir():
        raise ValidationError(f"Data directory does not exist: {directory}")

    regions = load_regions(directory / regions_name)
    scenarios = load_scenarios(directory / scenarios_name)
    assumptions = load_assumptions(directory / assumptions_name)
    return StudyInputs(
        regions=tuple(regions),
        scenarios=tuple(scenarios),
        assumptions=assumptions,
        source_dir=directory,
    )


def load_regions(path: str | Path) -> list[RegionBaseline]:
    rows = _read_csv_rows(path, REGION_COLUMNS)
    regions: list[RegionBaseline] = []
    seen: set[str] = set()

    for index, row in enumerate(rows, start=1):
        region_id = _require_text(row, "region_id", path, index)
        if region_id in seen:
            raise ValidationError(f"{path}: duplicate region_id '{region_id}'")
        seen.add(region_id)

        region = RegionBaseline(
            region_id=region_id,
            region_name=_require_text(row, "region_name", path, index),
            base_year=_parse_year(row.get("base_year"), path, index, "base_year"),
            population=_parse_positive(row.get("population"), path, index, "population"),
            gdp_per_capita=_parse_positive(
                row.get("gdp_per_capita"), path, index, "gdp_per_capita"
            ),
            co2_tonnes_per_gdp=_parse_non_negative(
                row.get("co2_tonnes_per_gdp"), path, index, "co2_tonnes_per_gdp"
            ),
            energy_kwh_per_capita=_parse_non_negative(
                row.get("energy_kwh_per_capita"), path, index, "energy_kwh_per_capita"
            ),
            water_m3_per_capita=_parse_non_negative(
                row.get("water_m3_per_capita"), path, index, "water_m3_per_capita"
            ),
            land_ha_per_capita=_parse_non_negative(
                row.get("land_ha_per_capita"), path, index, "land_ha_per_capita"
            ),
            land_area_km2=_parse_positive(
                row.get("land_area_km2"), path, index, "land_area_km2"
            ),
            data_status=_optional_text(row.get("data_status")),
        )
        regions.append(region)

    if not regions:
        raise ValidationError(f"{path}: no region rows found")
    return regions


def load_scenarios(path: str | Path) -> list[PopulationScenario]:
    rows = _read_csv_rows(path, SCENARIO_COLUMNS)
    scenarios: list[PopulationScenario] = []
    seen: set[str] = set()

    for index, row in enumerate(rows, start=1):
        name = _require_text(row, "scenario", path, index).lower()
        if name in seen:
            raise ValidationError(f"{path}: duplicate scenario '{name}'")
        seen.add(name)
        rate = _parse_growth_rate(
            row.get("annual_population_growth_rate"),
            path,
            index,
            "annual_population_growth_rate",
        )
        scenarios.append(
            PopulationScenario(
                name=name,
                annual_population_growth_rate=rate,
                description=_optional_text(row.get("description")) or "",
            )
        )

    missing = [name for name in REQUIRED_SCENARIOS if name not in seen]
    if missing:
        raise ValidationError(
            f"{path}: missing required scenario(s): {', '.join(missing)}"
        )
    if not scenarios:
        raise ValidationError(f"{path}: no scenario rows found")

    order = {name: position for position, name in enumerate(REQUIRED_SCENARIOS)}
    scenarios.sort(key=lambda item: (order.get(item.name, len(order)), item.name))
    return scenarios


def load_assumptions(path: str | Path) -> Assumptions:
    rows = _read_csv_rows(path, ("parameter", "value"))
    values: dict[str, str] = {}

    for index, row in enumerate(rows, start=1):
        parameter = _require_text(row, "parameter", path, index)
        if parameter in values:
            raise ValidationError(f"{path}: duplicate parameter '{parameter}'")
        raw_value = row.get("value")
        if raw_value is None or str(raw_value).strip() == "":
            raise ValidationError(f"{path}: row {index} is missing value for '{parameter}'")
        values[parameter] = str(raw_value).strip()

    missing = [name for name in ASSUMPTION_PARAMETERS if name not in values]
    if missing:
        raise ValidationError(
            f"{path}: missing required parameter(s): {', '.join(missing)}"
        )

    horizon = _parse_positive_int(values["horizon_years"], path, 0, "horizon_years")
    return Assumptions(
        gdp_per_capita_annual_growth=_parse_growth_rate(
            values["gdp_per_capita_annual_growth"],
            path,
            0,
            "gdp_per_capita_annual_growth",
        ),
        co2_intensity_annual_change=_parse_growth_rate(
            values["co2_intensity_annual_change"],
            path,
            0,
            "co2_intensity_annual_change",
        ),
        energy_per_capita_annual_change=_parse_growth_rate(
            values["energy_per_capita_annual_change"],
            path,
            0,
            "energy_per_capita_annual_change",
        ),
        water_per_capita_annual_change=_parse_growth_rate(
            values["water_per_capita_annual_change"],
            path,
            0,
            "water_per_capita_annual_change",
        ),
        land_per_capita_annual_change=_parse_growth_rate(
            values["land_per_capita_annual_change"],
            path,
            0,
            "land_per_capita_annual_change",
        ),
        horizon_years=horizon,
    )


def _read_csv_rows(path: str | Path, required_columns: Sequence[str]) -> list[dict[str, str]]:
    file_path = Path(path)
    if not file_path.is_file():
        raise ValidationError(f"Input file does not exist: {file_path}")

    try:
        text = file_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ValidationError(f"Could not read {file_path}: {exc}") from exc

    data_lines = [
        line for line in text.splitlines() if line.strip() and not line.lstrip().startswith("#")
    ]
    if not data_lines:
        raise ValidationError(f"{file_path}: file is empty")

    reader = csv.DictReader(data_lines)
    if reader.fieldnames is None:
        raise ValidationError(f"{file_path}: missing header row")

    fieldnames = [name.strip() for name in reader.fieldnames if name is not None]
    missing = [column for column in required_columns if column not in fieldnames]
    if missing:
        raise ValidationError(
            f"{file_path}: missing required column(s): {', '.join(missing)}"
        )

    rows: list[dict[str, str]] = []
    for raw in reader:
        cleaned = {
            (key.strip() if key else key): (value.strip() if isinstance(value, str) else value)
            for key, value in raw.items()
        }
        if _row_is_empty(cleaned):
            continue
        rows.append(cleaned)
    return rows


def _row_is_empty(row: Mapping[str, object]) -> bool:
    return all(value is None or str(value).strip() == "" for value in row.values())


def _require_text(row: Mapping[str, object], column: str, path: str | Path, index: int) -> str:
    value = row.get(column)
    text = "" if value is None else str(value).strip()
    if not text:
        raise ValidationError(f"{path}: row {index} is missing {column}")
    return text


def _optional_text(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _parse_float(value: object, path: str | Path, index: int, column: str) -> float:
    if value is None or str(value).strip() == "":
        location = f"row {index} " if index else ""
        raise ValidationError(f"{path}: {location}missing {column}")
    try:
        number = float(str(value).strip())
    except ValueError as exc:
        location = f"row {index} " if index else ""
        raise ValidationError(
            f"{path}: {location}{column} is not numeric: {value!r}"
        ) from exc
    if number != number:  # NaN
        location = f"row {index} " if index else ""
        raise ValidationError(f"{path}: {location}{column} is not a finite number")
    return number


def _parse_positive(value: object, path: str | Path, index: int, column: str) -> float:
    number = _parse_float(value, path, index, column)
    if number <= 0:
        raise ValidationError(f"{path}: row {index} {column} must be greater than 0")
    return number


def _parse_non_negative(value: object, path: str | Path, index: int, column: str) -> float:
    number = _parse_float(value, path, index, column)
    if number < 0:
        raise ValidationError(f"{path}: row {index} {column} must be 0 or greater")
    return number


def _parse_growth_rate(value: object, path: str | Path, index: int, column: str) -> float:
    number = _parse_float(value, path, index, column)
    if number <= -1:
        location = f"row {index} " if index else ""
        raise ValidationError(
            f"{path}: {location}{column} must be greater than -1 so the compound factor stays positive"
        )
    return number


def _parse_year(value: object, path: str | Path, index: int, column: str) -> int:
    number = _parse_float(value, path, index, column)
    if not number.is_integer():
        raise ValidationError(f"{path}: row {index} {column} must be an integer year")
    year = int(number)
    if year < 1:
        raise ValidationError(f"{path}: row {index} {column} must be a positive year")
    return year


def _parse_positive_int(value: object, path: str | Path, index: int, column: str) -> int:
    number = _parse_float(value, path, index, column)
    if not number.is_integer() or int(number) <= 0:
        location = f"row {index} " if index else ""
        raise ValidationError(f"{path}: {location}{column} must be a positive integer")
    return int(number)


def iter_required_scenario_names() -> Iterable[str]:
    return REQUIRED_SCENARIOS
