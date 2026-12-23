import os
import sys
from datetime import date, datetime, timedelta

import pytest
from flask import Flask

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import analytics as an          # noqa: E402
import analytics_store as store  # noqa: E402

TODAY = date(2026, 12, 10)  # a Thursday


def ts(days_ago, hour=12):
    d = datetime.combine(TODAY - timedelta(days=days_ago), datetime.min.time()).replace(hour=hour)
    return d.isoformat(timespec="seconds")


def task(done, days_ago=None, category="General", priority="normal"):
    return {"title": "t", "completed": done, "completed_at": ts(days_ago) if done else None,
            "created_at": None, "category": category, "priority": priority}


# --------------------------------------------------------------------------- #
# pure aggregation
# --------------------------------------------------------------------------- #
def test_xp_series_daily_and_cumulative_include_baseline():
    log = [
        {"timestamp": ts(40), "amount": 100, "source": "task"},   # before the window -> baseline
        {"timestamp": ts(1), "amount": 20, "source": "task"},
        {"timestamp": ts(0), "amount": 30, "source": "study"},
    ]
    r = an.xp_series(log, 7, TODAY)
    assert len(r["labels"]) == 7 and r["labels"][-1] == TODAY.isoformat()
    assert r["values"][-2:] == [20, 30]
    assert r["cumulative"][0] == 100 and r["cumulative"][-1] == 150
    assert r["total"] == 150 and r["period_total"] == 50
    assert r["by_source"] == {"task": 20, "study": 30}


def test_xp_series_ignores_bad_rows():
    r = an.xp_series([{"timestamp": "garbage", "amount": 5}, {"amount": 5}], 7, TODAY)
    assert r["total"] == 0


def test_coding_series_totals_and_topics():
    sessions = [
        {"topic": "Flask", "start": ts(0), "minutes": 60},
        {"topic": "Flask", "start": ts(1), "minutes": 30},
        {"topic": "JS", "start": ts(2), "minutes": 15},
        {"topic": "Old", "start": ts(90), "minutes": 500},  # outside range
    ]
    r = an.coding_series(sessions, 7, TODAY)
    assert r["total_minutes"] == 105
    assert list(r["by_topic"]) == ["Flask", "JS"]
    assert r["values"][-1] == 60


def test_weekly_progress_buckets_by_monday_week():
    tasks = [task(True, 0), task(True, 1), task(True, 3), task(True, 8)]  # Thu, Wed, Mon, last Wed
    r = an.weekly_progress(tasks, [], [], TODAY)
    assert r["labels"][0] == "Mon" and r["today_index"] == 3
    assert r["this_week"]["tasks"] == [1, 0, 1, 1, 0, 0, 0]
    assert r["totals"]["this_week"]["tasks"] == 3
    assert r["totals"]["last_week"]["tasks"] == 1


def test_task_stats():
    tasks = [task(True, 0, "Code"), task(True, 1, "Code"), task(False, category="Study", priority="high")]
    r = an.task_stats(tasks)
    assert r["values"] == [2, 1] and r["total"] == 3
    assert r["completion_rate"] == 66.7
    assert r["by_category"]["Code"] == {"done": 2, "pending": 0}
    assert r["by_priority"]["high"] == {"done": 0, "pending": 1}


def test_task_stats_empty():
    r = an.task_stats([])
    assert r["total"] == 0 and r["completion_rate"] == 0.0


def test_learning_series_cumulative():
    study = [{"timestamp": ts(0), "topic": "Flask"}, {"timestamp": ts(2), "topic": "SQL"},
             {"timestamp": ts(60), "topic": "HTML"}]
    r = an.learning_series(study, 7, TODAY)
    assert r["total"] == 3 and r["cumulative"][-1] == 3 and r["cumulative"][0] == 1


