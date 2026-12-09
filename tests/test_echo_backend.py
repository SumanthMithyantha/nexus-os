"""
Backend tests for ECHO (Gemini is faked, so no API key or network is needed).

Run from the project folder:
    python tests/test_echo_backend.py

Everything happens in a temporary folder. Your real data/echo_memory.json,
users.json and tasks.json are never touched.
"""

import json
import logging
import os
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

TMP = Path(tempfile.mkdtemp(prefix="echo-test-"))
os.environ["SECRET_KEY"] = "test-secret-key"
logging.disable(logging.CRITICAL)

import server                       # noqa: E402
import ai.brain as brain            # noqa: E402
import ai.features as features      # noqa: E402
import ai.gemini as gemini          # noqa: E402
import ai.memory as memory          # noqa: E402

# Point everything at the temporary folder.
server.BASE_DIR = TMP
memory.DATA_DIR = str(TMP / "data")
memory.MEMORY_FILE = str(TMP / "data" / "echo_memory.json")
MEM = memory.MEMORY_FILE

results = []


def check(name, cond, extra=""):
    results.append(bool(cond))
    print(("PASS " if cond else "FAIL ") + name + (f"   [{extra}]" if extra and not cond else ""))


def reset():
    for path in (MEM, MEM + ".corrupt"):
        if os.path.exists(path):
            os.remove(path)


def disk():
    return json.load(open(MEM, encoding="utf-8")) if os.path.exists(MEM) else {}


def client(user="tester"):
    c = server.app.test_client()
    if user:
        with c.session_transaction() as s:
            s["user"] = user
    return c


# ---- fake Gemini used by the app --------------------------------------------

captured = []
outage = {"on": False}


def fake_gemini(prompt):
    if outage["on"]:
        raise RuntimeError("simulated Gemini outage")
    captured.append(prompt)
    if isinstance(prompt["contents"], list):
        last = prompt["contents"][-1]["parts"][0]["text"]
        return "x" * 9000 if "BIGREPLY" in last else f"chat reply {len(captured)}"
    return "x" * 9000 if "BIGREPLY" in prompt["contents"] else "tool reply"


brain.ask_gemini = fake_gemini
features.ask_gemini = fake_gemini


# =============================================================================
print("\n== 1. Authentication: every AI endpoint is protected ==")
anon = client(None)
for method, url in [("post", "/api/chat"), ("get", "/api/chat/history"),
                    ("post", "/api/chat/clear"), ("post", "/api/ai/explain_code"),
                    ("post", "/api/ai/study_help")]:
    r = getattr(anon, method)(url, json={"message": "hi", "text": "x"})
    check(f"401 without login: {method.upper()} {url}", r.status_code == 401)
check("tampered session cookie is rejected", anon.post(
    "/api/chat", json={"message": "hi"},
    headers={"Cookie": "session=forged.value.here"}).status_code == 401)

# =============================================================================
print("\n== 2. Gemini wrapper: key, timeout, retry, bad responses ==")


class FakeAPIError(Exception):
    def __init__(self, code):
        super().__init__(f"HTTP {code}")
        self.code = code


class FakeResponse:
    def __init__(self, text):
        self.text = text


class FakeModels:
    def __init__(self, outcomes):
        self.outcomes, self.calls = list(outcomes), []

    def generate_content(self, **kwargs):
        self.calls.append(kwargs)
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return FakeResponse(outcome)


class FakeClient:
    def __init__(self, outcomes):
        self.models = FakeModels(outcomes)


def run_wrapper(outcomes, prompt="hi"):
    gemini._client = FakeClient(outcomes)
    gemini.RETRY_DELAY_SECONDS = 0
    try:
        return gemini.ask_gemini(prompt), gemini._client.models.calls, None
    except Exception as error:      # noqa: BLE001
        return None, gemini._client.models.calls, error


