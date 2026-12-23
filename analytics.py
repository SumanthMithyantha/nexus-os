"""
NEXUS OS - Phase 6 analytics.

Part 1: pure aggregation functions (no Flask, no file access -> easy to test).
Part 2: Flask blueprint exposing them as JSON for Chart.js.
"""
from collections import defaultdict
from datetime import datetime, timedelta

from flask import Blueprint, jsonify, redirect, render_template, request, session

import analytics_store as store

WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
GOAL_UNITS = {"coding_hours": "h", "xp": "XP", "tasks": "tasks", "study_topics": "topics", "manual": ""}


# =========================================================================== #
# helpers
# =========================================================================== #
def _to_dt(value):
    """Parse an ISO string to a naive datetime (timezone info is dropped)."""
    if not value:
        return None
    if isinstance(value, datetime):
        return value.replace(tzinfo=None)
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).replace(tzinfo=None)
    except ValueError:
        return None


def _to_date(value):
    dt = _to_dt(value)
    return dt.date() if dt else None


def _day_list(days, today):
    return [today - timedelta(days=i) for i in range(days - 1, -1, -1)]


def resolve_days(value, dates, today):
    """'7' -> 7, '30' -> 30, 'all' -> span back to the earliest date (7..365)."""
    if str(value) == "all":
        dates = [d for d in dates if d]
        if not dates:
            return 7
        return max(7, min((today - min(dates)).days + 1, 365))
    try:
        return max(1, min(int(value), 365))
    except (TypeError, ValueError):
        return 30


def _completed_tasks(tasks):
    return [t for t in tasks if t["completed"] and _to_date(t["completed_at"])]


# =========================================================================== #
# 6.3 XP analytics
# =========================================================================== #
def xp_series(log, days, today):
    start = today - timedelta(days=days - 1)
    daily, by_source, baseline = defaultdict(int), defaultdict(int), 0
    for entry in log:
        d = _to_date(entry.get("timestamp"))
        if d is None:
            continue
        amount = int(entry.get("amount", 0) or 0)
        if d < start:
            baseline += amount
        elif d <= today:
            daily[d] += amount
            by_source[entry.get("source") or "other"] += amount

    labels = _day_list(days, today)
    values = [daily[d] for d in labels]
    cumulative, running = [], baseline
    for v in values:
        running += v
        cumulative.append(running)
    return {
        "labels": [d.isoformat() for d in labels],
        "values": values,
        "cumulative": cumulative,
        "total": baseline + sum(values),
        "period_total": sum(values),
        "by_source": dict(by_source),
    }


# =========================================================================== #
# 6.4 Coding time
# =========================================================================== #
def coding_series(sessions, days, today):
    start = today - timedelta(days=days - 1)
    daily, by_topic = defaultdict(float), defaultdict(float)
    for s in sessions:
        d = _to_date(s.get("start"))
        if d is None or not (start <= d <= today):
            continue
        minutes = float(s.get("minutes", 0) or 0)
        daily[d] += minutes
        by_topic[s.get("topic") or "General"] += minutes

    labels = _day_list(days, today)
    values = [round(daily[d], 1) for d in labels]
    return {
        "labels": [d.isoformat() for d in labels],
        "values": values,
        "total_minutes": round(sum(values), 1),
        "by_topic": {k: round(v, 1) for k, v in sorted(by_topic.items(), key=lambda kv: -kv[1])},
    }


# =========================================================================== #
# 6.5 Weekly progress (this week vs last week, Monday-based)
# =========================================================================== #
def _bucket(week_start, items, date_of, value_of):
    arr = [0] * 7
    for item in items:
        d = date_of(item)
        if d is None:
            continue
        idx = (d - week_start).days
        if 0 <= idx < 7:
            arr[idx] += value_of(item)
    return arr


def weekly_progress(tasks, xp_log, sessions, today):
    this_start = today - timedelta(days=today.weekday())
    last_start = this_start - timedelta(days=7)
    done = _completed_tasks(tasks)

    def week(start):
        return {
            "tasks": _bucket(start, done, lambda t: _to_date(t["completed_at"]), lambda t: 1),
            "xp": _bucket(start, xp_log, lambda e: _to_date(e.get("timestamp")), lambda e: int(e.get("amount", 0) or 0)),
            "minutes": [round(m, 1) for m in _bucket(
                start, sessions, lambda s: _to_date(s.get("start")), lambda s: float(s.get("minutes", 0) or 0))],
        }

    this_week, last_week = week(this_start), week(last_start)
    return {
        "labels": WEEKDAYS,
        "today_index": today.weekday(),
        "this_week": this_week,
        "last_week": last_week,
        "totals": {
            "this_week": {k: round(sum(v), 1) for k, v in this_week.items()},
            "last_week": {k: round(sum(v), 1) for k, v in last_week.items()},
        },
    }


