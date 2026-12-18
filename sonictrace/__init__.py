"""SonicTrace: search recordings for aircraft-like tonal traces (Phase 1)."""

__version__ = "0.1.0"


class SonicTraceError(Exception):
    """A problem the user can act on; the CLI prints it without a traceback."""
