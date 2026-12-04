from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone


class ProfileImage(models.Model):
    owner = models.ForeignKey(User, on_delete=models.CASCADE)
    content_type = models.CharField(max_length=16)
    data = models.BinaryField()


class UserProfile(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='profile'
    )
    prefix = models.CharField(
        max_length=50,
        blank=True,
        null=True,
        default=''
    )
    prefix_color = models.CharField(
        max_length=20,
        blank=True,
        default="",
    )
    display_name = models.CharField(max_length=50, blank=True)
    bio = models.CharField(max_length=300, blank=True)
    status_text = models.CharField(max_length=80, blank=True)
    avatar_image = models.ForeignKey(ProfileImage, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    banner_image = models.ForeignKey(ProfileImage, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    PROFILE_COLORS = [
        ("violet", "Сиреневый"),
        ("blue", "Синий"),
        ("teal", "Бирюзовый"),
        ("rose", "Розовый"),
        ("amber", "Янтарный"),
    ]
    avatar_color = models.CharField(max_length=12, default="violet", choices=PROFILE_COLORS)
    banner_color = models.CharField(max_length=12, blank=True, choices=PROFILE_COLORS)
    is_muted = models.BooleanField(default=False)
    muted_until = models.DateTimeField(null=True, blank=True)
    is_banned = models.BooleanField(default=False)

    def check_mute_status(self):
        if self.is_muted and self.muted_until:
            if timezone.now() > self.muted_until:
                self.is_muted = False
                self.muted_until = None
                self.save(update_fields=["is_muted", "muted_until"])

        return self.is_muted


class Message(models.Model):
    saved_by = models.ManyToManyField(User, related_name="saved_messages", blank=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    content = models.TextField(default="")
    timestamp = models.DateTimeField(default=timezone.now)


class NewsMessage(models.Model):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="news_messages",
    )
    content = models.TextField(max_length=2000)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["timestamp"]


class Poll(models.Model):
    question = models.CharField("Вопрос", max_length=160)
    options = models.JSONField("Варианты ответа", default=list)

    def __str__(self):
        return self.question


class Vote(models.Model):
    poll = models.ForeignKey(Poll, on_delete=models.CASCADE, related_name="votes")
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    choice = models.PositiveSmallIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["poll", "user"], name="one_vote_per_poll"),
            models.CheckConstraint(condition=models.Q(choice__range=(1, 12)), name="valid_poll_choice"),
        ]


class DirectMessage(models.Model):
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name="sent_direct_messages")
    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name="received_direct_messages")
    content = models.CharField(max_length=2000)
    timestamp = models.DateTimeField(auto_now_add=True)
    read = models.BooleanField(default=False)

    class Meta:
        indexes = [models.Index(fields=["sender", "recipient", "id"], name="direct_message_pair_idx")]
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(sender=models.F("recipient")),
                name="direct_message_distinct_users",
            ),
        ]