# =========================================================================== #
# 6.6 Monthly goals
# =========================================================================== #
def _in_month(dt_value, month):
    d = _to_date(dt_value)
    return d is not None and d.strftime("%Y-%m") == month


def goal_current_value(goal, tasks, xp_log, sessions, study):
    month, metric = goal["month"], goal["metric"]
    if metric == "coding_hours":
        return round(sum(float(s.get("minutes", 0) or 0) for s in sessions if _in_month(s.get("start"), month)) / 60, 2)
    if metric == "xp":
        return sum(int(e.get("amount", 0) or 0) for e in xp_log if _in_month(e.get("timestamp"), month))
    if metric == "tasks":
        return sum(1 for t in _completed_tasks(tasks) if _in_month(t["completed_at"], month))
    if metric == "study_topics":
        return len({e.get("topic") for e in study if _in_month(e.get("timestamp"), month)})
    return float(goal.get("progress", 0) or 0)


def monthly_goals(goals, tasks, xp_log, sessions, study, month):
    out = []
    for g in goals:
        if g["month"] != month:
            continue
        current = goal_current_value(g, tasks, xp_log, sessions, study)
        target = float(g["target"])
        out.append({
            "id": g["id"],
            "title": g["title"],
            "metric": g["metric"],
            "unit": GOAL_UNITS.get(g["metric"], ""),
            "target": target,
            "current": current,
            "percent": min(100.0, round(current / target * 100, 1)) if target > 0 else 0.0,
        })
    return {"month": month, "goals": out}


# =========================================================================== #
# 6.7 Task statistics
# =========================================================================== #
def task_stats(tasks):
    completed = sum(1 for t in tasks if t["completed"])
    pending = len(tasks) - completed
    by_category = defaultdict(lambda: {"done": 0, "pending": 0})
    by_priority = defaultdict(lambda: {"done": 0, "pending": 0})
    for t in tasks:
        key = "done" if t["completed"] else "pending"
        by_category[t["category"]][key] += 1
        by_priority[t["priority"]][key] += 1
    return {
        "labels": ["Completed", "Pending"],
        "values": [completed, pending],
        "total": len(tasks),
        "completion_rate": round(completed / len(tasks) * 100, 1) if tasks else 0.0,
        "by_category": dict(by_category),
        "by_priority": dict(by_priority),
    }


# =========================================================================== #
# 6.8 Learning graphs
# =========================================================================== #
def learning_series(study, days, today):
    start = today - timedelta(days=days - 1)
    daily, by_topic, baseline = defaultdict(int), defaultdict(int), 0
    for e in study:
        d = _to_date(e.get("timestamp"))
        if d is None:
            continue
        if d < start:
            baseline += 1
        elif d <= today:
            daily[d] += 1
            by_topic[e.get("topic") or "General"] += 1

    labels = _day_list(days, today)
    values = [daily[d] for d in labels]
    cumulative, running = [], baseline
    for v in values:
        running += v
        cumulative.append(running)
    return {
        "labels": [d.isoformat() for d in labels],
        "values": values,
        "cumulative": cumulative,
        "by_topic": dict(sorted(by_topic.items(), key=lambda kv: -kv[1])),
        "total": baseline + sum(values),
    }


# =========================================================================== #
# Summary cards + streak
# =========================================================================== #
def summary(tasks, xp_log, sessions, study, today):
    this_start = today - timedelta(days=today.weekday())
    done = _completed_tasks(tasks)

    activity = set()
    for t in done:
        activity.add(_to_date(t["completed_at"]))
    for e in xp_log:
        activity.add(_to_date(e.get("timestamp")))
    for s in sessions:
        activity.add(_to_date(s.get("start")))
    for e in study:
        activity.add(_to_date(e.get("timestamp")))
    activity.discard(None)

    cursor = today if today in activity else today - timedelta(days=1)
    streak = 0
    while cursor in activity:
        streak += 1
        cursor -= timedelta(days=1)

    week_minutes = sum(float(s.get("minutes", 0) or 0) for s in sessions
                       if (d := _to_date(s.get("start"))) and this_start <= d <= today)
    return {
        "total_xp": sum(int(e.get("amount", 0) or 0) for e in xp_log),
        "tasks_done_week": sum(1 for t in done if this_start <= _to_date(t["completed_at"]) <= today),
        "coding_hours_week": round(week_minutes / 60, 1),
        "streak_days": streak,
    }


# =========================================================================== #
# Flask blueprint (6.9 backend integration)
# =========================================================================== #
analytics_bp = Blueprint("analytics", __name__)

@analytics_bp.before_request
def require_login():
    """Every analytics route needs a logged-in user (same rule as the rest of the app)."""
    if "user" not in session:
        if request.path.startswith("/api/"):
            return jsonify({"error": "Unauthorized"}), 401
        return redirect("/login")
    
