"""Document metadata. File contents live in storage (disk volume or S3)."""

import hashlib
import mimetypes
import uuid
from pathlib import PurePath

from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVector, SearchVectorField
from django.db import models

from core.scoping import FundScopedManager
from django.db.models import Q, Value
from django.db.models import Func
from django.db.models.functions import Coalesce, Concat, Now
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from .captable import Investment, ShareEvent
from .monitoring import Interaction
from .parties import Company
from .pipeline import Deal


def document_storage_key(instance, filename):
    """Opaque storage key: never derived from user data except the extension."""
    suffix = PurePath(filename).suffix.lower()[:10]
    now = timezone.now()
    return f"documents/{now:%Y/%m}/{uuid.uuid4().hex}{suffix}"


DOCUMENT_CATEGORIES = [
    "pitch_deck", "term_sheet", "shareholders_agreement", "subscription", "board_minutes", "board_material",
    "financials", "investor_report", "general_assembly", "cap_table", "charter", "regulatory", "legal", "meeting",
    "other",
]


class DocumentFolder(models.Model):
    """A group of documents of one company that belong together, e.g. all the papers of the Series B."""

    objects = FundScopedManager("company__fund")


    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name="document_folders",
                                verbose_name=_("company"))
    name = models.TextField(_("name"), help_text=_("e.g. Series B, Board 2026-03, Annual report 2025"))
    notes = models.TextField(_("notes"), blank=True, null=True)
    created_at = models.DateTimeField(_("created at"), default=timezone.now, db_default=Now(), editable=False)

    class Meta:
        db_table = "document_folders"
        ordering = ["company", "-created_at"]
        verbose_name = _("document folder")
        verbose_name_plural = _("document folders")
        constraints = [
            models.UniqueConstraint(fields=["company", "name"], name="document_folders_name_key"),
            models.CheckConstraint(condition=~Q(name=""), name="document_folders_name_check"),
        ]

    def __str__(self):
        return f"{self.company} / {self.name}"


class LiveDocuments(FundScopedManager("fund").__class__):
    """Documents not in the trash: what every page, search and Claude job sees."""

    def get_queryset(self):
        return super().get_queryset().filter(deleted_at__isnull=True)


