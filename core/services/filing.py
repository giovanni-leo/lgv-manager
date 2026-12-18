"""Filing new documents, as in Paperbrain: every new file (dropped on the Documents page or attached to an
email) waits in "To verify" with a suggested company and tag, each with a confidence. Confirming files it; in
automatic mode a suggestion confident enough is applied straight away."""

import re
import unicodedata
from datetime import date

from django.conf import settings
from django.db.models import Case, IntegerField, When

from core.models import AiJob, AppSetting, Company, Document, DocumentFolder

DEFAULTS = {
    "auto_file": False,        # apply confident suggestions without asking
    "auto_threshold": 0.9,     # both the company and the tag must reach it
}
Pending = Document.Review.PENDING
GIVEN = 1.0                    # confidence of what the person chose when dropping the file


# --- Settings ------------------------------------------------------------------------------------

def get_settings():
    values = dict(DEFAULTS)
    values.update({row.key: row.value for row in AppSetting.objects.filter(key__in=DEFAULTS)})
    values["auto_file"] = bool(values["auto_file"])
    values["auto_threshold"] = min(1.0, max(0.5, float(values["auto_threshold"])))
    return values


def save_settings(**changes):
    for key, value in changes.items():
        if key in DEFAULTS:
            AppSetting.objects.update_or_create(key=key, defaults={"value": value})


# --- Receiving a new document --------------------------------------------------------------------

def receive(doc, company=None, category=None, hints=()):
    """``doc`` was just saved with review_status "pending". What the person chose (company, tag) counts as
    certain; the rest is suggested, by Claude when it is configured, otherwise from the names in the text."""
    if company is not None:
        doc.suggested_company, doc.company_confidence = company, GIVEN
    if category:
        doc.suggested_category, doc.category_confidence = category, GIVEN
    if settings.AI_ENABLED:
        doc.suggestion_status = "queued"
        doc.save()
        AiJob.objects.create(kind=AiJob.Kind.DOCUMENT_FILING, fund=doc.fund, company=company,
                             params={"document": doc.pk, "hints": [h[:500] for h in hints][:5]})
        return doc
    _guess(doc)
    doc.save()
    return apply_policy(doc)


def _norm(text):
    text = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode().lower()
    return " " + re.sub(r"[^a-z0-9]+", " ", text).strip() + " "


LEGAL_FORMS = re.compile(r" (sa|ag|gmbh|sarl|ltd|inc|llc|bv|sas|srl|spa|plc|holding) ")
KEYWORDS = [  # (tag, words in the title or text that point to it); the first match wins
    ("term_sheet", ["term sheet", "termsheet"]),
    ("shareholders_agreement", ["shareholders agreement", "shareholder agreement", "aktionarbindungsvertrag",
                                "patto parasociale", "convention d actionnaires", "investors rights agreement",
                                "voting agreement"]),
    ("subscription", ["subscription agreement", "stock purchase agreement", "share purchase agreement",
                      "zeichnungsschein", "investment agreement", "bulletin de souscription"]),
    ("cap_table", ["cap table", "capitalization table", "capitalisation table", "aktienbuch", "share register"]),
    ("charter", ["articles of association", "certificate of incorporation", "statuten", "statuts", "statuto",
                 "commercial register", "handelsregister"]),
    ("general_assembly", ["general assembly", "generalversammlung", "assemblea", "assemblee generale",
                          "shareholders meeting"]),
    ("board_minutes", ["board minutes", "minutes of the board", "protokoll", "verbale", "proces verbal"]),
    ("board_material", ["board pack", "board deck", "board meeting", "board presentation"]),
    ("financials", ["financial statements", "balance sheet", "jahresrechnung", "bilancio", "annual accounts",
                    "income statement", "profit and loss"]),
    ("investor_report", ["investor report", "investor update", "quarterly report", "shareholder update",
                         "shareholder letter", "monthly update"]),
    ("pitch_deck", ["pitch deck", "investor presentation", "company presentation", " deck "]),
    ("meeting", ["meeting recording", " recording ", " call ", "zoom", "teams meeting"]),
]


