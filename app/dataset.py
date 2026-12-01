"""Validation for operator-supplied synthetic datasets loaded at startup."""

from pathlib import Path
from typing import Annotated

from pydantic import Field, StringConstraints, model_validator

from .models import CalendarDate, Dependency, Grievance, Input

Label = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)
]
RecordId = Annotated[str, StringConstraints(pattern=r"^[a-zA-Z0-9_-]{1,50}$")]


class SyntheticReport(Grievance, Input):
    id: RecordId
    text: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)
    ]
    department: Label
    district: Label
    location: Label
    created: CalendarDate
    closed: CalendarDate | None = None
    severity: Annotated[int, Field(ge=1, le=5)]

    @model_validator(mode="after")
    def check_closure(self):
        if self.closed and self.closed < self.created:
            raise ValueError("A report cannot close before receipt")
        return self


class SyntheticDependency(Dependency, Input):
    id: RecordId
    asset: RecordId
    label: Label
    district: Label
    location: Label


class SyntheticDataset(Input):
    grievances: Annotated[list[SyntheticReport], Field(max_length=5000)]
    dependencies: Annotated[list[SyntheticDependency], Field(max_length=5000)]

    @model_validator(mode="after")
    def unique_records(self):
        for table in (self.grievances, self.dependencies):
            if len({item.id for item in table}) != len(table):
                raise ValueError("Record IDs must be unique in each table")
        return self


def load_dataset(path: Path) -> SyntheticDataset:
    with path.open("rb") as data:
        payload = data.read(8 * 1024 * 1024 + 1)
    if len(payload) > 8 * 1024 * 1024:
        raise ValueError("Synthetic dataset exceeds 8 MiB")
    try:
        return SyntheticDataset.model_validate_json(payload)
    except ValueError as exc:
        raise ValueError(
            "Invalid synthetic dataset. Check the application record schema."
        ) from exc
