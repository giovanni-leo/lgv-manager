"""Company metrics, milestones and the interaction log."""

from django.conf import settings
from django.db import models

from core.scoping import FundScopedManager
from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from .common import currency_check, currency_field, money_field
from .parties import Company, Contact
from .pipeline import Deal


class CompanyMetric(models.Model):
    objects = FundScopedManager("company__fund")

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="metrics",
                                verbose_name=_("company"))
    as_of = models.DateField(_("as of"))
    cash = money_field(_("cash"))
    monthly_burn = money_field(_("monthly burn"))
    revenue_ttm = money_field(_("revenue (TTM)"))
    headcount = models.IntegerField(_("headcount"), null=True, blank=True)
    currency = currency_field()
    notes = models.TextField(_("notes"), blank=True, null=True)

    class Meta:
        db_table = "company_metrics"
        ordering = ["company", "-as_of"]
        verbose_name = _("company metric")
        verbose_name_plural = _("company metrics")
        constraints = [
            models.UniqueConstraint(fields=["company", "as_of"], name="company_metrics_company_id_as_of_key"),
            models.CheckConstraint(condition=Q(headcount__isnull=True) | Q(headcount__gte=0),
                                   name="company_metrics_headcount_check"),
            currency_check("company_metrics_currency_check"),
        ]

    def __str__(self):
        return f"{self.company} {self.as_of}"


class Milestone(models.Model):
    objects = FundScopedManager("company__fund")

    class Category(models.TextChoices):
        REGULATORY = "regulatory", _("Regulatory")
        CLINICAL = "clinical", _("Clinical")
        COMMERCIAL = "commercial", _("Commercial")
        FINANCING = "financing", _("Financing")
        OTHER = "other", _("Other")

    class Status(models.TextChoices):
        PLANNED = "planned", _("Planned")
        ACHIEVED = "achieved", _("Achieved")
        DELAYED = "delayed", _("Delayed")
        ABANDONED = "abandoned", _("Abandoned")

    class Kind(models.TextChoices):
        """Standard medtech milestones (optional, refines the category)."""

        FIRST_IN_HUMAN = "first_in_human", _("First-in-human study")
        PIVOTAL_STUDY = "pivotal_study", _("Pivotal study")
        CE_MARK = "ce_mark", _("CE marking")
        FDA_510K = "fda_510k", _("FDA 510(k)")
        FDA_DE_NOVO = "fda_de_novo", _("FDA De Novo")
        FDA_PMA = "fda_pma", _("FDA PMA")

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="milestones",
                                verbose_name=_("company"))
    title = models.TextField(_("title"))
    category = models.TextField(_("category"), choices=Category.choices)
    kind = models.TextField(_("standard milestone"), choices=Kind.choices, null=True, blank=True)
    target_date = models.DateField(_("target date"), null=True, blank=True)
    achieved_on = models.DateField(_("achieved on"), null=True, blank=True)
    status = models.TextField(_("status"), choices=Status.choices,
                              default=Status.PLANNED, db_default=Status.PLANNED)
    notes = models.TextField(_("notes"), blank=True, null=True)

    class Meta:
        db_table = "milestones"
        ordering = ["company", "target_date", "id"]
        verbose_name = _("milestone")
        verbose_name_plural = _("milestones")
        constraints = [
            models.CheckConstraint(
                condition=Q(category__in=["regulatory", "clinical", "commercial", "financing", "other"]),
                name="milestones_category_check",
            ),
            models.CheckConstraint(
                condition=Q(status__in=["planned", "achieved", "delayed", "abandoned"]),
                name="milestones_status_check",
            ),
            models.CheckConstraint(
                condition=Q(kind__isnull=True) | Q(kind__in=["first_in_human", "pivotal_study", "ce_mark", "fda_510k", "fda_de_novo", "fda_pma"]),
                name="milestones_kind_check",
            ),
        ]

    def __str__(self):
        return self.title


class Interaction(models.Model):
    objects = FundScopedManager("company__fund", "deal__fund")

    class Kind(models.TextChoices):
        MEETING = "meeting", _("Meeting")
        BOARD = "board", _("Board meeting")
        CALL = "call", _("Call")
        EMAIL = "email", _("Email")
        GENERAL_ASSEMBLY = "general_assembly", _("General assembly")
        REPORT = "report", _("Report received")
        NEWS = "news", _("News")
        NOTE = "note", _("Note")

    company = models.ForeignKey(Company, on_delete=models.CASCADE, null=True, blank=True,
                                related_name="interactions", verbose_name=_("company"))
    deal = models.ForeignKey(Deal, on_delete=models.CASCADE, null=True, blank=True,
                             related_name="interactions", verbose_name=_("deal"))
    contact = models.ForeignKey(Contact, on_delete=models.SET_NULL, null=True, blank=True,
                                related_name="interactions", verbose_name=_("contact"))
    occurred_on = models.DateField(_("date"))
    kind = models.TextField(_("kind"), choices=Kind.choices)
    summary = models.TextField(_("title"))
    details = models.TextField(_("notes"), blank=True, null=True)
    url = models.URLField(_("link"), max_length=1000, blank=True, null=True, help_text=_("The source of a news item."))
    document = models.ForeignKey("Document", on_delete=models.SET_NULL, null=True, blank=True, related_name="interactions",
                                 verbose_name=_("document"),
                                 help_text=_("e.g. the recording of the call, or the minutes of the board meeting"))

    # Three lists on a company or deal page: notes (what we learned), the agenda (governance dates, and anything
    # dated in the future) and news.
    NOTE_KINDS = ["call", "meeting", "email", "note"]
    AGENDA_KINDS = ["board", "general_assembly", "meeting"]

    @property
    def section(self):
        from django.utils import timezone

        if self.kind == "news":
            return "news"
        if self.kind in ("board", "general_assembly") or self.occurred_on > timezone.localdate():
            return "agenda"
        return "notes"

    class Meta:
        db_table = "interactions"
        ordering = ["-occurred_on", "-id"]
        verbose_name = _("interaction")
        verbose_name_plural = _("interactions")
        constraints = [
            models.CheckConstraint(
                condition=Q(kind__in=["meeting", "board", "call", "email", "general_assembly", "report",
                                      "news", "note"]),
                name="interactions_kind_check",
            ),
        ]

    def __str__(self):
        return f"{self.occurred_on} {self.summary[:60]}"


class ReportRequest(models.Model):
    """Our request to a company for its periodic report, prepared by the app and sent by one of us."""

    objects = FundScopedManager("company__fund")


    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="report_requests",
                                verbose_name=_("company"))
    period_end = models.DateField(_("period end"), help_text=_("Last day of the quarter (or period) reported."))
    sent_on = models.DateField(_("requested on"), null=True, blank=True)
    sent_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                related_name="+", verbose_name=_("requested by"))
    received_on = models.DateField(_("received on"), null=True, blank=True,
                                   help_text=_("Set by hand when the report arrived without a document in the app."))
    notes = models.TextField(_("notes"), blank=True, null=True)

    class Meta:
        db_table = "report_requests"
        ordering = ["company", "-period_end"]
        verbose_name = _("report request")
        verbose_name_plural = _("report requests")
        constraints = [models.UniqueConstraint(fields=["company", "period_end"],
                                               name="report_requests_company_period_key")]

    def __str__(self):
        return f"{self.company} – {self.period_end}"
