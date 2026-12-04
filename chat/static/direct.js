const form = document.getElementById("direct-form");
const messages = document.getElementById("direct-messages");
const input = form.elements.content;
const submit = form.querySelector("button");
const feedback = document.getElementById("direct-feedback");
const csrf = form.elements.csrfmiddlewaretoken.value;
let latest = Number(form.dataset.latest);
let acknowledged = 0;
let refreshing = false;

async function markRead() {
    if (document.hidden || latest <= acknowledged) return;
    const through = latest;
    const response = await fetch(form.dataset.read, {
        method: "POST",
        headers: {"X-CSRFToken": csrf},
        body: new URLSearchParams({through}),
    });
    if (response.ok && !response.redirected) {
        acknowledged = through;
        document.querySelector(".contact-row[aria-current=page]")?.classList.remove("unread");
    }
}

async function refresh(forceScroll = false) {
    if (refreshing) return;
    refreshing = true;
    try {
        const response = await fetch(`${form.dataset.updates}?after=${latest}`);
        if (!response.ok || response.redirected) throw new Error();
        const data = await response.json();
        if (data.html.trim()) {
            const nearBottom = messages.scrollHeight - messages.clientHeight - messages.scrollTop < 120;
            document.getElementById("direct-empty")?.remove();
            messages.insertAdjacentHTML("beforeend", data.html);
            if (nearBottom || forceScroll) messages.scrollTop = messages.scrollHeight;
            latest = data.latest;
        }
        await markRead();
        if (data.more) setTimeout(refresh, 0);
    } catch {
        // The next refresh retries from the last rendered message.
    } finally {
        refreshing = false;
    }
}

form.addEventListener("submit", async event => {
    event.preventDefault();
    if (submit.disabled || !input.value.trim()) return;
    submit.disabled = true;
    submit.setAttribute("aria-busy", "true");
    input.readOnly = true;
    feedback.textContent = "";
    try {
        const response = await fetch(form.action, {
            method: "POST",
            headers: {Accept: "application/json"},
            body: new FormData(form),
        });
        if (response.redirected) {
            location.assign(response.url);
            return;
        }
        const data = await response.json();
        if (!response.ok) {
            feedback.textContent = data.error;
            return;
        }
        input.value = "";
        await refresh(true);
    } catch {
        feedback.textContent = "Не удалось подтвердить отправку. Проверь переписку и соединение.";
    } finally {
        input.readOnly = false;
        submit.disabled = false;
        submit.removeAttribute("aria-busy");
        input.focus();
    }
});

messages.scrollTop = messages.scrollHeight;
refresh();
setInterval(() => { if (!document.hidden) refresh(); }, 3000);
document.addEventListener("visibilitychange", () => { if (!document.hidden) refresh(); });
