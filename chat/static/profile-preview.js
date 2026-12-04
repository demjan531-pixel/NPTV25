const form = document.getElementById("profile-form");
const preview = document.querySelector(".profile-preview");
const fields = form.elements;
const avatar = preview.querySelector(".avatar");
const banner = preview.querySelector(".profile-banner");

function connectImage(slot, container, alt) {
    const upload = fields.namedItem(`${slot}_upload`);
    const remove = fields.namedItem(`remove_${slot}`);
    const original = container.querySelector("img")?.src;
    const image = document.createElement("img");
    image.alt = alt;
    let localUrl;
    let source;

    upload.addEventListener("change", () => {
        if (localUrl) URL.revokeObjectURL(localUrl);
        localUrl = upload.files[0] ? URL.createObjectURL(upload.files[0]) : null;
        if (localUrl) remove.checked = false;
    });
    remove.addEventListener("change", () => {
        if (!remove.checked) return;
        upload.value = "";
        if (localUrl) URL.revokeObjectURL(localUrl);
        localUrl = null;
    });

    return (fallback = "") => {
        const nextSource = remove.checked ? null : localUrl || original;
        if (nextSource) {
            if (source !== nextSource) {
                image.src = nextSource;
                container.replaceChildren(image);
            }
        } else {
            container.textContent = fallback;
        }
        source = nextSource;
    };
}

const renderAvatar = connectImage("avatar", avatar, "");
const renderBanner = connectImage("banner", banner, "");
function updatePreview() {
    const name = fields.display_name.value.trim() || preview.dataset.username;
    const avatarColor = fields.avatar_color.value;
    const bannerColor = fields.banner_color.value || avatarColor;
    preview.querySelector("[data-preview-name]").textContent = name;
    preview.querySelector("[data-preview-status]").textContent = fields.status_text.value;
    preview.querySelector("[data-preview-bio]").textContent = fields.bio.value;
    avatar.className = `avatar avatar-${avatarColor}`;
    banner.className = `profile-banner avatar-${bannerColor}`;
    renderAvatar(Array.from(name)[0]);
    renderBanner();
}
form.addEventListener("input", updatePreview);
form.addEventListener("change", updatePreview);
updatePreview();
