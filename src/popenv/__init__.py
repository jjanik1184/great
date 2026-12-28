"""Population growth and environmental impact study toolkit."""

from popenv.data import StudyInputs, load_study
from popenv.fetchers import fetch_world_bank, import_un_wpp_csv
from popenv.model import ProjectionRow, project_study

__all__ = [
    "ProjectionRow",
    "StudyInputs",
    "fetch_world_bank",
    "import_un_wpp_csv",
    "load_study",
    "project_study",
]

__version__ = "0.2.0"
