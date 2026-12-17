"""The Documents page, as in Paperbrain: tags on the left, the documents of the tag in the middle (with search
and questions to Claude above them), the selected document readable on the right."""

from django.contrib import messages
from django.contrib.auth.decorators import permission_required
from django.contrib.postgres.search import SearchHeadline, SearchRank
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.html import escape
from django.utils.http import urlencode
from django.utils.safestring import mark_safe
from django.views.decorators.http import require_POST

from .funds import active_fund  # noqa: F401
from .models import AiJob, Company, Document, DocumentFolder
from .services import office, search

PAGE_SIZE = 60
OPEN, CLOSE = "\x02", "\x03"
FILTERS = ("company", "category", "folder", "year", "q")


def _snippet(text):
    """Headline from the database, with the matching words in <mark>; everything else escaped."""
    return mark_safe(escape(text or "").replace(OPEN, "<mark>").replace(CLOSE, "</mark>"))


def _ticked(g):
    return [int(i) for i in g.getlist("doc_ids") if str(i).isdigit()]


def _filtered(g):
    """The documents listed (company, tag, folder, year), narrowed to the ticked ones if any, then searched."""
    q = (g.get("q") or "").strip()[:500]
    base = Document.objects.all()
    if g.get("company", "").isdigit():
        base = base.filter(company_id=int(g["company"]))
    qs = base.select_related("company", "folder", "deal")
    if g.get("category") in {c.value for c in Document.Category}:
        qs = qs.filter(category=g["category"])
    if g.get("folder", "").isdigit():
        qs = qs.filter(folder_id=int(g["folder"]))
    if g.get("year", "").isdigit():
        qs = qs.filter(document_date__year=int(g["year"]))
    ticked = _ticked(g)
    if q and ticked:
        qs = qs.filter(pk__in=ticked)               # search only the ticked documents
    query = search.prefix_query(q) if q else None
    if q and query is None:
        qs = qs.filter(Q(title__icontains=q) | Q(original_filename__icontains=q))
    elif query is not None:
        qs = qs.filter(Q(search=query) | Q(title__icontains=q) | Q(original_filename__icontains=q))
        qs = qs.annotate(
            rank=SearchRank("search", query),
            headline=SearchHeadline("extracted_text", query, config=search.CONFIG, start_sel=OPEN, stop_sel=CLOSE,
                                    max_words=28, min_words=12, max_fragments=2, fragment_delimiter=" … "),
        ).order_by("-rank", "-document_date", "-uploaded_at")
    else:
        qs = qs.order_by("-document_date", "-uploaded_at")
    return base, qs, q


def _link(params, **changes):
    merged = {k: v for k, v in {**params, **changes}.items() if v not in (None, "")}
    return "?" + urlencode(merged)


@permission_required("core.view_document", raise_exception=True)
def documents(request):
    g = request.GET
    base, qs, q = _filtered(g)
    page = Paginator(qs, PAGE_SIZE).get_page(g.get("page"))
    for doc in page:
        doc.snippet = _snippet(getattr(doc, "headline", "")) if q and doc.extracted_text else ""
    params = {k: g.get(k, "") for k in FILTERS}
    counts = dict(base.values_list("category").annotate(n=Count("id")))
    tags = [{"value": "", "label": "All documents", "count": sum(counts.values()),
             "url": _link(params, category="", folder="", doc="")}]
    tags += [{"value": v, "label": label, "count": counts[v], "url": _link(params, category=v, folder="", doc="")}
             for v, label in Document.Category.choices if counts.get(v)]
    company = Company.objects.filter(pk=params["company"]).first() if params["company"].isdigit() else None
    folders = list(DocumentFolder.objects.filter(company=company).annotate(n=Count("documents"))) if company else []
    for f in folders:
        f.url = _link(params, folder=f.pk, category="", doc="")
    selected = None
    if g.get("doc", "").isdigit():
        selected = Document.objects.select_related("company", "folder", "deal").filter(pk=int(g["doc"])).first()
    for doc in page:
        doc.url = _link(params, doc=doc.pk, page=g.get("page", ""))
    question = AiJob.objects.filter(kind=AiJob.Kind.DOCUMENT_QUESTION, pk=g.get("ask") or 0,
                                    requested_by=request.user).first() if g.get("ask", "").isdigit() else None
    years = sorted({d.year for d in base.exclude(document_date=None).dates("document_date", "year")}, reverse=True)
    return render(request, "app/documents.html", {
        "page": page, "q": q, "total": page.paginator.count, "ticked": set(_ticked(g)), "params": params, "tags": tags, "folders": folders,
        "company": company, "years": years, "selected_doc": selected,
        "preview": _preview_context(selected) if selected else None, "question": _question_context(question),
        "companies": Company.objects.filter(documents__isnull=False).distinct().order_by("name"),
        "selected": params, "querystring": urlencode({k: v for k, v in params.items() if v}),
        "nav_section": "documents",
    })


