const container = document.getElementById("news-messages");
const form = document.getElementById("news-form");
const input = document.getElementById("news-input");
const status = document.getElementById("news-status");
const submitButton = form?.querySelector("button");
const emptyState = document.getElementById("news-empty-state");
const protocol = window.location.protocol === "https:" ? "wss" : "ws";
let socket = null;
let reconnectTimer = null;

function updateStatus(text, connected = false) {
    status.textContent = text;
    status.classList.toggle("connected", connected);
    updateSubmitButton();
}

function updateSubmitButton() {
    if (submitButton) {
        submitButton.disabled = socket?.readyState !== WebSocket.OPEN || !input.value.trim();
    }
}

function removeEmpty() {
    const empty = document.getElementById("news-empty");
    if (empty) empty.remove();
}

function addNews(data) {
    if (container.querySelector('[data-news-id="' + CSS.escape(String(data.id)) + '"]')) return;
    removeEmpty();

    const article = document.createElement("article");
    article.className = "news-item";
    article.dataset.newsId = data.id;

    const meta = document.createElement("div");
    meta.className = "news-meta";

    if (data.prefix) {
        const prefix = document.createElement("span");
        prefix.className = "user-prefix";
        prefix.textContent = data.prefix;
        if (data.prefix_color) prefix.style.color = data.prefix_color;
        meta.appendChild(prefix);
    }

    const username = document.createElement("strong");
    username.textContent = data.username;
    meta.appendChild(username);

    const badge = document.createElement("span");
    badge.className = "admin-badge";
    badge.textContent = "АДМИН";
    meta.appendChild(badge);

    const time = document.createElement("time");
    time.textContent = data.created_at;
    meta.appendChild(time);

    if (form) {
        const button = document.createElement("button");
        button.className = "news-delete";
        button.type = "button";
        button.dataset.deleteId = data.id;
        button.title = "Удалить новость";
        button.setAttribute("aria-label", "Удалить новость");
        button.textContent = "×";
        meta.appendChild(button);
    }

    const text = document.createElement("div");
    text.className = "news-text";
    text.textContent = data.text;

    article.append(meta, text);
    container.prepend(article);
}

function removeNews(id) {
    const item = container.querySelector('[data-news-id="' + CSS.escape(String(id)) + '"]');
    if (item) item.remove();

    if (!container.querySelector("[data-news-id], #news-empty")) {
        container.append(emptyState.content.cloneNode(true));
    }
}

function showSystem(text) {
    const item = document.createElement("article");
    item.className = "news-item news-system";
    item.textContent = text;
    container.prepend(item);
    container.scrollTop = 0;
}

function connect() {
    if (socket && (socket.readyState === WebSocket.OPEN || socket.readyState === WebSocket.CONNECTING)) return;

    updateStatus("Подключение...");
    socket = new WebSocket(`${protocol}://${window.location.host}/ws/news/`);

    socket.addEventListener("open", () => {
        updateStatus("В сети", true);
    });

    socket.addEventListener("message", event => {
        const data = JSON.parse(event.data);

        if (data.type === "news") addNews(data);
        if (data.type === "news_deleted") removeNews(data.id);
        if (data.type === "system") showSystem(data.message);
    });

    socket.addEventListener("error", () => updateStatus("Ошибка соединения"));

    socket.addEventListener("close", event => {
        if (event.code === 4401) {
            updateStatus("Нужна авторизация");
            return;
        }
        if (event.code === 4003) {
            updateStatus("Доступ запрещён");
            return;
        }
        updateStatus("Нет соединения");
        clearTimeout(reconnectTimer);
        reconnectTimer = setTimeout(connect, 2000);
    });
}

if (form) {
    form.addEventListener("submit", event => {
        event.preventDefault();
        const text = input.value.trim();

        if (!text || !socket || socket.readyState !== WebSocket.OPEN) return;

        socket.send(JSON.stringify({type: "message", message: text}));
        input.value = "";
        container.scrollTop = 0;
        updateSubmitButton();
        input.focus();
    });

    input.addEventListener("input", updateSubmitButton);
}

container.addEventListener("click", event => {
    const button = event.target.closest("[data-delete-id]");
    if (!button || !form || !socket || socket.readyState !== WebSocket.OPEN) return;

    socket.send(JSON.stringify({
        type: "delete_news",
        id: Number(button.dataset.deleteId)
    }));
});

connect();
