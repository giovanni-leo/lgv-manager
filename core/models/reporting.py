"""The quarterly investor report of a fund."""

from django.conf import settings
from django.db import models

from core.scoping import FundScopedManager
from django.db.models.functions import Now
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from .common import money_field
from .parties import Company, InvestingEntity


class FundReport(models.Model):
    """What is written by hand for one quarter; the figures come from the portfolio."""

    objects = FundScopedManager("fund")


    fund = models.ForeignKey(InvestingEntity, on_delete=models.CASCADE, related_name="reports",
                             verbose_name=_("fund"))
    period_end = models.DateField(_("quarter end"))
    executive_summary = models.TextField(_("executive summary"), blank=True, default="", db_default="",
                                         help_text=_("The letter to investors. Paragraphs separated by an empty line."))
    highlights = models.TextField(_("key highlights"), blank=True, default="", db_default="",
                                  help_text=_("One per line. Empty: the highlights of the company updates are used."))
    committed_capital = money_field(_("signed committed capital"))
    drawdowns = money_field(_("total drawdowns"))
    distributions = money_field(_("total distributions"))
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                   related_name="+", verbose_name=_("created by"))
    created_at = models.DateTimeField(_("created at"), default=timezone.now, db_default=Now(), editable=False)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        db_table = "fund_reports"
        ordering = ["fund", "-period_end"]
        verbose_name = _("investor report")
        verbose_name_plural = _("investor reports")
        constraints = [models.UniqueConstraint(fields=["fund", "period_end"], name="fund_reports_period_key")]

    def __str__(self):
        from core.services.reports import period_label

        return f"{self.fund.code or self.fund.name} {period_label(self.period_end)}"


class FundReportCompany(models.Model):
    """The update on one portfolio company in a quarterly report."""

    objects = FundScopedManager("report__fund")


    report = models.ForeignKey(FundReport, on_delete=models.CASCADE, related_name="sections",
                               verbose_name=_("report"))
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="report_sections",
                                verbose_name=_("company"))
    include = models.BooleanField(_("in the report"), default=False, db_default=False)
    position = models.IntegerField(_("order"), default=100, db_default=100)
    tagline = models.TextField(_("tagline"), blank=True, default="", db_default="",
                               help_text=_("One line under the name, e.g. what the company does."))
    body = models.TextField(_("update"), blank=True, default="", db_default="",
                            help_text=_("Paragraphs separated by an empty line."))
    highlight = models.TextField(_("highlight"), blank=True, default="", db_default="",
                                 help_text=_("One sentence for the key highlights of the quarter."))
    drafted_by_claude = models.BooleanField(_("drafted by Claude"), default=False, db_default=False)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        db_table = "fund_report_companies"
        ordering = ["report", "position", "company__name"]
        verbose_name = _("company update")
        verbose_name_plural = _("company updates")
        constraints = [models.UniqueConstraint(fields=["report", "company"], name="fund_report_companies_key")]

    def __str__(self):
        return f"{self.report} – {self.company}"
