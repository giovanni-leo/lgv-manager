"""Automatic data gathering: Claude jobs, the suggestions they produce, inbound emails."""

from django.conf import settings
from django.db import models

from core.scoping import FundScopedManager
from django.db.models import Q
from django.db.models.functions import Now
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from .parties import Company
from .pipeline import Deal


class InboundEmail(models.Model):
    """An email sent to the fund's intake mailbox (or uploaded as .eml)."""

    objects = FundScopedManager("fund")


    class Status(models.TextChoices):
        RECEIVED = "received", _("Received")
        PROCESSING = "processing", _("Processing")
        DONE = "done", _("Done")
        NEEDS_COMPANY = "needs_company", _("Company not recognised")
        REJECTED = "rejected", _("Sender not allowed")
        FAILED = "failed", _("Failed")

    message_id = models.TextField(_("message id"), unique=True)
    sender = models.TextField(_("from"))
    subject = models.TextField(_("subject"), blank=True)
    received_at = models.DateTimeField(_("received at"), default=timezone.now, db_default=Now())
    raw = models.FileField(_("original email"), upload_to="emails/%Y/%m/", max_length=512)
    status = models.TextField(_("status"), choices=Status.choices, default=Status.RECEIVED,
                              db_default=Status.RECEIVED)
    company = models.ForeignKey(Company, on_delete=models.SET_NULL, null=True, blank=True,
                                related_name="inbound_emails", verbose_name=_("company"))
    deal = models.ForeignKey(Deal, on_delete=models.SET_NULL, null=True, blank=True,
                             related_name="inbound_emails", verbose_name=_("deal"))
    summary = models.TextField(_("summary"), blank=True, null=True)
    note = models.TextField(_("processing note"), blank=True, null=True)
    fund = models.ForeignKey("InvestingEntity", on_delete=models.PROTECT, null=True, blank=True,
                             related_name="+", verbose_name=_("fund"),
                             help_text=_("Taken from the address it was sent to (e.g. mailbox+LGV2@…)."))

    class Meta:
        db_table = "inbound_emails"
        ordering = ["-received_at"]
        verbose_name = _("inbound email")
        verbose_name_plural = _("inbound emails")
        constraints = [
            models.CheckConstraint(
                condition=Q(status__in=["received", "processing", "done", "needs_company", "rejected", "failed"]),
                name="inbound_emails_status_check",
            ),
        ]

    def __str__(self):
        return f"{self.sender}: {self.subject}"


class AiJob(models.Model):
    """A unit of work for the background worker that calls Claude."""

    objects = FundScopedManager("fund", "company__fund", "deal__fund", "inbound_email__fund")


    class Kind(models.TextChoices):
        WEB_RESEARCH = "web_research", _("Web research")
        EMAIL = "email", _("Email analysis")
        CAP_TABLE = "cap_table", _("Cap table from documents")
        REPORT_UPDATE = "report_update", _("Company update for the investor report")
        DOCUMENT_QUESTION = "document_question", _("Question about documents")
        DOCUMENT_FILING = "document_filing", _("Filing suggestion for a new document")
        TRANSCRIPT_SUMMARY = "transcript_summary", _("Summary of a recording")

    class Status(models.TextChoices):
        QUEUED = "queued", _("Queued")
        RUNNING = "running", _("Running")
        DONE = "done", _("Done")
        FAILED = "failed", _("Failed")

    kind = models.TextField(_("kind"), choices=Kind.choices)
    status = models.TextField(_("status"), choices=Status.choices, default=Status.QUEUED, db_default=Status.QUEUED)
    company = models.ForeignKey(Company, on_delete=models.CASCADE, null=True, blank=True,
                                related_name="ai_jobs", verbose_name=_("company"))
    deal = models.ForeignKey(Deal, on_delete=models.SET_NULL, null=True, blank=True,
                             related_name="ai_jobs", verbose_name=_("deal"))
    inbound_email = models.ForeignKey(InboundEmail, on_delete=models.CASCADE, null=True, blank=True,
                                      related_name="jobs", verbose_name=_("inbound email"))
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                     related_name="+", verbose_name=_("requested by"))
    created_at = models.DateTimeField(_("created at"), default=timezone.now, db_default=Now())
    started_at = models.DateTimeField(_("started at"), null=True, blank=True)
    finished_at = models.DateTimeField(_("finished at"), null=True, blank=True)
    error = models.TextField(_("error"), blank=True, null=True)
    summary = models.TextField(_("summary"), blank=True, null=True)
    input_tokens = models.IntegerField(_("input tokens"), default=0, db_default=0)
    output_tokens = models.IntegerField(_("output tokens"), default=0, db_default=0)
    web_searches = models.IntegerField(_("web searches"), default=0, db_default=0)
    params = models.JSONField(_("parameters"), default=dict, blank=True, db_default={})
    fund = models.ForeignKey("InvestingEntity", on_delete=models.PROTECT, null=True, blank=True, editable=False,
                             related_name="+", verbose_name=_("fund"),
                             help_text=_("The fund whose documents and records the job may read."))
    in_history = models.BooleanField(_("in the question history"), default=True, db_default=True,
                                     help_text=_("Off when removed from the list; its cost still counts."))

    class Meta:
        db_table = "ai_jobs"
        ordering = ["-created_at"]
        verbose_name = _("Claude job")
        verbose_name_plural = _("Claude jobs")
        constraints = [
            models.CheckConstraint(condition=Q(kind__in=["web_research", "email", "cap_table", "report_update", "document_question", "document_filing", "transcript_summary"]), name="ai_jobs_kind_check"),
            models.CheckConstraint(condition=Q(status__in=["queued", "running", "done", "failed"]),
                                   name="ai_jobs_status_check"),
        ]
        indexes = [models.Index(fields=["status", "created_at"], name="ai_jobs_status_idx")]

    def __str__(self):
        return f"{self.get_kind_display()} #{self.pk} ({self.get_status_display()})"

    def save(self, *args, **kwargs):
        if self.fund_id is None:
            from core.scoping import default_fund

            owners = (self.company, self.deal, self.inbound_email)
            self.fund = next((o.fund for o in owners if o is not None and o.fund_id), None) or default_fund()
        super().save(*args, **kwargs)

    @property
    def is_active(self):
        return self.status in (self.Status.QUEUED, self.Status.RUNNING)

    @staticmethod
    def cost_expression():
        """The estimated cost in US dollars as a database expression, to add up many jobs."""
        from django.db.models import ExpressionWrapper, F, FloatField

        return ExpressionWrapper(
            (F("input_tokens") * settings.AI_PRICE_INPUT_PER_MTOK
             + F("output_tokens") * settings.AI_PRICE_OUTPUT_PER_MTOK) / 1_000_000.0
            + F("web_searches") * settings.AI_PRICE_PER_WEB_SEARCH, output_field=FloatField())

    @property
    def cost_usd(self):
        """Estimated cost in US dollars: tokens at the list prices in the settings, plus web searches."""
        return ((self.input_tokens * settings.AI_PRICE_INPUT_PER_MTOK
                 + self.output_tokens * settings.AI_PRICE_OUTPUT_PER_MTOK) / 1_000_000
                + self.web_searches * settings.AI_PRICE_PER_WEB_SEARCH)


