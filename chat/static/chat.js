const messages = document.getElementById("messages");
const form = document.getElementById("message-form");
const input = document.getElementById("message-input");
const activeUsers = document.getElementById("active-users");
const onlineCount = document.getElementById("online-count");
const status = document.getElementById("connection-status");
const submitButton = form.querySelector("button");
const emptyState = document.getElementById("chat-empty-state");
const currentUsername = form.dataset.username;
const currentUserIsAdmin = form.dataset.isAdmin === "true";
const protocol = window.location.protocol === "https:" ? "wss" : "ws";
let socket = null;
let reconnectTimer = null;
let heartbeatTimer = null;

function isNearBottom() {
    return messages.scrollHeight - messages.scrollTop - messages.clientHeight < 100;
}

function scrollToBottom() {
    messages.scrollTop = messages.scrollHeight;
}

function removeEmptyState() {
    const empty = document.getElementById("empty-chat");
    if (empty) empty.remove();
}

function addDeleteButton(meta, id) {
    if (!currentUserIsAdmin) return;
    const button = document.createElement("button");
    button.type = "button";
    button.className = "delete-message";
    button.dataset.deleteId = id;
    button.title = "Удалить сообщение";
    button.setAttribute("aria-label", "Удалить сообщение");
    button.textContent = "×";
    meta.appendChild(button);
}

function profileLink(user, className) {
    const link = document.createElement(user.user_id ? "a" : "span");
    link.className = className;
    if (user.user_id) link.href = form.dataset.profileUrl.replace("/0/", `/${user.user_id}/`);
    return link;
}

function addMessage(data) {
    const shouldScroll = isNearBottom();
    removeEmptyState();

    if (messages.querySelector(`[data-message-id="${CSS.escape(String(data.id))}"]`)) return;

    const article = document.createElement("article");
    article.className = "chat-message" + (data.is_me ? " own-message" : "");
    article.dataset.messageId = data.id;

    const meta = document.createElement("div");
    meta.className = "message-meta";

    const displayName = data.display_name || data.username;
    const avatarLink = profileLink(data, "chat-avatar");
    avatarLink.setAttribute("aria-label", `Профиль ${data.username}`);
    const avatar = document.createElement("span");
    avatar.className = "avatar avatar-" + (data.avatar_color || "violet");
    avatar.setAttribute("aria-hidden", "true");
    if (data.avatar_image_id) {
        const image = document.createElement("img");
        image.src = form.dataset.avatarUrl.replace("/0/", `/${data.avatar_image_id}/`);
        image.alt = "";
        avatar.appendChild(image);
    } else {
        avatar.textContent = Array.from(displayName)[0];
    }
    avatarLink.appendChild(avatar);

    if (data.prefix) {
        const prefix = document.createElement("span");
        prefix.className = "user-prefix";
        prefix.textContent = data.prefix;
        if (data.prefix_color) prefix.style.color = data.prefix_color;
        meta.appendChild(prefix);
    }

    const username = profileLink(data, "message-author");
    username.textContent = displayName;
    meta.appendChild(username);

    if (data.is_admin) {
        const badge = document.createElement("span");
        badge.className = "admin-badge";
        badge.textContent = "АДМИН";
        meta.appendChild(badge);
    }

    const time = document.createElement("time");
    time.textContent = data.created_at;
    meta.appendChild(time);
    const bookmark = document.getElementById("new-bookmark").content.firstElementChild.cloneNode(true);
    bookmark.dataset.bookmark = bookmark.dataset.bookmark.replace("/0/", `/${data.id}/`);
    meta.appendChild(bookmark);
    addDeleteButton(meta, data.id);

    const text = document.createElement("div");
    text.className = "message-text";
    text.textContent = data.text;

    article.append(avatarLink, meta, text);
    messages.appendChild(article);
    if (shouldScroll) scrollToBottom();
}

function removeMessage(id) {
    const article = messages.querySelector(`[data-message-id="${CSS.escape(String(id))}"]`);
    if (article) article.remove();

    if (!messages.querySelector("[data-message-id], #empty-chat")) {
        messages.append(emptyState.content.cloneNode(true));
    }
}

