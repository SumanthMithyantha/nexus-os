# NEXUS OS

An AI-powered developer dashboard and productivity platform. Track tasks, earn XP, follow a developer roadmap, chat with the ECHO AI assistant, and see your progress in an analytics dashboard.

**Stack:** Python · Flask · HTML/CSS/JavaScript · Chart.js · MongoDB Atlas · Google Gemini (ECHO)

## Features

- **Accounts:** sign up, log in and log out with hashed passwords, email verification, password reset and optional two-factor authentication (see Security).
- **Tasks and XP:** add and complete tasks, earn XP, level up, unlock achievements and claim daily rewards.
- **Developer Hub:** roadmap, projects and learning resources, plus live GitHub, weather, tech news and a daily quote (Phase 7).
- **ECHO AI:** a chat assistant powered by Google Gemini. It can explain, debug, refactor and generate code, summarize notes, build study plans, and run dashboard commands such as `add task: ...` or `mark Python basics as completed`.
- **Analytics:** see the section below.
- **Settings:** profile, theme, accent color, notification, ECHO and privacy settings, saved per user (Phase 9).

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

- Completing a task (dashboard or ECHO) stamps `completed_at` and logs XP to the XP log.
- Claiming a reward also logs XP.
- Telling ECHO `mark <topic> as completed` logs the topic once to the study log.
- XP, coding sessions, goals and the study log are stored in the MongoDB `analytics` collection.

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

## Live data widgets (Phase 7)

Four dashboard cards use public web data. **None of them needs an API key or a signup.** Each one is cached for a few minutes, and if its source is down the card shows a short message while the rest of the dashboard keeps working.

