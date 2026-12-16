// ==========================
// NOTIFICATION SETTINGS (Phase 10.5)
// ==========================

const notify = (() => {
    const defaults = { task_reminders: true, reward_alerts: true, sound: false };
    try {
        return { ...defaults, ...JSON.parse(document.body.dataset.notify || "{}") };
    } catch (e) {
        return defaults;
    }
})();

let audioCtx = null;

// A short, soft chime made in the browser (no audio file needed).
function playChime() {
    try {
        const Ctx = window.AudioContext || window.webkitAudioContext;
        if (!Ctx) return;
        audioCtx = audioCtx || new Ctx();
        const osc = audioCtx.createOscillator();
        const gain = audioCtx.createGain();
        const now = audioCtx.currentTime;
        osc.type = "sine";
        osc.frequency.value = 880;
        gain.gain.setValueAtTime(0.0001, now);
        gain.gain.exponentialRampToValueAtTime(0.12, now + 0.02);
        gain.gain.exponentialRampToValueAtTime(0.0001, now + 0.25);
        osc.connect(gain);
        gain.connect(audioCtx.destination);
        osc.start(now);
        osc.stop(now + 0.3);
    } catch (e) {}
}
// ==========================
// SESSION + STORAGE HELPERS
// ==========================

// Send people back to the login page if their session has expired.
const nativeFetch = window.fetch.bind(window);
window.fetch = async (...args) => {
    const response = await nativeFetch(...args);
    if (response.status === 401) {
        window.location.href = "/login";
    }
    return response;
};

// Notes, chat history and trackers are stored per user, so accounts that share
// a browser don't see each other's data.
const STORE_PREFIX = "nexus:" + (document.body.dataset.user || "guest") + ":";
const localStore = {
    getItem: key => localStorage.getItem(STORE_PREFIX + key),
    setItem: (key, value) => localStorage.setItem(STORE_PREFIX + key, value)
};

// One-time move of data saved by older versions (shared by all accounts) into
// the first account that opens the dashboard.
(function migrateLegacyStorage() {
    try {
        if (localStorage.getItem("nexus:migrated")) return;
        const legacyKeys = ["nexusNotes", "echoHistory"];
        for (let i = 0; i < 10; i++) legacyKeys.push("cyber" + i);
        legacyKeys.forEach(key => {
            const value = localStorage.getItem(key);
            if (value !== null && localStorage.getItem(STORE_PREFIX + key) === null) {
                localStorage.setItem(STORE_PREFIX + key, value);
            }
            localStorage.removeItem(key);
        });
        for (let i = 0; i < 10; i++) localStorage.removeItem("habit" + i);
        localStorage.setItem("nexus:migrated", "1");
    } catch (e) {}
})();

// Habits and goals reset every day.
const todayKey = new Date().toLocaleDateString("en-CA");

function loadDaily(name, count) {
    try {
        const saved = JSON.parse(localStore.getItem(name) || "null");
        if (saved && saved.date === todayKey && Array.isArray(saved.checked)) {
            return saved.checked;
        }
    } catch (e) {}
    return new Array(count).fill(false);
}

function saveDaily(name, checks) {
    localStore.setItem(name, JSON.stringify({
        date: todayKey,
        checked: Array.from(checks).map(c => c.checked)
    }));
}

// Rewards are decided by the server: one claim per day.
async function claimReward(url) {
    const response = await fetch(url, { method: "POST" });
    const data = await response.json();
    if (!data.already_claimed && data.awarded) {
        showToast(data.message, "reward");
    }
    loadXP();
    loadAchievements();
    loadBadges();
    return data;
}

// ==========================
// UI HELPERS
// ==========================
function escapeHtml(value) {
    return String(value).replace(/[&<>"']/g, c => ({
        "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
    }[c]));
}

function showToast(message, type = "info") {
    if (type === "reward" && !notify.reward_alerts) return;
    if (type === "reward" && notify.sound) playChime();
    if (!message) return;
    const region = document.getElementById("toast-region");
    if (!region) return;
    const toast = document.createElement("div");
    toast.className = "toast";
    toast.dataset.type = type;
    toast.textContent = message;
    region.appendChild(toast);
    setTimeout(() => {
        toast.classList.add("out");
        toast.addEventListener("animationend", () => toast.remove(), { once: true });
    }, 2800);
}

// ==========================
// GLOBAL STATE
// ==========================

// ==========================
// LIVE CLOCK
// ==========================

const liveTime = document.getElementById("live-clock");

if (liveTime) {
    function updateClock() {
        const now = new Date();
        liveTime.textContent = now.toLocaleTimeString();
    }

    setInterval(updateClock, 1000);
    updateClock();
}

// ==========================
// THEME TOGGLE
// ==========================

const themeToggle = document.getElementById("theme-toggle");

if (themeToggle) {
    themeToggle.addEventListener("click", () => {
        const light = document.body.classList.toggle("light-mode");
        themeToggle.setAttribute("aria-pressed", String(light));
        try { localStorage.setItem("nexus-theme", light ? "light" : "dark"); } catch (e) {}
        if (themeToggle) {
    themeToggle.addEventListener("click", () => {
        const light = document.body.classList.toggle("light-mode");
        themeToggle.setAttribute("aria-pressed", String(light));
        try { localStorage.setItem("nexus-theme", light ? "light" : "dark"); } catch (e) {}
        fetch("/api/settings", {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ appearance: { theme: light ? "light" : "dark" } }),
        }).catch(() => {});
    });
}
    });
}

// ==========================
// XP SYSTEM (BACKEND)
// ==========================

const xpText = document.getElementById("xp-text");
const levelText = document.getElementById("level-text");
const xpFill = document.getElementById("xp-fill");

async function loadXP() {

    const response = await fetch("/api/xp");

    const data = await response.json();
    if (data.error) return;
    const xp = data.xp;

    const level = data.level;

    levelText.textContent = `Level ${level}`;
    if (window.__nexusLevel && level > window.__nexusLevel) {
        levelText.classList.remove("level-up");
        void levelText.offsetWidth;
        levelText.classList.add("level-up");
        showToast(`Level ${level} reached`, "reward");
    }
    window.__nexusLevel = level;

    // Current level starts at
    const levelStart = (level - 1) * 100;

    // Current level ends at
    const levelEnd = level * 100;

    xpText.textContent = `${xp} / ${levelEnd} XP`;

    // Progress within current level
    const currentXP = xp - levelStart;

    const percent = (currentXP / 100) * 100;

animateProgressBar(xpFill, percent);
    syncRewardUI(data.rewards);
}


// ==========================
// ACHIEVEMENTS
// ==========================

async function loadAchievements() {

    const response = await fetch("/api/xp");

    const data = await response.json();

    const achievementList =
    document.getElementById("achievement-list");

    if (!data.achievements) return;
    achievementList.innerHTML = "";
    data.achievements.forEach(item => {

        const li = document.createElement("li");

        li.textContent = item;

        achievementList.appendChild(li);

    });

}


// ==========================
// NOTES SYSTEM
// ==========================

const notesInput = document.getElementById("notes-input");

if (notesInput) {
    notesInput.value = localStore.getItem("nexusNotes") || "";

    notesInput.addEventListener("input", () => {
        localStore.setItem("nexusNotes", notesInput.value);
    });
}

// ==========================
// TODO SYSTEM
// ==========================

