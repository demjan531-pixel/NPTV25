from django import forms

from .models import DirectMessage, Poll, UserProfile
from .profile_images import prepare_profile_image


class ProfileForm(forms.ModelForm):
    avatar_upload = forms.FileField(label="Аватарка", required=False)
    banner_upload = forms.FileField(label="Шапка", required=False)
    remove_avatar = forms.BooleanField(label="Убрать аватарку", required=False)
    remove_banner = forms.BooleanField(label="Убрать шапку", required=False)

    class Meta:
        model = UserProfile
        fields = ["display_name", "status_text", "bio", "avatar_color", "banner_color"]
        labels = {
            "display_name": "Имя на сайте", "status_text": "Статус", "bio": "О себе",
            "avatar_color": "Цвет аватара", "banner_color": "Цвет шапки",
        }
        widgets = {
            "display_name": forms.TextInput(attrs={"placeholder": "Имя или ник"}),
            "status_text": forms.TextInput(attrs={"placeholder": "Чем сейчас занят?"}),
            "bio": forms.Textarea(attrs={"rows": 4}),
        }

    def __init__(self, *args, can_use_gif=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.can_use_gif = can_use_gif
        accept = "image/jpeg,image/png,image/webp"
        if can_use_gif:
            accept += ",image/gif"
        for field in ("avatar_upload", "banner_upload"):
            self.fields[field].widget.attrs["accept"] = accept
        self.fields["banner_color"].choices = [("", "Как у аватара"), *UserProfile.PROFILE_COLORS]

    def clean_avatar_upload(self):
        return self.prepare_upload("avatar_upload", (384, 384))

    def clean_banner_upload(self):
        return self.prepare_upload("banner_upload", (1200, 600))

    def prepare_upload(self, field, size):
        upload = self.cleaned_data[field]
        if upload:
            return prepare_profile_image(upload, can_use_gif=self.can_use_gif, size=size)


class DirectMessageForm(forms.ModelForm):
    class Meta:
        model = DirectMessage
        fields = ["content"]
        widgets = {"content": forms.TextInput(attrs={
            "placeholder": "Личное сообщение…",
            "aria-label": "Личное сообщение",
            "autocomplete": "off",
        })}


class PollForm(forms.ModelForm):
    options = forms.CharField(
        label="Варианты ответа",
        help_text="От 2 до 12 вариантов. Каждый с новой строки и до 80 символов.",
        max_length=1100,
        widget=forms.Textarea(attrs={"rows": 6, "placeholder": "Первый вариант\nВторой вариант"}),
    )

    class Meta:
        model = Poll
        fields = ["question", "options"]
        widgets = {"question": forms.TextInput(attrs={"placeholder": "Что спросим у группы?"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.initial["options"] = "\n".join(self.instance.options)
            self.fields["options"].disabled = True

    def clean_options(self):
        options = [line.strip() for line in self.cleaned_data["options"].splitlines() if line.strip()]
        if not 2 <= len(options) <= 12 or any(len(option) > 80 for option in options):
            raise forms.ValidationError("Укажи от 2 до 12 вариантов длиной до 80 символов.")
        if len({option.casefold() for option in options}) != len(options):
            raise forms.ValidationError("Варианты не должны повторяться.")
        return options