def _guess(doc):
    """Suggestion without Claude: a company named in the folder path, the file name or the text; the tag from
    typical words. Never above 0.8, so that automatic filing does not rely on it alone at the usual threshold."""
    where = _norm(doc.source_path or "") + _norm(doc.original_filename)
    text = _norm((doc.extracted_text or "")[:30000])
    reasons = []
    if doc.company_confidence != GIVEN:
        best = None
        for c in Company.objects.exclude(status="archived"):
            for name in [c.name, *(c.aliases or "").splitlines()]:
                key = LEGAL_FORMS.sub(" ", _norm(name))
                if len(key.strip()) < 3:
                    continue
                score = 0.8 if key in where else 0.6 if key in text else 0
                if score and (best is None or score > best[0]):
                    best = (score, c, name)
        if best:
            doc.suggested_company, doc.company_confidence = best[1], best[0]
            reasons.append(f"“{best[2]}” appears in the {'file or folder name' if best[0] == 0.8 else 'text'}")
        else:
            doc.suggested_company, doc.company_confidence = None, 0.0
    if doc.category_confidence != GIVEN:
        title = _norm(doc.original_filename) + _norm(doc.source_path or "")
        found = next(((tag, w) for tag, words in KEYWORDS for w in words if w in title), None)
        score = 0.7
        if found is None:
            found, score = next(((tag, w) for tag, words in KEYWORDS for w in words if w in text[:6000]), None), 0.5
        doc.suggested_category, doc.category_confidence = (found[0], score) if found else ("other", 0.2)
        if found:
            reasons.append(f"“{found[1].strip()}” in the {'name' if score == 0.7 else 'text'}")
    reason = "; ".join(reasons)
    doc.suggestion_reason = (reason[:1].upper() + reason[1:]) if reason else "Nothing recognisable: choose by hand."
    doc.suggestion_status = "done"


def run_job(job):
    """The worker's part: ask Claude, record the suggestion, apply it if confident enough."""
    from core.ai import claude
    from core.ai.apply import parse_date
    from core.ai.jobs import _record_usage

    doc = Document.objects.filter(pk=job.params.get("document"), review_status=Pending).first()
    if doc is None:
        job.summary = "Document already filed or deleted."
        return
    companies = [(c.pk, c.name, [a.strip() for a in (c.aliases or "").splitlines() if a.strip()])
                 for c in Company.objects.exclude(status="archived").order_by("name")]
    hints = list(job.params.get("hints") or [])
    if doc.source_path and "/" in doc.source_path:
        hints.insert(0, f"Folder path: {doc.source_path}")
    if doc.company_confidence == GIVEN:
        hints.append(f"The person who uploaded it chose the company: {doc.suggested_company.name} "
                     f"(id {doc.suggested_company_id}).")
    data = None
    if not doc.extracted_text and (doc.size_bytes or 0) < 20 * 1024 * 1024:
        with doc.file.open("rb") as fh:
            data = fh.read()
    try:
        answer, usage = claude.suggest_filing(doc, companies, hints, data)
    except Exception:
        Document.objects.filter(pk=doc.pk).update(suggestion_status="failed")
        raise
    _record_usage(job, usage)
    ids = {pk for pk, _, _ in companies}
    clamp = lambda v: round(min(1.0, max(0.0, float(v or 0))), 2)  # noqa: E731
    if doc.company_confidence != GIVEN:
        if answer.company_id in ids:
            doc.suggested_company_id, doc.company_confidence = answer.company_id, clamp(answer.company_confidence)
        else:
            doc.suggested_company, doc.company_confidence = None, 0.0
    if doc.category_confidence != GIVEN:
        doc.suggested_category, doc.category_confidence = answer.category, clamp(answer.category_confidence)
    doc.suggested_title = (answer.title or "").strip()[:300] or None
    try:
        doc.suggested_date = parse_date(answer.document_date) if answer.document_date else None
    except Exception:  # noqa: BLE001 - a date Claude got wrong is simply left out
        doc.suggested_date = None
    doc.suggestion_reason = (answer.reason or "")[:1000]
    doc.suggestion_status = "done"
    doc.save()
    job.company_id = doc.suggested_company_id
    doc = apply_policy(doc)
    where = doc.suggested_company.name if doc.suggested_company_id else "no company"
    job.summary = (f"{doc.original_filename}: {where} ({doc.company_confidence:.0%}), "
                   f"{doc.get_suggested_category_display()} ({doc.category_confidence:.0%})"
                   + (", filed automatically" if doc.review_status == Document.Review.AUTO else ""))


def apply_policy(doc):
    """In automatic mode, file the document when both the company and the tag are confident enough."""
    values = get_settings()
    if not values["auto_file"] or doc.review_status != Pending or doc.suggested_company_id is None:
        return doc
    threshold = values["auto_threshold"]
    if (doc.company_confidence or 0) >= threshold and (doc.category_confidence or 0) >= threshold:
        doc, _ = file(doc, doc.suggested_company, doc.suggested_category or "other", auto=True)
    return doc