const todoInput = document.getElementById("todo-input");
const addTaskBtn = document.getElementById("add-task-btn");
const taskList = document.getElementById("task-list");

async function loadTasks() {
    const response = await fetch("/api/tasks");
    const tasks = await response.json();

    taskList.innerHTML = "";

    tasks.forEach((task, index) => {
        const li = document.createElement("li");

        li.classList.add("task-item");

        if (task.completed) {
            li.classList.add("completed");
        }

        li.innerHTML = `
            <button class="check-btn" aria-label="Mark as done" ${task.completed ? "disabled" : ""} onclick="completeTask(${index})"><svg class="i" aria-hidden="true"><use href="#i-check"/></svg></button>
            <span class="task-text">${escapeHtml(task.text)}</span>
            <button class="icon-btn delete-btn" aria-label="Delete task" onclick="deleteTask(${index})"><svg class="i" aria-hidden="true"><use href="#i-trash"/></svg></button>
        `;

        taskList.appendChild(li);
    });
}

async function addTask() {
    const task = todoInput.value.trim();
    if (!task) return;

    await fetch("/api/tasks", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ task })
    });

    todoInput.value = "";

    await loadTasks();
    const newest = taskList.lastElementChild;
    if (newest) newest.classList.add("enter");
    loadXP();
    loadAchievements();
}

async function completeTask(index) {
    const row = taskList.children[index];
    if (row) row.classList.add("completed");
    const response = await fetch(`/api/tasks/${index}`, { method: "PUT" });
    const data = await response.json().catch(() => ({}));
    if (data.awarded) showToast(`Task done. +${data.awarded} XP`, "reward");
    loadTasks();
    loadXP();
    loadAchievements();
    loadBadges();
}

async function deleteTask(index) {
    const row = taskList.children[index];
    if (row) {
        row.classList.add("leaving");
        await new Promise(resolve => setTimeout(resolve, 180));
    }
    await fetch(`/api/tasks/${index}`, { method: "DELETE" });
    loadTasks();
}

if (addTaskBtn) {
    addTaskBtn.addEventListener("click", addTask);
}

// ==========================
// DEVELOPER HUB
// ==========================

async function loadDeveloper() {
    const response = await fetch("/api/developer");
    const skills = await response.json();

    const developerList = document.getElementById("developer-list");
    developerList.innerHTML = "";

    skills.forEach(skill => {
        const div = document.createElement("div");

        div.className = "skill";

        div.innerHTML = `
            <div class="skill-name">
                <span>${escapeHtml(skill.skill)}</span>
                <span>${skill.progress}%</span>
            </div>

            <div class="skill-bar">
                <div class="skill-fill" style="width:${skill.progress}%"></div>
            </div>
        `;

        developerList.appendChild(div);
    });
}

// =========================
// LEARNING ROADMAP
// =========================

async function loadRoadmap() {

    const response = await fetch("/api/roadmap");

    const roadmap = await response.json();

    const roadmapList =
        document.getElementById("roadmap-list");

    roadmapList.innerHTML = "";

    roadmap.forEach(section => {

        const sectionDiv = document.createElement("div");

        sectionDiv.className = "roadmap-section";

        sectionDiv.innerHTML = `
            <h4>${escapeHtml(section.category)}</h4>
        `;

        section.topics.forEach(topic => {

            const topicDiv = document.createElement("div");

            topicDiv.className = "roadmap-topic";

            const state = topic.status === "Completed" ? "done"
                : topic.status === "In Progress" ? "progress" : "todo";
            const label = state === "done" ? "Done"
                : state === "progress" ? "In progress" : "Planned";
            topicDiv.innerHTML = `
                <span class="status-dot" data-state="${state}"></span>
                <span class="topic-name">${escapeHtml(topic.name)}</span>
                <span class="topic-state">${label}</span>
            `;

            sectionDiv.appendChild(topicDiv);

        });

        roadmapList.appendChild(sectionDiv);

    });

}

// =========================
// CODING RESOURCES
// =========================

async function loadResources() {

    const response = await fetch("/api/resources");

    const resources = await response.json();

    const resourcesList =
        document.getElementById("resources-list");

    resourcesList.innerHTML = "";

    resources.forEach(resource => {

        const a = document.createElement("a");

        a.className = "resource-item";

        a.href = resource.url;

        a.target = "_blank";
        a.rel = "noopener noreferrer";

        a.innerHTML = `
            <span class="res-icon">${resource.icon}</span>
            <span class="res-name">${escapeHtml(resource.name)}</span>
            <svg class="i res-go" aria-hidden="true"><use href="#i-external"/></svg>
        `;

        resourcesList.appendChild(a);

    });

}
// =========================
// PROJECT TRACKER
// =========================

async function loadProjects() {

    const response = await fetch("/api/projects");

    const projects = await response.json();

    const projectList =
        document.getElementById("project-list");

    projectList.innerHTML = "";

    projects.forEach(project => {

        const div = document.createElement("div");

        div.className = "project";

        div.innerHTML = `

            <div class="project-name">

                <span>${escapeHtml(project.name)}</span>

                <span>${project.progress}%</span>

            </div>

            <div class="project-bar">

                <div
                    class="project-fill"
                    style="width:${project.progress}%"
                ></div>

            </div>

        `;

        projectList.appendChild(div);

    });

}
// ==========================
// GITHUB PROGRESS (live data from /api/github/*)
// ==========================

async function loadGithub() {

    const githubInfo = document.getElementById("github-info");
    if (!githubInfo) return;

    try {

        const [profileRes, reposRes, activityRes] = await Promise.all([
            fetch("/api/github/profile"),
            fetch("/api/github/repos"),
            fetch("/api/github/activity")
        ]);

        const profile = await profileRes.json();
        const repos = await reposRes.json();
        const activity = await activityRes.json();

        // Any of the three can come back as {"error": "..."}.
        const failed = [profile, repos, activity].find(d => d && d.error);
        if (failed) throw new Error(failed.error);

        const days = activity.days;
        const most = Math.max(1, ...days.map(d => d.commits));

        const bars = days.map(d => {
            const height = d.commits === 0 ? 4 : Math.max(10, (d.commits / most) * 100);
            const label = `${d.date}: ${d.commits} commit${d.commits === 1 ? "" : "s"}`;
            return `<div class="gh-bar${d.commits === 0 ? " empty" : ""}"
                         style="height:${height}%" title="${escapeHtml(label)}"></div>`;
        }).join("");

        const latest = repos[0];
        const latestHtml = latest ? `
            <div class="gh-repo">
                <a href="${escapeHtml(latest.url)}" target="_blank" rel="noopener noreferrer">
                    ${escapeHtml(latest.name)}
                </a>
                <span class="gh-repo-lang">${escapeHtml(latest.language || "")}</span>
                <p>${escapeHtml(latest.description || "No description yet.")}</p>
            </div>` : "";

        githubInfo.innerHTML = `
            <div class="gh-profile">
                <img class="gh-avatar" src="${escapeHtml(profile.avatar_url)}" alt="" width="40" height="40">
                <a href="${escapeHtml(profile.profile_url)}" target="_blank" rel="noopener noreferrer">
                    @${escapeHtml(profile.username)}
                </a>
            </div>
            <dl class="stat-list">
                <div class="stat"><dt>Repositories</dt><dd>${profile.public_repos}</dd></div>
                <div class="stat"><dt>Followers</dt><dd>${profile.followers}</dd></div>
                <div class="stat"><dt>Commits (14 days)</dt><dd>${activity.total}</dd></div>
            </dl>
            <div class="gh-chart" role="img" aria-label="Commits per day, last 14 days">${bars}</div>
            <p class="gh-chart-label">Commits per day, last 14 days</p>
            ${latestHtml}
        `;

    } catch (error) {

        console.error("GitHub card error:", error);
        githubInfo.innerHTML =
            `<p class="gh-error">${escapeHtml(error.message || "Couldn't load GitHub data.")}</p>`;

    }

}