function renderUsers(users) {
    activeUsers.replaceChildren();
    onlineCount.textContent = users.length;

    users.forEach(user => {
        const item = document.createElement("div");
        item.className = "active-user";

        const dot = document.createElement("span");
        dot.className = "online-dot";
        dot.setAttribute("aria-hidden", "true");
        item.appendChild(dot);

        if (user.prefix) {
            const prefix = document.createElement("span");
            prefix.className = "user-prefix";
            prefix.textContent = user.prefix;
            if (user.prefix_color) prefix.style.color = user.prefix_color;
            item.appendChild(prefix);
        }

        const name = profileLink(user, "active-user-name");
        name.textContent = user.display_name || user.username;
        name.title = user.username;

        if (user.username === currentUsername) name.classList.add("current-user");

        item.appendChild(name);

        if (user.is_admin) {
            const badge = document.createElement("span");
            badge.className = "admin-badge user-admin-badge";
            badge.textContent = "АДМИН";
            item.appendChild(badge);
        }

        activeUsers.appendChild(item);
    });
}

function updateStatus(text, connected = false) {
    status.textContent = text;
    status.classList.toggle("connected", connected);
    updateSubmitButton();
}

function updateSubmitButton() {
    submitButton.disabled = socket?.readyState !== WebSocket.OPEN || !input.value.trim();
}

function startHeartbeat() {
    clearInterval(heartbeatTimer);
    heartbeatTimer = setInterval(() => {
        if (socket && socket.readyState === WebSocket.OPEN) {
            socket.send(JSON.stringify({type: "heartbeat"}));
        }
    }, 15000);
}

function showSystemMessage(text, error = false) {
    const article = document.createElement("article");
    article.className = "chat-message";

    const meta = document.createElement("div");
    meta.className = "message-meta";

    const username = document.createElement("strong");
    username.textContent = "Система";

    const message = document.createElement("div");
    message.className = "message-text";
    message.textContent = text;
    if (error) message.classList.add("is-error");

    meta.appendChild(username);
    article.append(meta, message);
    messages.appendChild(article);
    scrollToBottom();
}

function connectSocket() {
    if (socket && (socket.readyState === WebSocket.OPEN || socket.readyState === WebSocket.CONNECTING)) return;

    updateStatus("Подключение...");
    socket = new WebSocket(`${protocol}://${window.location.host}/ws/chat/`);

    socket.addEventListener("open", () => {
        updateStatus("В сети", true);
        startHeartbeat();
    });

    socket.addEventListener("close", event => {
        clearInterval(heartbeatTimer);
        renderUsers([]);

        if (event.code === 4401) {
            updateStatus("Нужна авторизация");
            return;
        }
        if (event.code === 4003) {
            updateStatus("Чат недоступен");
            return;
        }

        updateStatus("Нет соединения");
        clearTimeout(reconnectTimer);
        reconnectTimer = setTimeout(connectSocket, 2000);
    });

    socket.addEventListener("error", () => updateStatus("Ошибка соединения"));

    socket.addEventListener("message", event => {
        const data = JSON.parse(event.data);

        if (data.type === "message") addMessage(data);
        if (data.type === "message_deleted") removeMessage(data.id);

        if (data.type === "chat_cleared") {
            messages.replaceChildren(emptyState.content.cloneNode(true));
        }

        if (data.type === "presence") renderUsers(data.users);
        if (data.type === "system") showSystemMessage(data.message, data.error);

        if (data.type === "force_disconnect") {
            alert(data.reason || "Ты отключён от чата.");
            socket.close();
        }
    });
}

form.addEventListener("submit", event => {
    event.preventDefault();
    const text = input.value.trim();

    if (!text || !socket || socket.readyState !== WebSocket.OPEN) return;

    socket.send(JSON.stringify({type: "message", message: text}));
    input.value = "";
    storeDraft();
    updateSubmitButton();
    input.focus();
});

messages.addEventListener("click", event => {
    const button = event.target.closest("[data-delete-id]");
    if (!button || !currentUserIsAdmin) return;
    if (!socket || socket.readyState !== WebSocket.OPEN) return;

    const id = Number(button.dataset.deleteId);
    if (!Number.isInteger(id)) return;

    socket.send(JSON.stringify({type: "delete_message", id:id}));
});

const draftKey = "nptv25:chat:draft:" + form.dataset.userId;
function storeDraft() {
    try {
        if (input.value) localStorage.setItem(draftKey, input.value);
        else localStorage.removeItem(draftKey);
    } catch {
        // Chat remains usable when the browser disables local storage.
    }
}
try {
    input.value = localStorage.getItem(draftKey) || "";
} catch {}
input.addEventListener("input", () => {
    storeDraft();
    updateSubmitButton();
});

connectSocket();
scrollToBottom();

const mobileLayout = window.matchMedia("(max-width: 1000px)");
const membersPanel = document.querySelector(".chat-sidebar");
function resizeMembersPanel() {
    membersPanel.open = !mobileLayout.matches;
}
resizeMembersPanel();
mobileLayout.addEventListener("change", resizeMembersPanel);
