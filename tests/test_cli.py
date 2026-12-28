from __future__ import annotations

from pathlib import Path

from popenv.charts import matplotlib_available
from popenv.cli import main
from tests.conftest import SAMPLE_DIR


def test_validate_sample_data(capsys) -> None:
    exit_code = main(["validate", "--data-dir", str(SAMPLE_DIR)])
    captured = capsys.readouterr()
    assert exit_code == 0
    assert "Validated 3 region(s)" in captured.out
    assert "illustrative_example" in captured.out


def test_run_writes_csv_and_markdown(tmp_path: Path, capsys) -> None:
    output_dir = tmp_path / "outputs"
    exit_code = main(
        [
            "run",
            "--data-dir",
            str(SAMPLE_DIR),
            "--output-dir",
            str(output_dir),
            "--no-charts",
        ]
    )
    captured = capsys.readouterr()
    assert exit_code == 0
    assert (output_dir / "projections.csv").is_file()
    summary = (output_dir / "summary.md").read_text(encoding="utf-8")
    assert "illustrative_example" in summary
    assert "low" in summary and "medium" in summary and "high" in summary
    csv_text = (output_dir / "projections.csv").read_text(encoding="utf-8")
    assert "co2_tonnes" in csv_text
    assert "ILL-N" in csv_text
    assert "Horizon year:" in captured.out


def test_run_writes_charts_when_matplotlib_is_available(tmp_path: Path) -> None:
    if not matplotlib_available():
        return
    output_dir = tmp_path / "outputs"
    exit_code = main(
        ["run", "--data-dir", str(SAMPLE_DIR), "--output-dir", str(output_dir)]
    )
    assert exit_code == 0
    charts = list((output_dir / "charts").glob("*.png"))
    assert charts
    assert (output_dir / "charts" / "population.png").is_file()


def test_invalid_data_returns_error(tmp_path: Path, capsys) -> None:
    exit_code = main(["validate", "--data-dir", str(tmp_path / "missing")])
    captured = capsys.readouterr()
    assert exit_code == 1
    assert "error:" in captured.err
