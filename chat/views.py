import re

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import connection
from django.db.models import Exists, OuterRef, Q
from django.http import HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.utils.timezone import localtime
from django.views.decorators.http import require_POST

from .models import Message, NewsMessage, UserProfile


def message_history(user):
    saved = user.saved_messages.filter(pk=OuterRef("pk"))
    return Message.objects.select_related("user", "user__profile").annotate(is_saved=Exists(saved))


@login_required
def chat_page(request):
    recent_messages = (
        message_history(request.user)
        .order_by("-timestamp", "-pk")[:100]
    )

    messages = []

    for message in reversed(list(recent_messages)):
        profile = getattr(message.user, "profile", None)

        messages.append({
            "id": message.id,
            "user_id": message.user_id,
            "username": message.user.username,
            "display_name": getattr(profile, "display_name", "") or message.user.username,
            "avatar_color": getattr(profile, "avatar_color", "violet"),
            "avatar_image_id": getattr(profile, "avatar_image_id", None),
            "prefix": getattr(profile, "prefix", "") or "",
            "prefix_color": getattr(profile, "prefix_color", "") or "",
            "is_admin": (
                message.user.is_staff or
                message.user.is_superuser
            ),
            "is_saved": message.is_saved,
            "is_me": message.user_id == request.user.id,
            "text": message.content,
            "created_at": localtime(message.timestamp).strftime("%H:%M"),
        })

    current_profile, _ = UserProfile.objects.get_or_create(user=request.user)

    return render(
        request,
        "chat/chat.html",
        {
            "messages": messages,
            "is_admin": (
                request.user.is_staff or
                request.user.is_superuser
            ),
            "current_prefix": current_profile.prefix or "",
        },
    )


@login_required
def news_page(request):
    recent_news = (
        NewsMessage.objects.select_related("user", "user__profile")
        .order_by("-timestamp", "-pk")[:100]
    )

    news = []

    for item in recent_news:
        profile = getattr(item.user, "profile", None)

        news.append({
            "id": item.id,
            "username": item.user.username,
            "prefix": getattr(profile, "prefix", "") or "",
            "prefix_color": getattr(profile, "prefix_color", "") or "",
            "is_admin": (
                item.user.is_staff or
                item.user.is_superuser
            ),
            "text": item.content,
            "created_at": localtime(item.timestamp).strftime("%d.%m.%Y %H:%M"),
        })

    return render(
        request,
        "chat/news.html",
        {
            "news": news,
            "is_admin": (
                request.user.is_staff or
                request.user.is_superuser
            ),
        },
    )


@login_required
def library(request):
    saved_only = request.resolver_match.url_name == "saved"
    query = request.GET.get("q", "").strip()[:160]
    history = message_history(request.user)
    if saved_only:
        history = history.filter(is_saved=True)
    if query:
        if connection.vendor == "sqlite":
            # SQLite LIKE ignores case only for ASCII. REGEXP uses Unicode matching.
            literal = re.escape(query)
            history = history.filter(Q(content__iregex=literal) | Q(user__username__iregex=literal))
        else:
            history = history.filter(Q(content__icontains=query) | Q(user__username__icontains=query))
    elif not saved_only:
        history = history.none()

    page = Paginator(history.order_by("-timestamp", "-pk"), 25).get_page(request.GET.get("page"))
    return render(request, "chat/library.html", {"saved_only": saved_only, "query": query, "page_obj": page})


@login_required
@require_POST
def bookmark(request, pk):
    desired = request.POST.get("saved")
    if desired not in ("0", "1"):
        return HttpResponseBadRequest()
    item = get_object_or_404(Message, pk=pk)
    if desired == "1":
        item.saved_by.add(request.user)
    else:
        item.saved_by.remove(request.user)
    return JsonResponse({"saved": desired == "1"})
