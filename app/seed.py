"""Deterministic fictional service records, anchored to a fixed demonstration date."""

from datetime import date, timedelta

AS_OF = date(2026, 11, 30)
SCENARIOS = (
    (
        "food",
        "School Education",
        "Bhopal",
        ("Govt School Arera", "Govt School Kolar", "Govt School Bagsewania"),
        (
            "Midday meal had a foul smell and spoiled rice",
            "मध्याह्न भोजन में बदबू और खराब चावल",
        ),
        (
            ("SUP-014", "supplier", "Vindhya Meal Services"),
            ("LOT-1126", "batch", "Meal batch 1126"),
        ),
        "Shared food handling or batch quality issue",
        "Inspect supplier kitchen and retain a sample from the recorded batch.",
    ),
    (
        "water",
        "Public Health Engineering",
        "Indore",
        ("Ward 12 Rajendra Nagar", "Ward 14 Annapurna", "Ward 17 Sudama Nagar"),
        (
            "Low water pressure and intermittent water supply",
            "पानी का कम दबाव और बाधित जल आपूर्ति",
        ),
        (("PUMP-042", "asset", "Rajendra booster pump"),),
        "Shared booster pump or pressure-control fault",
        "Log pressure at the booster pump and compare readings across connected wards.",
    ),
    (
        "roads",
        "Public Works",
        "Jabalpur",
        ("Civic Centre Junction", "Wright Town Link", "Napier Town Link"),
        ("Pothole returned after road repair", "सड़क मरम्मत के बाद फिर गड्ढा"),
        (
            ("ROAD-019", "asset", "Civic Centre road segment"),
            ("CON-019", "contractor", "Narmada Maintenance Works"),
        ),
        "Recurring defect in the shared road repair",
        "Inspect repair depth, drainage and contractor work records for the shared segment.",
    ),
)
CENTRES = {
    "Bhopal": (77.41, 23.26),
    "Indore": (75.85, 22.72),
    "Jabalpur": (79.95, 23.18),
}
REPORT_DAYS = {
    "food": (
        (51, 42, 36, 25, 18, 12, 6, 3, 2, 1, 0),
        (47, 35, 28, 15, 9, 6, 4, 2, 1, 0),
    ),
    "water": (
        (51, 39, 26, 17, 13, 9, 6, 4, 3, 2, 1, 0),
        (48, 39, 32, 27, 16, 13, 6, 5, 4, 3, 1, 0),
        (51, 39, 33, 26, 24, 20, 19, 13, 11, 6, 5, 4, 3, 2, 1, 0),
    ),
    "roads": (
        (51, 44, 39, 27, 26, 25, 17, 13, 6, 4, 2, 0),
        (51, 39, 26, 22, 13, 12, 6, 4, 2),
        (51, 39, 36, 30, 26, 25, 18, 13, 6, 3, 2),
    ),
}


def generate():
    complaints, records = [], []
    for (
        service,
        department,
        district,
        locations,
        phrases,
        dependencies,
        _,
        _,
    ) in SCENARIOS:
        for index, location in enumerate(locations):
            for asset, kind, label in dependencies:
                records.append(
                    (f"D{len(records) + 1:03}", location, service, asset, kind, label)
                )
            if service == "food" and index == 2:
                continue
            for offset in REPORT_DAYS[service][index]:
                sequence = len(complaints) + 1
                created = AS_OF - timedelta(days=offset)
                closed = (
                    created + timedelta(days=1)
                    if offset in (51, 42, 39, 28, 26, 25, 18, 13, 6)
                    else None
                )
                text = phrases[(offset + index) % 2]
                if offset > 38 or (offset == 4 and index == 1):
                    text = {
                        "food": "Meal delivery schedule delayed",
                        "water": "Water billing statement missing",
                        "roads": "Road signage missing",
                    }[service]
                if offset == 3:
                    text += " again today"
                complaints.append(
                    (
                        f"G-{sequence:04}",
                        text,
                        service,
                        department,
                        district,
                        location,
                        created.isoformat(),
                        closed.isoformat() if closed else None,
                        "Resolved" if closed else "Open",
                        int(offset == 2 and service == "roads"),
                        min(5, (5 if service == "food" else 4) - index)
                        if offset < 8
                        else 2,
                    )
                )
    return complaints, records