class Suggestion(models.Model):
    """One proposed change, waiting for a person to accept or reject it."""

    objects = FundScopedManager("company__fund", "deal__fund")


    class Target(models.TextChoices):
        COMPANY_FIELD = "company_field", _("Company detail")
        DEAL_FIELD = "deal_field", _("Round detail")
        DEAL_NOTE = "deal_note", _("Investment terms")
        PARTICIPANT = "participant", _("Investor in the round")
        CONTACT = "contact", _("Contact")
        PAST_ROUND = "past_round", _("Past financing round")
        NEWS = "news", _("News")
        CAP_TABLE = "cap_table", _("Cap table")
        EVENT = "event", _("Upcoming event")
        FIGURES = "figures", _("Company figures")

    class Status(models.TextChoices):
        PENDING = "pending", _("Pending")
        ACCEPTED = "accepted", _("Accepted")
        REJECTED = "rejected", _("Rejected")

    job = models.ForeignKey(AiJob, on_delete=models.CASCADE, related_name="suggestions", verbose_name=_("job"))
    company = models.ForeignKey(Company, on_delete=models.CASCADE, null=True, blank=True,
                                related_name="suggestions", verbose_name=_("company"))
    deal = models.ForeignKey(Deal, on_delete=models.CASCADE, null=True, blank=True,
                             related_name="suggestions", verbose_name=_("deal"))
    target = models.TextField(_("type"), choices=Target.choices)
    payload = models.JSONField(_("proposed data"))
    label = models.TextField(_("proposal"))
    source_url = models.TextField(_("source"), blank=True, null=True)
    evidence = models.TextField(_("evidence"), blank=True, null=True)
    confidence = models.TextField(_("confidence"), blank=True, null=True)
    status = models.TextField(_("status"), choices=Status.choices, default=Status.PENDING,
                              db_default=Status.PENDING)
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                   related_name="+", verbose_name=_("decided by"))
    decided_at = models.DateTimeField(_("decided at"), null=True, blank=True)
    created_at = models.DateTimeField(_("created at"), default=timezone.now, db_default=Now())

    class Meta:
        db_table = "suggestions"
        ordering = ["created_at", "id"]
        verbose_name = _("suggestion")
        verbose_name_plural = _("suggestions")
        constraints = [
            models.CheckConstraint(
                condition=Q(target__in=["company_field", "deal_field", "deal_note", "participant", "contact",
                                        "past_round", "news", "event", "figures", "cap_table"]),
                name="suggestions_target_check",
            ),
            models.CheckConstraint(condition=Q(status__in=["pending", "accepted", "rejected"]),
                                   name="suggestions_status_check"),
            models.CheckConstraint(condition=Q(company__isnull=False) | Q(deal__isnull=False),
                                   name="suggestions_owner_check"),
        ]
        indexes = [models.Index(fields=["company", "status"], name="suggestions_company_status_idx")]

    def __str__(self):
        return self.label


class AppSetting(models.Model):
    """Settings changed from the app (Settings page), as key and JSON value."""

    key = models.TextField(_("key"), primary_key=True)
    value = models.JSONField(_("value"), null=True, blank=True)

    class Meta:
        db_table = "app_settings"
        verbose_name = _("setting")
        verbose_name_plural = _("settings")

    def __str__(self):
        return self.key
