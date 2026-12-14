"""Funds: each one a separate space. Administrators create them and choose who sees each."""

from django import forms
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render

from .funds import SESSION_KEY, ordered_funds
from .models import InvestingEntity


class FundForm(forms.ModelForm):
    members = forms.ModelMultipleChoiceField(
        label="People who see this fund", required=False, widget=forms.CheckboxSelectMultiple,
        queryset=get_user_model().objects.filter(is_active=True, is_superuser=False).order_by("first_name", "username"),
        help_text="Administrators see every fund.")

    class Meta:
        model = InvestingEntity
        fields = ["name", "code", "base_currency", "members", "report_template", "notes"]
        labels = {"name": "Fund name", "code": "Short name", "base_currency": "Currency"}
        help_texts = {"name": "As in the reports, e.g. Lake Growth Ventures 2",
                      "code": "Shown in the fund bar, e.g. LGV2",
                      "base_currency": "Investments, values and reports of the fund are in this currency.",
                      "report_template": "Optional: the Word file of the latest investor report (model of the next one).",
                      "notes": "Legal form, vintage, commitments… (for your reference)"}
        widgets = {"notes": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["code"].required = True

    def save(self, commit=True):
        fund = super().save(commit=False)
        fund.kind = fund.kind or InvestingEntity.Kind.FUND
        if commit:
            fund.save()
            self.save_m2m()
        return fund


def _admin(request):
    if not request.user.is_superuser:
        raise PermissionDenied


def fund_list(request):
    _admin(request)
    funds = ordered_funds().prefetch_related("members")
    return render(request, "app/funds.html", {"funds_all": funds})


def fund_edit(request, pk=None):
    _admin(request)
    fund = get_object_or_404(InvestingEntity, pk=pk) if pk else None
    form = FundForm(request.POST or None, request.FILES or None, instance=fund)
    if request.method == "POST" and form.is_valid():
        created = fund is None
        fund = form.save()
        if created:
            request.session[SESSION_KEY] = fund.pk
            messages.success(request, f"{fund.code} created: you are now working in it. Its pipeline, portfolio and "
                                      "documents start empty.")
            return redirect("home")
        messages.success(request, f"{fund.code} saved.")
        return redirect("fund_list")
    return render(request, "app/fund_form.html", {"form": form, "fund": fund})
