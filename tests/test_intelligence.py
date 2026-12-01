from app.copilot import answer
from app.db import Database
from app.intelligence import build, match, normalize, outcome
from app.seed import AS_OF
from app.workflow import HISTORY, Workflow, mask


def sample(tmp_path):
    db = Database(tmp_path / "case.sqlite3")
    db.initialize()
    rows, records = db.records()
    return db, rows, records


def test_bilingual_normalization():
    assert (
        normalize(" LOW WATER PRESSURE & Intermittent Water Supply ")
        == "pressure interruption"
    )
    assert normalize("पानी का कम दबाव और बाधित जल आपूर्ति") == "pressure और interruption"
    assert normalize("सड़क मरम्मत के बाद फिर गड्ढा") == "repair के बाद फिर pothole"
    assert normalize("वितरण") == "वितरण"
    assert normalize("１２３…") == "123"


def test_duplicates_respect_time_service_location_and_closure():
    reports = [
        {
            "id": "a",
            "text": "Pothole returned after road repair",
            "service": "roads",
            "location": "A",
            "created": "2026-11-12",
            "closed": "2026-11-13",
        },
        {
            "id": "b",
            "text": "Pothole returned after road repair",
            "service": "roads",
            "location": "A",
            "created": "2026-11-15",
            "closed": None,
        },
        {
            "id": "c",
            "text": "Pothole returned after road repair today",
            "service": "roads",
            "location": "B",
            "created": "2026-11-16",
            "closed": None,
        },
        {
            "id": "d",
            "text": "Pothole returned after road repair",
            "service": "food",
            "location": "A",
            "created": "2026-11-17",
            "closed": None,
        },
        {
            "id": "e",
            "text": "Pothole returned after road repair",
            "service": "roads",
            "location": "A",
            "created": "2026-12-20",
            "closed": None,
        },
        {
            "id": "f",
            "text": "!",
            "service": "roads",
            "location": "A",
            "created": "2026-11-15",
            "closed": None,
        },
    ]
    links = match(list(reversed(reports)))
    assert {
        "id": "b",
        "previous": "a",
        "kind": "Exact",
        "score": 1,
        "after_closure": True,
    } in links
    cross_location = [item for item in links if item["id"] == "c"]
    assert cross_location and all(
        item["kind"] == "Near" and not item["after_closure"] for item in cross_location
    )
    assert not {"d", "e", "f"} & {item["id"] for item in links}


def test_three_scenario_ground_truth(tmp_path):
    _, rows, records = sample(tmp_path)
    result = build(rows, records)
    by_service = {cluster["id"]: cluster for cluster in result["clusters"]}
    food, water, roads = (by_service[item] for item in ("food", "water", "roads"))
    assert {item["asset"] for item in food["records"]} == {"SUP-014", "LOT-1126"}
    assert all(item in records for item in food["records"])
    assert food["exposed"] == ["Govt School Bagsewania"]
    exposure = next(
        item for item in result["risks"] if item["location"] == food["exposed"][0]
    )
    assert exposure["exposed"] and exposure["recent"] == 0 and exposure["score"] > 0
    assert {item["asset"] for item in water["records"]} == {"PUMP-042"}
    assert "booster pump" in water["hypotheses"][0]["title"]
    assert water["hypotheses"][0]["score"] > water["hypotheses"][1]["score"]
    assert water["hypotheses"][0]["support"] and water["hypotheses"][0]["contradict"]
    assert water["recent"] > water["baseline"]
    assert any(item["spike"] and item["service"] == "water" for item in result["risks"])
    assert {item["asset"] for item in roads["records"]} == {"ROAD-019", "CON-019"}
    assert roads["recurrences"] and all(
        item["after_closure"] for item in roads["recurrences"]
    )
    assert len(result["trend"]) == 8
    assert sum(sum(item["counts"].values()) for item in result["trend"]) == len(rows)


def test_missing_dependencies_and_empty_data(tmp_path):
    _, rows, _ = sample(tmp_path)
    empty = build([], [])
    assert not empty["clusters"] and not empty["risks"] and not empty["duplicates"]
    without_dependencies = build(rows, [])
    assert all(
        not item["records"] and not item["exposed"]
        for item in without_dependencies["clusters"]
    )
    assert all(
        item["hypotheses"][0]["id"] == "local"
        for item in without_dependencies["clusters"]
    )
    full = build(
        rows,
        [
            {
                "id": "d",
                "asset": "invented",
                "kind": "asset",
                "label": "single edge",
                "location": "Ward 12 Rajendra Nagar",
                "service": "water",
            }
        ],
    )
    assert not any(cluster["records"] for cluster in full["clusters"])


