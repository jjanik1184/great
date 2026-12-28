# Illustrative sample data

**These files are example data for running and testing the pipeline.**

The numbers are invented. They are not United Nations World Population Prospects figures, World Bank Open Data figures, Our World in Data figures, or any other agency statistics. Region names are fictional (`Northreach`, `Midvale`, `Southmere`). Every data row is marked `data_status=illustrative_example`.

Use this folder to confirm that installation, validation, projections, reports, and charts work. Replace the CSVs with documented public extracts before drawing any real-world conclusion.

## Files

| File | Role |
| --- | --- |
| `regions.csv` | Baseline population, affluence, and indicator intensities for three fictional regions |
| `population_scenarios.csv` | Illustrative low, medium, and high annual population growth rates |
| `assumptions.csv` | Shared illustrative affluence, intensity, policy, and horizon parameters |
| `sensitivity.csv` | Illustrative low / central / high parameter bounds |

`urban_share` on `regions.csv` is also illustrative. Policy and sensitivity values exist so the sample run can exercise the new levers; they are not estimated from agency data.

Comment lines starting with `#` record the illustrative-data notice and are ignored by the loader.
