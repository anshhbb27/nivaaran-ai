import re
from datetime import date
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    StringConstraints,
    model_validator,
)

Service = Annotated[str, StringConstraints(max_length=40, pattern=r"^[a-z][a-z0-9-]*$")]
ClusterId = Annotated[
    str,
    StringConstraints(max_length=74, pattern=r"^[a-z][a-z0-9-]*(~[a-f0-9]{16}){0,2}$"),
]
Status = Literal["Planned", "In progress", "Implemented", "Verified"]
Title = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=3, max_length=180)
]
Owner = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=2, max_length=100)
]
Feedback = Annotated[str, StringConstraints(strip_whitespace=True, max_length=600)]


def require_iso_date(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError("Use a calendar date in YYYY-MM-DD form")
    return value


CalendarDate = Annotated[date, BeforeValidator(require_iso_date)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DecisionInput(Input):
    decision: Literal["Accepted", "Rejected"]
    feedback: Feedback = ""


class InterventionInput(Input):
    cluster: ClusterId
    title: Title
    owner: Owner
    deadline: CalendarDate


class InterventionUpdate(Input):
    status: Status
    completed: CalendarDate | None = None
    feedback: Feedback | None = None

    @model_validator(mode="after")
    def check_completion(self):
        if self.completed and self.status in ("Planned", "In progress"):
            raise ValueError(
                "Completion dates require an implemented or verified intervention"
            )
        return self


class Question(Input):
    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=3, max_length=300)
    ]


class Evidence(BaseModel):
    label: str
    detail: str
    route: str


class Answer(BaseModel):
    summary: str
    evidence: list[Evidence]


class Decision(BaseModel):
    cluster: ClusterId
    hypothesis: str
    decision: Literal["Accepted", "Rejected"]
    feedback: str


class Rate(BaseModel):
    total: int
    repeats: int
    rate: float | None


class Outcome(BaseModel):
    before: Rate
    after: Rate
    days: int
    complete: bool
    caveat: str


class Intervention(BaseModel):
    id: int
    service: Service
    district: str | None
    cluster: ClusterId
    title: str
    owner: str
    deadline: date
    status: Status
    completed: date | None
    feedback: str
    editable: bool
    outcome: Outcome | None


class Grievance(BaseModel):
    id: str
    text: str
    service: Service
    department: str
    district: str
    location: str
    created: date
    closed: date | None
    status: Literal["Open", "Resolved"]
    reopened: bool
    severity: int


class GrievancePage(BaseModel):
    items: list[Grievance]
    total: int
    page: int
    size: int


class Dependency(BaseModel):
    id: str
    location: str
    service: Service
    asset: str
    kind: Literal["asset", "supplier", "batch", "contractor"]
    label: str
    district: str | None = None


class Similarity(BaseModel):
    id: str
    previous: str
    kind: Literal["Exact", "Near"]
    score: float
    after_closure: bool


class Hypothesis(BaseModel):
    id: str
    title: str
    score: int
    support: list[str]
    contradict: list[str]
    complaints: list[str]


class Cluster(BaseModel):
    id: ClusterId
    service: Service
    district: str
    topic: str
    locations: list[str]
    count: int
    recent: int
    baseline: float
    recurrences: list[Similarity]
    records: list[Dependency]
    exposed: list[str]
    action: str
    hypotheses: list[Hypothesis]


class LocationRisk(BaseModel):
    cluster: ClusterId
    location: str
    district: str
    service: Service
    recent: int
    baseline: float
    repeats: int
    severity: int
    spike: bool
    score: int
    exposed: bool
    coordinates: tuple[float, float] | None


class TrendPoint(BaseModel):
    label: str
    counts: dict[Service, int]


class Analytics(BaseModel):
    clusters: list[Cluster]
    risks: list[LocationRisk]
    trend: list[TrendPoint]
    dependencies: list[Dependency]
    recurrence: list[Similarity]
    repeats: list[str]
    duplicates: list[Similarity]
    duplicate_counts: dict[str, int]
    total: int
    as_of: date
    services: list[Service]
    districts: list[str]