def test_goal_progress_per_metric_and_cap():
    month = TODAY.strftime("%Y-%m")
    goals = [
        {"id": "a", "title": "Code", "metric": "coding_hours", "target": 2, "month": month, "progress": 0},
        {"id": "b", "title": "Tasks", "metric": "tasks", "target": 10, "month": month, "progress": 0},
        {"id": "c", "title": "Manual", "metric": "manual", "target": 4, "month": month, "progress": 1},
        {"id": "d", "title": "Other month", "metric": "xp", "target": 1, "month": "2020-01", "progress": 0},
    ]
    sessions = [{"topic": "x", "start": ts(0), "minutes": 180}]
    r = an.monthly_goals(goals, [task(True, 0)], [], sessions, [], month)
    by_id = {g["id"]: g for g in r["goals"]}
    assert set(by_id) == {"a", "b", "c"}
    assert by_id["a"]["current"] == 3.0 and by_id["a"]["percent"] == 100.0  # capped at 100
    assert by_id["b"]["percent"] == 10.0
    assert by_id["c"]["percent"] == 25.0


def test_summary_streak_counts_consecutive_days():
    xp = [{"timestamp": ts(i), "amount": 1} for i in (0, 1, 2, 4)]  # gap at 3
    assert an.summary([], xp, [], [], TODAY)["streak_days"] == 3


def test_summary_streak_survives_empty_today():
    xp = [{"timestamp": ts(i), "amount": 1} for i in (1, 2)]
    assert an.summary([], xp, [], [], TODAY)["streak_days"] == 2


def test_resolve_days():
    assert an.resolve_days("7", [], TODAY) == 7
    assert an.resolve_days("nope", [], TODAY) == 30
    assert an.resolve_days("all", [], TODAY) == 7
    assert an.resolve_days("all", [TODAY - timedelta(days=99)], TODAY) == 100
    assert an.resolve_days("all", [TODAY - timedelta(days=9999)], TODAY) == 365


# --------------------------------------------------------------------------- #
# storage + API
# --------------------------------------------------------------------------- #
@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(store, "TASKS_FILE", str(tmp_path / "tasks.json"))
    app = Flask(__name__,
                template_folder=os.path.join(ROOT, "templates"),
                static_folder=os.path.join(ROOT, "static"))
    app.secret_key = "test"
    app.register_blueprint(an.analytics_bp)
    test_client = app.test_client()
    with test_client.session_transaction() as sess:
        sess["user"] = "tester"
    return test_client


def test_page_renders(client):
    r = client.get("/analytics")
    assert r.status_code == 200 and b"chart.js" in r.data


@pytest.mark.parametrize("path", ["summary", "xp", "coding", "weekly", "tasks", "learning", "goals"])
def test_endpoints_work_with_no_data(client, path):
    r = client.get(f"/api/analytics/{path}")
    assert r.status_code == 200 and r.is_json


def test_xp_logging_roundtrip(client):
    assert client.post("/api/analytics/xp", json={"amount": 25, "source": "task"}).status_code == 201
    assert client.post("/api/analytics/xp", json={"amount": "abc"}).status_code == 400
    data = client.get("/api/analytics/xp?range=7").get_json()
    assert data["total"] == 25 and data["values"][-1] == 25


def test_timer_start_stop_flow(client):
    assert client.post("/api/analytics/coding/stop").status_code == 409
    assert client.post("/api/analytics/coding/start", json={"topic": "Flask"}).status_code == 201
    again = client.post("/api/analytics/coding/start", json={"topic": "Other"})
    assert again.status_code == 200 and again.get_json()["already_running"] is True
    assert client.get("/api/analytics/coding/status").get_json()["active"]["topic"] == "Flask"
    stopped = client.post("/api/analytics/coding/stop")
    assert stopped.status_code == 200 and stopped.get_json()["topic"] == "Flask"
    assert client.get("/api/analytics/coding/status").get_json()["active"] is None
    assert len(store.get_sessions()) == 1


def test_manual_session_validation(client):
    assert client.post("/api/analytics/coding/manual", json={"minutes": 0}).status_code == 400
    assert client.post("/api/analytics/coding/manual", json={"minutes": "x"}).status_code == 400
    assert client.post("/api/analytics/coding/manual", json={"minutes": 45, "topic": "JS"}).status_code == 201
    assert client.get("/api/analytics/coding?range=7").get_json()["total_minutes"] == 45


