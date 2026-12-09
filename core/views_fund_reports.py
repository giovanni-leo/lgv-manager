"""The quarterly investor report of a fund: written on the page, figures from the portfolio, built as Word."""

from datetime import date, timedelta

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import permission_required
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .ai import jobs
from .funds import active_fund, ordered_funds
from .models import AiJob, FundReport, InvestingEntity
from .services import report_docx
from .services.fund_report import quarter_investments, start_report, sync_sections, update_documents, valuation
from .services.reports import last_period_end, period_label

DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
MONEY = {"max_digits": 18, "decimal_places": 2, "required": False, "min_value": 0}


class ReportForm(forms.ModelForm):
    class Meta:
        model = FundReport
        fields = ["executive_summary", "highlights", "committed_capital", "drawdowns", "distributions"]
        widgets = {"executive_summary": forms.Textarea(attrs={"rows": 12}),
                   "highlights": forms.Textarea(attrs={"rows": 5})}


def _section_fields(post, section):
    p = f"s{section.pk}-"
    section.include = post.get(p + "include") == "on"
    try:
        section.position = int(post.get(p + "position") or section.position)
    except ValueError:
        pass
    section.tagline = (post.get(p + "tagline") or "").strip()
    section.body = (post.get(p + "body") or "").strip()
    section.highlight = (post.get(p + "highlight") or "").strip()
    section.save()


@permission_required("core.view_fundreport", raise_exception=True)
def fund_reports(request):
    fund = active_fund(request)
    funds = [fund] if fund else list(ordered_funds())
    today = timezone.localdate()
    return render(request, "app/fund_reports.html", {
        "rows": [{"fund": f, "reports": list(f.reports.order_by("-period_end")[:8])} for f in funds],
        "next_label": period_label(last_period_end(today)), "nav_section": "reports"})


@require_POST
@permission_required("core.add_fundreport", raise_exception=True)
def fund_report_start(request):
    fund = get_object_or_404(InvestingEntity, pk=request.POST.get("fund"))
    period_end = None
    if request.POST.get("period_end"):
        try:
            period_end = last_period_end(date.fromisoformat(request.POST["period_end"]) + timedelta(days=1))
        except ValueError:
            period_end = None
    report = start_report(fund, period_end, request.user)
    return redirect("fund_report", pk=report.pk)


@permission_required("core.view_fundreport", raise_exception=True)
def fund_report(request, pk):
    report = get_object_or_404(FundReport.objects.select_related("fund"), pk=pk)
    can_edit = request.user.has_perm("core.change_fundreport")
    form = ReportForm(request.POST or None, instance=report)
    if request.method == "POST":
        if not can_edit:
            return HttpResponse(status=403)
        if form.is_valid():
            form.save()
            for section in report.sections.all():
                _section_fields(request.POST, section)
            draft = request.POST.get("draft")
            if draft:
                targets = report.sections.all() if draft == "all" else report.sections.filter(pk=draft)
                queued = 0
                for section in targets.select_related("company"):
                    if draft == "all" and not update_documents(section.company, report.period_end).exists():
                        continue
                    jobs.queue_report_update(section, request.user)
                    queued += 1
                messages.info(request, f"Claude is drafting {queued} company update(s): reload the page in a minute "
                                       "or two." if queued else "No company has documents of the quarter to draft from.")
            elif request.POST.get("download"):
                return redirect("fund_report_word", pk=report.pk)
            else:
                messages.success(request, "Saved.")
            return redirect("fund_report", pk=report.pk)
    sync_sections(report)
    sections = list(report.sections.select_related("company", "company__champion").order_by("position", "company__name"))
    running = {j.params.get("section"): j for j in AiJob.objects.filter(
        kind=AiJob.Kind.REPORT_UPDATE, params__section__in=[s.pk for s in sections]).order_by("created_at")}
    for s in sections:
        s.docs = list(update_documents(s.company, report.period_end)[:6])
        s.job = running.get(s.pk)
    val = valuation(report.fund, report.period_end)
    return render(request, "app/fund_report.html", {
        "report": report, "form": form, "sections": sections, "label": period_label(report.period_end),
        "val": val, "ccy": report.fund.base_currency, "investments": quarter_investments(report.fund, report.period_end),
        "can_edit": can_edit, "nav_section": "reports"})


@require_POST
@permission_required("core.change_investingentity", raise_exception=True)
def fund_report_template(request, pk):
    report = get_object_or_404(FundReport, pk=pk)
    upload = request.FILES.get("template")
    if not upload or not upload.name.lower().endswith(".docx"):
        messages.error(request, "Choose the Word file (.docx) of the latest investor report.")
        return redirect("fund_report", pk=pk)
    fund = report.fund
    fund.report_template.save(upload.name, upload, save=True)
    messages.success(request, f"Template of {fund.code or fund.name} replaced by {upload.name}.")
    return redirect("fund_report", pk=pk)


@permission_required("core.view_fundreport", raise_exception=True)
def fund_report_word(request, pk):
    report = get_object_or_404(FundReport.objects.select_related("fund"), pk=pk)
    if not report.fund.report_template:
        messages.error(request, "Upload the Word file of the previous report first: it is the model of the new one.")
        return redirect("fund_report", pk=pk)
    try:
        with report.fund.report_template.open("rb") as fh:
            data = report_docx.build(report, fh)
    except report_docx.TemplateError as exc:
        messages.error(request, f"The template cannot be used: {exc}")
        return redirect("fund_report", pk=pk)
    name = f"{report.fund.code or 'Fund'}_{period_label(report.period_end).replace(' ', '_')}_Investor_Report.docx"
    response = HttpResponse(data, content_type=DOCX)
    response["Content-Disposition"] = f'attachment; filename="{name}"'
    return response