// ==========================
// WEATHER (live data from /api/weather)
// ==========================

async function loadWeather() {

    const weatherInfo = document.getElementById("weather-info");
    if (!weatherInfo) return;

    try {

        const response = await fetch("/api/weather");
        const weather = await response.json();

        if (weather.error) throw new Error(weather.error);

        const forecast = weather.forecast.map(day => {
            const name = new Date(day.date + "T00:00:00")
                .toLocaleDateString(undefined, { weekday: "short" });
            return `
                <div class="wx-day" title="${escapeHtml(day.condition)}">
                    <span class="wx-day-name">${escapeHtml(name)}</span>
                    <span class="wx-day-max">${Math.round(day.max)}°</span>
                    <span class="wx-day-min">${Math.round(day.min)}°</span>
                </div>`;
        }).join("");

        weatherInfo.innerHTML = `
            <div class="wx-now">
                <span class="wx-temp">${Math.round(weather.temperature)}°C</span>
                <span class="wx-cond">${escapeHtml(weather.condition)}</span>
            </div>
            <p class="wx-city">${escapeHtml(weather.city)}</p>
            <dl class="stat-list">
                <div class="stat"><dt>Humidity</dt><dd>${weather.humidity}%</dd></div>
                <div class="stat"><dt>Wind</dt><dd>${weather.wind} km/h</dd></div>
            </dl>
            <div class="wx-forecast">${forecast}</div>
        `;

    } catch (error) {

        console.error("Weather card error:", error);
        weatherInfo.innerHTML =
            `<p class="wx-error">${escapeHtml(error.message || "Couldn't load the weather.")}</p>`;

    }

}

// ==========================
// NEWS (live headlines from /api/news/<topic>)
// ==========================

function timeAgo(isoDate) {
    if (!isoDate) return "";
    const minutes = Math.round((Date.now() - new Date(isoDate).getTime()) / 60000);
    if (isNaN(minutes) || minutes < 0) return "";
    if (minutes < 60) return `${Math.max(minutes, 1)} min ago`;
    const hours = Math.round(minutes / 60);
    if (hours < 24) return `${hours} h ago`;
    return `${Math.round(hours / 24)} d ago`;
}

async function loadNews(topic) {

    const list = document.getElementById("news-list");
    if (!list) return;

    list.innerHTML = `<p class="news-loading">Loading headlines…</p>`;

    try {

        const response = await fetch("/api/news/" + encodeURIComponent(topic));
        const stories = await response.json();

        if (stories.error) throw new Error(stories.error);

        list.innerHTML = stories.map(story => `
            <a class="news-item" href="${escapeHtml(story.url)}" target="_blank" rel="noopener noreferrer">
                <span class="news-title">${escapeHtml(story.title)}</span>
                <span class="news-meta">${escapeHtml(story.source)} · ${escapeHtml(timeAgo(story.published))}</span>
            </a>
        `).join("");

    } catch (error) {

        console.error("News card error:", error);
        list.innerHTML =
            `<p class="news-error">${escapeHtml(error.message || "Couldn't load the news.")}</p>`;

    }

}

document.querySelectorAll(".news-tab").forEach(tab => {
    tab.addEventListener("click", () => {
        document.querySelectorAll(".news-tab").forEach(t => {
            const active = t === tab;
            t.classList.toggle("active", active);
            t.setAttribute("aria-selected", String(active));
        });
        loadNews(tab.dataset.topic);
    });
});

// ==========================
// DAILY MOTIVATION (live quote from /api/quote)
// ==========================

async function loadQuote() {

    const quoteInfo = document.getElementById("quote-info");
    if (!quoteInfo) return;

    try {

        const response = await fetch("/api/quote");
        const data = await response.json();

        if (data.error) throw new Error(data.error);

        // ZenQuotes asks apps that use it to credit them.
        const credit = data.source === "ZenQuotes"
            ? `<p class="quote-credit">Quotes by <a href="https://zenquotes.io/" target="_blank" rel="noopener noreferrer">ZenQuotes</a></p>`
            : "";

        quoteInfo.innerHTML = `
            <blockquote class="quote-text">“${escapeHtml(data.quote)}”</blockquote>
            <p class="quote-author">— ${escapeHtml(data.author)}</p>
            ${credit}
        `;

    } catch (error) {

        console.error("Quote card error:", error);
        quoteInfo.innerHTML =
            `<p class="quote-error">${escapeHtml(error.message || "Couldn’t load today’s quote.")}</p>`;

    }

}
// ==========================
// ECHO CHAT
// ==========================

const sendBtn = document.getElementById("send-btn");
const voiceBtn = document.getElementById("voice-btn");
let echoInput = document.getElementById("echo-input");
const chatMessages = document.getElementById("chat-messages");
const clearChatBtn = document.getElementById("clear-chat-btn");

let chatHistory = [];

// Code needs multiple lines, and a single-line <input> flattens pasted code.
// If #echo-input is an <input>, swap it for a <textarea> that grows as you type.
// Set this to false to keep your original <input>.
const ECHO_USE_TEXTAREA = true;

function upgradeEchoInput() {

    if (!ECHO_USE_TEXTAREA || !echoInput || echoInput.tagName !== "INPUT") return;

    const old = echoInput;
    const look = getComputedStyle(old);
    const area = document.createElement("textarea");

    area.id = old.id;
    area.className = old.className;
    area.placeholder = old.placeholder;
    area.rows = 1;
    area.autocomplete = "off";
    area.setAttribute("aria-label", old.getAttribute("aria-label") || "Message ECHO");
    area.style.cssText = old.style.cssText;
    area.style.resize = "none";
    area.style.overflowY = "auto";
    area.style.fontFamily = look.fontFamily;
    area.style.fontSize = look.fontSize;
    area.style.lineHeight = look.lineHeight;
    area.style.color = look.color;

    old.replaceWith(area);
    echoInput = area;

}

function echoAutoGrow() {

    if (!echoInput || echoInput.tagName !== "TEXTAREA") return;

    echoInput.style.height = "auto";
    echoInput.style.height = Math.min(echoInput.scrollHeight, 160) + "px";

}

upgradeEchoInput();

// Keep these in sync with server.py (MAX_CHAT_LENGTH) and ai/features.py (MAX_INPUT_CHARS).
const ECHO_CHAT_MAX = 2000;
const ECHO_TOOL_MAX = 8000;
const ECHO_TOPIC_MAX = 100;   // matches MAX_TOPIC_LENGTH in server.py

// Browser copy of the conversation. The server only keeps the last 20 messages,
// so there is no reason to let this grow forever.
const ECHO_LOCAL_HISTORY_MAX = 100;

