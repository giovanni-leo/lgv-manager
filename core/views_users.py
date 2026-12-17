"""Users, for administrators: role, the funds each one sees, active or not, two-factor login, new users."""

import secrets

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from django_otp import devices_for_user
from django_otp.plugins.otp_static.models import StaticDevice
from django_otp.plugins.otp_totp.models import TOTPDevice

from .funds import ordered_funds
from .roles import ADMIN, ROLES, assign_role, role_of

ROLE_HELP = {"viewer": "sees everything, changes nothing", "editor": "adds and changes data",
             "admin": "also manages users and funds, sees every fund"}


def _admin(request):
    if not request.user.is_superuser:
        raise PermissionDenied


def _other_admins(user):
    return get_user_model().objects.filter(is_superuser=True, is_active=True).exclude(pk=user.pk).exists()


def user_list(request):
    _admin(request)
    users = list(get_user_model().objects.order_by("-is_active", "first_name", "username").prefetch_related("funds"))
    for u in users:
        u.role = role_of(u) or ""
        u.fund_ids = {f.pk for f in u.funds.all()}
        u.two_factor = any(True for _ in devices_for_user(u, confirmed=True))
    return render(request, "app/users.html", {
        "users": users, "roles": [(r, ROLE_HELP[r]) for r in ROLES], "funds_all": list(ordered_funds()),
        "nav_section": "users"})


@require_POST
def user_save(request, pk):
    _admin(request)
    user = get_object_or_404(get_user_model(), pk=pk)
    role = request.POST.get("role")
    active = request.POST.get("is_active") == "on"
    if role not in ROLES:
        messages.error(request, "Choose a role.")
        return redirect("user_list")
    losing_admin = user.is_superuser and (role != ADMIN or not active)
    if losing_admin and user == request.user:
        messages.error(request, "You cannot take away your own administrator role or deactivate yourself: "
                                "ask another administrator.")
        return redirect("user_list")
    if losing_admin and not _other_admins(user):
        messages.error(request, "There must be at least one active administrator.")
        return redirect("user_list")
    assign_role(user, role)
    user.is_active = active
    user.save(update_fields=["is_active"])
    fund_ids = {int(i) for i in request.POST.getlist("funds") if i.isdigit()}
    user.funds.set([f for f in ordered_funds() if f.pk in fund_ids])
    messages.success(request, f"{user.get_full_name() or user.username}: saved ({role}"
                              f"{'' if active else ', deactivated'}).")
    return redirect("user_list")


@require_POST
def user_reset_two_factor(request, pk):
    _admin(request)
    user = get_object_or_404(get_user_model(), pk=pk)
    for model in (TOTPDevice, StaticDevice):
        model.objects.filter(user=user).delete()
    messages.success(request, f"{user.get_full_name() or user.username} will set up two-factor login again "
                              "at the next login.")
    return redirect("user_list")


@require_POST
def user_add(request):
    _admin(request)
    post = request.POST
    username = (post.get("username") or "").strip()
    role = post.get("role")
    User = get_user_model()
    if not username or role not in ROLES:
        messages.error(request, "Give a user name and a role.")
        return redirect("user_list")
    if User.objects.filter(username__iexact=username).exists():
        messages.error(request, f"The user name “{username}” is taken.")
        return redirect("user_list")
    password = secrets.token_urlsafe(12)
    user = User.objects.create_user(username, (post.get("email") or "").strip(), password,
                                    first_name=(post.get("first_name") or "").strip(),
                                    last_name=(post.get("last_name") or "").strip())
    assign_role(user, role)
    fund_ids = {int(i) for i in post.getlist("funds") if i.isdigit()}
    user.funds.set([f for f in ordered_funds() if f.pk in fund_ids])
    messages.success(request, f"Created {username} ({role}). One-time password: {password} — send it privately; "
                              "at the first login they set up two-factor login and should change it (Security).")
    return redirect("user_list")
