from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.text import slugify
from django.utils.translation import gettext_lazy as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST
from django_ratelimit.decorators import ratelimit

from apps.dashboard import services as dashboard_services
from apps.processes.models import UserProcessProgress

from . import services
from .forms import WalletItemForm
from .models import WalletItem
from .validators import CONTENT_TYPES_BY_EXTENSION


def _own_item_or_404(request, pk):
    return get_object_or_404(WalletItem, pk=pk, user=request.user)


def _safe_next_url(request, fallback):
    candidate = request.POST.get("next", "")
    if candidate and url_has_allowed_host_and_scheme(
        candidate, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return candidate
    return fallback


@login_required
@never_cache
def wallet_home_view(request):
    dashboard_services.sync_notifications(request.user)
    category = services.valid_category(request.GET.get("category", "").strip())
    query = request.GET.get("q", "").strip()
    items = services.annotate_items(services.filter_items(request.user, category, query))
    context = {
        "items": items,
        "category": category,
        "query": query,
        "filters": services.get_category_filters(request.user, reverse("wallet:home"), category, query),
        "total_count": services.get_user_items(request.user).count(),
        "expiring_count": services.get_expiring_items(request.user).count(),
        "page_title": _("Wallet"),
    }
    context.update(dashboard_services.get_sidebar_context(request.user))
    return render(request, "wallet/home.html", context)


@login_required
@never_cache
def quick_access_view(request):
    context = {
        "pinned_items": _with_qr(services.annotate_items(services.get_pinned_items(request.user))),
        "recent_items": services.annotate_items(services.get_recent_unpinned_items(request.user)),
        "page_title": _("Quick Access"),
    }
    return render(request, "wallet/quick_access.html", context)


def _with_qr(items):
    for item in items:
        item.qr_svg = services.render_qr_svg(item.qr_payload) if item.qr_payload else None
    return items


@login_required
@never_cache
def item_detail_view(request, pk):
    item = _own_item_or_404(request, pk)
    services.annotate_items([item])
    _with_qr([item])
    context = {"item": item, "page_title": item.title}
    context.update(dashboard_services.get_sidebar_context(request.user))
    return render(request, "wallet/item_detail.html", context)


@login_required
@never_cache
@ratelimit(key="user", rate="30/m", method="POST", block=True)
def item_create_view(request):
    if request.method == "POST":
        form = WalletItemForm(request.POST, request.FILES, user=request.user)
        if form.is_valid():
            item = form.save()
            messages.success(request, _("Added to your wallet."))
            return redirect("wallet:item_detail", pk=item.pk)
    else:
        initial = {}
        category = services.valid_category(request.GET.get("category", ""))
        if category:
            initial["category"] = category
        form = WalletItemForm(user=request.user, initial=initial)

    context = {
        "form": form,
        "category_options": services.get_category_options(),
        "page_title": _("Add to wallet"),
        "is_edit": False,
    }
    context.update(dashboard_services.get_sidebar_context(request.user))
    return render(request, "wallet/item_form.html", context)


@login_required
@never_cache
@ratelimit(key="user", rate="30/m", method="POST", block=True)
def item_edit_view(request, pk):
    item = _own_item_or_404(request, pk)
    if request.method == "POST":
        form = WalletItemForm(request.POST, request.FILES, instance=item, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, _("Wallet item updated."))
            return redirect("wallet:item_detail", pk=item.pk)
    else:
        form = WalletItemForm(instance=item, user=request.user)

    context = {
        "form": form,
        "item": item,
        "category_options": services.get_category_options(),
        "page_title": _("Edit item"),
        "is_edit": True,
    }
    context.update(dashboard_services.get_sidebar_context(request.user))
    return render(request, "wallet/item_form.html", context)


@login_required
@require_POST
def item_delete_view(request, pk):
    item = _own_item_or_404(request, pk)
    item.delete()
    messages.success(request, _("Removed from your wallet."))
    return redirect("wallet:home")


@login_required
@require_POST
def toggle_pin_view(request, pk):
    item = _own_item_or_404(request, pk)
    services.toggle_pin(item)
    if request.htmx:
        return render(request, "components/wallet/pin_button.html", {"item": item})
    return redirect(_safe_next_url(request, reverse("wallet:item_detail", kwargs={"pk": item.pk})))


@login_required
@require_GET
@never_cache
def item_file_view(request, pk):
    item = _own_item_or_404(request, pk)
    content_type = CONTENT_TYPES_BY_EXTENSION.get(item.file_extension) if item.file else None
    if not content_type:
        raise Http404()
    filename = f"{slugify(item.title) or 'wallet-item'}{item.file_extension}"
    return FileResponse(
        item.file.open("rb"),
        content_type=content_type,
        as_attachment=request.GET.get("download") == "1",
        filename=filename,
    )


@login_required
@require_POST
def add_process_checklist_view(request, slug):
    progress = get_object_or_404(
        UserProcessProgress.objects.select_related("process"), user=request.user, process__slug=slug
    )
    if services.user_has_reached_item_limit(request.user):
        messages.error(request, _("Your wallet is full. Delete an item before adding another."))
        return redirect("processes:track_progress", slug=slug)
    item = services.create_process_checklist_item(request.user, progress)
    messages.success(request, _("Checklist saved to your wallet."))
    return redirect("wallet:item_detail", pk=item.pk)