// Slash commands: "/explain <code>" runs a one-shot AI tool instead of normal chat.
const ECHO_COMMANDS = {
    "/explain": { mode: "explain_code", label: "Explain code" },
    "/debug": { mode: "debug_code", label: "Debug code" },
    "/refactor": { mode: "refactor_code", label: "Refactor code" },
    "/generate": { mode: "generate_code", label: "Generate code" },
    "/summarize": { mode: "summarize_notes", label: "Summarize notes" },
    "/study": { mode: "study_help", label: "Study help" }
};

const ECHO_HELP_TEXT =
    "ECHO tools. Start a message with a command:\n" +
    "- `/explain` your code: explain what it does\n" +
    "- `/debug` your code and error: find the bug\n" +
    "- `/refactor` your code: clean it up\n" +
    "- `/generate` what you want: write code\n" +
    "- `/summarize` your notes: short summary\n" +
    "- `/study` a topic: learn it step by step. Use `/study topic | question` to name the topic ECHO saves to your learning progress";


// --------------------------
// Save / Load Chat History
// --------------------------

function saveChatHistory() {
    if (chatHistory.length > ECHO_LOCAL_HISTORY_MAX) {
        chatHistory = chatHistory.slice(-ECHO_LOCAL_HISTORY_MAX);
    }

    try {
        localStore.setItem("echoHistory", JSON.stringify(chatHistory));
    } catch (error) {
        console.error("Could not save chat history:", error);
    }
}

window.addEventListener("load", loadChatHistory);

// The server's memory is the source of truth. The copy in localStorage is only a
// cache, used to show the conversation if the server can't be reached.
async function loadChatHistory() {

    let history = null;

    try {

        const response = await fetch("/api/chat/history", { cache: "no-store" });

        if (response.ok) {

            const data = await response.json();

            if (Array.isArray(data.history)) {
                history = data.history;
            }

        }

    } catch (error) {

        console.error("Could not load chat history from the server:", error);

    }

    if (history === null) {

        try {
            history = JSON.parse(localStore.getItem("echoHistory"));
        } catch (error) {
            history = null;
        }

    }

    if (!Array.isArray(history)) return;

    chatHistory = history
        .filter(chat => chat && typeof chat.message === "string" &&
                        (chat.sender === "user" || chat.sender === "echo"))
        .slice(-ECHO_LOCAL_HISTORY_MAX);

    // Refresh the cache so it matches what the server has.
    saveChatHistory();

    chatMessages.innerHTML = "";

    chatHistory.forEach(chat => {

        addMessage(chat.message, chat.sender);

    });

}

// --------------------------
// Clear Chat History
// --------------------------

let echoClearing = false;

async function clearChatHistory() {

    // Don't clear while a reply is on its way: it would reappear after the clear.
    if (echoBusy) {
        showToast("ECHO is still replying. Try again in a moment.", "error");
        return;
    }

    if (echoClearing) return;

    echoClearing = true;
    if (clearChatBtn) clearChatBtn.disabled = true;

    try {

        const response = await fetch("/api/chat/clear", {
            method: "POST"
        });

        if (!response.ok) {
            throw new Error("Could not clear conversation.");
        }

        // The server confirmed, so clear the browser copy too.
        chatHistory = [];

        // Remove saved browser history.
        saveChatHistory();

        // Remove messages from the chat window.
        chatMessages.innerHTML = "";

        // Show a fresh welcome message.
        addMessage(
            "History cleared. What would you like to work on next?",
            "echo"
        );

        showToast("Conversation cleared. Your preferences and learning progress are kept.", "success");

    } catch (error) {

        // Nothing was cleared on the server, so keep the chat window as it is.
        console.error("Clear chat error:", error);

        showToast("Unable to clear chat history.", "error");

    } finally {

        echoClearing = false;
        if (clearChatBtn) clearChatBtn.disabled = false;

    }

}

if (clearChatBtn) {
    clearChatBtn.addEventListener("click", () => {

        const confirmed = confirm(
            "Are you sure you want to clear your ECHO conversation?"
        );

        if (confirmed) {
            clearChatHistory();
        }

    });
}

// --------------------------
// Rich message rendering
// (builds DOM nodes with textContent only, never innerHTML, so AI output
//  can't inject markup into the page)
// --------------------------

function installEchoStyles() {
    if (document.getElementById("echo-rich-styles")) return;

    const style = document.createElement("style");
    style.id = "echo-rich-styles";
    style.textContent = `
        .echo-message .echo-line { margin: 2px 0; }
        .echo-message .echo-inline {
            background: rgba(127,127,127,.2); padding: 1px 5px; border-radius: 5px;
            font-family: ui-monospace, Consolas, monospace; font-size: .9em;
        }
        .echo-message .echo-code {
            margin: 6px 0; border-radius: 8px; overflow: hidden;
            background: rgba(0,0,0,.28); border: 1px solid rgba(127,127,127,.35);
        }
        .echo-message .echo-code-head {
            display: flex; justify-content: space-between; align-items: center;
            padding: 3px 8px; font-size: 12px; background: rgba(127,127,127,.18);
        }
        .echo-message .echo-copy {
            background: none; color: inherit; cursor: pointer; font-size: 12px;
            border: 1px solid rgba(127,127,127,.5); border-radius: 6px; padding: 1px 8px;
        }
        .echo-message .echo-code pre {
            margin: 0; padding: 8px; overflow-x: auto; white-space: pre;
            font: 12.5px/1.4 ui-monospace, Consolas, monospace;
        }
    `;
    document.head.appendChild(style);
}

installEchoStyles();

function echoMakeEl(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
}

async function echoCopyText(text) {
    try {
        await navigator.clipboard.writeText(text);
        return true;
    } catch (error) {
        const area = echoMakeEl("textarea");
        area.value = text;
        area.style.position = "fixed";
        area.style.opacity = "0";
        document.body.appendChild(area);
        area.select();
        let done = false;
        try { done = document.execCommand("copy"); } catch (e) {}
        area.remove();
        return done;
    }
}