answer, calls, err = run_wrapper(["  hello  "])
check("normal reply is returned trimmed", answer == "hello" and len(calls) == 1)
answer, calls, err = run_wrapper([FakeAPIError(503), "recovered"])
check("503 once -> retried and succeeds", answer == "recovered" and len(calls) == 2)
answer, calls, err = run_wrapper([FakeAPIError(429), "recovered"])
check("429 (rate limit) once -> retried and succeeds", answer == "recovered" and len(calls) == 2)
answer, calls, err = run_wrapper([FakeAPIError(503), FakeAPIError(503)])
check("503 twice -> gives up after one retry", err is not None and len(calls) == 2)
answer, calls, err = run_wrapper([FakeAPIError(400)])
check("400 (bad request) is NOT retried", err is not None and len(calls) == 1)
answer, calls, err = run_wrapper([FakeAPIError(403)])
check("403 (bad key) is NOT retried", err is not None and len(calls) == 1)
answer, calls, err = run_wrapper([TimeoutError("slow"), "ok"])
check("timeout once -> retried and succeeds", answer == "ok" and len(calls) == 2)
answer, calls, err = run_wrapper([""])
check("empty / blocked reply raises, not retried", err is not None and len(calls) == 1)
answer, calls, err = run_wrapper(["fine"], prompt={"system_instruction": "SYS", "contents": [{"role": "user", "parts": [{"text": "q"}]}]})
check("system instruction + contents are passed through", calls[0]["config"]["system_instruction"] == "SYS" and calls[0]["contents"][0]["role"] == "user")
check("model name comes from GEMINI_MODEL / default", calls[0]["model"] == gemini.MODEL)

saved_key = os.environ.pop("GEMINI_API_KEY", None)
gemini._client = None
try:
    gemini.ask_gemini("hi")
    check("missing GEMINI_API_KEY raises a clear error", False)
except RuntimeError as error:
    check("missing GEMINI_API_KEY raises a clear error", "GEMINI_API_KEY" in str(error))
if saved_key:
    os.environ["GEMINI_API_KEY"] = saved_key
gemini._client = None

# =============================================================================
print("\n== 3. /study topic saving + learning progress ==")
reset(); c = client()
r = c.post("/api/ai/study_help", json={"text": "loops | how do for loops work?", "topic": "loops"})
check("study_help with topic -> 200", r.status_code == 200 and r.get_json()["response"] == "tool reply")
check("topic written to echo_memory.json", disk()["tester"]["learning_progress"] == {"loops": "studied"}, str(disk()))
c.post("/api/ai/study_help", json={"text": "no topic here"})
c.post("/api/ai/explain_code", json={"text": "x=1", "topic": "should-not-save"})
check("no topic / non-study mode save no progress", disk()["tester"]["learning_progress"] == {"loops": "studied"})
check("bad topic type -> 400", c.post("/api/ai/study_help", json={"text": "x", "topic": ["a"]}).status_code == 400)
check("too-long topic -> 400", c.post("/api/ai/study_help", json={"text": "x", "topic": "t" * 101}).status_code == 400)
captured.clear()
c.post("/api/chat", json={"message": "what next?"})
check("saved topics reach ECHO's chat prompt", "- loops: studied" in captured[-1]["system_instruction"])

# =============================================================================
print("\n== 4. Conversation memory: save, retrieve, clear, preferences ==")
reset(); captured.clear(); c = client("alice")
c.post("/api/chat", json={"message": "my first question"})
c.post("/api/chat", json={"message": "please explain things simply"})
c.post("/api/chat", json={"message": "and a follow up"})
texts = [m["parts"][0]["text"] for m in captured[-1]["contents"]]
check("follow-up prompt includes earlier messages", "my first question" in texts and "and a follow up" in texts)
check("contents start with a user turn", captured[-1]["contents"][0]["role"] == "user")
check("preference detected + saved", disk()["alice"]["preferences"].get("explanation_style", "").startswith("Explain everything"))
check("preference injected into prompt", "explanation_style" in captured[-1]["system_instruction"])
check("history stored: 3 user + 3 assistant", len(disk()["alice"]["history"]) == 6)

r = c.get("/api/chat/history")
hist = r.get_json()["history"]
check("GET /api/chat/history returns the conversation in order", r.status_code == 200 and [h["sender"] for h in hist] == ["user", "echo"] * 3, str(hist))
check("history response is not cacheable", r.headers.get("Cache-Control") == "no-store")
check("history messages match what was sent", hist[0]["message"] == "my first question")

bob = client("bob"); captured.clear()
bob.post("/api/chat", json={"message": "bob here"})
check("users are isolated", [m["parts"][0]["text"] for m in captured[-1]["contents"]] == ["bob here"])
check("another user's history endpoint shows only their own", len(bob.get("/api/chat/history").get_json()["history"]) == 2)

c.post("/api/ai/study_help", json={"text": "decorators", "topic": "decorators"})
r = c.post("/api/chat/clear")
check("clear -> 200", r.status_code == 200)
check("clear empties history only", disk()["alice"]["history"] == [] and disk()["alice"]["preferences"] and disk()["alice"]["learning_progress"] == {"decorators": "studied"})
check("history endpoint is empty after clear", c.get("/api/chat/history").get_json()["history"] == [])
check("bob untouched by alice's clear", len(disk()["bob"]["history"]) == 2)

