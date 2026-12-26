"""Every module with tables, imported in one place.

Alembic compares the database with the tables it finds here. It would propose to drop a table whose
module is missing.
"""

from sample_hub_api.shared.db import (
    accounts,
    attempts,
    events,
    files,
    pieces,
    quantities,
    samples,
    step_templates,
    steps,
    workspaces,
)
from sample_hub_api.shared.db.base import Base

__all__ = [
    "Base",
    "accounts",
    "attempts",
    "events",
    "files",
    "pieces",
    "quantities",
    "samples",
    "step_templates",
    "steps",
    "workspaces",
]