def _today():
    return datetime.now().date()

def _user():
    """The logged-in username (the before_request check guarantees it exists)."""
    return session["user"]
def _error(message, status=400):
    return jsonify({"error": message}), status


def _body():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}

@analytics_bp.route("/analytics")
def analytics_page():
    return render_template("analytics.html")


@analytics_bp.route("/api/analytics/summary")
def api_summary():
        return jsonify(summary(store.get_tasks(_user()), store.get_xp_log(_user()), store.get_sessions(),
                           store.get_study_log(), _today()))


@analytics_bp.route("/api/analytics/xp")
def api_xp():
    log, today = store.get_xp_log(_user()), _today()
    days = resolve_days(request.args.get("range", "30"), [_to_date(e.get("timestamp")) for e in log], today)
    return jsonify(xp_series(log, days, today))


@analytics_bp.route("/api/analytics/coding")
def api_coding():
    sessions, today = store.get_sessions(), _today()
    days = resolve_days(request.args.get("range", "30"), [_to_date(s.get("start")) for s in sessions], today)
    return jsonify(coding_series(sessions, days, today))


@analytics_bp.route("/api/analytics/weekly")
def api_weekly():
        return jsonify(weekly_progress(store.get_tasks(_user()), store.get_xp_log(_user()), store.get_sessions(), _today()))


@analytics_bp.route("/api/analytics/tasks")
def api_tasks():
    return jsonify(task_stats(store.get_tasks(_user())))


@analytics_bp.route("/api/analytics/learning")
def api_learning():
    study, today = store.get_study_log(), _today()
    days = resolve_days(request.args.get("range", "30"), [_to_date(e.get("timestamp")) for e in study], today)
    return jsonify(learning_series(study, days, today))


# ---- goals ---------------------------------------------------------------- #
@analytics_bp.route("/api/analytics/goals", methods=["GET"])
def api_goals_get():
    month = request.args.get("month")
    if month is None or month == "":
        month = _today().strftime("%Y-%m")
    elif not store.MONTH_RE.match(month):
        return _error("month must be YYYY-MM")
    return jsonify(monthly_goals(store.get_goals(), store.get_tasks(_user()), store.get_xp_log(_user()),
                        store.get_sessions(), store.get_study_log(), month))
@analytics_bp.route("/api/analytics/goals", methods=["POST"])


def api_goals_add():
    data = _body()
    try:
        goal = store.add_goal(data.get("title"), data.get("metric", "manual"), data.get("target"),
                              month=data.get("month"), progress=data.get("progress", 0))
    except (ValueError, TypeError) as exc:
        return _error(str(exc))
    return jsonify(goal), 201


@analytics_bp.route("/api/analytics/goals/<goal_id>", methods=["PUT"])
def api_goals_update(goal_id):
    try:
        goal = store.update_goal(goal_id, **_body())
    except (ValueError, TypeError) as exc:
        return _error(str(exc))
    return jsonify(goal) if goal else _error("goal not found", 404)


@analytics_bp.route("/api/analytics/goals/<goal_id>", methods=["DELETE"])
def api_goals_delete(goal_id):
    return jsonify({"deleted": True}) if store.delete_goal(goal_id) else _error("goal not found", 404)


# ---- coding timer --------------------------------------------------------- #
@analytics_bp.route("/api/analytics/coding/status")
def api_timer_status():
    active = store.get_active_session()
    if not active:
        return jsonify({"active": None})
    elapsed = (datetime.now() - datetime.fromisoformat(active["start"])).total_seconds()
    return jsonify({"active": {"topic": active["topic"], "elapsed_seconds": max(int(elapsed), 0)}})


@analytics_bp.route("/api/analytics/coding/start", methods=["POST"])
def api_timer_start():
    try:
        active, created = store.start_session(_body().get("topic", "General"))
    except (ValueError, TypeError) as exc:
        return _error(str(exc))
    return jsonify({"active": active, "already_running": not created}), 201 if created else 200


@analytics_bp.route("/api/analytics/coding/stop", methods=["POST"])
def api_timer_stop():
    session = store.stop_session()
    return jsonify(session) if session else _error("no active session", 409)


@analytics_bp.route("/api/analytics/coding/manual", methods=["POST"])
def api_timer_manual():
    data = _body()
    try:
        session = store.add_session(data.get("minutes"), data.get("topic", "General"))
    except (ValueError, TypeError) as exc:
        return _error(str(exc))
    return jsonify(session), 201


# ---- XP hook (optional: lets any part of the app log XP over HTTP) --------- #
@analytics_bp.route("/api/analytics/xp", methods=["POST"])
def api_xp_log():
    data = _body()
    try:
        entry = store.log_xp(data.get("amount"), data.get("source", "manual"), username=_user())
    except (ValueError, TypeError) as exc:
        return _error(str(exc))
    return jsonify(entry), 201