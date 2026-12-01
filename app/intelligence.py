"""Explainable intelligence over synthetic grievances and recorded dependencies."""

import math
import re
import unicodedata
from collections import defaultdict
from datetime import date
from functools import lru_cache

from sklearn.feature_extraction.text import TfidfVectorizer

from .seed import AS_OF, CENTRES, SCENARIOS

TAXONOMY = {
    "meal": ("midday meal", "मध्याह्न भोजन"),
    "spoiled": ("foul smell", "spoiled rice", "बदबू", "खराब चावल"),
    "pressure": ("low water pressure", "पानी का कम दबाव"),
    "interruption": ("intermittent water supply", "बाधित जल आपूर्ति"),
    "pothole": ("pothole", "गड्ढा"),
    "repair": ("road repair", "सड़क मरम्मत"),
}
SYMPTOMS = {
    "food": {"spoiled"},
    "water": {"pressure", "interruption"},
    "roads": {"pothole", "repair"},
}


@lru_cache(maxsize=4096)
def normalize(text):
    text = unicodedata.normalize("NFKC", text).casefold()
    for term, variants in TAXONOMY.items():
        for variant in variants:
            text = text.replace(variant, term)
    return " ".join(re.findall(r"[\w\u0900-\u097f]+", text))


def elapsed(later, earlier):
    return (date.fromisoformat(later) - date.fromisoformat(earlier)).days


def age(when):
    return elapsed(AS_OF.isoformat(), when)


def match(rows):
    """Search only the previous 40 reports per service within 30 days."""
    rows = sorted(rows, key=lambda row: (row["created"], row["id"]))
    if not rows:
        return []
    texts = [normalize(row["text"]) for row in rows]
    matrix = TfidfVectorizer(
        analyzer="char", ngram_range=(2, 4), lowercase=False
    ).fit_transform([value or "empty" for value in texts] + ["vocabulary guard"])[:-1]
    history = defaultdict(list)
    links = []
    for index, row in enumerate(rows):
        candidates = [
            position
            for position in history[row["service"]][-40:]
            if elapsed(row["created"], rows[position]["created"]) <= 30
        ]
        if candidates and texts[index]:
            scores = (matrix[candidates] @ matrix[index].T).toarray().ravel()
            for position, score in zip(candidates, scores, strict=True):
                if not texts[position]:
                    continue
                exact = texts[position] == texts[index]
                if exact or score >= 0.74:
                    other = rows[position]
                    links.append(
                        {
                            "id": row["id"],
                            "previous": other["id"],
                            "kind": "Exact" if exact else "Near",
                            "score": round(float(score), 3),
                            "after_closure": bool(
                                other["closed"]
                                and row["location"] == other["location"]
                                and elapsed(row["created"], other["closed"]) > 0
                            ),
                        }
                    )
        history[row["service"]].append(index)
    return links


def trace_dependencies(records, service, locations):
    dependencies = [record for record in records if record["service"] == service]
    reported = set(locations)
    assets = defaultdict(set)
    for record in dependencies:
        assets[record["asset"]].add(record["location"])
    shared = {
        asset for asset, connected in assets.items() if len(connected & reported) > 1
    }
    evidence = [record for record in dependencies if record["asset"] in shared]
    exposed = sorted({record["location"] for record in evidence} - reported)
    return evidence, exposed, shared


def pulse_risks(service, district, symptoms, returns, exposed):
    by_location = defaultdict(list)
    for row in symptoms:
        by_location[row["location"]].append(row)
    returned_ids = {link["id"] for link in returns}
    risks = []
    for location in [*by_location, *exposed]:
        reports = by_location.get(location, [])
        recent = sum(age(row["created"]) < 7 for row in reports)
        average = sum(7 <= age(row["created"]) < 35 for row in reports) / 4
        repeats = sum(
            row["id"] in returned_ids and age(row["created"]) < 14 for row in reports
        )
        severity = max(
            (row["severity"] for row in reports if age(row["created"]) < 7), default=0
        )
        exposure = location in exposed
        risk = min(
            100,
            round(
                9 * severity
                + min(25, 6 * max(0, recent - average))
                + min(20, 4 * repeats)
                + min(12, 4 * len(by_location))
                + 25 * exposure
            ),
        )
        risks.append(
            {
                "location": location,
                "district": district,
                "service": service,
                "recent": recent,
                "baseline": average,
                "repeats": repeats,
                "severity": severity,
                "spike": recent >= 3
                and recent >= average + 2 * math.sqrt(max(1, average)),
                "score": risk,
                "exposed": exposure,
                "coordinates": CENTRES[district],
            }
        )
    return risks