| Card | Source | Cache | Route |
|---|---|---|---|
| GitHub | [GitHub REST API](https://docs.github.com/rest) (public data) | 10 min | `GET /api/github/profile`, `/repos`, `/activity` |
| Weather | [Open-Meteo](https://open-meteo.com/) | 15 min | `GET /api/weather` |
| News (Tech, AI, Security) | RSS feeds: Hacker News, TechCrunch, BleepingComputer | 15 min | `GET /api/news/<tech\|ai\|security>` |
| Daily motivation | [ZenQuotes](https://zenquotes.io/), with a local fallback list | 1 day | `GET /api/quote` |

All of these routes need a logged-in session (otherwise `401`). A failing data source returns `502`.

How it is built: each widget has a `*_service.py` file that fetches and caches the data, and a `*_routes.py` file that exposes it as a login-protected Flask blueprint.

Optional settings in `.env`:

```
GITHUB_USERNAME=your-github-username
WEATHER_CITY=Mysuru
WEATHER_LAT=12.29791
WEATHER_LON=76.63925
```

To change the weather city, set all three `WEATHER_` values. Open-Meteo's [geocoding search](https://open-meteo.com/en/docs/geocoding-api) gives you the coordinates for any city.

## File upload and analysis (Phase 8)

ECHO can read files you upload and work with them. Click the folder icon in the ECHO chat box and choose a file. **Files are read in memory and never saved to disk**, and nothing new needs to be set up in `.env`.

| File type | What ECHO does |
|---|---|
| `.py` `.js` `.html` `.css` `.json` | Explains the code |
| `.txt` `.md` `.csv` | Summarizes the notes |
| `.pdf` | Summarizes the text (first 50 pages) |

| Route | What it does |
|---|---|
| `POST /api/read-file` | Returns the text of an uploaded file |
| `POST /api/files/analyze` | Reads a file and has ECHO `summarize` or `explain` it (explain works on code files only) |

Both routes need a logged-in session (otherwise `401`). Bad files get a short `400` message: unsupported type, empty file, not UTF-8 text, a renamed fake PDF, a password-protected PDF, or a scanned PDF with no text. Files longer than ECHO's input limit are cut to fit, and the dashboard shows a notice when that happens.

How it is built: `file_service.py` reads and checks the upload (text decoding and PDF extraction with [pypdf](https://pypdf.readthedocs.io/)), and `server.py` sends the text to ECHO's existing summarize and explain tools.

Run the Phase 8 tests (they use a fake AI, so no Gemini key is needed):

```
py -m pytest tests/test_phase8.py -v
```

## Settings (Phase 9)

Open `/settings` after logging in (the gear icon in the sidebar). Every change saves as soon as you make it, and each user has their own settings, stored under `"settings"` in their record in the MongoDB `users` collection. A user with no saved settings gets the defaults below.

| Card | Setting | Options (default first) |
|---|---|---|
| User Profile | Display name, bio | Up to 40 and 160 characters. An empty display name falls back to your username. |
| Theme | Theme | `dark`, `light` |
| Accent Color | Accent | `blue`, `cyan`, `purple`, `green`, `orange`, `pink` |
| Notifications | Task reminders, reward alerts, sound | on, on, off |
| ECHO AI | Tone, response length | `friendly`, `professional`, `concise`; `balanced`, `short`, `detailed` |
| Privacy | Save chat history | on |

### What each setting does

- **Profile:** the display name replaces your username in the sidebar and the "Welcome back" banner. Your login username never changes.
- **Theme and accent:** applied by the server when a page loads, so your choice follows you to any browser. The sun/moon button on the dashboard saves the same setting.
- **Notifications:** reward alerts control the XP and level-up pop-ups, sound plays a short chime with them, and task reminders show one "You have N open tasks" message per browser tab. These are in-page alerts, not browser push notifications.
- **ECHO AI:** tone and response length are added to ECHO's instructions in the chat. If a message asks for a different length or tone, the message wins. They also apply to the one-shot tools (`/explain`, `/debug` and so on) and to file Summarize and Explain.
- **Privacy:** with **Save chat history** off, ECHO still replies, but the conversation is put back exactly as it was after each chat message, tool call or file analysis, so nothing new is kept. Preferences, learning progress and study plans are still saved. **Clear chat history** empties the saved conversation, and **Download my data** gives you a JSON file of your account, settings, tasks and ECHO data (never your password).

### Settings API

All routes need a logged-in session (otherwise `401`).

| Route | Purpose |
|---|---|
| `GET /api/settings` | Your settings, with defaults filled in |
| `PUT /api/settings` | Partial update, for example `{"appearance": {"theme": "light"}}`. Unknown or invalid values return `400` and nothing is saved. |
| `GET /api/export` | Download `nexus-os-data.json` |
| `POST /api/chat/clear` | Clear the saved ECHO conversation |

### How it is built

- `server.py` holds `SETTINGS_SCHEMA` (every setting, its type, limits and default), the settings routes, and `page_context()`, which gives each page the username, display name, theme, accent and notification settings.
- Files: `templates/settings.html`, `static/css/settings.css`, `static/css/accent.css`, `static/js/settings.js`.
- `ai/brain.py` turns tone and length into prompt text, and `ai/memory.py` has `set_history` for the privacy switch.

Run the Phase 9 tests (the test file keeps its original name; tests use the separate `nexus_os_test` database):

```
py -m pytest tests/test_phase10.py -v
```

## Database (Phase 10)

Data is stored in MongoDB Atlas, in the `nexus_os` database.

| Collection | Contents |
|---|---|
| `users` | Accounts, settings, XP and security data |
| `tasks` | Tasks |
| `analytics` | XP log, coding sessions, goals and study log |
| `echo_memory` | ECHO history, preferences and learning progress, one record per user |
| `content` | Developer, roadmap, projects, GitHub and resources content |

The `migrate_*.py` scripts were used to move the old JSON data into MongoDB. On a new database you only need `migrate_content.py`. Do not rerun the other migration scripts on a database that is in use.

## Security (Phase 11)

- **Passwords:** stored only as hashes. New passwords must be 6 to 128 characters.
- **Input validation:** usernames must be 3 to 24 letters, numbers, dots, dashes or underscores, and requests over 2 MB are rejected.
- **CSRF protection:** data-changing requests from other sites are blocked (`403`).
- **Cookies:** session cookies are `HttpOnly` and `SameSite=Lax`, and HTTPS-only on Render.
- **Email verification:** add an email on the Settings page (your password is required). The link lasts 1 hour.
- **Password reset:** open `/forgot-password`. Only verified emails receive a link, which lasts 30 minutes. Changing the password signs out older sessions.
- **Two-factor authentication:** turn it on in Settings and scan the QR code with an authenticator app. Save the 8 recovery codes; each works once.

### Rate limits

| Action | Limit |
|---|---|
| Login | 5 failed attempts per 5 minutes, per IP address |
| Signup | 10 per hour, per IP address |
| AI requests (shared across chat, tools and file analysis) | 10 per minute, per user |
| Verification emails | 3 per 10 minutes, per user |
| Forgot password | 5 per 15 minutes, per IP address |
| Password reset | 10 per 15 minutes, per IP address |
| Two-factor login | 5 failed attempts per 5 minutes |

Limits are kept in memory, so they reset when the server restarts and are counted separately by each server process.

## Getting started

Requires Python 3.10 or newer.

```powershell
git clone https://github.com/SumanthMithyantha/nexus-os.git
cd nexus-os
py -m pip install -r requirements.txt
```

You also need a MongoDB Atlas cluster. In Atlas, allow your IP address under **Network Access**.

Create a `.env` file in the project folder:

```
GEMINI_API_KEY=your_key_here
MONGODB_URI=your_atlas_connection_string
# Print emails in the terminal (local development only)
MAIL_CONSOLE=1
# Optional:
# MONGODB_DB=nexus_os
# GEMINI_MODEL=gemini-3.5-flash-lite
# SECRET_KEY=a-long-random-string
# APP_URL=http://127.0.0.1:5000
# MAIL_USERNAME=your-gmail-address
# MAIL_APP_PASSWORD=your-gmail-app-password
# GITHUB_USERNAME=your-github-username
# WEATHER_CITY=Mysuru
# WEATHER_LAT=12.29791
# WEATHER_LON=76.63925
```

To send real email, remove `MAIL_CONSOLE` and set `MAIL_USERNAME` and `MAIL_APP_PASSWORD`.

Load the roadmap, projects and resources content once, then start the server:

```powershell
py migrate_content.py
py server.py
```

Then open <http://127.0.0.1:5000> and create an account. The app starts without a Gemini key, but ECHO's AI features won't work until one is set. If `SECRET_KEY` is not set, a random one is generated and saved to `.secret_key`.

Set `FLASK_DEBUG=1` for auto-reload while developing (local use only).

## Deployment (Phase 12, in progress)

The code is prepared for [Render](https://render.com/):

| Setting | Value |
|---|---|
| Build command | `pip install -r requirements.txt` |
| Start command | `gunicorn server:app` |

Set these environment variables in Render:

- `SECRET_KEY` (required; the app will not start on Render without it)
- `MONGODB_URI`
- `GEMINI_API_KEY`
- `APP_URL` (your public `https://` address, used in email links)

Atlas must also allow connections from Render under **Network Access**.

Do not set `MAIL_CONSOLE` online, because reset links would be written to the server logs. Render's free web services [block SMTP ports](https://render.com/changelog/free-web-services-will-no-longer-allow-outbound-traffic-to-smtp-ports), so Gmail sending will not work on the free plan. Use a paid plan or switch to an email provider's HTTP API.

The server logs to the console, which you can read in Render's log view.

## Tests

```powershell
py -m pytest
```

Tests need `MONGODB_URI` and a working Atlas connection. They use the `nexus_os_test` database, which is cleared before every test.

`tests/test_echo_backend.py` is an older standalone script that has not been updated for MongoDB. **Do not run it**, as it could write to your real database.

## Project structure

```
server.py            Flask app: pages, auth, tasks, XP, settings, ECHO routes
analytics.py         Analytics calculations and the /analytics blueprint
analytics_store.py   MongoDB storage for XP, coding sessions, goals and study logs
file_service.py      Reads uploaded text and PDF files for ECHO
github_service.py    GitHub data (profile, repositories, commit activity)
github_routes.py     /api/github/* routes
weather_service.py   Weather and forecast (Open-Meteo)
weather_routes.py    /api/weather route
news_service.py      Tech, AI and security headlines from RSS feeds
news_routes.py       /api/news/<topic> route
quotes_service.py    Daily quote (ZenQuotes with a local fallback)
quotes_routes.py     /api/quote route
db.py                MongoDB connection
rate_limit.py        In-memory rate limiter
mailer.py            Sends email, or prints it in console mode
email_routes.py      Email verification
password_routes.py   Password reset
twofa_routes.py      Two-factor authentication
migrate_*.py         JSON to MongoDB migration scripts
*.json               Seed content for migrate_content.py
pytest.ini           Limits pytest to the tests/ folder
ai/                  ECHO: Gemini client, prompts, command router, memory
templates/           HTML pages (dashboard, analytics, settings, login, signup, password reset, 2FA)
static/              CSS and JavaScript
tests/               Automated tests
```

## Data and privacy

User accounts, settings, tasks, analytics and ECHO memory are stored in MongoDB. `.env` and `.secret_key` are listed in `.gitignore` and never committed. In the app, **Settings > Privacy** lets each user stop saving new chats, clear their saved ECHO conversation, and download their own data.

## Known limitations

- Real email sending has not been confirmed to work yet; local development uses console mode.
- Coding sessions, goals and the study log are shared across users and are not yet scoped per user.
- The GitHub card shows public data only. Without a token, GitHub allows 60 requests per hour per IP address, so answers are cached. The contributions calendar is not included.
- Widget caches live in memory and reset when the server restarts.
- Notifications are in-page messages and a short chime, not browser push notifications.