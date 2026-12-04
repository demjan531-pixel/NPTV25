from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.paginator import Paginator
from django.db import connection, transaction
from django.db.models import Exists, OuterRef, Q, Subquery
from django.http import HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .forms import DirectMessageForm, ProfileForm
from .models import DirectMessage, UserProfile


def open_members():
    return User.objects.filter(is_active=True).select_related("profile")


@login_required
def profile(request, pk):
    member = get_object_or_404(open_members(), pk=pk)
    return render(request, "chat/profile.html", {"member": member})


@login_required
@require_http_methods(["GET", "POST"])
def edit_profile(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    form = ProfileForm(request.POST if request.method == "POST" else None, instance=profile)
    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("profile", pk=request.user.pk)
    return render(request, "chat/edit_profile.html", {"form": form})


def thread_messages(user_id, peer_id):
    return DirectMessage.objects.filter(
        Q(sender_id=user_id, recipient_id=peer_id) | Q(sender_id=peer_id, recipient_id=user_id),
    )


def available_peers(user):
    return open_members().exclude(pk=user.pk)


def inbox_context(user):
    contacts = available_peers(user)
    threads = contacts.annotate(
        latest_id=Subquery(thread_messages(user.pk, OuterRef("pk")).order_by("-pk").values("pk")[:1]),
        unread=Exists(DirectMessage.objects.filter(sender_id=OuterRef("pk"), recipient=user, read=False)),
    ).filter(latest_id__isnull=False).order_by("-latest_id")
    return {"threads": threads}


@never_cache
@login_required
def inbox(request):
    query = request.GET.get("q", "").strip()[:150]
    contacts = available_peers(request.user).order_by("username")
    if query:
        contacts = contacts.filter(Q(username__icontains=query) | Q(profile__display_name__icontains=query))
    context = inbox_context(request.user)
    context.update(query=query, contacts=Paginator(contacts, 30).get_page(request.GET.get("page")))
    return render(request, "chat/inbox.html", context)


def create_direct_message(sender, recipient, content):
    with transaction.atomic():
        if connection.features.has_select_for_update:
            # Keep committed message IDs in order within this conversation for incremental updates.
            User.objects.select_for_update().get(pk=min(sender.pk, recipient.pk))
        DirectMessage.objects.create(sender=sender, recipient=recipient, content=content)


def cursor(value):
    if value and value.isascii() and value.isdecimal() and len(value) <= 18:
        return int(value)
    return None


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def direct_thread(request, pk):
    peer = get_object_or_404(available_peers(request.user), pk=pk)
    form = DirectMessageForm(request.POST if request.method == "POST" else None)
    if request.method == "POST":
        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        if profile.is_banned or profile.check_mute_status():
            form.add_error("content", "Отправка сообщений для твоего аккаунта ограничена.")
        wants_json = request.headers.get("Accept") == "application/json"
        if form.is_valid():
            create_direct_message(request.user, peer, form.cleaned_data["content"])
            if wants_json:
                return JsonResponse({"sent": True}, status=201)
            return redirect("direct_thread", pk=peer.pk)
        if wants_json:
            return JsonResponse({"error": form.errors["content"][0]}, status=400)

    history = thread_messages(request.user.pk, peer.pk).select_related("sender", "sender__profile")
    before = cursor(request.GET.get("before"))
    if before:
        history = history.filter(pk__lt=before)
    items = list(history.order_by("-pk")[:101])
    context = inbox_context(request.user)
    context.update(
        peer=peer, form=form, direct_messages=reversed(items[:100]),
        older=items[99].pk if len(items) > 100 else None,
        latest=items[0].pk if items else 0,
        browsing_history=before is not None,
    )
    return render(request, "chat/inbox.html", context, status=400 if form.errors else 200)


@never_cache
@login_required
@require_GET
def direct_updates(request, pk):
    peer = get_object_or_404(available_peers(request.user), pk=pk)
    after = cursor(request.GET.get("after"))
    if after is None:
        return HttpResponseBadRequest()
    items = list(thread_messages(request.user.pk, peer.pk).filter(pk__gt=after)
                 .select_related("sender", "sender__profile").order_by("pk")[:101])
    return JsonResponse({
        "html": render_to_string("chat/direct_messages.html", {"direct_messages": items[:100]}),
        "latest": items[:100][-1].pk if items else after,
        "more": len(items) > 100,
    })


@never_cache
@login_required
@require_POST
def direct_read(request, pk):
    peer = get_object_or_404(available_peers(request.user), pk=pk)
    through = cursor(request.POST.get("through"))
    if through is None:
        return HttpResponseBadRequest()
    DirectMessage.objects.filter(sender=peer, recipient=request.user, read=False, pk__lte=through).update(read=True)
    return JsonResponse({"read": True})
