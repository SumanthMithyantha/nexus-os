(() => {
  "use strict";

  /* ------------------------------------------------------------------ */
  /* setup                                                               */
  /* ------------------------------------------------------------------ */
  const COLORS = ["#6c8cff", "#38d9a9", "#ffb86b", "#ff6b9d", "#b197fc", "#63e6be", "#ffd43b", "#4dabf7"];
  Chart.defaults.color = "#8b95a5";
  Chart.defaults.borderColor = "rgba(255,255,255,0.07)";
  Chart.defaults.font.family = "Inter, system-ui, sans-serif";
  Chart.defaults.maintainAspectRatio = false;

  const state = { range: "30", weekly: null, goalMonth: null };
  const charts = {};

  const $ = (sel) => document.querySelector(sel);

  /* ------------------------------------------------------------------ */
  /* helpers                                                             */
  /* ------------------------------------------------------------------ */
  async function api(path, options) {
    const res = await fetch(path, options);
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.error || `Request failed (${res.status})`);
    return data;
  }

  function send(method, path, body) {
    return api(path, {
      method,
      headers: { "Content-Type": "application/json" },
      body: body ? JSON.stringify(body) : undefined,
    });
  }

  function toast(message, isError = false) {
    const box = $("#toast");
    box.textContent = message;
    box.classList.toggle("error", isError);
    box.hidden = false;
    clearTimeout(toast.timer);
    toast.timer = setTimeout(() => (box.hidden = true), 3000);
  }

  function drawChart(canvasId, config) {
    if (charts[canvasId]) charts[canvasId].destroy();
    charts[canvasId] = new Chart(document.getElementById(canvasId), config);
  }

  // Show a friendly message instead of an empty chart.
  function setEmpty(canvasId, isEmpty) {
    const canvas = document.getElementById(canvasId);
    canvas.closest(".chart-box").hidden = isEmpty;
    const msg = canvas.closest(".card").querySelector(".empty");
    if (msg) msg.hidden = !isEmpty;
    if (isEmpty && charts[canvasId]) {
      charts[canvasId].destroy();
      delete charts[canvasId];
    }
  }

  const shortDate = (iso) => iso.slice(5); // "2026-12-10" -> "12-10"
  const sum = (arr) => arr.reduce((a, b) => a + b, 0);
  const fmtHours = (minutes) => `${(minutes / 60).toFixed(1)}h`;
  const pad = (n) => String(n).padStart(2, "0");

  function el(tag, props = {}, children = []) {
    const node = document.createElement(tag);
    Object.entries(props).forEach(([k, v]) => {
      if (k === "class") node.className = v;
      else if (k === "text") node.textContent = v; // textContent: user text can't inject HTML
      else node.setAttribute(k, v);
    });
    children.forEach((c) => node.append(c));
    return node;
  }

  const baseScales = (extra = {}) => ({
    x: { grid: { display: false }, ...(extra.x || {}) },
    y: { beginAtZero: true, ...(extra.y || {}) },
  });

  /* ------------------------------------------------------------------ */
  /* summary cards                                                       */
  /* ------------------------------------------------------------------ */
  async function loadSummary() {
    const s = await api("/api/analytics/summary");
    $("#kpiXp").textContent = s.total_xp.toLocaleString();
    $("#kpiTasks").textContent = s.tasks_done_week;
    $("#kpiCoding").textContent = `${s.coding_hours_week}h`;
    $("#kpiStreak").textContent = `${s.streak_days} day${s.streak_days === 1 ? "" : "s"}`;
  }

  /* ------------------------------------------------------------------ */
  /* 6.3 XP                                                              */
  /* ------------------------------------------------------------------ */
  async function loadXp() {
    const d = await api(`/api/analytics/xp?range=${state.range}`);
    const empty = d.total === 0;
    setEmpty("xpChart", empty);
    if (empty) return;

    drawChart("xpChart", {
      type: "bar",
      data: {
        labels: d.labels.map(shortDate),
        datasets: [
          { type: "bar", label: "Daily XP", data: d.values, backgroundColor: "rgba(108,140,255,.55)", borderRadius: 4, yAxisID: "y" },
          { type: "line", label: "Total XP", data: d.cumulative, borderColor: "#38d9a9", backgroundColor: "#38d9a9", tension: 0.35, pointRadius: 2, yAxisID: "y1" },
        ],
      },
      options: {
        interaction: { mode: "index", intersect: false },
        scales: {
          x: { grid: { display: false }, ticks: { maxTicksLimit: 10 } },
          y: { beginAtZero: true, title: { display: true, text: "Daily XP" } },
          y1: { beginAtZero: true, position: "right", grid: { drawOnChartArea: false }, title: { display: true, text: "Total XP" } },
        },
      },
    });
  }

  /* ------------------------------------------------------------------ */
  /* 6.4 Coding time                                                     */
  /* ------------------------------------------------------------------ */
  async function loadCoding() {
    const d = await api(`/api/analytics/coding?range=${state.range}`);
    const empty = d.total_minutes === 0;
    setEmpty("codingChart", empty);
    setEmpty("codingTopicChart", empty);
    if (empty) return;

    drawChart("codingChart", {
      type: "bar",
      data: {
        labels: d.labels.map(shortDate),
        datasets: [{ label: "Minutes", data: d.values, backgroundColor: "rgba(56,217,169,.6)", borderRadius: 4 }],
      },
      options: {
        plugins: { legend: { display: false }, tooltip: { callbacks: { label: (c) => `${c.parsed.y} min (${fmtHours(c.parsed.y)})` } } },
        scales: { ...baseScales({ x: { ticks: { maxTicksLimit: 10 } } }), y: { beginAtZero: true, title: { display: true, text: "Minutes" } } },
      },
    });

    const topics = Object.keys(d.by_topic);
    drawChart("codingTopicChart", {
      type: "doughnut",
      data: { labels: topics, datasets: [{ data: topics.map((t) => d.by_topic[t]), backgroundColor: COLORS, borderWidth: 0 }] },
      options: {
        cutout: "62%",
        plugins: { legend: { position: "right" }, tooltip: { callbacks: { label: (c) => `${c.label}: ${fmtHours(c.parsed)}` } } },
      },
    });
  }

  /* ----- timer ----- */
  const timer = { running: false, elapsed: 0, tick: null };

  function renderClock() {
    const s = timer.elapsed;
    $("#timerClock").textContent = `${pad(Math.floor(s / 3600))}:${pad(Math.floor((s % 3600) / 60))}:${pad(s % 60)}`;
  }

  function setTimerUi(running) {
    timer.running = running;
    $("#timerBtn").textContent = running ? "Stop" : "Start";
    $("#timerBtn").classList.toggle("danger", running);
    $("#timerBtn").classList.toggle("primary", !running);
    $("#timerClock").classList.toggle("running", running);
    $("#timerTopic").disabled = running;
    clearInterval(timer.tick);
    if (running) timer.tick = setInterval(() => { timer.elapsed += 1; renderClock(); }, 1000);
  }

  async function syncTimer() {
    const { active } = await api("/api/analytics/coding/status");
    timer.elapsed = active ? active.elapsed_seconds : 0;
    if (active) $("#timerTopic").value = active.topic;
    setTimerUi(Boolean(active));
    renderClock();
  }

  async function toggleTimer() {
    try {
      if (timer.running) {
        const session = await send("POST", "/api/analytics/coding/stop");
        timer.elapsed = 0;
        setTimerUi(false);
        renderClock();
        toast(`Saved ${session.minutes} min of ${session.topic}`);
        await Promise.all([loadCoding(), loadWeekly(), loadSummary()]);
      } else {
        await send("POST", "/api/analytics/coding/start", { topic: $("#timerTopic").value });
        timer.elapsed = 0;
        setTimerUi(true);
        renderClock();
      }
    } catch (err) {
      toast(err.message, true);
      syncTimer();
    }
  }

  async function addManual() {
    const minutes = Number($("#manualMinutes").value);
    if (!(minutes > 0)) return toast("Enter the number of minutes", true);
    try {
      await send("POST", "/api/analytics/coding/manual", { minutes, topic: $("#timerTopic").value });
      $("#manualMinutes").value = "";
      toast(`Added ${minutes} min`);
      await Promise.all([loadCoding(), loadWeekly(), loadSummary()]);
    } catch (err) {
      toast(err.message, true);
    }
  }

  /* ------------------------------------------------------------------ */
  /* 6.5 Weekly progress                                                 */
  /* ------------------------------------------------------------------ */
  const METRIC_LABEL = { tasks: "Tasks", xp: "XP", minutes: "Minutes" };

  function renderWeekly() {
    const d = state.weekly;
    if (!d) return;
    const metric = $("#weeklyMetric").value;
    const thisTotal = d.totals.this_week[metric];
    const lastTotal = d.totals.last_week[metric];
    let trend = "";
    if (lastTotal > 0) {
      const pct = Math.round(((thisTotal - lastTotal) / lastTotal) * 100);
      trend = ` (${pct >= 0 ? "+" : ""}${pct}% vs last week)`;
    }
    $("#weeklySummary").textContent = `This week: ${thisTotal} ${METRIC_LABEL[metric].toLowerCase()} · Last week: ${lastTotal}${trend}`;

    drawChart("weeklyChart", {
      type: "bar",
      data: {
        labels: d.labels,
        datasets: [
          { label: "Last week", data: d.last_week[metric], backgroundColor: "rgba(139,149,165,.35)", borderRadius: 4 },
          { label: "This week", data: d.this_week[metric], backgroundColor: "rgba(108,140,255,.8)", borderRadius: 4 },
        ],
      },
      options: { interaction: { mode: "index", intersect: false }, scales: baseScales() },
    });
  }

  async function loadWeekly() {
    state.weekly = await api("/api/analytics/weekly");
    renderWeekly();
  }

  /* ------------------------------------------------------------------ */
  /* 6.7 Task statistics                                                 */
  /* ------------------------------------------------------------------ */
  async function loadTasks() {
    const d = await api("/api/analytics/tasks");
    const empty = d.total === 0;
    setEmpty("taskStatusChart", empty);
    setEmpty("taskCategoryChart", empty);
    $("#taskRate").textContent = empty ? "" : `${d.completion_rate}% completed (${d.values[0]} of ${d.total})`;
    if (empty) return;

    drawChart("taskStatusChart", {
      type: "doughnut",
      data: { labels: d.labels, datasets: [{ data: d.values, backgroundColor: ["#38d9a9", "#ffb86b"], borderWidth: 0 }] },
      options: { cutout: "62%", plugins: { legend: { position: "bottom" } } },
    });

    const cats = Object.keys(d.by_category);
    drawChart("taskCategoryChart", {
      type: "bar",
      data: {
        labels: cats,
        datasets: [
          { label: "Completed", data: cats.map((c) => d.by_category[c].done), backgroundColor: "#38d9a9", borderRadius: 4 },
          { label: "Pending", data: cats.map((c) => d.by_category[c].pending), backgroundColor: "#ffb86b", borderRadius: 4 },
        ],
      },
      options: {
        scales: {
          x: { stacked: true, grid: { display: false } },
          y: { stacked: true, beginAtZero: true, ticks: { precision: 0 } },
        },
      },
    });
  }

  /* ------------------------------------------------------------------ */
  /* 6.8 Learning graphs                                                 */
  /* ------------------------------------------------------------------ */
  async function loadLearning() {
    const d = await api(`/api/analytics/learning?range=${state.range}`);
    const empty = d.total === 0;
    setEmpty("learningChart", empty);
    setEmpty("learningTopicChart", empty);
    if (empty) return;

    drawChart("learningChart", {
      type: "line",
      data: {
        labels: d.labels.map(shortDate),
        datasets: [{ label: "Topics completed (total)", data: d.cumulative, borderColor: "#b197fc", backgroundColor: "rgba(177,151,252,.15)", fill: true, tension: 0.35, pointRadius: 2 }],
      },
      options: {
        plugins: { legend: { display: false } },
        scales: { x: { grid: { display: false }, ticks: { maxTicksLimit: 10 } }, y: { beginAtZero: true, ticks: { precision: 0 } } },
      },
    });

    const topics = Object.keys(d.by_topic).slice(0, 8);
    drawChart("learningTopicChart", {
      type: "bar",
      data: { labels: topics, datasets: [{ label: "Times completed", data: topics.map((t) => d.by_topic[t]), backgroundColor: COLORS, borderRadius: 4 }] },
      options: {
        indexAxis: "y",
        plugins: { legend: { display: false } },
        scales: { x: { beginAtZero: true, ticks: { precision: 0 } }, y: { grid: { display: false } } },
      },
    });
  }

  /* ------------------------------------------------------------------ */
  /* 6.6 Monthly goals                                                   */
  /* ------------------------------------------------------------------ */
  const fmtNum = (n) => (Number.isInteger(n) ? n : Number(n.toFixed(1)));

  function goalCard(g) {
    const actions = el("div", { class: "goal-actions" });

    if (g.metric === "manual") {
      const input = el("input", { type: "number", min: "0", step: "any", value: String(g.current), "aria-label": "Progress" });
      const save = el("button", { text: "Update" });
      save.addEventListener("click", async () => {
        try {
          await send("PUT", `/api/analytics/goals/${g.id}`, { progress: Number(input.value) });
          await loadGoals();
        } catch (err) { toast(err.message, true); }
      });
      actions.append(input, save);
    }

    const del = el("button", { class: "danger", text: "Delete", "aria-label": `Delete goal ${g.title}` });
    del.addEventListener("click", async () => {
      if (!window.confirm(`Delete goal "${g.title}"?`)) return;
      try {
        await send("DELETE", `/api/analytics/goals/${g.id}`);
        await loadGoals();
      } catch (err) { toast(err.message, true); }
    });
    actions.append(del);

    const unit = g.unit ? ` ${g.unit}` : "";
    return el("div", { class: `goal${g.percent >= 100 ? " done" : ""}` }, [
      el("div", { class: "goal-top" }, [
        el("div", {}, [
          el("div", { class: "goal-title", text: g.title }),
          el("div", { class: "goal-meta", text: `${fmtNum(g.current)} / ${fmtNum(g.target)}${unit} · ${g.percent}%` }),
        ]),
        actions,
      ]),
      el("div", { class: "bar", role: "progressbar", "aria-valuemin": "0", "aria-valuemax": "100", "aria-valuenow": String(g.percent) }, [
        el("span", { style: `width:${g.percent}%` }),
      ]),
    ]);
  }

  async function loadGoals() {
    const d = await api("/api/analytics/goals");
    state.goalMonth = d.month;
    $("#goalMonth").textContent = `· ${d.month}`;
    const list = $("#goalList");
    list.replaceChildren(...d.goals.map(goalCard));
    $("#goalEmpty").hidden = d.goals.length > 0;
  }

  async function addGoal(event) {
    event.preventDefault();
    try {
      await send("POST", "/api/analytics/goals", {
        title: $("#goalTitle").value,
        metric: $("#goalMetric").value,
        target: Number($("#goalTarget").value),
        month: state.goalMonth,
      });
      $("#goalForm").reset();
      await loadGoals();
    } catch (err) {
      toast(err.message, true);
    }
  }

  /* ------------------------------------------------------------------ */
  /* boot                                                                */
  /* ------------------------------------------------------------------ */
  function loadRangeCharts() {
    return Promise.all([loadXp(), loadCoding(), loadLearning()]);
  }

  function loadAll() {
    const jobs = [loadSummary(), loadRangeCharts(), loadWeekly(), loadTasks(), loadGoals(), syncTimer()];
    return Promise.allSettled(jobs).then((results) => {
      const failed = results.find((r) => r.status === "rejected");
      if (failed) toast(failed.reason.message || "Some charts failed to load", true);
    });
  }

  document.querySelectorAll(".range-bar button").forEach((btn) =>
    btn.addEventListener("click", () => {
      document.querySelectorAll(".range-bar button").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state.range = btn.dataset.range;
      loadRangeCharts().catch((err) => toast(err.message, true));
    })
  );

  $("#weeklyMetric").addEventListener("change", renderWeekly);
  $("#timerBtn").addEventListener("click", toggleTimer);
  $("#manualBtn").addEventListener("click", addManual);
  $("#goalForm").addEventListener("submit", addGoal);

  loadAll();
})();
