"""
Phase 10 tests: settings API and settings page.

Run from the project folder:  py -m pytest tests/test_phase10.py -v

users.json is replaced by an in-memory list, so your real data is never touched.
"""

import sys
from pathlib import Path

import pytest

# Make "import server" work when pytest is started from any folder.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import server  # noqa: E402


# =========================
# HELPERS
# =========================

@pytest.fixture
def users(monkeypatch):
    """Two fake users, held in memory instead of users.json."""
    data = [
        {"username": "alice", "password": "x", "xp": 0, "level": 1, "achievements": []},
        {"username": "bob", "password": "x", "xp": 0, "level": 1, "achievements": []},
    ]
    monkeypatch.setattr(server, "load_users", lambda: data)
    monkeypatch.setattr(server, "save_users", lambda saved: None)
    return data


@pytest.fixture
def client():
    server.app.config["TESTING"] = True
    with server.app.test_client() as test_client:
        yield test_client


def login_as(client, name):
    with client.session_transaction() as sess:
        sess["user"] = name
    return client


@pytest.fixture
def alice(client, users):
    return login_as(client, "alice")


def put(client, payload):
    return client.put("/api/settings", json=payload)


# =========================
# PAGE
# =========================

def test_settings_page_redirects_when_logged_out(client):
    response = client.get("/settings")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_settings_page_loads_when_logged_in(alice):
    response = alice.get("/settings")
    assert response.status_code == 200
    assert b"Settings" in response.data


# =========================
# API: AUTH
# =========================

def test_settings_api_requires_login(client):
    assert client.get("/api/settings").status_code == 401
    assert put(client, {"appearance": {"theme": "light"}}).status_code == 401


# =========================
# API: READ
# =========================

def test_defaults_for_a_user_with_no_settings(alice):
    data = alice.get("/api/settings").get_json()
    assert data["appearance"] == {"theme": "dark", "accent": "blue"}
    assert data["profile"] == {"display_name": "", "bio": ""}
    assert data["privacy"]["save_chat_history"] is True
    assert set(data) == {"profile", "appearance", "notifications", "ai", "privacy"}


def test_bad_stored_values_fall_back_to_defaults(alice, users):
    users[0]["settings"] = {"appearance": {"theme": "neon", "accent": "purple"}}
    data = alice.get("/api/settings").get_json()
    assert data["appearance"]["theme"] == "dark"      # bad value ignored
    assert data["appearance"]["accent"] == "purple"   # good value kept


# =========================
# API: UPDATE
# =========================

def test_valid_update_is_saved(alice, users):
    response = put(alice, {"appearance": {"theme": "light", "accent": "purple"}})
    assert response.status_code == 200
    assert response.get_json()["appearance"] == {"theme": "light", "accent": "purple"}
    assert users[0]["settings"]["appearance"]["accent"] == "purple"
    # ...and it comes back on the next read
    assert alice.get("/api/settings").get_json()["appearance"]["theme"] == "light"


def test_partial_update_keeps_other_values(alice):
    put(alice, {"appearance": {"theme": "light"}})
    data = put(alice, {"ai": {"tone": "concise"}}).get_json()
    assert data["appearance"]["theme"] == "light"
    assert data["ai"]["tone"] == "concise"


def test_text_is_trimmed_and_control_characters_removed(alice):
    data = put(alice, {"profile": {"display_name": "  Sumantha\x00  "}}).get_json()
    assert data["profile"]["display_name"] == "Sumantha"


@pytest.mark.parametrize("payload", [
    {"appearance": {"accent": "hotpink"}},                 # not an allowed choice
    {"appearance": {"theme": 5}},                          # wrong type
    {"notifications": {"sound": "yes"}},                   # bool expected
    {"profile": {"display_name": "a" * 41}},               # too long
    {"profile": {"bio": ["not", "text"]}},                 # wrong type
    {"unknown_section": {"x": 1}},                         # unknown section
    {"appearance": {"colour": "red"}},                     # unknown key
    {"appearance": "dark"},                                # section is not an object
])
def test_invalid_updates_are_rejected(alice, payload):
    response = put(alice, payload)
    assert response.status_code == 400
    assert "error" in response.get_json()


def test_empty_body_is_rejected(alice):
    assert put(alice, {}).status_code == 400


def test_one_bad_value_saves_nothing(alice, users):
    response = put(alice, {
        "appearance": {"theme": "light"},     # valid
        "ai": {"tone": "shouting"},           # invalid
    })
    assert response.status_code == 400
    assert "settings" not in users[0]
    assert alice.get("/api/settings").get_json()["appearance"]["theme"] == "dark"


