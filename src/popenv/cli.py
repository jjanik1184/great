"""Command-line interface for the study pipeline."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from popenv.charts import matplotlib_available, write_charts
from popenv.data import load_study
from popenv.errors import StudyError
from popenv.fetchers import (
    CONTRAST_GEOGRAPHIES,
    OWID_CO2_URL,
    UN_WPP_CSV_GZ_URL,
    WORLD_BANK_INDICATORS,
    fetch_contrast_dataset,
    fetch_owid_csv,
    fetch_world_bank,
    import_un_wpp_csv,
    write_metadata,
    write_observations_csv,
    write_rows_csv,
)
from popenv.model import project_study
from popenv.report import format_console_summary, write_projections_csv, write_summary_markdown

DEFAULT_DATA_DIR = Path("data/sample")
DEFAULT_OUTPUT_DIR = Path("outputs")
COMMANDS = {"run", "validate", "fetch", "-h", "--help"}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="popenv",
        description=(
            "Project environmental impact indicators under low, medium, and high "
            "population-growth scenarios."
        ),
    )
    subparsers = parser.add_subparsers(dest="command")

    run_parser = subparsers.add_parser("run", help="Validate inputs, project scenarios, and write outputs")
    run_parser.add_argument(
        "--data-dir",
        type=Path,
        default=DEFAULT_DATA_DIR,
        help="Directory containing regions.csv, population_scenarios.csv, and assumptions.csv",
    )
    run_parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Directory for projections.csv, summary.md, and charts",
    )
    run_parser.add_argument(
        "--no-charts",
        action="store_true",
        help="Skip chart generation even if matplotlib is installed",
    )
    run_parser.add_argument(
        "--sensitivity",
        action="store_true",
        help="Force low/central/high sensitivity bands when sensitivity.csv is present",
    )
    run_parser.add_argument(
        "--no-sensitivity",
        action="store_true",
        help="Skip sensitivity bands even if sensitivity.csv is present",
    )

    subparsers.add_parser("validate", help="Validate CSV inputs without writing projections")
    validate_parser = subparsers.choices["validate"]
    validate_parser.add_argument(
        "--data-dir",
        type=Path,
        default=DEFAULT_DATA_DIR,
        help="Directory containing the study CSV files",
    )

    fetch_parser = subparsers.add_parser(
        "fetch",
        help="Download or import public World Bank, Our World in Data, or UN WPP series",
    )
    fetch_parser.add_argument(
        "--source",
        choices=("worldbank", "owid", "un-wpp", "contrast"),
        default="contrast",
        help="Public source to fetch. 'contrast' builds the default three-geography study extract.",
    )
    fetch_parser.add_argument(
        "--preset",
        choices=("contrast",),
        help="Shortcut for --source contrast",
    )
    fetch_parser.add_argument(
        "--countries",
        default="NGA,SSF,JPN",
        help="Comma-separated ISO3 codes or UN location names",
    )
    fetch_parser.add_argument("--start-year", type=int, default=2010)
    fetch_parser.add_argument("--end-year", type=int, default=2024)
    fetch_parser.add_argument(
        "--indicators",
        default=",".join(WORLD_BANK_INDICATORS),
        help="Comma-separated World Bank indicator codes",
    )
    fetch_parser.add_argument(
        "--owid-url",
        default=OWID_CO2_URL,
        help="Our World in Data CSV URL",
    )
    fetch_parser.add_argument(
        "--un-wpp-csv",
        default=UN_WPP_CSV_GZ_URL,
        help="Local path or URL for a UN WPP TotalPopulationBySex CSV or CSV.GZ",
    )
    fetch_parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("data/public"),
        help="Directory for fetched extracts, study CSVs, and metadata.json",
    )
    fetch_parser.add_argument(
        "--skip-owid",
        action="store_true",
        help="When using the contrast preset, skip Our World in Data downloads",
    )
    fetch_parser.add_argument(
        "--skip-un-wpp",
        action="store_true",
        help="When using the contrast preset, skip the UN WPP download",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    raw_args = list(sys.argv[1:] if argv is None else argv)
    if not raw_args or raw_args[0] not in COMMANDS:
        raw_args = ["run", *raw_args]
    args = parser.parse_args(raw_args)

    try:
        if args.command == "validate":
            return _validate(args.data_dir)
        if args.command == "fetch":
            return _fetch(args)
        include_sensitivity = _sensitivity_flag(args)
        return _run(
            args.data_dir,
            args.output_dir,
            charts=not args.no_charts,
            include_sensitivity=include_sensitivity,
        )
    except StudyError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


def _sensitivity_flag(args: argparse.Namespace) -> bool | None:
    if args.no_sensitivity:
        return False
    if args.sensitivity:
        return True
    return None


def _validate(data_dir: Path) -> int:
    inputs = load_study(data_dir)
    print(
        f"Validated {len(inputs.regions)} region(s) and "
        f"{len(inputs.scenario_names)} scenario(s) from {data_dir}"
    )
    if inputs.illustrative_only:
        print(
            "Data notice: sample rows are illustrative_example values, "
            "not agency statistics."
        )
    if inputs.sensitivity:
        print(f"Sensitivity bounds loaded for {len(inputs.sensitivity.parameters)} parameter(s).")
    return 0


def _run(
    data_dir: Path,
    output_dir: Path,
    *,
    charts: bool,
    include_sensitivity: bool | None,
) -> int:
    inputs = load_study(data_dir)
    use_sensitivity = (
        inputs.sensitivity is not None if include_sensitivity is None else include_sensitivity
    )
    if use_sensitivity and inputs.sensitivity is None:
        raise StudyError("sensitivity.csv is required when --sensitivity is set")
    rows = project_study(inputs, include_sensitivity=use_sensitivity)
    output_dir.mkdir(parents=True, exist_ok=True)

    csv_path = write_projections_csv(rows, output_dir / "projections.csv")
    chart_paths: list[Path] = []
    if charts:
        chart_paths = write_charts(rows, output_dir / "charts")
        if not chart_paths and not matplotlib_available():
            print(
                "matplotlib is not installed; skipped charts. "
                "Install requirements.txt to enable PNG output.",
                file=sys.stderr,
            )

    summary_path = write_summary_markdown(
        inputs,
        rows,
        output_dir / "summary.md",
        chart_paths=chart_paths,
    )

    print(format_console_summary(inputs, rows))
    print()
    print(f"Wrote {csv_path}")
    print(f"Wrote {summary_path}")
    for path in chart_paths:
        print(f"Wrote {path}")
    return 0


def _fetch(args: argparse.Namespace) -> int:
    source = "contrast" if args.preset == "contrast" else args.source
    countries = [item.strip() for item in args.countries.split(",") if item.strip()]
    output_dir: Path = args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)

    if source == "contrast":
        written = fetch_contrast_dataset(
            output_dir,
            start_year=args.start_year,
            end_year=args.end_year,
            include_owid=not args.skip_owid,
            include_un_wpp=not args.skip_un_wpp,
        )
        print(f"Fetched contrast dataset into {output_dir}")
        for label, path in written.items():
            print(f"Wrote {path} ({label})")
        print("Geographies: " + ", ".join(item["name"] for item in CONTRAST_GEOGRAPHIES))
        return 0

    if source == "worldbank":
        indicators = [item.strip() for item in args.indicators.split(",") if item.strip()]
        result = fetch_world_bank(
            countries,
            indicators=indicators,
            start_year=args.start_year,
            end_year=args.end_year,
        )
        csv_path = write_observations_csv(result.observations, output_dir / "world_bank_observations.csv")
        meta_path = write_metadata(result.metadata, output_dir / "metadata.json")
        print(f"Wrote {csv_path}")
        print(f"Wrote {meta_path}")
        print(f"Observations: {len(result.observations)}")
        return 0

    if source == "owid":
        result = fetch_owid_csv(args.owid_url, countries=countries)
        rows = result.metadata.get("rows", [])
        csv_path = write_rows_csv(rows, output_dir / "owid_extract.csv")  # type: ignore[arg-type]
        meta_path = write_metadata(result.metadata, output_dir / "metadata.json")
        print(f"Wrote {csv_path}")
        print(f"Wrote {meta_path}")
        print(f"Rows: {result.metadata.get('row_count')}")
        return 0

    result = import_un_wpp_csv(args.un_wpp_csv, countries=countries)
    csv_path = write_observations_csv(result.observations, output_dir / "un_wpp_population.csv")
    meta_path = write_metadata(result.metadata, output_dir / "metadata.json")
    print(f"Wrote {csv_path}")
    print(f"Wrote {meta_path}")
    print(f"Observations: {len(result.observations)}")
    return 0
