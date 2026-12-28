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

OPTIONAL_ASSUMPTION_PARAMETERS = (
    "clean_energy_transition_rate",
    "technology_efficiency_annual_improvement",
    "urbanization_annual_shift",
)

POLICY_RATE_PARAMETERS = (
    "clean_energy_transition_rate",
    "technology_efficiency_annual_improvement",
)

SENSITIVITY_PARAMETERS = (
    "gdp_per_capita_annual_growth",
    "co2_intensity_annual_change",
    "energy_per_capita_annual_change",
    "water_per_capita_annual_change",
    "land_per_capita_annual_change",
    "clean_energy_transition_rate",
    "technology_efficiency_annual_improvement",
    "urbanization_annual_shift",
)

DEFAULT_FILENAMES = {
    "regions": "regions.csv",
    "scenarios": "population_scenarios.csv",
    "assumptions": "assumptions.csv",
    "sensitivity": "sensitivity.csv",
}

DEFAULT_URBAN_SHARE = 0.5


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
    urban_share: float | None = None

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
    region_id: str | None = None


@dataclass(frozen=True)
class Assumptions:
    gdp_per_capita_annual_growth: float
    co2_intensity_annual_change: float
    energy_per_capita_annual_change: float
    water_per_capita_annual_change: float
    land_per_capita_annual_change: float
    horizon_years: int
    clean_energy_transition_rate: float = 0.0
    technology_efficiency_annual_improvement: float = 0.0
    urbanization_annual_shift: float = 0.0

    def replaced(self, **changes: float | int) -> "Assumptions":
        payload = {
            "gdp_per_capita_annual_growth": self.gdp_per_capita_annual_growth,
            "co2_intensity_annual_change": self.co2_intensity_annual_change,
            "energy_per_capita_annual_change": self.energy_per_capita_annual_change,
            "water_per_capita_annual_change": self.water_per_capita_annual_change,
            "land_per_capita_annual_change": self.land_per_capita_annual_change,
            "horizon_years": self.horizon_years,
            "clean_energy_transition_rate": self.clean_energy_transition_rate,
            "technology_efficiency_annual_improvement": (
                self.technology_efficiency_annual_improvement
            ),
            "urbanization_annual_shift": self.urbanization_annual_shift,
        }
        payload.update(changes)
        return Assumptions(**payload)


@dataclass(frozen=True)
class ParameterBound:
    parameter: str
    low: float
    central: float
    high: float


@dataclass(frozen=True)
class SensitivityBounds:
    parameters: tuple[ParameterBound, ...]

    def bound_map(self, name: str) -> dict[str, float]:
        if name not in {"low", "central", "high"}:
            raise ValidationError(f"Unknown sensitivity bound: {name}")
        return {item.parameter: getattr(item, name) for item in self.parameters}


@dataclass(frozen=True)
class StudyInputs:
    regions: tuple[RegionBaseline, ...]
    scenarios: tuple[PopulationScenario, ...]
    assumptions: Assumptions
    source_dir: Path | None = None
    sensitivity: SensitivityBounds | None = None

    @property
    def illustrative_only(self) -> bool:
        statuses = {region.data_status for region in self.regions}
        return statuses == {"illustrative_example"}

    def scenario_by_name(self, name: str) -> PopulationScenario:
        for scenario in self.scenarios:
            if scenario.name == name and scenario.region_id is None:
                return scenario
        for scenario in self.scenarios:
            if scenario.name == name:
                return scenario
        raise ValidationError(f"Unknown scenario: {name}")

    def scenario_for(self, region_id: str, name: str) -> PopulationScenario:
        for scenario in self.scenarios:
            if scenario.name == name and scenario.region_id == region_id:
                return scenario
        return self.scenario_by_name(name)

    @property
    def scenario_names(self) -> tuple[str, ...]:
        names: list[str] = []
        for scenario in self.scenarios:
            if scenario.name not in names:
                names.append(scenario.name)
        return tuple(names)