class Document(models.Model):
    objects = LiveDocuments()
    with_trash = FundScopedManager("fund")       # the trash page, restoring, purging

    class Category(models.TextChoices):
        PITCH_DECK = "pitch_deck", _("Pitch deck")
        TERM_SHEET = "term_sheet", _("Term sheet")
        SHAREHOLDERS_AGREEMENT = "shareholders_agreement", _("Shareholders' agreement")
        SUBSCRIPTION = "subscription", _("Subscription agreement")
        BOARD_MINUTES = "board_minutes", _("Board minutes")
        BOARD_MATERIAL = "board_material", _("Board material")
        FINANCIALS = "financials", _("Financial statements")
        INVESTOR_REPORT = "investor_report", _("Investor report")
        GENERAL_ASSEMBLY = "general_assembly", _("General assembly minutes")
        CAP_TABLE = "cap_table", _("Cap table")
        CHARTER = "charter", _("Charter / certificate of incorporation")
        REGULATORY = "regulatory", _("Regulatory")
        LEGAL = "legal", _("Legal")
        MEETING = "meeting", _("Meeting / call")
        OTHER = "other", _("Other")

    company = models.ForeignKey(Company, on_delete=models.CASCADE, null=True, blank=True,
                                related_name="documents", verbose_name=_("company"))
    deal = models.ForeignKey(Deal, on_delete=models.CASCADE, null=True, blank=True,
                             related_name="documents", verbose_name=_("deal"))
    folder = models.ForeignKey(DocumentFolder, on_delete=models.SET_NULL, null=True, blank=True,
                               related_name="documents", verbose_name=_("folder"))
    category = models.TextField(_("category"), choices=Category.choices,
                                default=Category.OTHER, db_default=Category.OTHER)
    fund = models.ForeignKey("InvestingEntity", on_delete=models.PROTECT, null=True, blank=True, editable=False,
                             related_name="+", verbose_name=_("fund"))
    title = models.TextField(_("title"))
    original_filename = models.TextField(_("original filename"), editable=False)
    # The schema's storage_key column holds the storage path of the file.
    file = models.FileField(_("file"), db_column="storage_key", max_length=512, unique=True,
                            upload_to=document_storage_key)
    mime_type = models.TextField(_("MIME type"), null=True, blank=True, editable=False)
    size_bytes = models.BigIntegerField(_("size (bytes)"), null=True, blank=True, editable=False)
    sha256 = models.CharField(_("SHA-256"), max_length=64, editable=False)
    document_date = models.DateField(_("document date"), null=True, blank=True)
    preview = models.FileField(_("PDF copy for reading"), upload_to="previews/%Y/%m/", max_length=512, null=True,
                               blank=True, editable=False,
                               help_text=_("Word, Excel and PowerPoint files are shown through a PDF copy."))
    preview_failed = models.BooleanField(_("PDF copy failed"), default=False, db_default=False, editable=False)
    uploaded_at = models.DateTimeField(_("uploaded at"), default=timezone.now, db_default=Now(), editable=False)
    extracted_text = models.TextField(_("extracted text"), null=True, blank=True, editable=False)
    # Title, file name and text; punctuation becomes spaces so "2024-117" or "4521/B" index as separate words.
    search = models.GeneratedField(
        expression=SearchVector(
            Func(Concat(Coalesce("title", Value("", output_field=models.TextField())),
                        Value(" ", output_field=models.TextField()),
                        Coalesce("original_filename", Value("", output_field=models.TextField())),
                        Value(" ", output_field=models.TextField()),
                        Coalesce("extracted_text", Value("", output_field=models.TextField())),
                        output_field=models.TextField()),
                 Value("[[:punct:]]"), Value(" "), Value("g"), function="regexp_replace",
                 output_field=models.TextField()),
            config="vc_search",
        ),
        output_field=SearchVectorField(),
        db_persist=True,
    )
    notes = models.TextField(_("notes"), blank=True, null=True)

    # Filing: a new document waits in "To verify" (review_status "pending") until its company and tag are
    # confirmed; "auto" means the suggestion was confident enough to be applied without asking.
    class Review(models.TextChoices):
        PENDING = "pending", _("To verify")
        AUTO = "auto", _("Filed automatically")

    review_status = models.TextField(_("filing"), choices=Review.choices, null=True, blank=True, editable=False)
    source_path = models.TextField(_("path when uploaded"), null=True, blank=True, editable=False,
                                   help_text=_("e.g. NeuroPath/Series B/SPA.pdf, when a folder was dropped"))
    suggested_company = models.ForeignKey(Company, on_delete=models.SET_NULL, null=True, blank=True, editable=False,
                                          related_name="+", verbose_name=_("suggested company"))
    company_confidence = models.FloatField(_("confidence in the company"), null=True, blank=True, editable=False)
    suggested_category = models.TextField(_("suggested tag"), choices=Category.choices, null=True, blank=True,
                                          editable=False)
    category_confidence = models.FloatField(_("confidence in the tag"), null=True, blank=True, editable=False)
    suggested_title = models.TextField(_("suggested title"), null=True, blank=True, editable=False)
    suggested_date = models.DateField(_("suggested date"), null=True, blank=True, editable=False)
    suggestion_reason = models.TextField(_("why"), null=True, blank=True, editable=False)
    suggestion_status = models.TextField(_("suggestion"), null=True, blank=True, editable=False,
                                         help_text=_("queued, done or failed"))
    # Audio and video: the transcript made on the server (Whisper), and Claude's summary of it. The plain text
    # also goes into extracted_text, so that search and Claude's questions read it like a PDF's.
    transcript = models.JSONField(_("transcript"), null=True, blank=True, editable=False,
                                  help_text=_('{"language", "duration", "segments": [[start, end, text], …]}'))
    transcript_status = models.TextField(_("transcription"), null=True, blank=True, editable=False,
                                         help_text=_("queued, running, done or failed"))
    summary = models.TextField(_("summary"), null=True, blank=True, editable=False)
    deleted_at = models.DateTimeField(_("in the trash since"), null=True, blank=True, editable=False,
                                      help_text=_("Deleted documents stay in the trash for 30 days, then go for good."))
    suggestion_accepted = models.BooleanField(_("suggestion accepted"), null=True, blank=True, editable=False,
                                              help_text=_("Set when the document is filed: were company and tag the "
                                                          "ones suggested?"))

    class Meta:
        db_table = "documents"
        ordering = ["-document_date", "-uploaded_at"]
        verbose_name = _("document")
        verbose_name_plural = _("documents")
        constraints = [
            models.CheckConstraint(
                condition=Q(category__in=DOCUMENT_CATEGORIES), name="documents_category_check"
            ),
            # Only a document waiting in "To verify" may have no company yet.
            models.CheckConstraint(
                condition=Q(company__isnull=False) | Q(deal__isnull=False)
                | Q(review_status__isnull=False, review_status="pending"),
                name="documents_owner_check"
            ),
            models.CheckConstraint(condition=Q(sha256__regex=r"^[0-9a-f]{64}$"),
                                   name="documents_sha256_check"),
            # NULLS NOT DISTINCT: also blocks duplicates among deal-only documents.
            models.UniqueConstraint(fields=["sha256", "company"], nulls_distinct=False,
                                    name="documents_sha_company_idx"),
        ]
        indexes = [
            GinIndex(fields=["search"], name="documents_search_idx"),
        ]

    def __str__(self):
        return self.title

    @property
    def to_verify(self):
        return self.review_status == self.Review.PENDING

    def save(self, *args, **kwargs):
        """Fill in file metadata (hash, size, MIME type) when a new file is attached."""
        if self.fund_id is None:
            from core.scoping import default_fund

            self.fund = (self.company.fund if self.company_id else None) or (
                self.deal.fund if self.deal_id else None) or default_fund()
        upload = self.file
        if upload and not getattr(upload, "_committed", True):
            digest = hashlib.sha256()
            upload.seek(0)
            for chunk in upload.chunks():
                digest.update(chunk)
            upload.seek(0)
            self.sha256 = digest.hexdigest()
            self.size_bytes = upload.size
            self.original_filename = PurePath(upload.name).name
            self.mime_type = (getattr(upload.file, "content_type", None)
                              or mimetypes.guess_type(upload.name)[0])
            if not self.title:
                self.title = PurePath(upload.name).stem
            if self.extracted_text is None:
                from core.services.doc_text import extract_text

                upload.seek(0)
                self.extracted_text = extract_text(upload.read(), self.original_filename, self.mime_type)
                upload.seek(0)
        super().save(*args, **kwargs)


