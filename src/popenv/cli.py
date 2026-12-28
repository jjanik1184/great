"""Command-line interface for the study pipeline."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from popenv.charts import matplotlib_available, write_charts
from popenv.data import load_study
from popenv.errors import StudyError
from popenv.model import project_study
from popenv.report import format_console_summary, write_projections_csv, write_summary_markdown

DEFAULT_DATA_DIR = Path("data/sample")
DEFAULT_OUTPUT_DIR = Path("outputs")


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

    subparsers.add_parser("validate", help="Validate CSV inputs without writing projections")
    validate_parser = subparsers.choices["validate"]
    validate_parser.add_argument(
        "--data-dir",
        type=Path,
        default=DEFAULT_DATA_DIR,
        help="Directory containing the study CSV files",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    raw_args = list(sys.argv[1:] if argv is None else argv)
    if not raw_args or raw_args[0] not in {"run", "validate", "-h", "--help"}:
        raw_args = ["run", *raw_args]
    args = parser.parse_args(raw_args)

    try:
        if args.command == "validate":
            return _validate(args.data_dir)
        return _run(args.data_dir, args.output_dir, charts=not args.no_charts)
    except StudyError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


def _validate(data_dir: Path) -> int:
    inputs = load_study(data_dir)
    print(
        f"Validated {len(inputs.regions)} region(s) and "
        f"{len(inputs.scenarios)} scenario(s) from {data_dir}"
    )
    if inputs.illustrative_only:
        print(
            "Data notice: sample rows are illustrative_example values, "
            "not agency statistics."
        )
    return 0


def _run(data_dir: Path, output_dir: Path, *, charts: bool) -> int:
    inputs = load_study(data_dir)
    rows = project_study(inputs)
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
