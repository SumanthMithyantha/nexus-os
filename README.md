# NEXUS OS

An AI-powered developer dashboard and productivity platform. Track tasks, earn XP, follow a developer roadmap, chat with the ECHO AI assistant, and see your progress in an analytics dashboard.

**Stack:** Python · Flask · HTML/CSS/JavaScript · Chart.js · JSON file storage · Google Gemini (ECHO)

## Features

- **Accounts:** sign up, log in and log out with hashed passwords and session cookies.
- **Tasks and XP:** add and complete tasks, earn XP, level up, unlock achievements and claim daily rewards.
- **Developer Hub:** roadmap, projects, GitHub and learning resources.
- **ECHO AI:** a chat assistant powered by Google Gemini. It can explain, debug, refactor and generate code, summarize notes, build study plans, and run dashboard commands such as `add task: ...` or `mark Python basics as completed`.
- **Analytics:** see the section below.

## Analytics (Phase 6)

Open `/analytics` after logging in. All analytics routes require login, and tasks and XP are shown only for the logged-in user.

| Section | What it shows |
|---|---|
| Summary cards | Total XP, tasks done this week, coding hours this week, activity streak |
| XP over time | Daily XP bars with a cumulative line (7 days, 30 days or all time) |
| Coding time | Start/stop timer or manual entry, daily minutes chart and time by topic |
| Weekly progress | This week against last week for tasks, XP and coding minutes |
| Task statistics | Completed against pending, and tasks by category |
| Learning graphs | Study topics completed over time and per topic |
| Monthly goals | Create goals for coding hours, XP, tasks or study topics, with live progress bars |

<!-- Add a screenshot: save it as docs/analytics.png, then remove the comment marks around the next line -->
<!-- ![Analytics dashboard](docs/analytics.png) -->

### How the data is collected

- Completing a task (dashboard or ECHO) stamps `completed_at` and logs XP to `data/xp_log.json`.
- Claiming a reward also logs XP.
- Telling ECHO `mark <topic> as completed` logs the topic once to `data/study_log.json`.
- Coding sessions are saved to `data/coding_sessions.json`, and goals to `data/goals.json`.

### Analytics API

All routes return JSON and need a logged-in session (otherwise `401`).

| Route | Purpose |
|---|---|
| `GET /api/analytics/summary` | Summary cards |
| `GET /api/analytics/xp?range=7\|30\|all` | XP series |
| `GET /api/analytics/coding?range=7\|30\|all` | Coding time series |
| `GET /api/analytics/weekly` | This week against last week |
| `GET /api/analytics/tasks` | Task statistics |
| `GET /api/analytics/learning?range=7\|30\|all` | Learning series |
| `GET/POST /api/analytics/goals`, `PUT/DELETE /api/analytics/goals/<id>` | Monthly goals |
| `GET /api/analytics/coding/status`, `POST /api/analytics/coding/start\|stop\|manual` | Coding timer |

## Getting started

Requires Python 3.10 or newer.

```powershell
git clone https://github.com/SumanthMithyantha/nexus-os.git
cd nexus-os
py -m pip install -r requirements.txt
```

Create a `.env` file in the project folder:

```
GEMINI_API_KEY=your_key_here
# Optional:
# GEMINI_MODEL=gemini-3.5-flash-lite
# SECRET_KEY=a-long-random-string
```

Start the server:

```powershell
py server.py
```

Then open <http://127.0.0.1:5000> and create an account. The app starts without a Gemini key, but ECHO's AI features won't work until one is set. If `SECRET_KEY` is not set, a random one is generated and saved to `.secret_key`.

Set `FLASK_DEBUG=1` for auto-reload while developing (local use only).

## Tests

```powershell
py -m pytest tests -q              # analytics tests
py tests/test_echo_backend.py      # ECHO backend checks (Gemini is faked, no API key needed)
```

## Project structure

```
server.py            Flask app: pages, auth, tasks, XP, ECHO routes
analytics.py         Analytics calculations and the /analytics blueprint
analytics_store.py   JSON storage for XP, coding sessions, goals and study logs
ai/                  ECHO: Gemini client, prompts, command router, memory
templates/           HTML pages
static/              CSS and JavaScript
tests/               Automated tests
data/                Generated analytics data (not committed)
```

## Data and privacy

User accounts, tasks, the secret key and the `data/` logs are stored in local JSON files that are listed in `.gitignore` and never committed.

## Known limitations

- Storage is JSON files (MongoDB is planned).
- Coding sessions, goals and the study log are shared across users and are not yet scoped per user.