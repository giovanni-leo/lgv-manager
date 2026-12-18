"""The fund's to-do list: tasks written by hand (sign a waiver, make a payment…) and tasks made by the fund's rules
(the periodic reports to obtain). A task made by a rule has a fixed key, so it is made once: marked done or not
needed it stays so, and it closes by itself when what it waits for happens (the report arrives)."""

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.db.models.functions import Now
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from core.scoping import FundScopedManager

from .parties import Company
from .pipeline import Deal


class Task(models.Model):
    objects = FundScopedManager("fund")

    class Kind(models.TextChoices):
        REPORT = "report", _("Report")
        SIGN = "sign", _("Signature")
        PAYMENT = "payment", _("Payment")
        SEND = "send", _("Send / reply")
        PREPARE = "prepare", _("Prepare a meeting")
        OTHER = "other", _("Other")

    class Status(models.TextChoices):
        OPEN = "open", _("Open")
        DONE = "done", _("Done")
        NOT_NEEDED = "not_needed", _("Not needed")

    title = models.TextField(_("task"))
    kind = models.TextField(_("kind"), choices=Kind.choices, default=Kind.OTHER, db_default=Kind.OTHER)
    company = models.ForeignKey(Company, on_delete=models.CASCADE, null=True, blank=True, related_name="tasks",
                                verbose_name=_("company"))
    deal = models.ForeignKey(Deal, on_delete=models.CASCADE, null=True, blank=True, related_name="tasks",
                             verbose_name=_("deal"))
    fund = models.ForeignKey("InvestingEntity", on_delete=models.PROTECT, null=True, blank=True, editable=False,
                             related_name="+", verbose_name=_("fund"))
    due_on = models.DateField(_("due"), null=True, blank=True)
    notes = models.TextField(_("notes"), blank=True, null=True)
    document = models.ForeignKey("Document", on_delete=models.SET_NULL, null=True, blank=True, related_name="tasks",
                                 verbose_name=_("document"))
    status = models.TextField(_("status"), choices=Status.choices, default=Status.OPEN, db_default=Status.OPEN)
    snoozed_until = models.DateField(_("snoozed until"), null=True, blank=True,
                                     help_text=_("Hidden from the list until this day."))
    # Made by a rule: which one, and its key (e.g. report:12:2026-09-30); made once per key.
    rule = models.TextField(_("rule"), null=True, blank=True, editable=False)
    key = models.TextField(_("key"), null=True, blank=True, unique=True, editable=False)
    created_at = models.DateTimeField(_("created at"), default=timezone.now, db_default=Now(), editable=False)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                   related_name="+", editable=False, verbose_name=_("created by"))
    closed_at = models.DateTimeField(_("closed at"), null=True, blank=True, editable=False)
    closed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                  related_name="+", editable=False, verbose_name=_("closed by"))
    close_note = models.TextField(_("why closed"), null=True, blank=True,
                                  help_text=_("e.g. “Report received: Q3 investor report”, or why it was not needed"))

    class Meta:
        db_table = "tasks"
        ordering = [models.F("due_on").asc(nulls_last=True), "id"]
        verbose_name = _("task")
        verbose_name_plural = _("tasks")
        constraints = [
            models.CheckConstraint(condition=Q(kind__in=["report", "sign", "payment", "send", "prepare", "other"]),
                                   name="tasks_kind_check"),
            models.CheckConstraint(condition=Q(status__in=["open", "done", "not_needed"]), name="tasks_status_check"),
        ]

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if self.fund_id is None:
            from core.scoping import default_fund

            owner = self.company or (self.deal.company if self.deal_id else None)
            self.fund = (owner.fund if owner and owner.fund_id else None) or default_fund()
        super().save(*args, **kwargs)

    @property
    def is_open(self):
        return self.status == self.Status.OPEN

    def snoozed(self, today=None):
        return bool(self.is_open and self.snoozed_until and self.snoozed_until > (today or timezone.localdate()))