def test_users_have_separate_settings(client, users):
    put(login_as(client, "alice"), {"appearance": {"accent": "pink"}})
    bob = login_as(client, "bob")
    assert bob.get("/api/settings").get_json()["appearance"]["accent"] == "blue"
    
    # =========================
# PROFILE: DISPLAY NAME
# =========================

def test_display_name_defaults_to_username(alice):
    assert "Welcome back, alice" in alice.get("/").get_data(as_text=True)


def test_saved_display_name_shows_on_dashboard_and_settings(alice):
    put(alice, {"profile": {"display_name": "Sumantha K"}})
    assert "Welcome back, Sumantha K" in alice.get("/").get_data(as_text=True)
    assert "Sumantha K" in alice.get("/settings").get_data(as_text=True)


def test_display_name_is_escaped_in_pages(alice):
    put(alice, {"profile": {"display_name": "<b>x</b>"}})
    html = alice.get("/").get_data(as_text=True)
    assert "<b>x</b>" not in html
    assert "&lt;b&gt;x&lt;/b&gt;" in html


def test_clearing_display_name_falls_back_to_username(alice):
    put(alice, {"profile": {"display_name": "Sumantha K"}})
    put(alice, {"profile": {"display_name": "   "}})
    assert "Welcome back, alice" in alice.get("/").get_data(as_text=True)
    
    # =========================
# THEME (10.3a)
# =========================

def test_dashboard_is_dark_by_default(alice):
    assert 'class="light-mode"' not in alice.get("/").get_data(as_text=True)


def test_saved_light_theme_is_applied_on_dashboard_and_settings(alice):
    put(alice, {"appearance": {"theme": "light"}})
    assert 'class="light-mode"' in alice.get("/").get_data(as_text=True)
    assert 'class="light-mode"' in alice.get("/settings").get_data(as_text=True)


def test_saved_theme_is_synced_to_local_storage(alice):
    put(alice, {"appearance": {"theme": "light"}})
    html = alice.get("/").get_data(as_text=True)
    assert 'setItem("nexus-theme","light")' in html


def test_switching_back_to_dark_removes_the_class(alice):
    put(alice, {"appearance": {"theme": "light"}})
    put(alice, {"appearance": {"theme": "dark"}})
    assert 'class="light-mode"' not in alice.get("/").get_data(as_text=True)
    
    # =========================
# THEME PICKER (10.3b)
# =========================

def test_settings_page_has_theme_picker(alice):
    html = alice.get("/settings").get_data(as_text=True)
    assert 'data-theme="dark"' in html
    assert 'data-theme="light"' in html
    assert "Coming in Step 10.3" not in html
    
    # =========================
# ACCENT (10.4a)
# =========================

def test_default_accent_is_applied_to_pages(alice):
    assert 'data-accent="blue"' in alice.get("/").get_data(as_text=True)


def test_saved_accent_is_applied_to_dashboard_and_settings(alice):
    put(alice, {"appearance": {"accent": "green"}})
    assert 'data-accent="green"' in alice.get("/").get_data(as_text=True)
    assert 'data-accent="green"' in alice.get("/settings").get_data(as_text=True)
    
    # =========================
# ACCENT PICKER (10.4b)
# =========================

def test_settings_page_has_six_accent_swatches(alice):
    html = alice.get("/settings").get_data(as_text=True)
    assert html.count('class="accent-option"') == 6
    for color in ("blue", "cyan", "purple", "green", "orange", "pink"):
        assert f'class="accent-option" data-accent="{color}"' in html
    assert "Coming in Step 10.4" not in html
    
    # =========================
# NOTIFICATIONS (10.5a)
# =========================

def test_dashboard_carries_notification_settings(alice):
    import re
    html = alice.get("/").get_data(as_text=True)
    assert "data-notify=" in html
    assert re.search(r'"reward_alerts":\s*true', html)
    assert re.search(r'"sound":\s*false', html)


def test_changed_notification_settings_reach_the_dashboard(alice):
    import re
    put(alice, {"notifications": {"reward_alerts": False, "sound": True}})
    html = alice.get("/").get_data(as_text=True)
    assert re.search(r'"reward_alerts":\s*false', html)
    assert re.search(r'"sound":\s*true', html)

# =========================
# NOTIFICATIONS (10.5a)
# =========================

def test_dashboard_carries_notification_settings(alice):
    import re
    html = alice.get("/").get_data(as_text=True)
    assert "data-notify=" in html
    assert re.search(r'"reward_alerts":\s*true', html)
    assert re.search(r'"sound":\s*false', html)


def test_changed_notification_settings_reach_the_dashboard(alice):
    import re
    put(alice, {"notifications": {"reward_alerts": False, "sound": True}})
    html = alice.get("/").get_data(as_text=True)
    assert re.search(r'"reward_alerts":\s*false', html)
    assert re.search(r'"sound":\s*true', html)


