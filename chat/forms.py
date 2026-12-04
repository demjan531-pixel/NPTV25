from django import forms

from .models import DirectMessage, Poll, UserProfile


class ProfileForm(forms.ModelForm):
    class Meta:
        model = UserProfile
        fields = ["display_name", "bio", "avatar_color"]
        labels = {"display_name": "Имя на сайте", "bio": "О себе", "avatar_color": "Цвет аватара"}
        widgets = {
            "display_name": forms.TextInput(attrs={"placeholder": "Имя или ник"}),
            "bio": forms.Textarea(attrs={"rows": 4}),
        }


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
