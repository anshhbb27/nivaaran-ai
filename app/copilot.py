"""Route supported questions to bounded, evidence-linked answers."""

import re


def answer(question, analytics, interventions):
    query = question.casefold()
    words = set(re.findall(r"[a-z0-9-]+", query))
    services = words.intersection(analytics["services"])
    districts = {
        district
        for district in analytics["districts"]
        if re.search(r"(?<!\w)" + re.escape(district.casefold()) + r"(?!\w)", query)
    }

    def within_scope(item):
        return (not services or item.get("service") in services) and (
            not districts or item.get("district") in districts
        )

    clusters = [cluster for cluster in analytics["clusters"] if within_scope(cluster)]
    risks = [risk for risk in analytics["risks"] if within_scope(risk)]
    if any(word in query for word in ("intervention", "deadline", "overdue")):
        overdue = "overdue" in words

        def past_due(item):
            return (
                item["status"] in ("Planned", "In progress")
                and item["deadline"] < analytics["as_of"]
            )

        rows = [
            item
            for item in interventions
            if within_scope(item)
            and item["status"] != "Verified"
            and (not overdue or past_due(item))
        ]
        rows.sort(key=lambda item: item["deadline"])
        return (
            "Overdue interventions."
            if overdue
            else "Open interventions and their deadlines."
        ), [
            {
                "label": item["title"],
                "detail": f"{item['owner']} · {item['deadline']} · {item['status']}"
                + (" · Past due" if past_due(item) else ""),
                "route": f"tracker/{item['id']}",
            }
            for item in rows[:8]
        ]
    kinds = {kind for kind in ("supplier", "batch", "contractor") if kind in query}
    if kinds:
        groups = {}
        for record in analytics["dependencies"]:
            if record["kind"] in kinds and within_scope(record):
                key = (
                    record["service"],
                    record.get("district"),
                    record["label"],
                    record["asset"],
                )
                groups.setdefault(key, []).append((record["location"], record["id"]))
        return "Recorded dependencies and connected locations.", [
            {
                "label": f"{label} ({asset})",
                "detail": ", ".join(
                    f"{location} [{record}]" for location, record in links[:8]
                ),
                "route": "trace/"
                + next(
                    (
                        item["id"]
                        for item in clusters
                        if item["service"] == service and item["district"] == district
                    ),
                    service,
                ),
            }
            for (service, district, label, asset), links in list(groups.items())[:8]
        ]
    if any(word in query for word in ("closure", "resolution", "returned", "resolved")):
        links = analytics["recurrence"]
        if services or districts:
            # Scoped results use the active patterns shown in CauseIQ.
            report_ids = {
                link["id"] for cluster in clusters for link in cluster["recurrences"]
            }
            links = [link for link in links if link["id"] in report_ids]
            summary = "Closure matches in active patterns for the selected scope."
        else:
            summary = (
                "Reports matched to a previously closed complaint at the same location."
            )
        return summary, [
            {
                "label": item["id"],
                "detail": f"Matches closed report {item['previous']} ({item['kind']})",
                "route": "grievances/" + item["id"],
            }
            for item in reversed(links[-8:])
        ]
    if "repeat" in query or "location" in query:
        return (
            "Locations with matching reports after closure in the last 14 reporting days.",
            [
                {
                    "label": item["location"],
                    "detail": f"{item['repeats']} returns · {item['district']}",
                    "route": "cause/" + item["cluster"],
                }
                for item in [risk for risk in risks if risk["repeats"]][:8]
            ],
        )
    if any(word in query for word in ("action", "priorit", "prevent")):
        return "Suggested checks in evidence-score order.", [
            {
                "label": item["district"],
                "detail": item["action"],
                "route": "cause/" + item["id"],
            }
            for item in clusters[:8]
        ]
    if services or words & {"trend", "trends", "increasing", "spike"}:
        return (
            "Recent symptom reports compared with the preceding four-week average.",
            [
                {
                    "label": item["hypotheses"][0]["title"],
                    "detail": f"{item['recent']} this week vs {item['baseline']:.1f}/week · {item['district']} · {item['action']}",
                    "route": "cause/" + item["id"],
                }
                for item in clusters[:8]
            ],
        )
    return (
        "Ask about trends, repeat reports, suppliers, closure returns, preventive actions or interventions.",
        [],
    )
