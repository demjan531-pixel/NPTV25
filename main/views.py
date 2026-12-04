from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.http import HttpResponseBadRequest, HttpResponseForbidden
from django.views.decorators.http import require_POST
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme

from chat.forms import PollForm
from chat.models import Message, NewsMessage, Poll, Vote

from .forms import RegisterForm


def index(request):
    poll = Poll.objects.order_by("-pk").first()
    context = {"poll": poll, "can_create_poll": request.user.is_staff or request.user.is_superuser}
    if poll:
        totals = dict(poll.votes.values_list("choice").annotate(total=Count("pk")))
        total = sum(totals.values())
        selected = None
        if request.user.is_authenticated:
            selected = poll.votes.filter(user=request.user).values_list("choice", flat=True).first()
        context.update(
            total=total,
            choices=[
                {"id": i, "label": label, "selected": i == selected,
                 "percent": round(100 * totals.get(i, 0) / total) if total else 0}
                for i, label in enumerate(poll.options, 1)
            ],
        )
    if request.user.is_authenticated:
        context["last_chat"] = Message.objects.select_related("user").order_by("-timestamp", "-pk").first()
        context["last_news"] = NewsMessage.objects.order_by("-timestamp", "-pk").first()
        context["saved_count"] = request.user.saved_messages.count()
    return render(request, "index.html", context)


@login_required
@require_POST
def vote(request, pk):
    poll = Poll.objects.order_by("-pk").first()
    if poll is None or pk != poll.pk:
        return redirect("index")
    choice = request.POST.get("choice")
    if choice not in {str(i) for i in range(1, len(poll.options) + 1)}:
        return HttpResponseBadRequest()
    Vote.objects.update_or_create(user=request.user, poll=poll, defaults={"choice": int(choice)})
    return redirect("index")


@login_required
def create_poll(request):
    if not (request.user.is_staff or request.user.is_superuser):
        return HttpResponseForbidden("Опросы могут создавать только администраторы.")
    form = PollForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("index")
    return render(request, "poll_form.html", {"form": form})


def register(request):
    next_url = request.POST.get("next", request.GET.get("next", ""))
    if not url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        next_url = ""

    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            form.save()
            query = {"next": next_url} if next_url else None
            return redirect(reverse("login", query=query))
    else:
        form = RegisterForm()

    return render(request, "registration/register.html", {"form": form, "next": next_url})


def terms(request):
    return render(request, "terms.html")
