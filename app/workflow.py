"""Scoped officer workflow and analytics snapshot."""

import re
from threading import Lock

from .intelligence import build, outcome
from .seed import LEGACY_DISTRICTS

HISTORY = (
    {
        "id": -1,
        "cluster": "water",
        "title": "Clean intake screen and recheck pressure",
        "owner": "Indore water operations",
        "deadline": "2026-11-12",
        "status": "Verified",
        "completed": "2026-11-09",
        "feedback": "Low pressure returned in later reports. Inspect booster controls.",
    },
    {
        "id": -2,
        "cluster": "roads",
        "title": "Patch Civic Centre segment",
        "owner": "Jabalpur maintenance",
        "deadline": "2026-11-18",
        "status": "Implemented",
        "completed": "2026-11-15",
        "feedback": "Review drainage after the next inspection.",
    },
    {
        "id": -3,
        "cluster": "food",
        "title": "Check meal batch storage logs",
        "owner": "Bhopal school inspection",
        "deadline": "2026-11-28",
        "status": "In progress",
        "completed": None,
        "feedback": "",
    },
)
TRANSITIONS = {
    "Planned": {"Planned", "In progress"},
    "In progress": {"In progress", "Implemented"},
    "Implemented": {"Implemented", "Verified"},
    "Verified": {"Verified"},
}


def mask(text):
    text = re.sub(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", "[email masked]", text)
    return re.sub(
        r"(?<!\w)(?:\+91[ -]?)?[6-9](?:[ -]?\d){9}(?!\w)", "[phone masked]", text
    )


class WorkflowError(Exception):
    def __init__(self, status, message):
        self.status, self.message = status, message


class Workflow:
    def __init__(self, db):
        self.db = db
        self.lock = Lock()
        self.snapshot = None

    def analytics(self):
        with self.lock:
            if self.snapshot is None:
                rows, records = self.db.records()
                self.snapshot = (rows, build(rows, records))
            return self.snapshot

    def invalidate(self):
        with self.lock:
            self.snapshot = None

    def cluster(self, service):
        for cluster in self.analytics()[1]["clusters"]:
            if cluster["id"] == service:
                return cluster
        raise WorkflowError(404, "Cluster not found")

    def decisions(self, scope):
        with self.db.connect() as conn:
            return [
                dict(row)
                for row in conn.execute(
                    "SELECT cluster,hypothesis,decision,feedback FROM decisions WHERE scope = ? ORDER BY cluster,hypothesis",
                    (scope,),
                )
            ]

    def decide(self, scope, cluster, hypothesis, form):
        if hypothesis not in {
            item["id"] for item in self.cluster(cluster)["hypotheses"]
        }:
            raise WorkflowError(404, "Hypothesis not found")
        feedback = mask(form.feedback)
        with self.db.connect() as conn:
            conn.execute(
                """INSERT INTO decisions VALUES (?,?,?,?,?)
                            ON CONFLICT(scope,cluster,hypothesis) DO UPDATE
                            SET decision=excluded.decision,feedback=excluded.feedback""",
                (scope, cluster, hypothesis, form.decision, feedback),
            )
        return {
            "cluster": cluster,
            "hypothesis": hypothesis,
            "decision": form.decision,
            "feedback": feedback,
        }

    @staticmethod
    def scope_for_cluster(key, analytics):
        service = key.split("~", 1)[0]
        match = next((row for row in analytics["clusters"] if row["id"] == key), None)
        if match:
            return service, match["district"]
        return service, LEGACY_DISTRICTS.get(service)

    def describe(self, item, editable):
        rows, analytics = self.analytics()
        key = item["cluster"]
        service, district = self.scope_for_cluster(key, analytics)
        return {
            **item,
            "service": service,
            "district": district,
            "editable": editable,
            "outcome": outcome(
                rows,
                set(analytics["repeats"]),
                service,
                item["completed"],
                district=district,
                as_of=analytics["as_of"],
            ),
        }

    def intervention_records(self, scope):
        """List workspace and seed history without calculating outcome windows."""
        return [dict(row) for row in self._saved_interventions(scope)] + (
            list(HISTORY) if not self.db.dataset else []
        )

    def _saved_interventions(self, scope):
        with self.db.connect() as conn:
            items = conn.execute(
                """SELECT id,cluster,title,owner,deadline,status,completed,feedback
                   FROM interventions WHERE scope=? ORDER BY id DESC LIMIT 50""",
                (scope,),
            ).fetchall()
        return items

    def interventions(self, scope):
        return [
            self.describe(item, item["id"] > 0)
            for item in self.intervention_records(scope)
        ]

    def create(self, scope, form):
        self.cluster(form.cluster)
        with self.db.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            count = conn.execute(
                "SELECT count(*) FROM interventions WHERE scope=?", (scope,)
            ).fetchone()[0]
            if count >= 50:
                raise WorkflowError(
                    409, "This demo workspace has reached its 50-intervention limit"
                )
            item_id = conn.execute(
                """INSERT INTO interventions (scope,cluster,title,owner,deadline,status,feedback)
                   VALUES (?,?,?,?,?,'Planned','')""",
                (
                    scope,
                    form.cluster,
                    mask(form.title),
                    mask(form.owner),
                    form.deadline.isoformat(),
                ),
            ).lastrowid
            item = dict(
                conn.execute(
                    "SELECT * FROM interventions WHERE id=? AND scope=?",
                    (item_id, scope),
                ).fetchone()
            )
        return self.describe(item, True)

    def update(self, scope, item_id, form):
        as_of = self.analytics()[1]["as_of"]
        with self.db.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            existing = conn.execute(
                "SELECT * FROM interventions WHERE id=? AND scope=?", (item_id, scope)
            ).fetchone()
            if existing is None:
                raise WorkflowError(404, "Intervention not found in this workspace")
            if form.status not in TRANSITIONS[existing["status"]]:
                raise WorkflowError(409, "Advance the intervention one stage at a time")
            completed = (
                form.completed.isoformat() if form.completed else existing["completed"]
            )
            if existing["status"] == "Verified" and completed != existing["completed"]:
                raise WorkflowError(409, "A verified completion date is locked")
            if completed and completed > as_of:
                raise WorkflowError(
                    422, "Completion must be on or before the synthetic reporting date"
                )
            if form.status in ("Implemented", "Verified") and not completed:
                raise WorkflowError(
                    422, "Enter a completion date to compare the reporting windows"
                )
            feedback = (
                existing["feedback"] if form.feedback is None else mask(form.feedback)
            )
            conn.execute(
                "UPDATE interventions SET status=?,completed=?,feedback=? WHERE id=? AND scope=?",
                (form.status, completed, feedback, item_id, scope),
            )
            item = dict(
                conn.execute(
                    "SELECT * FROM interventions WHERE id=? AND scope=?",
                    (item_id, scope),
                ).fetchone()
            )
        return self.describe(item, True)