# =========================
# NOTIFICATION SWITCHES (10.5b)
# =========================

def test_settings_page_has_notification_switches(alice):
    html = alice.get("/settings").get_data(as_text=True)
    for key in ("task_reminders", "reward_alerts", "sound"):
        assert f'data-key="{key}"' in html
    assert "Coming in Step 10.5" not in html


# =========================
# ECHO STYLE SETTINGS (10.6a)
# =========================

def test_style_instructions_use_saved_choices():
    from ai.brain import style_instructions
    text = style_instructions({"tone": "concise", "response_length": "short"})
    assert "Brief and to the point" in text
    assert "Keep answers short" in text


def test_style_instructions_fall_back_to_defaults():
    from ai.brain import style_instructions
    text = style_instructions(None)
    assert "Warm, encouraging" in text
    assert "Match the length to the question" in text


def test_chat_passes_saved_ai_settings(alice, monkeypatch):
    seen = {}

    def fake_reply(username, message, task_actions=None, style=None):
        seen["style"] = style
        return "ok"

    monkeypatch.setattr(server, "get_ai_response", fake_reply)
    put(alice, {"ai": {"tone": "professional", "response_length": "detailed"}})
    response = alice.post("/api/chat", json={"message": "hi"})
    assert response.status_code == 200
    assert seen["style"] == {"tone": "professional", "response_length": "detailed"}


# =========================
# ECHO AI PICKERS (10.6b)
# =========================

def test_settings_page_has_ai_pickers(alice):
    html = alice.get("/settings").get_data(as_text=True)
    assert html.count('class="choice-option"') == 6
    for value in ("friendly", "professional", "concise", "short", "balanced", "detailed"):
        assert f'data-value="{value}"' in html
    assert "Coming in Step 10.6" not in html


# =========================
# PRIVACY: SAVE CHAT HISTORY (10.7a)
# =========================

def _fake_memory(monkeypatch, start):
    """Replace ECHO's saved history with an in-memory list so no real files are touched."""
    saved = {"history": list(start)}
    monkeypatch.setattr(server, "get_history", lambda username: saved["history"])
    monkeypatch.setattr(server, "set_history", lambda username, history: saved.update(history=history))

    def fake_reply(username, message, task_actions=None, style=None):
        saved["history"].append({"role": "user", "message": message})
        return "ok"

    monkeypatch.setattr(server, "get_ai_response", fake_reply)
    return saved


def test_chat_is_not_saved_when_history_is_off(alice, monkeypatch):
    saved = _fake_memory(monkeypatch, [{"role": "user", "message": "old"}])
    put(alice, {"privacy": {"save_chat_history": False}})
    assert alice.post("/api/chat", json={"message": "secret"}).status_code == 200
    assert saved["history"] == [{"role": "user", "message": "old"}]


def test_chat_is_saved_when_history_is_on(alice, monkeypatch):
    saved = _fake_memory(monkeypatch, [])
    assert alice.post("/api/chat", json={"message": "hello"}).status_code == 200
    assert saved["history"] == [{"role": "user", "message": "hello"}]


# =========================
# PRIVACY CARD + EXPORT (10.7b)
# =========================

def test_settings_page_has_privacy_controls(alice):
    html = alice.get("/settings").get_data(as_text=True)
    assert 'data-privacy="save_chat_history"' in html
    assert 'id="clear-chat"' in html
    assert 'href="/api/export"' in html
    assert "Coming in Step 10.7" not in html


def test_export_requires_login(client):
    assert client.get("/api/export").status_code == 401


def test_export_contains_my_data_and_no_password(alice, monkeypatch):
    monkeypatch.setattr(server, "load_tasks", lambda: [
        {"username": "alice", "text": "mine", "completed": False},
        {"username": "bob", "text": "not mine", "completed": False},
    ])
    monkeypatch.setattr(server, "get_history", lambda username: [{"role": "user", "message": "hi"}])
    monkeypatch.setattr(server, "get_preferences", lambda username: {})
    monkeypatch.setattr(server, "get_learning_progress", lambda username: {})
    monkeypatch.setattr(server, "get_study_plans", lambda username: [])
    put(alice, {"profile": {"display_name": "Alice"}})

    response = alice.get("/api/export")
    assert response.status_code == 200
    assert "attachment" in response.headers["Content-Disposition"]

    data = response.get_json()
    assert "password" not in data["account"]
    assert data["settings"]["profile"]["display_name"] == "Alice"
    assert [task["text"] for task in data["tasks"]] == ["mine"]
    assert data["echo"]["history"] == [{"role": "user", "message": "hi"}]
