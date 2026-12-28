"""Population growth and environmental impact study toolkit."""

from popenv.data import StudyInputs, load_study
from popenv.model import ProjectionRow, project_study

__all__ = [
    "ProjectionRow",
    "StudyInputs",
    "load_study",
    "project_study",
]

__version__ = "0.1.0"
