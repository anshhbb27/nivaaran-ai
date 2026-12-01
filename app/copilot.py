"""Bounded intent matching and retrieval over named application datasets."""

import re


def answer(question, analytics, interventions):
    query = question.casefold()
    clusters = analytics["clusters"]
    if any(word in query for word in ("intervention", "deadline", "overdue")):
        rows = [item for item in interventions if item["status"] != "Verified"][:8]
        return "Open interventions and their deadlines.", [
            {
                "label": item["title"],
                "detail": f"{item['owner']} · {item['deadline']} · {item['status']}"
                + (
                    " · Past due"
                    if item["deadline"] < analytics["as_of"]
                    and item["status"] in ("Planned", "In progress")
                    else ""
                ),
            }
            for item in rows
        ]
    if any(word in query for word in ("supplier", "batch", "contractor")):
        kinds = {kind for kind in ("supplier", "batch", "contractor") if kind in query}
        groups = {}
        for item in analytics["dependencies"]:
            if item["kind"] in kinds:
                groups.setdefault((item["label"], item["asset"]), []).append(
                    (item["location"], item["id"])
                )
        return "Recorded dependencies and connected locations.", [
            {
                "label": f"{label} ({asset})",
                "detail": ", ".join(
                    f"{location} [{record}]" for location, record in links
                ),
            }
            for (label, asset), links in groups.items()
        ]
    if any(word in query for word in ("closure", "resolution", "returned", "resolved")):
        return (
            "Reports matched to a previously closed complaint at the same location.",
            [
                {
                    "label": item["id"],
                    "detail": f"Matches closed report {item['previous']} ({item['kind']})",
                }
                for item in analytics["recurrence"][-8:]
            ],
        )
    words = set(re.findall(r"[a-z0-9-]+", query))
    selected_services = words & {item["service"] for item in clusters}
    if selected_services or words & {"trend", "trends", "increasing", "spike"}:
        return (
            "Recent symptom reports compared with the preceding four-week average.",
            [
                {
                    "label": item["hypotheses"][0]["title"],
                    "detail": f"{item['recent']} this week vs {item['baseline']:.1f}/week · {item['district']} · {item['action']}",
                }
                for item in clusters
                if not selected_services or item["service"] in selected_services
            ],
        )
    if "repeat" in query or "location" in query:
        return (
            "Locations with matching reports after closure in the last 14 reporting days.",
            [
                {
                    "label": item["location"],
                    "detail": f"{item['repeats']} returns · {item['district']}",
                }
                for item in analytics["risks"]
                if item["repeats"]
            ],
        )
    if any(word in query for word in ("action", "priorit", "prevent")):
        return "Suggested checks in evidence-score order.", [
            {"label": item["district"], "detail": item["action"]} for item in clusters
        ]
    return (
        "Ask about trends, repeat reports, suppliers, closure returns, preventive actions or interventions.",
        [],
    )