# =============================================================================
print("\n== 5. AI tools: code explanation, debugging, refactor, generate, summarize, study ==")
reset(); c = client("tess")
for mode, cmd in [("explain_code", "/explain"), ("debug_code", "/debug"), ("refactor_code", "/refactor"),
                  ("generate_code", "/generate"), ("summarize_notes", "/summarize"), ("study_help", "/study")]:
    captured.clear()
    r = c.post(f"/api/ai/{mode}", json={"text": "some input"})
    task = captured[-1]["system_instruction"]
    check(f"{mode}: 200, reply returned, ECHO persona + task prompt used",
          r.status_code == 200 and r.get_json()["response"] == "tool reply" and "You are ECHO" in task and "TASK:" in task)
hist = c.get("/api/chat/history").get_json()["history"]
check("all six tool exchanges recorded in chat history", len(hist) == 12 and hist[0]["message"] == "/explain some input" and hist[1]["message"] == "tool reply", str(hist[:2]))
c.post("/api/ai/summarize_notes", json={"text": "long notes " * 50, "label": "Summarize my notes (550 characters)"})
check("label replaces the full input in history", c.get("/api/chat/history").get_json()["history"][-2]["message"] == "Summarize my notes (550 characters)")
check("label too long -> 400", c.post("/api/ai/summarize_notes", json={"text": "x", "label": "l" * 201}).status_code == 400)
c.post("/api/ai/explain_code", json={"text": "BIGREPLY"})
check("oversized replies are truncated in memory", disk()["tess"]["history"][-1]["message"].endswith("…[truncated]") and len(disk()["tess"]["history"][-1]["message"]) < 8100)
captured.clear(); c.post("/api/chat", json={"message": "why did you explain it that way?"})
check("chat follow-up can see the earlier tool exchange", any("/explain some input" in m["parts"][0]["text"] for m in captured[-1]["contents"]))
before = len(disk()["tess"]["history"])
outage["on"] = True
r = c.post("/api/ai/debug_code", json={"text": "x ="})
outage["on"] = False
check("tool outage -> 400 + friendly error", r.status_code == 400 and "couldn't reach" in r.get_json()["error"])
check("failed tool call leaves no trace in history", len(disk()["tess"]["history"]) == before)

# =============================================================================
print("\n== 6. Context window and storage cap ==")
reset(); c = client("dave"); captured.clear()
for i in range(55):
    c.post("/api/chat", json={"message": f"m{i}"})
check("storage capped at MAX_HISTORY (100)", len(disk()["dave"]["history"]) == memory.MAX_HISTORY == 100)
check("Gemini only receives the last CONTEXT_MESSAGES (<= 20)", len(captured[-1]["contents"]) <= brain.CONTEXT_MESSAGES)
check("context window starts with a user turn", captured[-1]["contents"][0]["role"] == "user")
check("chat window still gets all 100 stored messages", len(c.get("/api/chat/history").get_json()["history"]) == 100)
reset()
memory.save_memory({"carol": {"history": [{"role": "assistant", "message": "stale"}, {"role": "user", "message": "u1"}], "preferences": {}, "learning_progress": {}}})
captured.clear(); client("carol").post("/api/chat", json={"message": "hello"})
check("a leading assistant message is dropped before calling Gemini", captured[-1]["contents"][0]["role"] == "user")

# =============================================================================
print("\n== 7. Persistence across a restart (a brand-new Python process) ==")
reset(); c = client("rita")
c.post("/api/chat", json={"message": "please give detailed explanations"})
c.post("/api/ai/study_help", json={"text": "recursion", "topic": "recursion"})
PROBE = r'''
import json, os, sys
sys.path.insert(0, os.environ["ECHO_ROOT"])
import ai.memory as m
import ai.brain as b
m.DATA_DIR = os.environ["ECHO_DATA"]
m.MEMORY_FILE = os.path.join(m.DATA_DIR, "echo_memory.json")
seen = {}
def fake(prompt):
    seen["p"] = prompt
    return "ok"
b.ask_gemini = fake
before = len(m.get_history("rita"))
b.get_ai_response("rita", "after restart")
print(json.dumps({
    "before": before,
    "progress": m.get_learning_progress("rita"),
    "prefs": m.get_preferences("rita"),
    "system": seen["p"]["system_instruction"],
    "context": [x["parts"][0]["text"] for x in seen["p"]["contents"]],
}))
'''
out = subprocess.run([sys.executable, "-c", PROBE], capture_output=True, text=True,
                     env={**os.environ, "ECHO_ROOT": str(ROOT), "ECHO_DATA": memory.DATA_DIR})
