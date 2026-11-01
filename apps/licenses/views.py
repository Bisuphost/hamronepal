from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_GET, require_POST
from django_ratelimit.decorators import ratelimit

from . import services
from .forms import LicenseCheckForm, LicenseWatchForm
from .models import LicenseWatch


def _safe_next_url(request, fallback):
    candidate = request.POST.get("next", "")
    if candidate and url_has_allowed_host_and_scheme(
        candidate, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return candidate
    return fallback


@login_required
@require_GET
def check_view(request):
    number = request.GET.get("number", "").strip()
    form = LicenseCheckForm({"number": number}) if number else LicenseCheckForm()

    result = None
    watch_form = None
    meta = None
    already_watching = False
    if number and form.is_valid():
        normalized = form.cleaned_data["number"]
        result = services.check_license(normalized)
        if result.ok and not result.is_ready:
            already_watching = services.is_watching(request.user, normalized)
            if not already_watching:
                watch_form = LicenseWatchForm(initial={"number": normalized})
                meta = services.get_meta()

    return render(
        request,
        "licenses/check.html",
        {
            "form": form,
            "watch_form": watch_form,
            "result": result,
            "meta": meta,
            "number": number,
            "already_watching": already_watching,
            "meta_description": _(
                "Check whether your Nepal smart driving license has been printed, "
                "and get an email the moment it is."
            ),
        },
    )


@login_required
@ratelimit(key="user", rate="10/m", method="POST", block=True)
@require_POST
def subscribe_view(request):
    form = LicenseWatchForm(request.POST)
    number = request.POST.get("number", "").strip()

    if form.is_valid():
        number = form.cleaned_data["number"]
        LicenseWatch.objects.get_or_create(
            user=request.user,
            license_number=number,
            is_active=True,
        )
        messages.success(
            request, _("You're set. We'll email you the moment this license is reported printed.")
        )
    else:
        messages.error(request, _("That didn't look like a valid license number. Please try again."))

    return redirect(f"{reverse('licenses:check')}?number={number}")


@login_required
@require_POST
def unsubscribe_view(request, pk):
    watch = get_object_or_404(LicenseWatch, pk=pk, user=request.user)
    watch.is_active = False
    watch.save(update_fields=["is_active"])
    messages.success(request, _("Notification cancelled."))
    return redirect(_safe_next_url(request, reverse("core:dashboard")))
