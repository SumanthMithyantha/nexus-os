// NEXUS OS: email verification on the Settings page (Phase 12.4).

(function () {
    const form = document.getElementById("email-form");
    const input = document.getElementById("email-input");
    const passwordInput = document.getElementById("email-password");
    const state = document.getElementById("email-state");
    const button = document.getElementById("email-save");
    const message = document.getElementById("email-message");

    async function loadEmail() {
        try {
            const res = await fetch("/api/email", { cache: "no-store" });
            if (!res.ok) return;
            const data = await res.json();
            input.value = data.email;
            if (data.email) {
                state.textContent = data.verified ? "Verified ✓" : "Not verified yet";
            }
        } catch (error) {
            state.textContent = "Could not load your email.";
        }
    }

    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        button.disabled = true;
        message.className = "settings-message";
        message.textContent = "Sending…";

        try {
            const res = await fetch("/api/email", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ email: input.value, password: passwordInput.value }),
            });
            const data = await res.json().catch(() => ({}));
            if (!res.ok) throw new Error(data.error || "Something went wrong.");
            message.textContent = data.message;
            passwordInput.value = "";
            await loadEmail();
        } catch (error) {
            message.classList.add("error");
            message.textContent = error.message;
        } finally {
            button.disabled = false;
        }
    });

    loadEmail();
})();