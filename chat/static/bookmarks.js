document.addEventListener("click", async event => {
    const button = event.target.closest("[data-bookmark]");
    if (!button || button.disabled) return;

    const feedback = document.getElementById("bookmark-feedback");
    const save = button.getAttribute("aria-pressed") !== "true";
    button.disabled = true;
    try {
        const response = await fetch(button.dataset.bookmark, {
            method: "POST",
            headers: {"X-CSRFToken": document.querySelector("[name=csrfmiddlewaretoken]").value},
            body: new URLSearchParams({saved: save ? "1" : "0"}),
        });
        if (!response.ok || response.redirected) throw new Error();
        const {saved} = await response.json();
        if (!saved && button.closest("[data-saved-list]")) {
            location.reload();
            return;
        }
        button.setAttribute("aria-pressed", String(saved));
        button.title = saved ? "Убрать из избранного" : "В избранное";
        feedback.textContent = saved ? "Сообщение в избранном" : "Закладка снята";
    } catch {
        feedback.textContent = "Не удалось изменить закладку. Обнови страницу и попробуй ещё раз.";
    } finally {
        button.disabled = false;
    }
});