def rank_hypotheses(title, locations, shared, returns, symptoms, other):
    location_points = min(36, len(locations) * 12)
    dependency_points = 35 if shared else 0
    recurrence_points = min(20, len(returns) * 2)
    hypotheses = [
        {
            "id": "shared",
            "title": title,
            "score": location_points + dependency_points + recurrence_points,
            "support": [
                f"{len(locations)} locations with matching symptoms · +{location_points}",
                f"{len(shared)} shared dependencies in supplied records · +{dependency_points}",
                f"{len(returns)} matched returns after closure · +{recurrence_points}",
            ],
            "contradict": [
                f"{len(other)} service reports show other symptoms or are outside the active window",
                "No field inspection measurements are in the dataset.",
            ],
            "complaints": [row["id"] for row in symptoms[-8:]],
        },
        {
            "id": "local",
            "title": "Separate location-level incidents",
            "score": 15 if shared else 60,
            "support": [
                f"{len(other)} records fall outside the active symptom pattern",
                "Review priority is 60 when a shared link is absent and 15 when one is recorded.",
            ],
            "contradict": [f"{len(shared)} documented shared dependencies"],
            "complaints": other[-8:],
        },
    ]
    return sorted(hypotheses, key=lambda item: -item["score"])


def build(rows, records):
    links = match(rows)
    by_id = {row["id"]: row for row in rows}
    recurrence = list(
        {link["id"]: link for link in links if link["after_closure"]}.values()
    )
    repeat_ids = {
        link["id"]
        for link in links
        if by_id[link["id"]]["location"] == by_id[link["previous"]]["location"]
    }
    clusters, risks = [], []
    for service, _, district, _, _, _, hypothesis, action in SCENARIOS:
        local = [
            row
            for row in rows
            if row["service"] == service and row["district"] == district
        ]
        symptoms = [
            row
            for row in local
            if 0 <= age(row["created"]) < 35
            and SYMPTOMS[service] & set(normalize(row["text"]).split())
        ]
        if not symptoms:
            continue
        locations = sorted({row["location"] for row in symptoms})
        evidence, exposed, shared = trace_dependencies(records, service, locations)
        symptom_ids = {row["id"] for row in symptoms}
        returns = [link for link in recurrence if link["id"] in symptom_ids]
        other = [row["id"] for row in local if row["id"] not in symptom_ids]
        clusters.append(
            {
                "id": service,
                "district": district,
                "locations": locations,
                "count": len(symptoms),
                "recent": sum(age(row["created"]) < 7 for row in symptoms),
                "baseline": sum(7 <= age(row["created"]) < 35 for row in symptoms) / 4,
                "recurrences": returns,
                "records": evidence,
                "exposed": exposed,
                "action": action
                if shared
                else "Confirm symptoms locally and request dependency records.",
                "hypotheses": rank_hypotheses(
                    hypothesis, locations, shared, returns, symptoms, other
                ),
            }
        )
        risks.extend(pulse_risks(service, district, symptoms, returns, exposed))
    clusters.sort(key=lambda cluster: -cluster["hypotheses"][0]["score"])
    risks.sort(key=lambda risk: (-risk["score"], risk["location"]))
    trend = [
        {
            "label": f"{week}w ago" if week else "This week",
            **{
                service: sum(
                    row["service"] == service
                    and week * 7 <= age(row["created"]) < (week + 1) * 7
                    for row in rows
                )
                for service in SYMPTOMS
            },
        }
        for week in range(7, -1, -1)
    ]
    return {
        "clusters": clusters,
        "risks": risks,
        "trend": trend,
        "dependencies": records,
        "recurrence": recurrence,
        "repeats": sorted(repeat_ids),
        "duplicates": links,
        "total": len(rows),
        "as_of": AS_OF.isoformat(),
    }


def outcome(rows, repeat_ids, service, completed, days=14):
    if not completed:
        return None
    groups = ({}, {})
    for group in groups:
        group.update(total=0, repeats=0, rate=None)
    for row in rows:
        if row["service"] != service:
            continue
        delta = elapsed(row["created"], completed)
        if -days <= delta < days:
            group = groups[int(delta >= 0)]
            group["total"] += 1
            group["repeats"] += row["id"] in repeat_ids
    for group in groups:
        if group["total"]:
            group["rate"] = round(100 * group["repeats"] / group["total"], 1)
    return {
        "before": groups[0],
        "after": groups[1],
        "days": days,
        "complete": age(completed) >= days - 1,
        "caveat": "Observational comparison across reporting locations for this service.",
    }
