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
        cls.poll = Poll.objects.create(question="После пар?", options=["Домой", "В кафе", "В клуб"])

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


class ProfilesAndMessagesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alice = User.objects.create_user("Alice")
        cls.bob = User.objects.create_user("Bob")
        cls.admin = User.objects.create_user("Moderator", is_staff=True)

    def test_edit_profile_does_not_allow_changing_other_accounts_or_permissions(self):
        self.client.force_login(self.alice)
        response = self.client.post(reverse("edit_profile"), {
            "display_name": "Алиса", "bio": "Привет!", "avatar_color": "teal",
            "user": self.bob.pk, "prefix": "АДМИН", "is_banned": "true",
        })
        self.assertRedirects(response, reverse("profile", args=[self.alice.pk]))
        profile = self.alice.profile
        self.assertEqual(profile.display_name, "Алиса")
        self.assertEqual(profile.prefix, "")
        self.assertFalse(profile.is_banned)
        self.client.force_login(self.bob)
        response = self.client.get(reverse("profile", args=[self.alice.pk]))
        self.assertContains(response, "Привет!")
        self.assertContains(response, reverse("direct_thread", args=[self.alice.pk]))

    def test_private_history_and_unread_are_scoped_to_the_pair(self):
        from .models import DirectMessage

        self.client.force_login(self.alice)
        bob_thread = reverse("direct_thread", args=[self.bob.pk])
        content = "Только для Боба <script>alert(1)</script>"
        sent = self.client.post(bob_thread, {"content": content}, HTTP_ACCEPT="application/json")
        self.assertEqual(sent.status_code, 201)
        message = DirectMessage.objects.get()
        self.assertFalse(message.read)
        self.assertEqual(self.client.post(reverse("direct_thread", args=[self.alice.pk]), {"content": "self"}).status_code, 404)
        for reader in (self.bob, self.admin):
            self.client.force_login(reader)
            alice_thread = reverse("direct_thread", args=[self.alice.pk])
            response = self.client.get(alice_thread)
            updates = self.client.get(reverse("direct_updates", args=[self.alice.pk]), {"after": 0}).json()["html"]
            if reader == self.bob:
                self.assertContains(response, "Только для Боба &lt;script&gt;")
                self.assertIn("Только для Боба &lt;script&gt;", updates)
                self.assertNotIn("<script>", updates)
            else:
                self.assertNotContains(response, "Только для Боба")
                self.assertEqual(updates.strip(), "")
                self.client.post(reverse("direct_read", args=[self.alice.pk]), {"through": message.pk})
        message.refresh_from_db()
        self.assertFalse(message.read)
        self.client.force_login(self.bob)
        self.client.post(reverse("direct_read", args=[self.alice.pk]), {"through": message.pk})
        message.refresh_from_db()
        self.assertTrue(message.read)

    def test_muted_member_cannot_send_direct_message(self):
        from .models import DirectMessage, UserProfile

        UserProfile.objects.create(user=self.alice, is_muted=True)
        self.client.force_login(self.alice)
        response = self.client.post(
            reverse("direct_thread", args=[self.bob.pk]), {"content": "Привет"}, HTTP_ACCEPT="application/json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(DirectMessage.objects.exists())

    def test_poll_creation_requires_admin_and_accepts_more_than_three_choices(self):
        url = reverse("create_poll")
        data = {"question": "Когда встречаемся?", "options": "Понедельник\nВторник\nСреда\nЧетверг\nПятница"}
        self.client.force_login(self.alice)
        self.assertEqual(self.client.post(url, data).status_code, 403)
        self.client.force_login(self.admin)
        self.assertRedirects(self.client.post(url, data), reverse("index"))
        poll = Poll.objects.latest("pk")
        self.assertEqual(len(poll.options), 5)
        self.assertContains(self.client.get(reverse("index")), "Пятница")
        self.client.force_login(self.alice)
        self.assertRedirects(self.client.post(reverse("vote", args=[poll.pk]), {"choice": "5"}), reverse("index"))
        self.assertEqual(Vote.objects.get(user=self.alice, poll=poll).choice, 5)