probe = json.loads(out.stdout.strip().splitlines()[-1]) if out.returncode == 0 else {}
check("new process reads the same history", probe.get("before") == 4, out.stderr[-300:])
check("new process reads the same learning progress", probe.get("progress") == {"recursion": "studied"})
check("new process reads the same preferences", "explanation_style" in probe.get("prefs", {}))
check("new process's prompt contains topics + preference", "- recursion: studied" in probe.get("system", "") and "detailed explanations" in probe.get("system", ""))
check("new process remembers the earlier conversation", "please give detailed explanations" in probe.get("context", []))

# =============================================================================
print("\n== 8. Validation and error handling ==")
reset(); c = client("erin")
outage["on"] = True
r = c.post("/api/chat", json={"message": "will fail"})
outage["on"] = False
j = r.get_json()
check("Gemini outage on chat -> 503 with error AND response", r.status_code == 503 and j["error"] == j["response"] == brain.AI_UNAVAILABLE_MESSAGE)
check("failed chat message is not left in memory", disk()["erin"]["history"] == [])
check("service recovers after an outage", c.post("/api/chat", json={"message": "back"}).status_code == 200)
brain.ask_gemini = gemini.ask_gemini; features.ask_gemini = gemini.ask_gemini
saved_key = os.environ.pop("GEMINI_API_KEY", None); gemini._client = None
check("missing GEMINI_API_KEY -> 503, no crash (chat)", c.post("/api/chat", json={"message": "x"}).status_code == 503)
check("missing GEMINI_API_KEY -> 400, no crash (tool)", c.post("/api/ai/explain_code", json={"text": "x"}).status_code == 400)
if saved_key:
    os.environ["GEMINI_API_KEY"] = saved_key
brain.ask_gemini = fake_gemini; features.ask_gemini = fake_gemini
for label, kw, code in [
        ("empty message", {"json": {"message": "  "}}, 400),
        ("missing message", {"json": {}}, 400),
        ("number message", {"json": {"message": 5}}, 400),
        ("control characters only", {"json": {"message": "\x00\x01"}}, 400),
        ("JSON list body", {"data": "[1]", "content_type": "application/json"}, 400),
        ("invalid JSON", {"data": "{x", "content_type": "application/json"}, 400),
        ("2001 characters", {"json": {"message": "a" * 2001}}, 400),
        ("200 KB body", {"json": {"message": "a" * 200000}}, 413)]:
    check(f"chat validation: {label} -> {code}", c.post("/api/chat", **kw).status_code == code)
check("unknown tool mode -> 404", c.post("/api/ai/hack", json={"text": "x"}).status_code == 404)
check("empty tool text -> 400", c.post("/api/ai/debug_code", json={"text": ""}).status_code == 400)
check("8001-character tool text -> 400", c.post("/api/ai/debug_code", json={"text": "a" * 8001}).status_code == 400)
check("wrong HTTP method -> 405", c.get("/api/chat").status_code == 405)
check("invalid input is never saved to memory", disk()["erin"]["history"][-2]["message"] == "back" or len(disk()["erin"]["history"]) == 2)

print("\n== 9. Corrupted memory file ==")
reset(); os.makedirs(memory.DATA_DIR, exist_ok=True)
open(MEM, "w").write("{ this is not json")
check("chat still works", client("frank").post("/api/chat", json={"message": "hello"}).status_code == 200)
check("broken file kept as a .corrupt backup", os.path.exists(MEM + ".corrupt"))
check("fresh valid memory written", "frank" in disk())

print("\n== 10. Concurrency ==")
reset()
def study(i):
    client("grace").post("/api/ai/study_help", json={"text": f"t{i}", "topic": f"topic-{i}"})
threads = [threading.Thread(target=study, args=(i,)) for i in range(30)]
[t.start() for t in threads]; [t.join() for t in threads]
check("30 parallel study saves: none lost, file valid", len(disk()["grace"]["learning_progress"]) == 30)
reset()
def chat(i):
    client("heidi").post("/api/chat", json={"message": f"parallel {i}"})
threads = [threading.Thread(target=chat, args=(i,)) for i in range(10)]
[t.start() for t in threads]; [t.join() for t in threads]
h = disk()["heidi"]["history"]
check("10 parallel chats: 20 messages, valid file", len(h) == 20 and sum(m["role"] == "user" for m in h) == 10)
check("no temp files left behind", [f for f in os.listdir(memory.DATA_DIR) if f.endswith(".tmp")] == [])

print(f"\n{sum(results)}/{len(results)} checks passed")
sys.exit(0 if all(results) else 1)