def test_goal_crud_and_validation(client):
    assert client.post("/api/analytics/goals", json={"title": "", "metric": "xp", "target": 5}).status_code == 400
    assert client.post("/api/analytics/goals", json={"title": "x", "metric": "bad", "target": 5}).status_code == 400
    assert client.post("/api/analytics/goals", json={"title": "x", "metric": "xp", "target": 0}).status_code == 400

    created = client.post("/api/analytics/goals", json={"title": "Earn XP", "metric": "xp", "target": 100})
    assert created.status_code == 201
    gid = created.get_json()["id"]

    client.post("/api/analytics/xp", json={"amount": 40})
    goals = client.get("/api/analytics/goals").get_json()["goals"]
    assert goals[0]["percent"] == 40.0

    assert client.put(f"/api/analytics/goals/{gid}", json={"target": 80}).get_json()["target"] == 80
    assert client.put("/api/analytics/goals/missing", json={"target": 80}).status_code == 404
    assert client.delete(f"/api/analytics/goals/{gid}").status_code == 200
    assert client.delete(f"/api/analytics/goals/{gid}").status_code == 404


def test_tasks_adapter_handles_different_field_names(client):
    from db import get_db

    database = get_db()
    assert database.name.endswith("_test"), "Refusing to write to a non-test database"
    database["tasks"].insert_many([
        {"username": "tester", "text": "A", "done": True, "completedAt": datetime.now().isoformat()},
        {"username": "tester", "name": "B", "status": "pending"},
    ])

    stats = client.get("/api/analytics/tasks").get_json()
    assert stats["values"] == [1, 1]
    assert client.get("/api/analytics/summary").get_json()["tasks_done_week"] == 1

def test_corrupt_json_file_does_not_crash(client, tmp_path):
    (tmp_path / "xp_log.json").write_text("{not json")
    assert client.get("/api/analytics/xp").status_code == 200


def test_analytics_input_validation_hardening(client):
    # Non-dict JSON bodies must not cause 500s.
    assert client.post("/api/analytics/xp", json=[1, 2]).status_code == 400
    assert client.post("/api/analytics/goals", json="nope").status_code == 400
    assert client.post("/api/analytics/coding/start", json=[1]).status_code == 201
    client.post("/api/analytics/coding/stop")

    # Non-string topics.
    assert client.post("/api/analytics/coding/start", json={"topic": 123}).status_code == 400
    assert client.post("/api/analytics/coding/manual", json={"minutes": 10, "topic": ["x"]}).status_code == 400

    # Non-finite, bool, or out-of-range minutes.
    for bad_minutes in (True, "nan", "inf", -5, 1441):
        assert client.post("/api/analytics/coding/manual", json={"minutes": bad_minutes}).status_code == 400

    # Invalid XP amount or source.
    for bad_amount in (True, 0, -10, 1001, 2.5, "inf", "nan"):
        assert client.post("/api/analytics/xp", json={"amount": bad_amount}).status_code == 400
        assert client.post("/api/analytics/xp", json={"amount": 10, "source": 123}).status_code == 400

    # Invalid month / target / goal updates.
    assert client.get("/api/analytics/goals?month=bad").status_code == 400
    for bad_target in (True, "nan", "inf", -1, 1_000_001):
        assert client.post("/api/analytics/goals", json={"title": "G", "metric": "xp", "target": bad_target}).status_code == 400
        assert client.post("/api/analytics/goals", json={"title": "G", "metric": "xp", "target": 10, "month": "2026-13"}).status_code == 400

    gid = client.post("/api/analytics/goals", json={"title": "Valid", "metric": "manual", "target": 10}).get_json()["id"]
    assert client.put(f"/api/analytics/goals/{gid}", json={"title": 123}).status_code == 400
    assert client.put(f"/api/analytics/goals/{gid}", json={"progress": -1}).status_code == 400
    assert client.put(f"/api/analytics/goals/{gid}", json={"month": "bad"}).status_code == 400
    assert client.put(f"/api/analytics/goals/{gid}", json=["bad"]).status_code == 200