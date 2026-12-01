"""Explainable intelligence over synthetic grievances and recorded dependencies."""

import math
import re
import unicodedata
from collections import defaultdict
from datetime import date
from functools import lru_cache
from hashlib import sha256

from sklearn.feature_extraction.text import TfidfVectorizer

from .seed import AS_OF, CENTRES, LEGACY_DISTRICTS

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


def age(when, as_of=AS_OF.isoformat()):
    return elapsed(as_of, when)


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
            for position in history[(row["service"], row.get("district"))][-40:]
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
        history[(row["service"], row.get("district"))].append(index)
    return links


def trace_dependencies(records, service, district, locations, unambiguous):
    dependencies = [
        record
        for record in records
        if record["service"] == service
        and (
            record.get("district") == district
            or (not record.get("district") and unambiguous)
        )
    ]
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


def pulse_risks(service, district, symptoms, returns, exposed, as_of):
    by_location = defaultdict(list)
    for row in symptoms:
        by_location[row["location"]].append(row)
    returned_ids = {link["id"] for link in returns}
    risks = []
    for location in [*by_location, *exposed]:
        reports = by_location.get(location, [])
        recent = sum(age(row["created"], as_of) < 7 for row in reports)
        average = sum(7 <= age(row["created"], as_of) < 35 for row in reports) / 4
        repeats = sum(
            row["id"] in returned_ids and age(row["created"], as_of) < 14
            for row in reports
        )
        severity = max(
            (row["severity"] for row in reports if age(row["created"], as_of) < 7),
            default=0,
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
                "coordinates": CENTRES.get(district),
                "cluster": cluster_key(service, district),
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
                f"{len(locations)} locations with qualifying reports · +{location_points}",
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


def cluster_key(service, district):
    if LEGACY_DISTRICTS.get(service) == district:
        return service
    return f"{service}~{sha256(district.encode()).hexdigest()[:16]}"


def inspection(evidence):
    assets = ", ".join(
        dict.fromkeys(f"{row['label']} ({row['asset']})" for row in evidence)
    )
    if not assets:
        return (
            "Potential common operating conditions",
            "Confirm symptoms locally and request dependency records.",
        )
    kinds = {row["kind"] for row in evidence}
    if "supplier" in kinds:
        check = "Inspect supplier kitchen or delivery operations and review handling records"
    elif "contractor" in kinds:
        check = (
            "Inspect the work and compare it with contractor and maintenance records"
        )
    else:
        check = "Inspect shared equipment and compare service readings across connected locations"
    return "Possible fault involving " + assets, f"{check} for {evidence[0]['asset']}."


def build(rows, records):
    as_of = max((row["created"] for row in rows), default=AS_OF.isoformat())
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
    cluster_rows = defaultdict(list)
    service_districts = defaultdict(set)
    for row in rows:
        key = (row["service"], row["district"])
        cluster_rows[key].append(row)
        service_districts[row["service"]].add(row["district"])
    matched = {link[field] for link in links for field in ("id", "previous")}
    clusters, risks = [], []
    for (service, district), local in cluster_rows.items():
        symptoms = [
            row
            for row in local
            if 0 <= age(row["created"], as_of) < 35
            and (
                SYMPTOMS.get(service, set()) & set(normalize(row["text"]).split())
                or row["id"] in matched
            )
        ]
        if not symptoms:
            continue
        locations = sorted({row["location"] for row in symptoms})
        evidence, exposed, _ = trace_dependencies(
            records,
            service,
            district,
            locations,
            len(service_districts[service]) == 1,
        )
        shared = {row["asset"] for row in evidence}
        title, action = inspection(evidence)
        symptom_ids = {row["id"] for row in symptoms}
        returns = [link for link in recurrence if link["id"] in symptom_ids]
        other = [row["id"] for row in local if row["id"] not in symptom_ids]
        clusters.append(
            {
                "id": cluster_key(service, district),
                "service": service,
                "district": district,
                "locations": locations,
                "count": len(symptoms),
                "recent": sum(age(row["created"], as_of) < 7 for row in symptoms),
                "baseline": sum(
                    7 <= age(row["created"], as_of) < 35 for row in symptoms
                )
                / 4,
                "recurrences": returns,
                "records": evidence,
                "exposed": exposed,
                "action": action,
                "hypotheses": rank_hypotheses(
                    title, locations, shared, returns, symptoms, other
                ),
            }
        )
        risks.extend(pulse_risks(service, district, symptoms, returns, exposed, as_of))
    clusters.sort(key=lambda cluster: -cluster["hypotheses"][0]["score"])
    risks.sort(key=lambda risk: (-risk["score"], risk["location"]))
    services = sorted(service_districts)
    weeks = [dict.fromkeys(services, 0) for _ in range(8)]
    for row in rows:
        week = age(row["created"], as_of) // 7
        if week < 8:
            weeks[week][row["service"]] += 1
    trend = [
        {"label": f"{week}w ago" if week else "This week", "counts": weeks[week]}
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
        "as_of": as_of,
        "services": services,
        "districts": sorted({row["district"] for row in rows}),
    }


def outcome(
    rows,
    repeat_ids,
    service,
    completed,
    days=14,
    *,
    district=None,
    as_of=AS_OF.isoformat(),
):
    if not completed:
        return None
    groups = ({}, {})
    for group in groups:
        group.update(total=0, repeats=0, rate=None)
    for row in rows:
        if row["service"] != service or (district and row["district"] != district):
            continue
        delta = elapsed(row["created"], completed)
        if -days <= delta < days and row["created"] <= as_of:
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
        "complete": age(completed, as_of) >= days - 1,
        "caveat": "Observational comparison for the intervention’s service and reporting district.",
    }