# --- Filing --------------------------------------------------------------------------------------

def folder_for(company, path):
    """The company folder for the folders the file was dropped in; a leading folder named after the company
    itself ("NeuroPath/Series B/…") is left out."""
    parts = [p.strip() for p in str(path or "").replace("\\", "/").split("/")[:-1] if p.strip()]
    names = {LEGAL_FORMS.sub(" ", _norm(n)).strip() for n in [company.name, *(company.aliases or "").splitlines()]}
    while parts and LEGAL_FORMS.sub(" ", _norm(parts[0])).strip() in names:
        parts.pop(0)
    name = " / ".join(parts)[:100]
    if not name:
        return None
    return company.document_folders.filter(name__iexact=name).first() or \
        DocumentFolder.objects.create(company=company, name=name)


def file(doc, company, category, title=None, document_date=None, auto=False):
    """Give the document its company and tag (and title, date, folder). Returns (document, message). The same
    file already filed for that company: the new copy is removed and the existing one returned."""
    twin = Document.objects.filter(sha256=doc.sha256, company=company).exclude(pk=doc.pk).first()
    if twin is not None:
        remove(doc)
        return twin, f"“{twin.title}” was already filed for {company.name}: the copy was removed."
    from . import trash

    trash.purge_twins(doc.sha256, company)
    accepted = None
    if not auto and doc.suggestion_status == "done":
        accepted = doc.suggested_company_id == company.pk and doc.suggested_category == category
    if doc.deal_id and company.pk not in (doc.deal.company_id, doc.deal.portfolio_company_id):
        doc.deal = None
    doc.company, doc.category = company, category
    doc.title = (title or doc.suggested_title or doc.title or doc.original_filename)[:300]
    doc.document_date = document_date or doc.suggested_date or doc.document_date
    if doc.folder_id is None or doc.folder.company_id != company.pk:
        doc.folder = folder_for(company, doc.source_path)
    doc.fund = company.fund or doc.fund
    doc.review_status = Document.Review.AUTO if auto else None
    doc.suggestion_accepted = accepted
    doc.save()
    return doc, ""


NO_CHANGE = object()


def refile(doc, company=None, category=None, folder=NO_CHANGE, title=None, document_date=NO_CHANGE):
    """Correct a filed document. A folder belongs to a company: choosing one moves the document there too.
    Returns an error message, or "" when saved."""
    from . import trash

    if folder is not NO_CHANGE and folder is not None:
        company = folder.company
    if company is not None and company.pk != doc.company_id:
        twin = Document.objects.filter(sha256=doc.sha256, company=company).exclude(pk=doc.pk).first()
        if twin is not None:
            return f"“{doc.title}”: {company.name} already has this file, as “{twin.title}”."
        trash.purge_twins(doc.sha256, company)
        doc.company = company
        doc.fund = company.fund or doc.fund
        if doc.deal_id and company.pk not in (doc.deal.company_id, doc.deal.portfolio_company_id):
            doc.deal = None
        if doc.folder_id and doc.folder.company_id != company.pk:
            doc.folder = None
    if category:
        doc.category = category
    if folder is not NO_CHANGE:
        doc.folder = folder
    if title:
        doc.title = title[:300]
    if document_date is not NO_CHANGE:
        doc.document_date = document_date
    doc.save()
    return ""


def remove(doc):
    from . import trash

    trash.purge(doc)


def to_verify():
    return Document.objects.filter(review_status=Pending)


def stats(threshold):
    """How often the suggestions were right, overall and among those at or above the threshold."""
    rows = list(Document.objects.filter(suggestion_accepted__isnull=False)
                .values_list("company_confidence", "category_confidence", "suggestion_accepted"))
    above = [ok for a, b, ok in rows if min(a or 0, b or 0) >= threshold]
    return {"total": len(rows), "accepted": sum(1 for *_, ok in rows if ok),
            "above": len(above), "above_accepted": sum(above)}


def claim_order():
    """Filing suggestions come after everything else, so that a question is not stuck behind a big folder."""
    return Case(When(kind=AiJob.Kind.DOCUMENT_FILING, then=1), default=0, output_field=IntegerField())


def parse_day(value):
    try:
        return date.fromisoformat(value) if value else None
    except ValueError:
        return None

