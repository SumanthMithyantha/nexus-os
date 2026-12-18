// NEXUS OS: Settings page (Phase 10).

(function () {
    const username = document.body.dataset.user;
    const status = document.getElementById("settings-status");

    // One helper for every settings request.
    async function api(method, body) {
        const options = { method, headers: {} };
        if (body !== undefined) {
            options.headers["Content-Type"] = "application/json";
            options.body = JSON.stringify(body);
        }

        const res = await fetch("/api/settings", options);

        if (res.status === 401) {
            window.location.href = "/login";
            return null;
        }

        const data = await res.json().catch(() => ({}));
        if (!res.ok) {
            throw new Error(data.error || "Something went wrong.");
        }
        return data;
    }

    // ==========================
    // PROFILE
    // ==========================

    const form = document.getElementById("profile-form");
    const nameInput = document.getElementById("profile-name");
    const bioInput = document.getElementById("profile-bio");
    const nameCount = document.getElementById("profile-name-count");
    const bioCount = document.getElementById("profile-bio-count");
    const saveBtn = document.getElementById("profile-save");
    const message = document.getElementById("profile-message");
    const sidebarName = document.getElementById("sidebar-name");
    const sidebarAvatar = document.getElementById("sidebar-avatar");

    function updateCounts() {
        nameCount.textContent = nameInput.value.length;
        bioCount.textContent = bioInput.value.length;
    }

    function showInSidebar(displayName) {
        const shown = displayName || username;
        sidebarName.textContent = shown;
        sidebarAvatar.textContent = (shown[0] || "D").toUpperCase();
    }

    function fillProfile(profile) {
        nameInput.value = profile.display_name;
        bioInput.value = profile.bio;
        updateCounts();
        showInSidebar(profile.display_name);
    }

    nameInput.addEventListener("input", updateCounts);
    bioInput.addEventListener("input", updateCounts);

    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        saveBtn.disabled = true;
        message.className = "settings-message";
        message.textContent = "Saving…";

        try {
            const data = await api("PUT", {
                profile: {
                    display_name: nameInput.value,
                    bio: bioInput.value,
                },
            });
            if (!data) return;
            window.nexusSettings = data;
            fillProfile(data.profile);
            message.textContent = "Saved ✓";
        } catch (error) {
            message.classList.add("error");
            message.textContent = error.message;
        } finally {
            saveBtn.disabled = false;
        }
    });

    // ==========================
    // THEME
    // ==========================

    const themeButtons = document.querySelectorAll(".theme-option");
    const themeMessage = document.getElementById("theme-message");

    function currentTheme() {
        return document.body.classList.contains("light-mode") ? "light" : "dark";
    }

    // Apply a theme on screen: page class, button highlight, and the browser copy.
    function showTheme(theme) {
        document.body.classList.toggle("light-mode", theme === "light");
        themeButtons.forEach((button) => {
            button.setAttribute("aria-pressed", String(button.dataset.theme === theme));
        });
        try { localStorage.setItem("nexus-theme", theme); } catch (e) {}
    }

    themeButtons.forEach((button) => {
        button.addEventListener("click", async () => {
            const previous = currentTheme();
            const theme = button.dataset.theme;
            if (theme === previous) return;

            showTheme(theme);
            themeMessage.className = "settings-message";
            themeMessage.textContent = "Saving…";

            try {
                const data = await api("PUT", { appearance: { theme } });
                if (!data) return;
                window.nexusSettings = data;
                themeMessage.textContent = "Saved ✓";
            } catch (error) {
                showTheme(previous);   // the save failed, so undo the change on screen
                themeMessage.classList.add("error");
                themeMessage.textContent = error.message;
            }
        });
    });

    // ==========================
    // ACCENT COLOR
    // ==========================

    const accentButtons = document.querySelectorAll(".accent-option");
    const accentMessage = document.getElementById("accent-message");

    // Apply an accent on screen: the page's data-accent and the swatch ring.
    function showAccent(accent) {
        document.body.dataset.accent = accent;
        accentButtons.forEach((button) => {
            button.setAttribute("aria-pressed", String(button.dataset.accent === accent));
        });
    }

    accentButtons.forEach((button) => {
        button.addEventListener("click", async () => {
            const previous = document.body.dataset.accent;
            const accent = button.dataset.accent;
            if (accent === previous) return;

            showAccent(accent);
            accentMessage.className = "settings-message";
            accentMessage.textContent = "Saving…";

            try {
                const data = await api("PUT", { appearance: { accent } });
                if (!data) return;
                window.nexusSettings = data;
                accentMessage.textContent = "Saved ✓";
            } catch (error) {
                showAccent(previous);   // the save failed, so undo the change on screen
                accentMessage.classList.add("error");
                accentMessage.textContent = error.message;
            }
        });
    });

    // ==========================
    // LOAD
    // ==========================

    // NOTIFICATIONS: each switch saves as soon as it is flipped.
    const notifySwitches = document.querySelectorAll(".switch[data-key]");
    const notifyMessage = document.getElementById("notifications-message");

    function showNotifications(values) {
        notifySwitches.forEach((box) => {
            box.checked = Boolean(values[box.dataset.key]);
        });
    }

    notifySwitches.forEach((box) => {
        box.addEventListener("change", async () => {
            const key = box.dataset.key;
            const wanted = box.checked;
            notifyMessage.className = "settings-message";
            notifyMessage.textContent = "Saving…";

            try {
                const data = await api("PUT", { notifications: { [key]: wanted } });
                if (!data) return;
                window.nexusSettings = data;
                notifyMessage.textContent = "Saved ✓";
            } catch (error) {
                box.checked = !wanted;   // the save failed, so flip it back
                notifyMessage.classList.add("error");
                notifyMessage.textContent = error.message;
            }
        });
    });

    // ECHO AI STYLE: tone and response length, saved as soon as a choice is clicked.
    const aiButtons = document.querySelectorAll(".choice-option[data-setting]");
    const aiMessage = document.getElementById("ai-message");

    function showAi(values) {
        aiButtons.forEach((button) => {
            button.setAttribute("aria-pressed", String(values[button.dataset.setting] === button.dataset.value));
        });
    }

    function currentAi() {
        const values = {};
        aiButtons.forEach((button) => {
            if (button.getAttribute("aria-pressed") === "true") {
                values[button.dataset.setting] = button.dataset.value;
            }
        });
        return values;
    }

    aiButtons.forEach((button) => {
        button.addEventListener("click", async () => {
            const key = button.dataset.setting;
            const value = button.dataset.value;
            const previous = currentAi();
            if (previous[key] === value) return;

            showAi({ ...previous, [key]: value });
            aiMessage.className = "settings-message";
            aiMessage.textContent = "Saving…";

            try {
                const data = await api("PUT", { ai: { [key]: value } });
                if (!data) return;
                window.nexusSettings = data;
                aiMessage.textContent = "Saved ✓";
            } catch (error) {
                showAi(previous);   // the save failed, so go back to the old choice
                aiMessage.classList.add("error");
                aiMessage.textContent = error.message;
            }
        });
    });

    // PRIVACY: the history switch saves at once; clearing needs a second click to confirm.
    const privacySwitch = document.querySelector(".switch[data-privacy]");
    const clearBtn = document.getElementById("clear-chat");
    const privacyMessage = document.getElementById("privacy-message");
    let clearTimer = null;

    privacySwitch.addEventListener("change", async () => {
        const wanted = privacySwitch.checked;
        privacyMessage.className = "settings-message";
        privacyMessage.textContent = "Saving…";

        try {
            const data = await api("PUT", { privacy: { save_chat_history: wanted } });
            if (!data) return;
            window.nexusSettings = data;
            privacyMessage.textContent = wanted
                ? "ECHO will keep your chats. Saved ✓"
                : "New chats won't be saved. Saved ✓";
        } catch (error) {
            privacySwitch.checked = !wanted;   // the save failed, so flip it back
            privacyMessage.classList.add("error");
            privacyMessage.textContent = error.message;
        }
    });

    function resetClearButton() {
        clearTimeout(clearTimer);
        clearBtn.classList.remove("confirm");
        clearBtn.textContent = "Clear chat history";
    }

    clearBtn.addEventListener("click", async () => {
        // First click: ask for confirmation. It goes back to normal after 4 seconds.
        if (!clearBtn.classList.contains("confirm")) {
            clearBtn.classList.add("confirm");
            clearBtn.textContent = "Click again to confirm";
            clearTimer = setTimeout(resetClearButton, 4000);
            return;
        }

        resetClearButton();
        privacyMessage.className = "settings-message";
        privacyMessage.textContent = "Clearing…";

        try {
            const res = await fetch("/api/chat/clear", { method: "POST" });
            if (res.status === 401) {
                window.location.href = "/login";
                return;
            }
            if (!res.ok) throw new Error("Could not clear your chat history.");
            privacyMessage.textContent = "Chat history cleared ✓ Your preferences and learning progress are kept.";
        } catch (error) {
            privacyMessage.classList.add("error");
            privacyMessage.textContent = error.message;
        }
    });

    (async function load() {
        try {
            const data = await api("GET");
            if (!data) return;
            window.nexusSettings = data;
            fillProfile(data.profile);
            showTheme(data.appearance.theme);
            showAccent(data.appearance.accent);
            showAi(data.ai);
            privacySwitch.checked = Boolean(data.privacy.save_chat_history);
            showNotifications(data.notifications);
            status.textContent = "Your settings are loaded.";
        } catch (error) {
            status.textContent = "Could not load your settings. Try refreshing the page.";
        }
    })();
})();