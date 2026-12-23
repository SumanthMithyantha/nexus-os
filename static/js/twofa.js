// NEXUS OS: Two-Factor Authentication card on Settings (Phase 12.6).

(function () {
    const stateEl = document.getElementById("twofa-state");
    const offBox = document.getElementById("twofa-off");
    const startBtn = document.getElementById("twofa-start");
    const enableForm = document.getElementById("twofa-enable-form");
    const enableCode = document.getElementById("twofa-enable-code");
    const enableBtn = document.getElementById("twofa-enable-btn");
    const cancelBtn = document.getElementById("twofa-cancel");
    const qrImg = document.getElementById("twofa-qr");
    const secretEl = document.getElementById("twofa-secret");
    const disableForm = document.getElementById("twofa-disable-form");
    const disablePassword = document.getElementById("twofa-disable-password");
    const disableCode = document.getElementById("twofa-disable-code");
    const disableBtn = document.getElementById("twofa-disable-btn");
    const messageEl = document.getElementById("twofa-message");

    function setMessage(text, isError) {
        messageEl.className = isError ? "settings-message error" : "settings-message";
        messageEl.textContent = text || "";
    }

    function showState(enabled) {
        stateEl.textContent = enabled
            ? "Enabled — your account asks for a 6-digit code at sign-in."
            : "Off — add an authenticator app for extra security.";
        offBox.hidden = enabled;
        disableForm.hidden = !enabled;
        if (enabled) {
            enableForm.hidden = true;
            enableCode.value = "";
        } else {
            disablePassword.value = "";
            disableCode.value = "";
        }
    }

    async function loadStatus() {
        try {
            const res = await fetch("/api/2fa/status", { cache: "no-store" });
            if (!res.ok) return;
            const data = await res.json();
            showState(Boolean(data.enabled));
        } catch (error) {
            stateEl.textContent = "Could not load 2FA status.";
        }
    }

    startBtn.addEventListener("click", async () => {
        startBtn.disabled = true;
        setMessage("Generating QR code…", false);
        try {
            const res = await fetch("/api/2fa/setup", { method: "POST" });
            const data = await res.json().catch(() => ({}));
            if (!res.ok) throw new Error(data.error || "Could not start 2FA setup.");
            if (typeof data.qr === "string" && data.qr.startsWith("data:image/svg+xml")) {
                qrImg.src = data.qr;
            }
            secretEl.textContent = data.secret || "";
            enableForm.hidden = false;
            setMessage("", false);
            enableCode.focus();
        } catch (error) {
            setMessage(error.message, true);
        } finally {
            startBtn.disabled = false;
        }
    });

    cancelBtn.addEventListener("click", () => {
        enableForm.hidden = true;
        enableCode.value = "";
        qrImg.removeAttribute("src");
        secretEl.textContent = "";
        setMessage("", false);
    });

    enableForm.addEventListener("submit", async (event) => {
        event.preventDefault();
        enableBtn.disabled = true;
        setMessage("Verifying…", false);
        try {
            const res = await fetch("/api/2fa/enable", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ code: enableCode.value }),
            });
            const data = await res.json().catch(() => ({}));
            if (!res.ok) throw new Error(data.error || "Could not enable 2FA.");
            setMessage(data.message, false);
            showState(true);
            const codes = document.getElementById("twofa-codes");
            codes.textContent = "Save these recovery codes now. They are shown only once:\n"
                + data.recovery_codes.join("\n");
            codes.hidden = false;
        } catch (error) {
            setMessage(error.message, true);
        } finally {
            enableBtn.disabled = false;
        }
    });

    disableForm.addEventListener("submit", async (event) => {
        event.preventDefault();
        disableBtn.disabled = true;
        setMessage("Disabling…", false);
        try {
            const res = await fetch("/api/2fa/disable", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    password: disablePassword.value,
                    code: disableCode.value,
                }),
            });
            const data = await res.json().catch(() => ({}));
            if (!res.ok) throw new Error(data.error || "Could not disable 2FA.");
            setMessage(data.message, false);
            showState(false);
            document.getElementById("twofa-codes").hidden = true;
        } catch (error) {
            setMessage(error.message, true);
        } finally {
            disableBtn.disabled = false;
        }
    });

    loadStatus();
})();