def load_study(
    data_dir: str | Path,
    *,
    regions_name: str = DEFAULT_FILENAMES["regions"],
    scenarios_name: str = DEFAULT_FILENAMES["scenarios"],
    assumptions_name: str = DEFAULT_FILENAMES["assumptions"],
    sensitivity_name: str = DEFAULT_FILENAMES["sensitivity"],
) -> StudyInputs:
    """Load the standard CSV files from a directory."""
    directory = Path(data_dir)
    if not directory.is_dir():
        raise ValidationError(f"Data directory does not exist: {directory}")

    regions = load_regions(directory / regions_name)
    scenarios = load_scenarios(directory / scenarios_name)
    assumptions = load_assumptions(directory / assumptions_name)
    sensitivity_path = directory / sensitivity_name
    sensitivity = load_sensitivity(sensitivity_path, assumptions) if sensitivity_path.is_file() else None
    region_ids = {region.region_id for region in regions}
    scenario_region_ids = {scenario.region_id for scenario in scenarios if scenario.region_id}
    missing_regions = sorted(scenario_region_ids - region_ids)
    if missing_regions:
        raise ValidationError(
            "population_scenarios.csv references unknown region_id(s): "
            + ", ".join(missing_regions)
        )
    uncovered = sorted(region_ids - scenario_region_ids) if scenario_region_ids else []
    if uncovered:
        raise ValidationError(
            "population_scenarios.csv is missing region-specific rates for: "
            + ", ".join(uncovered)
        )
    return StudyInputs(
        regions=tuple(regions),
        scenarios=tuple(scenarios),
        assumptions=assumptions,
        source_dir=directory,
        sensitivity=sensitivity,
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
            urban_share=_parse_optional_share(row.get("urban_share"), path, index, "urban_share"),
        )
        regions.append(region)

    if not regions:
        raise ValidationError(f"{path}: no region rows found")
    return regions


def load_scenarios(path: str | Path) -> list[PopulationScenario]:
    rows = _read_csv_rows(path, SCENARIO_COLUMNS)
    scenarios: list[PopulationScenario] = []
    seen: set[tuple[str, str | None]] = set()
    region_ids: set[str] = set()
    shared_names: set[str] = set()

    for index, row in enumerate(rows, start=1):
        name = _require_text(row, "scenario", path, index).lower()
        region_id = _optional_text(row.get("region_id"))
        key = (name, region_id)
        if key in seen:
            label = f"{name}/{region_id}" if region_id else name
            raise ValidationError(f"{path}: duplicate scenario '{label}'")
        seen.add(key)
        if region_id:
            region_ids.add(region_id)
        else:
            shared_names.add(name)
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
                region_id=region_id,
            )
        )

    if region_ids and shared_names:
        raise ValidationError(
            f"{path}: mix of shared and region-specific scenario rows is not supported"
        )
    if region_ids:
        for region_id in sorted(region_ids):
            missing = [
                name
                for name in REQUIRED_SCENARIOS
                if (name, region_id) not in seen
            ]
            if missing:
                raise ValidationError(
                    f"{path}: region '{region_id}' is missing scenario(s): {', '.join(missing)}"
                )
    else:
        missing = [name for name in REQUIRED_SCENARIOS if name not in shared_names]
        if missing:
            raise ValidationError(
                f"{path}: missing required scenario(s): {', '.join(missing)}"
            )
    if not scenarios:
        raise ValidationError(f"{path}: no scenario rows found")

    order = {name: position for position, name in enumerate(REQUIRED_SCENARIOS)}
    scenarios.sort(
        key=lambda item: (
            item.region_id or "",
            order.get(item.name, len(order)),
            item.name,
        )
    )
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
        clean_energy_transition_rate=_optional_policy_rate(
            values, "clean_energy_transition_rate", path
        ),
        technology_efficiency_annual_improvement=_optional_policy_rate(
            values, "technology_efficiency_annual_improvement", path
        ),
        urbanization_annual_shift=_optional_urban_shift(values, path),
    )