class DocumentLink(models.Model):
    """Extra links from a document to an investment, cap-table event or interaction."""

    objects = FundScopedManager("document__fund")


    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="links",
                                 verbose_name=_("document"))
    investment = models.ForeignKey(Investment, on_delete=models.CASCADE, null=True, blank=True,
                                   related_name="document_links", verbose_name=_("investment"))
    share_event = models.ForeignKey(ShareEvent, on_delete=models.CASCADE, null=True, blank=True,
                                    related_name="document_links", verbose_name=_("share event"))
    interaction = models.ForeignKey(Interaction, on_delete=models.CASCADE, null=True, blank=True,
                                    related_name="document_links", verbose_name=_("interaction"))

    class Meta:
        db_table = "document_links"
        verbose_name = _("document link")
        verbose_name_plural = _("document links")
        constraints = [
            models.CheckConstraint(
                condition=(Q(investment__isnull=False, share_event__isnull=True, interaction__isnull=True)
                           | Q(investment__isnull=True, share_event__isnull=False, interaction__isnull=True)
                           | Q(investment__isnull=True, share_event__isnull=True, interaction__isnull=False)),
                name="document_links_one_target_check",
            ),
            models.UniqueConstraint(fields=["document", "investment"], name="document_links_investment_key"),
            models.UniqueConstraint(fields=["document", "share_event"], name="document_links_share_event_key"),
            models.UniqueConstraint(fields=["document", "interaction"], name="document_links_interaction_key"),
        ]

    def __str__(self):
        target = self.investment or self.share_event or self.interaction
        return f"{self.document} → {target}"
