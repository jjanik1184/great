"""Validation and pipeline errors."""


class StudyError(Exception):
    """Base error for study loading, validation, and projection."""


class ValidationError(StudyError):
    """Raised when an input table fails schema or value checks."""