def load_sensitivity(path: str | Path, assumptions: Assumptions) -> SensitivityBounds:
    rows = _read_csv_rows(path, ("parameter", "low", "central", "high"))
    bounds: list[ParameterBound] = []
    seen: set[str] = set()
    central_values = {
        "gdp_per_capita_annual_growth": assumptions.gdp_per_capita_annual_growth,
        "co2_intensity_annual_change": assumptions.co2_intensity_annual_change,
        "energy_per_capita_annual_change": assumptions.energy_per_capita_annual_change,
        "water_per_capita_annual_change": assumptions.water_per_capita_annual_change,
        "land_per_capita_annual_change": assumptions.land_per_capita_annual_change,
        "clean_energy_transition_rate": assumptions.clean_energy_transition_rate,
        "technology_efficiency_annual_improvement": (
            assumptions.technology_efficiency_annual_improvement
        ),
        "urbanization_annual_shift": assumptions.urbanization_annual_shift,
    }

    for index, row in enumerate(rows, start=1):
        parameter = _require_text(row, "parameter", path, index)
        if parameter not in SENSITIVITY_PARAMETERS:
            raise ValidationError(f"{path}: unknown sensitivity parameter '{parameter}'")
        if parameter in seen:
            raise ValidationError(f"{path}: duplicate parameter '{parameter}'")
        seen.add(parameter)
        low = _parse_sensitivity_value(row.get("low"), path, index, parameter, "low")
        central = _parse_sensitivity_value(row.get("central"), path, index, parameter, "central")
        high = _parse_sensitivity_value(row.get("high"), path, index, parameter, "high")
        expected = central_values[parameter]
        if abs(central - expected) > 1e-12:
            raise ValidationError(
                f"{path}: central value for '{parameter}' must match assumptions.csv "
                f"({expected})"
            )
        bounds.append(ParameterBound(parameter=parameter, low=low, central=central, high=high))

    if not bounds:
        raise ValidationError(f"{path}: no sensitivity rows found")
    return SensitivityBounds(parameters=tuple(bounds))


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


def _parse_optional_share(value: object, path: str | Path, index: int, column: str) -> float | None:
    if value is None or str(value).strip() == "":
        return None
    number = _parse_float(value, path, index, column)
    if number < 0 or number > 1:
        raise ValidationError(f"{path}: row {index} {column} must be between 0 and 1")
    return number


def _optional_policy_rate(values: Mapping[str, str], parameter: str, path: str | Path) -> float:
    if parameter not in values:
        return 0.0
    number = _parse_float(values[parameter], path, 0, parameter)
    if number < 0 or number >= 1:
        raise ValidationError(
            f"{path}: {parameter} must be at least 0 and less than 1"
        )
    return number


def _optional_urban_shift(values: Mapping[str, str], path: str | Path) -> float:
    if "urbanization_annual_shift" not in values:
        return 0.0
    number = _parse_float(values["urbanization_annual_shift"], path, 0, "urbanization_annual_shift")
    if number <= -1 or number >= 1:
        raise ValidationError(
            f"{path}: urbanization_annual_shift must be greater than -1 and less than 1"
        )
    return number


def _parse_sensitivity_value(
    value: object, path: str | Path, index: int, parameter: str, column: str
) -> float:
    number = _parse_float(value, path, index, f"{parameter}.{column}")
    if parameter in POLICY_RATE_PARAMETERS:
        if number < 0 or number >= 1:
            raise ValidationError(
                f"{path}: row {index} {parameter}.{column} must be at least 0 and less than 1"
            )
        return number
    if parameter == "urbanization_annual_shift":
        if number <= -1 or number >= 1:
            raise ValidationError(
                f"{path}: row {index} {parameter}.{column} must be greater than -1 and less than 1"
            )
        return number
    if number <= -1:
        raise ValidationError(
            f"{path}: row {index} {parameter}.{column} must be greater than -1"
        )
    return number


def _parse_positive_int(value: object, path: str | Path, index: int, column: str) -> int:
    number = _parse_float(value, path, index, column)
    if not number.is_integer() or int(number) <= 0:
        location = f"row {index} " if index else ""
        raise ValidationError(f"{path}: {location}{column} must be a positive integer")
    return int(number)


def iter_required_scenario_names() -> Iterable[str]:
    return REQUIRED_SCENARIOS