def _preview_context(doc):
    how = office.kind(doc)
    return {"doc": doc, "kind": how, "pdf_url": reverse("document_pdf", args=[doc.pk])
            if how in ("pdf", "office") else None,
            "failed": how == "office" and doc.preview_failed and not doc.preview}


@permission_required("core.view_document", raise_exception=True)
def document_view(request, pk):
    """The right column for one document (loaded without reloading the page)."""
    doc = get_object_or_404(Document.objects.select_related("company", "folder", "deal"), pk=pk)
    return render(request, "app/_document_preview.html", {"preview": _preview_context(doc)})


@permission_required("core.view_document", raise_exception=True)
def document_pdf(request, pk):
    """The document as a PDF for reading: the file itself, or the PDF copy of a Word/Excel/PowerPoint file."""
    doc = get_object_or_404(Document, pk=pk)
    how = office.kind(doc)
    if how == "pdf":
        source, name = doc.file, doc.original_filename
    elif how == "office":
        if not doc.preview:
            try:
                office.make_preview(doc)
            except office.ConversionError as exc:
                Document.objects.filter(pk=doc.pk).update(preview_failed=True)
                return HttpResponse(f"{escape(str(exc))} Download the original file instead.", status=503,
                                    content_type="text/plain")
        source, name = doc.preview, f"{doc.title}.pdf"
    else:
        raise Http404
    response = FileResponse(source.open("rb"), content_type="application/pdf", filename=name)
    response["Content-Disposition"] = response["Content-Disposition"].replace("attachment", "inline")
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, max-age=300"
    return response


# --- Questions to Claude ------------------------------------------------------------------------

def _question_context(job):
    if job is None:
        return None
    cited = list(Document.objects.filter(pk__in=job.params.get("cited") or []))
    order = {pk: i for i, pk in enumerate(job.params.get("cited") or [])}
    cited.sort(key=lambda d: order.get(d.pk, 0))
    return {"job": job, "cited": cited, "question": job.params.get("question", ""),
            "running": job.status in (AiJob.Status.QUEUED, AiJob.Status.RUNNING)}


@require_POST
@permission_required("core.view_document", raise_exception=True)
def document_ask(request):
    from django.conf import settings

    from .ai import jobs

    question = (request.POST.get("q") or "").strip()
    params = {k: request.POST.get(k, "") for k in ("company", "category", "folder", "year")}
    ticked_ids = request.POST.getlist("doc_ids")
    back = reverse("documents") + _link(params, q=question)
    if not settings.AI_ENABLED:
        messages.error(request, "Claude is not configured: add ANTHROPIC_API_KEY to the .env file.")
        return redirect(back)
    if len(question) < 3:
        messages.error(request, "Type a question first, e.g. “What liquidation preference do the Series B shares have?”")
        return redirect(back)
    company = Company.objects.filter(pk=params["company"]).first() if params["company"].isdigit() else None
    chosen = [int(i) for i in request.POST.getlist("doc_ids") if i.isdigit()]
    chosen = list(Document.objects.filter(pk__in=chosen).values_list("pk", flat=True))
    scope = {} if chosen else {k: params[k] for k in ("category", "folder", "year") if params[k]}
    job = jobs.queue_document_question(question, request.user, company=company, document_ids=chosen, **scope)
    back = reverse("documents") + _link(params, q=question, ask=job.pk)
    return redirect(back + "".join(f"&doc_ids={i}" for i in ticked_ids if i.isdigit()))


@permission_required("core.view_document", raise_exception=True)
def document_answer(request, pk):
    job = get_object_or_404(AiJob, pk=pk, kind=AiJob.Kind.DOCUMENT_QUESTION, requested_by=request.user)
    return render(request, "app/_document_answer.html", {"question": _question_context(job),
                                                         "params": {k: request.GET.get(k, "") for k in FILTERS}})
