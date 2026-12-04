from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone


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
    is_muted = models.BooleanField(default=False)
    muted_until = models.DateTimeField(null=True, blank=True)
    is_banned = models.BooleanField(default=False)

    def check_mute_status(self):
        if self.is_muted and self.muted_until:
            if timezone.now() > self.muted_until:
                self.is_muted = False
                self.muted_until = None
                self.save()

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
    first = models.CharField("Первый вариант", max_length=80)
    second = models.CharField("Второй вариант", max_length=80)
    third = models.CharField("Третий вариант", max_length=80)

    def __str__(self):
        return self.question


class Vote(models.Model):
    poll = models.ForeignKey(Poll, on_delete=models.CASCADE, related_name="votes")
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    choice = models.PositiveSmallIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["poll", "user"], name="one_vote_per_poll"),
            models.CheckConstraint(condition=models.Q(choice__range=(1, 3)), name="valid_poll_choice"),
        ]
