from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Message, NewsMessage, Poll, Vote


class GroupHubTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.me = User.objects.create_user("Паша")
        cls.other = User.objects.create_user("Лена")
        cls.message = Message.objects.create(user=cls.other, content="Встреча за корпусом")
        cls.news = NewsMessage.objects.create(user=cls.me, content="Новый кабинет")
        cls.poll = Poll.objects.create(question="После пар?", first="Домой", second="В кафе", third="В клуб")

    def test_guest_visibility(self):
        for name in ("saved", "search", "chat", "news"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 302)
        home = self.client.get(reverse("index"))
        self.assertNotContains(home, self.message.content)
        self.assertNotContains(home, self.news.content)

    def test_news_and_chat_for_existing_users_without_profiles(self):
        self.client.force_login(self.me)
        self.assertContains(self.client.get(reverse("chat")), self.message.content)
        self.assertContains(self.client.get(reverse("news")), self.news.content)
        self.assertContains(self.client.get(reverse("index")), self.news.content)

    def test_private_idempotent_bookmarks(self):
        self.client.force_login(self.me)
        url = reverse("bookmark", args=[self.message.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        for _ in range(2):
            self.assertEqual(self.client.post(url, {"saved": "1"}).json(), {"saved": True})
        self.assertContains(self.client.get(reverse("saved")), self.message.content)
        self.client.force_login(self.other)
        self.assertNotContains(self.client.get(reverse("saved")), self.message.content)
        self.client.post(url, {"saved": "0"})
        self.assertEqual(self.me.saved_messages.count(), 1)
        self.message.delete()
        self.assertFalse(self.me.saved_messages.exists())

    def test_search_includes_older_than_latest_hundred_and_literal_matches(self):
        Message.objects.bulk_create([Message(user=self.me, content="другое") for _ in range(101)])
        self.client.force_login(self.me)
        self.assertNotContains(self.client.get(reverse("chat")), self.message.content)
        for query in ("вСТРЕЧА", "лена"):
            result = self.client.get(reverse("search"), {"q": query})
            self.assertContains(result, self.message.content)
        self.assertNotContains(self.client.get(reverse("search"), {"q": ".*"}), self.message.content)

    def test_one_changeable_vote(self):
        self.client.force_login(self.me)
        url = reverse("vote", args=[self.poll.pk])
        for option in ("1", "3", "3"):
            self.assertRedirects(self.client.post(url, {"choice": option}), reverse("index"))
        self.assertEqual(Vote.objects.get(user=self.me).choice, 3)
        response = self.client.get(reverse("index"))
        self.assertEqual(response.context["total"], 1)
        self.assertEqual(response.context["choices"][2]["percent"], 100)
        self.assertEqual(self.client.post(url, {"choice": "4"}).status_code, 400)