function echoRenderInline(text, parent) {
    text.split(/(`[^`\n]+`|\*\*[^*\n]+\*\*)/g).forEach(part => {
        if (!part) return;
        if (part.length > 2 && part[0] === "`" && part[part.length - 1] === "`") {
            parent.appendChild(echoMakeEl("code", "echo-inline", part.slice(1, -1)));
        } else if (part.length > 4 && part.startsWith("**") && part.endsWith("**")) {
            parent.appendChild(echoMakeEl("strong", "", part.slice(2, -2)));
        } else {
            parent.appendChild(document.createTextNode(part));
        }
    });
}

function echoRenderText(text, parent) {
    text.split("\n").forEach(line => {
        if (!line.trim()) return;

        const row = echoMakeEl("div", "echo-line");
        const heading = line.match(/^#{1,4}\s+(.*)$/);
        const bullet = line.match(/^\s*[-*]\s+(.*)$/);
        const numbered = line.match(/^\s*(\d+)[.)]\s+(.*)$/);

        if (heading) {
            const strong = echoMakeEl("strong");
            echoRenderInline(heading[1], strong);
            row.appendChild(strong);
        } else if (bullet) {
            row.appendChild(document.createTextNode("\u2022 "));
            echoRenderInline(bullet[1], row);
        } else if (numbered) {
            row.appendChild(document.createTextNode(numbered[1] + ". "));
            echoRenderInline(numbered[2], row);
        } else {
            echoRenderInline(line, row);
        }

        parent.appendChild(row);
    });
}

function echoRenderCode(lang, code, parent) {
    const wrap = echoMakeEl("div", "echo-code");
    const head = echoMakeEl("div", "echo-code-head");
    head.appendChild(echoMakeEl("span", "", lang || "code"));

    const btn = echoMakeEl("button", "echo-copy", "Copy");
    btn.type = "button";
    btn.addEventListener("click", async () => {
        const ok = await echoCopyText(code);
        btn.textContent = ok ? "Copied!" : "Copy failed";
        setTimeout(() => { btn.textContent = "Copy"; }, 1500);
    });
    head.appendChild(btn);

    const pre = echoMakeEl("pre");
    pre.appendChild(echoMakeEl("code", "", code));

    wrap.appendChild(head);
    wrap.appendChild(pre);
    parent.appendChild(wrap);
}

function echoRenderRich(text, parent) {
    const fence = /```([\w+#-]*)[ \t]*\n?([\s\S]*?)```/g;
    let last = 0;
    let match;

    while ((match = fence.exec(text)) !== null) {
        echoRenderText(text.slice(last, match.index), parent);
        echoRenderCode(match[1], match[2].replace(/\n$/, ""), parent);
        last = match.index + match[0].length;
    }

    echoRenderText(text.slice(last), parent);
}

// --------------------------
// Display Message
// --------------------------

function addMessage(message, sender) {

    const div = document.createElement("div");

    if (sender === "user") {
        div.textContent = message;
        div.className = "user-message";
    } else {
        div.className = "echo-message";
        echoRenderRich(String(message), div);
    }

    chatMessages.appendChild(div);

    chatMessages.scrollTop =
        chatMessages.scrollHeight;

}

// --------------------------
// Server request helper
// --------------------------

// Returns { ok, text }. Never throws. A 401 is handled globally by the
// fetch wrapper at the top of this file (it sends people to /login).
async function echoRequest(url, body) {

    try {

        const response = await fetch(url, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body)
        });

        let data = {};

        try {
            data = await response.json();
        } catch (error) {
            // Not JSON (for example a server error page).
        }

        if (response.ok && data.response) {
            return { ok: true, text: data.response };
        }

        return {
            ok: false,
            text: data.error || data.response ||
                (response.ok
                    ? "ECHO didn’t send a reply. Try again."
                    : `Something went wrong (${response.status}). Try again.`)
        };

    } catch (error) {

        console.error(error);

        return {
            ok: false,
            text: "I couldn’t reach the server. Check your connection and try again."
        };

    }

}

// --------------------------
// Slash commands
// --------------------------

// The topic ECHO saves to learning progress for /study.
// "/study loops | how do for loops work?"  -> topic "loops"
// "/study Python decorators"                -> topic "Python decorators" (first line)
function deriveStudyTopic(text) {

    const bar = text.indexOf("|");

    let topic = bar > 0 ? text.slice(0, bar) : text.split("\n")[0];

    topic = topic.replace(/\s+/g, " ").trim().replace(/[?.!:;,\s]+$/, "");

    if (topic.length > ECHO_TOPIC_MAX) {
        topic = topic.slice(0, ECHO_TOPIC_MAX);

        // Cut at a word boundary when there is one.
        const lastSpace = topic.lastIndexOf(" ");
        if (lastSpace > 40) topic = topic.slice(0, lastSpace);

        topic = topic.trim();
    }

    return topic;

}

// Returns null for normal chat, otherwise { help: true } or { mode, text }.
function parseEchoCommand(message) {

    if (!message.startsWith("/")) return null;

    const firstSpace = message.search(/\s/);
    const name = (firstSpace === -1 ? message : message.slice(0, firstSpace)).toLowerCase();
    const rest = firstSpace === -1 ? "" : message.slice(firstSpace).trim();

    if (name === "/help") return { help: true };

    const command = ECHO_COMMANDS[name];

    // Unknown "/something" is sent as normal chat (for example a file path).
    if (!command) return null;

    if (!rest) return { help: true, missing: command.label };

    return {
        mode: command.mode,
        text: rest,
        label: command.label,
        topic: command.mode === "study_help" ? deriveStudyTopic(rest) : ""
    };

}

// --------------------------
// Send Message
// --------------------------

let echoBusy = false;


// ==========================
// ECHO FILE UPLOAD (Phase 8)
// ==========================

const fileInput = document.getElementById("echo-file");
const fileBtn = document.getElementById("file-btn");

// Code files are explained; notes and PDFs are summarized.
// Keep in sync with CODE_EXTENSIONS in server.py.
const ECHO_CODE_EXTENSIONS = ["py", "js", "html", "css", "json"];

// sendMessage() checks this flag, so keep the declaration.
let echoFileBusy = false;

async function analyzeFile(file) {

    const extension = file.name.split(".").pop().toLowerCase();
    const action = ECHO_CODE_EXTENSIONS.includes(extension) ? "explain" : "summarize";
    const verb = action === "explain" ? "Explain" : "Summarize";

    echoBusy = true;
    echoFileBusy = true;
    if (sendBtn) sendBtn.disabled = true;
    if (fileBtn) fileBtn.disabled = true;

    let typing = null;

    try {

        addMessage(`${verb} file: ${file.name}`, "user");

        typing = document.createElement("div");
        typing.className = "echo-message typing";
        typing.setAttribute("aria-label", "ECHO is typing");
        typing.innerHTML = "<span></span><span></span><span></span>";
        chatMessages.appendChild(typing);
        chatMessages.scrollTop = chatMessages.scrollHeight;

        const formData = new FormData();
        formData.append("file", file);
        formData.append("action", action);

        let ok = false;
        let text = "";
        let truncated = false;

        try {

            const response = await fetch("/api/files/analyze", {
                method: "POST",
                body: formData
            });

            let data = {};

            try {
                data = await response.json();
            } catch (error) {
                // Not JSON (for example a server error page).
            }

            if (response.ok && data.response) {
                ok = true;
                text = data.response;
                truncated = Boolean(data.truncated);
            } else {
                text = data.error || `Something went wrong (${response.status}). Try again.`;
            }

        } catch (error) {

            console.error("File analyze error:", error);
            text = "I couldn’t reach the server. Check your connection and try again.";

        }

        typing.remove();
        typing = null;

        addMessage(text, "echo");

        if (ok) {

            if (truncated) {
                showToast("Only the first part of this file was analyzed. It is longer than ECHO’s limit.", "info");
            }

            chatHistory.push({ sender: "user", message: `${verb} file: ${file.name}` });
            chatHistory.push({ sender: "echo", message: text });
            saveChatHistory();

        }

    } finally {

        if (typing) typing.remove();

        echoBusy = false;
        echoFileBusy = false;
        if (sendBtn) sendBtn.disabled = false;
        if (fileBtn) fileBtn.disabled = false;

    }

}

if (fileBtn && fileInput) {

    fileBtn.addEventListener("click", () => {
        if (!echoBusy && !echoFileBusy) {
            fileInput.click();
        }
    });

    fileInput.addEventListener("change", () => {

        const file = fileInput.files[0];
        fileInput.value = "";   // lets you pick the same file again later

        if (!file || echoBusy || echoFileBusy) return;

        analyzeFile(file);

    });

}


// sendMessage() reads the chat box. A button can instead pass the text to send
// and a short label to show in the chat (so a whole note isn't pasted into the chat window).
async function sendMessage(forcedText, shownLabel) {

    if (echoBusy || echoFileBusy) return;

    const fromButton = typeof forcedText === "string";

    const message = (fromButton ? forcedText : echoInput.value).trim();

    if (!message) return;

    const shown = (fromButton && typeof shownLabel === "string") ? shownLabel : message;

    const command = parseEchoCommand(message);

    // "/help", or a command with nothing after it: show usage, don't call the server.
    if (command && command.help) {
        if (!fromButton) {
            echoInput.value = "";
            echoAutoGrow();
        }
        addMessage(shown, "user");
        addMessage(
            command.missing
                ? `Add something after the command, for example: ${message} ...\n\n${ECHO_HELP_TEXT}`
                : ECHO_HELP_TEXT,
            "echo"
        );
        return;
    }

    // Check length here so an over-long message isn't sent (or saved) at all.
    const payload = command ? command.text : message;
    const limit = command ? ECHO_TOOL_MAX : ECHO_CHAT_MAX;

    if (payload.length > limit) {
        showToast(
            `Too long: ${payload.length} / ${limit} characters. Please shorten it.`,
            "error"
        );
        return;
    }

    echoBusy = true;
    if (sendBtn) sendBtn.disabled = true;

    let typing = null;

    try {

        // Show user message
        addMessage(shown, "user");

        if (!fromButton) {
            echoInput.value = "";
            echoAutoGrow();
        }

        // Typing animation

        typing =
            document.createElement("div");

        typing.className = "echo-message typing";
        typing.setAttribute("aria-label", "ECHO is typing");
        typing.innerHTML = "<span></span><span></span><span></span>";

        chatMessages.appendChild(typing);

        chatMessages.scrollTop =
            chatMessages.scrollHeight;

        const started = Date.now();

        let result;

        if (command) {

            const body = { text: command.text };

            // Study help saves this topic to the user's learning progress.
            if (command.topic) body.topic = command.topic;

            // A button can ask for a short label (not the whole note) in the saved history.
            if (shown !== message) body.label = shown;

            result = await echoRequest("/api/ai/" + command.mode, body);

        } else {

            result = await echoRequest("/api/chat", { message: message });

        }

        // Keep the typing animation visible for at least 0.8s so replies don't pop in abruptly.
        const wait = 800 - (Date.now() - started);
        if (wait > 0) {
            await new Promise(resolve => setTimeout(resolve, wait));
        }

        typing.remove();
        typing = null;

        addMessage(result.text, "echo");

        // Only successful exchanges are saved.
        if (result.ok) {
            if (command && command.topic) {
                showToast("Learning progress saved: " + command.topic, "success");
            }

            chatHistory.push({ sender: "user", message: shown });
            chatHistory.push({ sender: "echo", message: result.text });
            saveChatHistory();
        }

        // Refresh dashboard widgets when ECHO changes tasks.
        const isTaskCommand =
    /^(add|new)\s+(a\s+)?task\b|^(done|complete|finish)\b|^(delete|remove)\s+(a\s+)?task\b|^(show|list|what|what's|whats)\b.*\b(tasks|goals)\b/i
        .test(message.trim());

        if (result.ok && !command && isTaskCommand) {
            try {
                await loadTasks();
                await loadXP();
                await loadAchievements();
                await loadBadges();
            } catch (error) {
                console.error("Dashboard refresh failed:", error);
            }
        }

    } catch (error) {

        console.error("ECHO message error:", error);

        showToast(
            "Something went wrong while sending your message. Please try again.",
            "error"
        );

    } finally {

        if (typing) typing.remove();

        echoBusy = false;
        if (sendBtn) sendBtn.disabled = false;
        if (echoInput) echoInput.focus();

    }

}

// --------------------------
// Events
// --------------------------

if (sendBtn) {

    sendBtn.addEventListener(
        "click",
        sendMessage
    );

}

if (echoInput) {

    echoInput.addEventListener("input", echoAutoGrow);

    echoInput.addEventListener(
        "keydown",
        function (e) {

            // Enter sends. Shift+Enter adds a new line (if the box is a textarea).
            // isComposing avoids sending while an input method is still picking characters.
            if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {

                e.preventDefault();

                sendMessage();

            }

        }
    );

}
// --------------------------
// Tools toolbar (one-click buttons for the AI tools)
// --------------------------

function installEchoToolbar() {

    if (!chatMessages || !echoInput || document.getElementById("echo-toolbar")) return;

    const style = document.createElement("style");
    style.textContent = `
        .echo-toolbar { display: flex; flex-wrap: wrap; gap: 6px; margin: 8px 0; }
        .echo-chip {
            background: none; color: inherit; cursor: pointer; font: inherit; font-size: 12.5px;
            border: 1px solid rgba(127,127,127,.5); border-radius: 999px; padding: 3px 11px;
        }
        .echo-chip:hover { background: rgba(127,127,127,.18); }
    `;
    document.head.appendChild(style);

    const bar = echoMakeEl("div", "echo-toolbar");
    bar.id = "echo-toolbar";
    bar.setAttribute("role", "toolbar");
    bar.setAttribute("aria-label", "ECHO tools");

    Object.keys(ECHO_COMMANDS).forEach(name => {

        const chip = echoMakeEl("button", "echo-chip", ECHO_COMMANDS[name].label);
        chip.type = "button";
        chip.title = name + " ...";

        chip.addEventListener("click", () => {

            // Summarize runs straight on the Notes widget when it has text.
            if (name === "/summarize" && typeof notesInput !== "undefined" &&
                notesInput && notesInput.value.trim()) {

                const notes = notesInput.value.trim();

                sendMessage(
                    name + " " + notes,
                    "Summarize my notes (" + notes.length + " characters)"
                );

                return;
            }

            // Everything else: type the command for the user, they paste their code after it.
            echoInput.value = name + " ";
            echoAutoGrow();
            echoInput.focus();

        });

        bar.appendChild(chip);

    });

    chatMessages.insertAdjacentElement("afterend", bar);

}

installEchoToolbar();

// ==========================
// DAILY GOALS (reset every day)
// ==========================
const goalChecks = document.querySelectorAll(".goal-check");
const goalFill = document.getElementById("goal-fill");
const goalText = document.getElementById("goal-text");

function updateGoals(userInitiated = false) {
    const total = goalChecks.length;
    const completed = Array.from(goalChecks).filter(g => g.checked).length;

    goalFill.style.width = (completed / total) * 100 + "%";
    goalText.textContent = `${completed} / ${total} goals completed`;
    saveDaily("goals", goalChecks);

    if (userInitiated && completed === total) {
        claimReward("/api/goals-reward");
    }
}

const savedGoals = loadDaily("goals", goalChecks.length);
goalChecks.forEach((goal, i) => {
    goal.checked = Boolean(savedGoals[i]);
    goal.addEventListener("change", () => updateGoals(true));
});
updateGoals();

// ==========================
// INITIAL LOAD (ONLY ONCE)
// ==========================

loadTasks();
loadXP();
loadAchievements();
loadDeveloper();
loadRoadmap();
loadResources();
loadProjects();
loadGithub();
loadWeather();
loadNews("tech");
loadQuote()

// ==========================
// CALENDAR
// ==========================

const monthYear =
document.getElementById("month-year");

const calendarGrid =
document.getElementById("calendar-grid");

const prevMonth =
document.getElementById("prev-month");

const nextMonth =
document.getElementById("next-month");

let currentDate =
new Date();

function loadCalendar(){

    calendarGrid.innerHTML = "";

    const year =
    currentDate.getFullYear();

    const month =
    currentDate.getMonth();

    const firstDay =
    new Date(year, month, 1).getDay();

    const totalDays =
    new Date(year, month + 1, 0).getDate();

    const months = [

        "January",
        "February",
        "March",
        "April",
        "May",
        "June",
        "July",
        "August",
        "September",
        "October",
        "November",
        "December"

    ];

    monthYear.textContent =
    `${months[month]} ${year}`;

    // Empty boxes before the 1st day

    for(let i = 0; i < firstDay; i++){

        const empty =
        document.createElement("div");

        calendarGrid.appendChild(empty);

    }

    // Days

    for(let day = 1; day <= totalDays; day++){

        const cell =
        document.createElement("div");

        cell.className =
        "calendar-day";

        cell.textContent =
        day;

        const today =
        new Date();

        if(

            day === today.getDate() &&

            month === today.getMonth() &&

            year === today.getFullYear()

        ){

            cell.classList.add("today");

        }

        calendarGrid.appendChild(cell);

    }

}

// Previous Month

prevMonth.addEventListener("click", () => {

    currentDate.setMonth(

        currentDate.getMonth() - 1

    );

    loadCalendar();

});

// Next Month

nextMonth.addEventListener("click", () => {

    currentDate.setMonth(

        currentDate.getMonth() + 1

    );

    loadCalendar();

});

// Initial Load

loadCalendar();

// ==========================
// HABIT TRACKER (resets every day)
// ==========================
const habitChecks = document.querySelectorAll(".habit-check");
const habitFill = document.getElementById("habit-fill");
const habitText = document.getElementById("habit-text");

function updateHabits(userInitiated = false) {
    const total = habitChecks.length;
    const completed = Array.from(habitChecks).filter(h => h.checked).length;

    habitFill.style.width = (completed / total) * 100 + "%";
    habitText.textContent = `${completed} / ${total} habits completed`;
    saveDaily("habits", habitChecks);

    if (userInitiated && completed === total) {
        claimReward("/api/habit-reward");
    }
}

const savedHabits = loadDaily("habits", habitChecks.length);
habitChecks.forEach((habit, i) => {
    habit.checked = Boolean(savedHabits[i]);
    habit.addEventListener("change", () => updateHabits(true));
});
updateHabits();

// ==========================
// PASSWORD GENERATOR
// ==========================

const generateBtn =
document.getElementById("generate-password");

const copyBtn =
document.getElementById("copy-password");

const passwordOutput =
document.getElementById("generated-password");

generateBtn.addEventListener("click", generatePassword);

copyBtn.addEventListener("click", copyPassword);

function generatePassword() {

    const length =
    parseInt(
        document.getElementById("password-length").value
    );

    const useUpper =
    document.getElementById("uppercase").checked;

    const useLower =
    document.getElementById("lowercase").checked;

    const useNumbers =
    document.getElementById("numbers").checked;

    const useSymbols =
    document.getElementById("symbols").checked;

    const upper =
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ";

    const lower =
    "abcdefghijklmnopqrstuvwxyz";

    const numbers =
    "0123456789";

    const symbols =
    "!@#$%^&*()_-+=<>?/{}[]";

    let characters = "";

    if (useUpper) characters += upper;

    if (useLower) characters += lower;

    if (useNumbers) characters += numbers;

    if (useSymbols) characters += symbols;

    if (characters === "") {

        showToast("Select at least one character type.", "error");

        return;

    }

    let password = "";

    for (let i = 0; i < length; i++) {

        const randomIndex =
        Math.floor(Math.random() * characters.length);

        password += characters[randomIndex];

    }

    passwordOutput.value = password;

}

function copyPassword() {

    if (passwordOutput.value === "") {

        showToast("Generate a password first.", "error");

        return;

    }

    navigator.clipboard.writeText(
        passwordOutput.value
    );

    showToast("Password copied", "success");
}
// ==========================
// PASSWORD STRENGTH CHECKER
// ==========================

const checkStrengthBtn =
document.getElementById("check-strength");

const strengthInput =
document.getElementById("strength-input");

const strengthResult =
document.getElementById("strength-result");

checkStrengthBtn.addEventListener(
    "click",
    checkPasswordStrength
);

function checkPasswordStrength(){

    const password = strengthInput.value;
    if (!password) { setStrength("", "Strength: not checked"); return; }

    let score = 0;

    // Length
    if(password.length >= 8){
        score++;
    }

    // Uppercase
    if(/[A-Z]/.test(password)){
        score++;
    }

    // Lowercase
    if(/[a-z]/.test(password)){
        score++;
    }

    // Numbers
    if(/[0-9]/.test(password)){
        score++;
    }

    // Symbols
    if(/[!@#$%^&*()_+\-=\[\]{};':"\\|,.<>\/?]/.test(password)){
        score++;
    }

    if(score <= 2){

        setStrength("1", "Strength: weak");

    }

    else if(score <= 4){

        setStrength("2", "Strength: medium");

    }

    else{

        setStrength("3", "Strength: strong");

    }

}
// ==========================
// CYBER LEARNING TRACKER
// ==========================

const cyberChecks =
document.querySelectorAll(".cyber-check");

const cyberProgressFill =
document.getElementById("cyber-progress-fill");

const cyberProgressText =
document.getElementById("cyber-progress-text");

function updateCyberProgress(){

    let completed = 0;

    cyberChecks.forEach((check, index)=>{

        if(check.checked){

            completed++;

        }

        localStore.setItem(
            "cyber" + index,
            check.checked
        );

    });

    const percent =
    (completed / cyberChecks.length) * 100;

    cyberProgressFill.style.width =
    percent + "%";

    cyberProgressText.textContent =
    completed + " / " +
    cyberChecks.length +
    " completed";

}

// Restore saved progress

cyberChecks.forEach((check, index)=>{

    const saved =
    localStore.getItem("cyber" + index);

    if(saved === "true"){

        check.checked = true;

    }

    check.addEventListener(
        "change",
        updateCyberProgress
    );

});

updateCyberProgress();

// ==========================
// SECURITY TIPS
// ==========================

const securityTips = [
    "Never reuse the same password on multiple websites.",
    "Enable two-factor authentication (2FA) wherever it’s offered.",
    "Don’t click suspicious links or open unexpected attachments.",
    "Check that a website uses HTTPS before you sign in.",
    "Keep your operating system and software up to date.",
    "Use a password manager so every password can be unique and strong.",
    "Lock your devices with a PIN or biometrics.",
    "Back up important files regularly, and test the backup.",
    "Never share your passwords with anyone.",
    "Be careful on public Wi-Fi. Use a VPN for anything sensitive."
];

const securityTip =
document.getElementById("security-tip");

const nextSecurityTip =
document.getElementById("next-security-tip");

nextSecurityTip.addEventListener(
    "click",
    showSecurityTip
);

function showSecurityTip(){

    const randomIndex =
    Math.floor(
        Math.random() * securityTips.length
    );

    securityTip.textContent =
    securityTips[randomIndex];
    securityTip.classList.remove("swap");
    void securityTip.offsetWidth;
    securityTip.classList.add("swap");

}

// Show one tip when the page loads
showSecurityTip();

// ==========================
// BADGES
// ==========================

const badgesContainer =
document.getElementById("badges-container");

async function loadBadges(){

    try{

        const response =
        await fetch("/api/xp");

        const data =
        await response.json();

        if(!data.achievements) return;
        badgesContainer.innerHTML = "";

        if(data.achievements.length === 0){

            badgesContainer.innerHTML = `

                <div class="badge locked">

                    No badges yet

                </div>

            `;

            return;

        }

        data.achievements.forEach((badge)=>{

            const badgeElement =
            document.createElement("div");

            badgeElement.className =
            "badge";

            badgeElement.textContent =
            badge;

            badgesContainer.appendChild(
                badgeElement
            );

        });

    }

    catch(error){

        console.error(error);

    }

}

loadBadges();

// ==========================
// DAILY REWARD
// ==========================

const claimRewardBtn =
document.getElementById("claim-daily-reward");

const rewardText =
document.getElementById("daily-reward-text");

function syncRewardUI(rewards) {
    if (!rewards || !rewards.daily) return;
    rewardText.innerHTML = "Already claimed today.<br>Come back tomorrow.";
    claimRewardBtn.disabled = true;
    claimRewardBtn.textContent = "Claimed";
}

claimRewardBtn.addEventListener("click", claimDailyReward);

async function claimDailyReward() {
    claimRewardBtn.disabled = true;
    const response = await fetch("/api/daily-reward", { method: "POST" });
    const data = await response.json();

    if (data.already_claimed) {
        syncRewardUI({ daily: true });
        return;
    }

    rewardText.innerHTML = `Reward claimed.<br><strong>+${data.awarded} XP</strong>`;
    claimRewardBtn.textContent = "Claimed";
    loadXP();
    loadAchievements();
    loadBadges();
}

// ==========================
// PROGRESS BAR ANIMATION
// ==========================

function animateProgressBar(bar, targetWidth){
    const target = Math.max(0, Math.min(100, targetWidth));
    if (!bar.dataset.ready) {
        bar.style.width = "0%";
        void bar.offsetWidth;
        bar.dataset.ready = "1";
    }
    requestAnimationFrame(() => { bar.style.width = target + "%"; });
}

// ==========================
// UI ENHANCEMENTS (front end only)
// ==========================

// Strength meter
function setStrength(level, label) {
    const meter = document.getElementById("strength-meter");
    strengthResult.textContent = label;
    strengthResult.dataset.level = level || "0";
    if (meter) meter.dataset.level = level || "0";
}
if (strengthInput) strengthInput.addEventListener("input", checkPasswordStrength);

// Copy button feedback
if (copyBtn) {
    copyBtn.addEventListener("click", () => {
        if (!passwordOutput.value) return;
        copyBtn.dataset.state = "copied";
        setTimeout(() => { delete copyBtn.dataset.state; }, 1600);
    });
}

// Today label
const todayLabel = document.getElementById("today-label");
if (todayLabel) {
    todayLabel.textContent = new Date().toLocaleDateString(undefined, {
        weekday: "long", month: "long", day: "numeric"
    });
}

// Add task with Enter
if (todoInput) {
    todoInput.addEventListener("keydown", e => { if (e.key === "Enter") addTask(); });
}

// Notes: autosave status
const noteStatus = document.getElementById("saved-note");
const saveNoteBtn = document.getElementById("save-note-btn");
let noteTimer;
function markNoteSaved(text) {
    if (!noteStatus) return;
    noteStatus.textContent = text;
    noteStatus.dataset.state = "saved";
    clearTimeout(noteTimer);
    noteTimer = setTimeout(() => {
        noteStatus.textContent = "Saves automatically as you type.";
        delete noteStatus.dataset.state;
    }, 2200);
}
if (notesInput) notesInput.addEventListener("input", () => markNoteSaved("Saved"));
if (saveNoteBtn) {
    saveNoteBtn.addEventListener("click", () => {
        localStore.setItem("nexusNotes", notesInput.value);
        markNoteSaved("Saved");
        showToast("Note saved", "success");
    });
}

// Calendar: select a day
if (calendarGrid) {
    calendarGrid.addEventListener("click", e => {
        const cell = e.target.closest(".calendar-day");
        if (!cell) return;
        calendarGrid.querySelectorAll(".selected").forEach(c => c.classList.remove("selected"));
        cell.classList.add("selected");
    });
}

// Widget search (Ctrl/⌘ + K)
const searchInput = document.getElementById("global-search");
const searchEmpty = document.getElementById("search-empty");
const searchKbd = document.getElementById("search-kbd");
if (searchKbd && /Mac|iPhone|iPad/.test(navigator.platform)) searchKbd.textContent = "⌘ K";
if (searchInput) {
    const cards = () => document.querySelectorAll(".widget-grid > .widget-card");
    searchInput.addEventListener("input", () => {
        const q = searchInput.value.trim().toLowerCase();
        let visible = 0;
        cards().forEach(card => {
            const title = (card.querySelector("h3")?.textContent || "").toLowerCase();
            const match = !q || title.includes(q);
            card.hidden = !match;
            if (match) visible++;
        });
        searchEmpty.hidden = visible > 0;
        searchEmpty.textContent = `No widgets match “${searchInput.value.trim()}”.`;
    });
    document.addEventListener("keydown", e => {
        if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
            e.preventDefault();
            searchInput.focus();
            searchInput.select();
        }
    });
    searchInput.addEventListener("keydown", e => {
        if (e.key === "Escape") {
            searchInput.value = "";
            searchInput.dispatchEvent(new Event("input"));
            searchInput.blur();
        }
    });
}

// Sidebar: highlight the section in view
(function () {
    const links = document.querySelectorAll(".nav-link[data-target]");
    if (!links.length) return;
    const ids = ["tasks", "developer", "echo"];
    let ticking = false;
    function update() {
        ticking = false;
        const line = window.innerHeight * 0.35;
        let current = "top";
        ids.forEach(id => {
            const el = document.getElementById(id);
            if (el && el.getBoundingClientRect().top <= line) current = id;
        });
        if (window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 4) current = "echo";
        links.forEach(l => l.classList.toggle("active", l.dataset.target === current));
    }
    window.addEventListener("scroll", () => {
        if (!ticking) { ticking = true; requestAnimationFrame(update); }
    }, { passive: true });
    window.addEventListener("resize", update);
    update();
})();

// ==========================
// TASK REMINDER (Phase 10.5)
// One gentle reminder per browser session, only if the user wants it.
// ==========================

(async function taskReminder() {
    if (!notify.task_reminders) return;
    try {
        if (sessionStorage.getItem("nexus-reminded")) return;
        const res = await fetch("/api/tasks");
        if (!res.ok) return;
        const tasks = await res.json();
        const open = tasks.filter((task) => !task.completed).length;
        sessionStorage.setItem("nexus-reminded", "1");
        if (open > 0) {
            showToast("You have " + open + " open task" + (open === 1 ? "" : "s") + ".", "info");
        }
    } catch (e) {}
})();