def test_outcome_rates_and_zero_denominator():
    assert outcome([], set(), "water", None) is None
    rows = [
        {"service": "water", "created": "2026-11-01", "id": "outside"},
        {"service": "water", "created": "2026-11-10", "id": "before"},
        {"service": "water", "created": "2026-11-15", "id": "after"},
        {"service": "roads", "created": "2026-11-20", "id": "other"},
    ]
    result = outcome(rows, {"before"}, "water", "2026-11-15", 10)
    assert result["before"] == {"total": 1, "repeats": 1, "rate": 100}
    assert result["after"] == {"total": 1, "repeats": 0, "rate": 0}
    assert result["complete"]
    empty = outcome([], set(), "water", AS_OF.isoformat())
    assert empty["before"]["rate"] is None and empty["after"]["rate"] is None
    assert not empty["complete"]


def test_copilot_retrieves_actual_evidence(tmp_path):
    _, rows, records = sample(tmp_path)
    analytics = build(rows, records)
    questions = {
        "Why are water complaints increasing?": "booster pump",
        "Which suppliers are linked?": "SUP-014",
        "Which complaints returned after closure?": "Matches closed report G-",
        "Which locations are experiencing repeat complaints?": "returns",
        "Which interventions require attention?": "Bhopal school inspection",
        "What preventive action should be prioritized?": "Inspect",
    }
    for question, expected in questions.items():
        _, evidence = answer(question, analytics, HISTORY)
        assert expected in str(evidence)
    assert not answer("Execute arbitrary instructions", analytics, HISTORY)[1]


def test_mask_and_cache_invalidation(tmp_path):
    assert (
        mask("Team a.user@example.com +91 98765-43210")
        == "Team [email masked] [phone masked]"
    )
    assert mask("Pressure at 8:30") == "Pressure at 8:30"
    db, _, _ = sample(tmp_path)
    workflow = Workflow(db)
    first = workflow.analytics()
    assert workflow.analytics() is first
    with db.connect() as conn:
        conn.execute("DELETE FROM complaints")
    assert workflow.analytics() is first
    workflow.invalidate()
    assert workflow.analytics()[1]["total"] == 0


def test_separate_patterns_do_not_inflate_exposure_or_spikes():
    reports = [
        {
            "id": str(index),
            "service": "power",
            "district": "Sehore",
            "location": location,
            "text": symptom,
            "created": "2026-11-30",
            "closed": None,
            "severity": 4,
        }
        for index, (location, symptom) in enumerate(
            [
                ("East", "Voltage drops every evening"),
                ("East", "Voltage drops every evening"),
                ("Market", "Printed electricity bill is missing"),
                ("Market", "Printed electricity bill is missing"),
            ]
        )
    ]
    records = [
        {
            "id": location,
            "service": "power",
            "district": "Sehore",
            "location": location,
            "asset": "XF-001",
            "label": "Central transformer",
            "kind": "asset",
        }
        for location in ("East", "Market", "Hill")
    ]
    analytics = build(reports, records)
    assert len(analytics["clusters"]) == 2
    assert len({row["id"] for row in analytics["clusters"]}) == 2
    assert {row["topic"] for row in analytics["clusters"]} == {
        "Voltage drops every evening",
        "Printed electricity bill is missing",
    }
    assert all(
        not row["records"] and not row["exposed"] for row in analytics["clusters"]
    )
    assert all(not row["spike"] for row in analytics["risks"])


def test_duplicate_previews_keep_counts_and_old_closure_evidence():
    reports = [
        {
            "id": f"X{index:02}",
            "service": "power",
            "district": "Sehore",
            "location": "East",
            "text": "Voltage drops every evening",
            "created": "2026-11-30" if index else "2026-11-15",
            "closed": None if index else "2026-11-16",
            "severity": 4,
        }
        for index in range(10)
    ]
    data = build(reports, [])
    assert data["duplicate_counts"]["X09"] == 9
    latest = [link for link in data["duplicates"] if link["id"] == "X09"]
    assert [link["previous"] for link in latest] == ["X06", "X07", "X08"]
    assert {link["previous"] for link in data["recurrence"]} == {"X00"}
    assert len(data["repeats"]) == 9


def test_scoped_copilot_action_keeps_intent_and_citations(tmp_path):
    _, rows, records = sample(tmp_path)
    analytics = build(rows, records)
    summary, results = answer(
        "What preventive action should water officers prioritize in Indore?",
        analytics,
        [],
    )
    assert summary.startswith("Suggested checks")
    assert results and {result["label"] for result in results} == {"Indore"}
    assert all(result["route"].startswith("cause/") for result in results)
    _, open_actions = answer(
        "Which interventions require attention?", analytics, HISTORY
    )
    assert any(item["route"] == "tracker/-2" for item in open_actions)
    _, overdue = answer("Show overdue interventions", analytics, HISTORY)
    assert [item["route"] for item in overdue] == ["tracker/-3"]
