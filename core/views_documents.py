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
from .services import filing, office, search

PAGE_SIZE = 60
OPEN, CLOSE = "\x02", "\x03"
FILTERS = ("company", "category", "folder", "year", "q", "review", "trash", "sort")
SORTS = {"date": ("-document_date", "-uploaded_at"), "uploaded": ("-uploaded_at",), "name": ("title",)}
PENDING = Document.Review.PENDING


def _snippet(text):
    """Headline from the database, with the matching words in <mark>; everything else escaped."""
    return mark_safe(escape(text or "").replace(OPEN, "<mark>").replace(CLOSE, "</mark>"))


def _ticked(g):
    return [int(i) for i in g.getlist("doc_ids") if str(i).isdigit()]


def _filed(g):
    """The documents already filed (not waiting in To verify), of the company chosen if any."""
    base = Document.objects.exclude(review_status=PENDING)
    if g.get("company", "").isdigit():
        base = base.filter(company_id=int(g["company"]))
    return base


def _filtered(g):
    """The documents listed (company, tag, folder, year; or those to verify), narrowed to the ticked ones if any,
    then searched."""
    q = (g.get("q") or "").strip()[:500]
    if g.get("trash") == "1":
        from .services import trash

        base = trash.trashed()
        qs = base.select_related("company", "folder", "deal")
    elif g.get("review") == "1":
        base = Document.objects.filter(review_status=PENDING)
        qs = base.select_related("suggested_company", "folder", "deal")
    else:
        base = _filed(g)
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
        )
        qs = qs.order_by(*SORTS[g["sort"]]) if g.get("sort") in SORTS else qs.order_by("-rank", "-document_date")
    elif g.get("sort") in SORTS:
        qs = qs.order_by(*SORTS[g["sort"]], "-id")
    elif g.get("trash") == "1":
        qs = qs.order_by("-deleted_at", "-id")
    elif g.get("review") == "1":
        qs = qs.order_by("-uploaded_at", "-id")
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
    review = params["review"] == "1"
    counts = dict(_filed(g).values_list("category").annotate(n=Count("id")))
    tags = [{"value": "", "label": "All documents", "count": sum(counts.values()),
             "url": _link(params, category="", folder="", doc="", review="", trash="", q="")}]
    tags += [{"value": v, "label": label, "count": counts[v],
              "url": _link(params, category=v, folder="", doc="", review="", trash="", q="")}
             for v, label in Document.Category.choices if counts.get(v)]
    from .services import filing

    pending = filing.to_verify()
    review_link = {"count": pending.count(), "url": _link({}, review="1"),
                   "reading": pending.filter(suggestion_status="queued").count()}
    from .services import trash

    trash_link = {"count": trash.trashed().count(), "url": _link({}, trash="1"), "days": trash.DAYS}
    company = Company.objects.filter(pk=params["company"]).first() if params["company"].isdigit() else None
    live = Q(documents__deleted_at__isnull=True) & ~Q(documents__review_status=PENDING)
    folders = list(DocumentFolder.objects.filter(company=company).annotate(n=Count("documents", filter=live))) \
        if company else []
    for f in folders:
        f.url = _link(params, folder=f.pk, category="", doc="", review="", trash="", q="")
    selected = None
    if g.get("doc", "").isdigit():
        selected = Document.with_trash.select_related("company", "folder", "deal").filter(pk=int(g["doc"])).first()
    for doc in page:
        doc.url = _link(params, doc=doc.pk, page=g.get("page", ""))
    question = AiJob.objects.filter(kind=AiJob.Kind.DOCUMENT_QUESTION, pk=g.get("ask") or 0,
                                    requested_by=request.user).first() if g.get("ask", "").isdigit() else None
    years = sorted({d.year for d in _filed(g).exclude(document_date=None).dates("document_date", "year")},
                   reverse=True)
    return render(request, "app/documents.html", {
        "page": page, "q": q, "total": page.paginator.count, "ticked": set(_ticked(g)), "params": params, "tags": tags, "folders": folders,
        "company": company, "years": years, "selected_doc": selected,
        "preview": _preview_context(selected) if selected else None, "question": _question_context(question),
        "companies": Company.objects.filter(documents__isnull=False, documents__deleted_at__isnull=True)
        .distinct().order_by("name"),
        "selected": params, "querystring": urlencode({k: v for k, v in params.items() if v}),
        "review": review, "to_verify": review_link, "in_trash": params["trash"] == "1", "trash": trash_link,
        "move_companies": Company.objects.exclude(status="archived").order_by("name"),
        "move_folders": DocumentFolder.objects.select_related("company").order_by("company__name", "name"), "categories": Document.Category.choices, "nav_section": "documents",
    })


def _preview_context(doc):
    how = office.kind(doc)
    context = {"doc": doc, "kind": how, "pdf_url": reverse("document_pdf", args=[doc.pk])
               if how in ("pdf", "office") else None,
               "failed": how == "office" and doc.preview_failed and not doc.preview}
    if how == "zip":
        import zipfile

        from .services import zipview

        try:
            context["zip"] = zipview.entries(doc.file.path)
        except (zipfile.BadZipFile, OSError):
            context["zip_error"] = True
    elif how in ("audio", "video"):
        context["media_url"] = reverse("document_media", args=[doc.pk])
        context["transcript"] = _transcript_context(doc)
    companies = Company.objects.exclude(status="archived").order_by("name")
    if doc.deleted_at:
        from datetime import timedelta

        from .services import trash

        context["trashed"] = {"until": doc.deleted_at + timedelta(days=trash.DAYS)}
    elif doc.to_verify:
        context["filing"] = {"companies": companies, "categories": Document.Category.choices}
    else:
        context["details"] = {"companies": companies, "categories": Document.Category.choices,
                              "folders": DocumentFolder.objects.select_related("company").order_by("name")}
    return context


@permission_required("core.view_document", raise_exception=True)
def document_view(request, pk):
    """The right column for one document (loaded without reloading the page)."""
    doc = get_object_or_404(Document.with_trash.select_related("company", "folder", "deal"), pk=pk)
    return render(request, "app/_document_preview.html", {"preview": _preview_context(doc)})


@permission_required("core.view_document", raise_exception=True)
def document_thumb(request, pk):
    """The small picture of the document for the list (404: the page shows an icon instead)."""
    from django.core.files.storage import default_storage

    from .services import thumbnails

    doc = get_object_or_404(Document.with_trash, pk=pk)
    path = thumbnails.thumbnail(doc)
    if path is None:
        raise Http404
    response = FileResponse(default_storage.open(path, "rb"), content_type="image/jpeg")
    response["Cache-Control"] = "private, max-age=86400"
    response["X-Content-Type-Options"] = "nosniff"
    return response


def _next(request, default=None):
    """Back to the page the person was on: the "next" field, or else the page the form was sent from."""
    from urllib.parse import urlsplit

    nxt = request.POST.get("next") or ""
    if not nxt.startswith("/documents/"):
        ref = urlsplit(request.META.get("HTTP_REFERER") or "")
        if ref.netloc == request.get_host() and ref.path == reverse("documents"):
            nxt = ref.path + (f"?{ref.query}" if ref.query else "")
    return nxt if nxt.startswith("/documents/") and not nxt.startswith("//") else (default or reverse("documents"))


def _ids(request):
    return [int(i) for i in request.POST.getlist("doc_ids") if i.isdigit()]


def _choice(post):
    """Company, tag and folder chosen in a form ("" = leave as it is, folder "none" = out of its folder)."""
    company = Company.objects.filter(pk=int(post["company"])).first() if str(post.get("company", "")).isdigit() \
        else None
    category = post.get("category") if post.get("category") in {c.value for c in Document.Category} else None
    folder = filing.NO_CHANGE
    if post.get("folder") == "none":
        folder = None
    elif str(post.get("folder", "")).isdigit():
        folder = DocumentFolder.objects.select_related("company").filter(pk=int(post["folder"])).first() \
            or filing.NO_CHANGE
    return company, category, folder


@require_POST
@permission_required("core.change_document", raise_exception=True)
def document_details(request, pk):
    """Correct one filed document: company, tag, folder, title, date (the form above its preview)."""
    doc = get_object_or_404(Document.objects.exclude(review_status=PENDING), pk=pk)
    company, category, folder = _choice(request.POST)
    date = filing.parse_day(request.POST.get("document_date"))
    error = filing.refile(doc, company=company, category=category, folder=folder,
                          title=(request.POST.get("title") or "").strip() or None, document_date=date)
    if error:
        messages.error(request, error)
    else:
        messages.success(request, f"“{doc.title}” saved.")
    return redirect(_next(request))


@require_POST
@permission_required("core.change_document", raise_exception=True)
def documents_bulk_edit(request):
    """Give the selected (filed) documents a tag, a company or a folder; also what dragging them onto a tag or a
    folder does."""
    company, category, folder = _choice(request.POST)
    if not (company or category or folder is not filing.NO_CHANGE):
        messages.error(request, "Choose a tag, a company or a folder.")
        return redirect(_next(request))
    done, errors = 0, []
    for doc in Document.objects.exclude(review_status=PENDING).filter(pk__in=_ids(request)):
        error = filing.refile(doc, company=company, category=category, folder=folder)
        if error:
            errors.append(error)
        else:
            done += 1
    if done:
        messages.success(request, f"{done} document{'s' if done != 1 else ''} changed.")
    for error in errors[:5]:
        messages.error(request, error)
    return redirect(_next(request))


@require_POST
@permission_required("core.delete_document", raise_exception=True)
def documents_trash(request):
    """Move the selected documents to the trash (also documents waiting in To verify)."""
    from .services import trash

    n = trash.trash(Document.objects.filter(pk__in=_ids(request)))
    messages.success(request, f"{n} document{'s' if n != 1 else ''} moved to the trash. "
                              f"They can be restored for {trash.DAYS} days.")
    return redirect(_next(request))


@require_POST
@permission_required("core.delete_document", raise_exception=True)
def documents_restore(request):
    from .services import trash

    restored, dropped = trash.restore(trash.trashed().filter(pk__in=_ids(request)))
    messages.success(request, f"{restored} document{'s' if restored != 1 else ''} restored."
                     + (f" {dropped} already filed again meanwhile: the copy in the trash was deleted." if dropped
                        else ""))
    return redirect(_next(request, reverse("documents") + "?trash=1"))


@require_POST
@permission_required("core.delete_document", raise_exception=True)
def documents_purge(request):
    """Delete for good: the selected documents in the trash, or all of them ("empty the trash")."""
    from .services import trash

    docs = trash.trashed() if request.POST.get("all") == "1" else trash.trashed().filter(pk__in=_ids(request))
    n = 0
    for doc in docs:
        trash.purge(doc)
        n += 1
    messages.success(request, f"{n} document{'s' if n != 1 else ''} deleted for good.")
    return redirect(reverse("documents") + "?trash=1")


RANGE = __import__("re").compile(r"^bytes=(\d*)-(\d*)$")


@permission_required("core.view_document", raise_exception=True)
def document_media(request, pk):
    """An audio or video file for the browser's own player, in pieces (HTTP Range): playback starts at once and
    the player can jump anywhere without downloading the whole file."""
    import os

    from django.http import StreamingHttpResponse

    from .services import media

    doc = get_object_or_404(Document.with_trash, pk=pk)
    if not media.kind(doc.mime_type, doc.original_filename):
        raise Http404
    path = doc.file.path
    size = os.path.getsize(path)
    start, end, status = 0, size - 1, 200
    match = RANGE.match(request.headers.get("Range", "").strip())
    if match and (match.group(1) or match.group(2)):
        if match.group(1):
            start = int(match.group(1))
            end = min(int(match.group(2)), size - 1) if match.group(2) else size - 1
        else:                                          # "bytes=-500": the last 500 bytes
            start = max(0, size - int(match.group(2)))
        if start > end or start >= size:
            response = HttpResponse(status=416)
            response["Content-Range"] = f"bytes */{size}"
            return response
        status = 206

    def chunks(first, last):
        with open(path, "rb") as fh:
            fh.seek(first)
            left = last - first + 1
            while left > 0:
                block = fh.read(min(1024 * 1024, left))
                if not block:
                    break
                left -= len(block)
                yield block

    response = StreamingHttpResponse(chunks(start, end), status=status,
                                     content_type=doc.mime_type or "application/octet-stream")
    response["Content-Length"] = str(end - start + 1)
    response["Accept-Ranges"] = "bytes"
    if status == 206:
        response["Content-Range"] = f"bytes {start}-{end}/{size}"
    response["Cache-Control"] = "private, max-age=3600"
    response["X-Content-Type-Options"] = "nosniff"
    return response


@permission_required("core.view_document", raise_exception=True)
def document_zip_entry(request, pk, index):
    """One file from inside a zip, extracted on the fly (size-capped): PDFs and images to be shown in the preview,
    anything else as a download."""
    import mimetypes
    import zipfile
    from urllib.parse import quote

    from django.http import StreamingHttpResponse

    from .services import zipview

    doc = get_object_or_404(Document.with_trash, pk=pk)
    if not zipview.is_zip(doc.mime_type, doc.original_filename):
        raise Http404
    try:
        name, size, stream, archive = zipview.open_entry(doc.file.path, index)
    except zipview.EntryUnavailable as exc:
        return HttpResponse(str(exc), status=422, content_type="text/plain")
    except (zipfile.BadZipFile, OSError, NotImplementedError):
        return HttpResponse("This file cannot be taken out of the zip: download the zip.", status=422,
                            content_type="text/plain")

    def chunks():
        try:
            while block := stream.read(1024 * 1024):
                yield block
        finally:
            stream.close()
            archive.close()

    base = name.rsplit("/", 1)[-1] or "file"
    shown = bool(zipview.SHOWN.search(base))
    response = StreamingHttpResponse(chunks(), content_type=mimetypes.guess_type(base)[0] or "application/octet-stream")
    response["Content-Length"] = str(size)
    response["Content-Disposition"] = f"{'inline' if shown else 'attachment'}; filename*=UTF-8''{quote(base)}"
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, max-age=300"
    return response


@permission_required("core.view_document", raise_exception=True)
def document_pdf(request, pk):
    """The document as a PDF for reading: the file itself, or the PDF copy of a Word/Excel/PowerPoint file."""
    doc = get_object_or_404(Document.with_trash, pk=pk)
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


# --- Uploading by dragging files or folders onto the page ------------------------------------

@require_POST
@permission_required("core.add_document", raise_exception=True)
def document_upload(request):
    """One file per request (the page sends them one after the other and shows the progress). With the company
    and the tag both chosen the file is filed at once; otherwise it waits in "To verify" with a suggestion."""
    import hashlib

    from django.conf import settings
    from django.http import JsonResponse

    from .services import filing

    upload = request.FILES.get("file")
    if upload is None:
        return JsonResponse({"error": "No file received."}, status=400)
    if upload.size > settings.DOCUMENT_MAX_UPLOAD_MB * 1024 * 1024:
        return JsonResponse({"error": f"larger than {settings.DOCUMENT_MAX_UPLOAD_MB} MB"}, status=400)
    post = request.POST
    company = Company.objects.filter(pk=int(post["company"])).first() if str(post.get("company", "")).isdigit() \
        else None
    category = post.get("category") if post.get("category") in {c.value for c in Document.Category} else None
    folder = DocumentFolder.objects.filter(pk=int(post["folder"]), company=company).first() \
        if company and str(post.get("folder", "")).isdigit() else None
    recorded = post.get("recorded") == "1"                 # a meeting recorded with the Record button
    if recorded:
        from django.core.files.uploadedfile import SimpleUploadedFile

        from .services import media

        suffix = "." + upload.name.rsplit(".", 1)[-1].lower() if "." in upload.name else ".webm"
        upload = SimpleUploadedFile(upload.name, media.remux(upload.read(), suffix),
                                    content_type=upload.content_type or "audio/webm")
    relpath = str(post.get("relpath") or upload.name)[:500]
    digest = hashlib.sha256()
    for chunk in upload.chunks():
        digest.update(chunk)
    upload.seek(0)
    twins = Document.objects.filter(sha256=digest.hexdigest())
    twin = (twins.filter(Q(company=company) | Q(review_status=Document.Review.PENDING)) if company else twins).first()
    if twin:
        where = "in To verify" if twin.to_verify else f"for {twin.company.name}" if twin.company else "here"
        return JsonResponse({"skipped": f"already {where} as “{twin.title}”", "id": twin.pk})
    from .services import trash

    trash.purge_twins(digest.hexdigest(), company if company and category else None)
    if company and category:
        doc = Document(company=company, category=category, source_path=relpath,
                       folder=filing.folder_for(company, relpath) or folder)
        doc.file = upload
        doc.save()
        _recording_date(doc)
        _transcribe_if_short(doc, always=recorded)
        return JsonResponse({"id": doc.pk, "title": doc.title, "pending": False})
    doc = Document(review_status=Document.Review.PENDING, source_path=relpath, folder=folder,
                   category=category or Document.Category.OTHER, notes="Uploaded on the Documents page")
    doc.file = upload
    doc.save()
    _recording_date(doc)
    _transcribe_if_short(doc, always=recorded)
    doc = filing.receive(doc, company=company, category=category)
    return JsonResponse({"id": doc.pk, "title": doc.title, "pending": doc.to_verify})


def _recording_date(doc):
    """Audio and video: the recording date written in the file becomes the document date (or its suggestion)."""
    from .services import media

    if doc.document_date or not media.kind(doc.mime_type, doc.original_filename):
        return
    when = media.recording_date(doc.file.path)
    if when:
        field = "suggested_date" if doc.to_verify else "document_date"
        setattr(doc, field, when)
        doc.save(update_fields=[field])


def _transcribe_if_short(doc, always=False):
    from .services import transcribe

    if always:
        transcribe.queue(doc)
    else:
        transcribe.maybe_queue(doc)


# --- Transcripts of audio and video ------------------------------------------------------------------

def _transcript_context(doc):
    from .services import transcribe

    job = AiJob.objects.filter(kind=AiJob.Kind.TRANSCRIPT_SUMMARY, params__document=doc.pk).order_by("-created_at").first()
    data = doc.transcript or {}
    return {"doc": doc, "segments": [{"start": a, "stamp": transcribe.stamp(a), "text": t}
                                     for a, _b, t in data.get("segments", [])],
            "progress": data.get("progress"), "error": data.get("error"), "language": data.get("language"),
            "enabled": transcribe.enabled(), "summary_job": job,
            "summarizing": bool(job and job.status in (AiJob.Status.QUEUED, AiJob.Status.RUNNING))}


@permission_required("core.view_document", raise_exception=True)
def document_transcript(request, pk):
    """The transcript part of the preview (reloaded while the transcription or the summary is under way)."""
    doc = get_object_or_404(Document.with_trash, pk=pk)
    return render(request, "app/_transcript.html", {"t": _transcript_context(doc)})


@require_POST
@permission_required("core.change_document", raise_exception=True)
def document_transcribe(request, pk):
    from .services import transcribe

    doc = get_object_or_404(Document, pk=pk)
    if transcribe.can_transcribe(doc):
        transcribe.queue(doc)
    return render(request, "app/_transcript.html", {"t": _transcript_context(doc)})


@require_POST
@permission_required("core.view_document", raise_exception=True)
def document_summarize(request, pk):
    from django.conf import settings

    from .ai import jobs

    doc = get_object_or_404(Document, pk=pk)
    if settings.AI_ENABLED and doc.transcript_status == "done":
        jobs.queue_transcript_summary(doc, request.user)
    return render(request, "app/_transcript.html", {"t": _transcript_context(doc)})


@permission_required("core.view_document", raise_exception=True)
def document_transcript_txt(request, pk):
    from urllib.parse import quote

    from .services import transcribe

    doc = get_object_or_404(Document.with_trash, pk=pk)
    if not doc.transcript or not doc.transcript.get("segments"):
        raise Http404
    response = HttpResponse(transcribe.as_text_file(doc), content_type="text/plain; charset=utf-8")
    response["Content-Disposition"] = f"attachment; filename*=UTF-8''{quote(doc.title + ' - transcript.txt')}"
    return response


# --- To verify: filing new documents ---------------------------------------------------------------

def _back(request):
    return _next(request, reverse("documents") + "?review=1")


@require_POST
@permission_required("core.change_document", raise_exception=True)
def document_file(request, pk):
    """File one document from the form above its preview (the suggestion, or what the person chose)."""
    from .services import filing

    doc = get_object_or_404(Document, pk=pk, review_status=Document.Review.PENDING)
    post = request.POST
    company = Company.objects.filter(pk=int(post["company"])).first() if str(post.get("company", "")).isdigit() \
        else None
    category = post.get("category")
    if company is None or category not in {c.value for c in Document.Category}:
        messages.error(request, "Choose the company and the tag.")
        return redirect(_back(request) + f"&doc={doc.pk}")
    doc, note = filing.file(doc, company, category, title=(post.get("title") or "").strip() or None,
                            document_date=filing.parse_day(post.get("document_date")))
    messages.success(request, note or f"“{doc.title}” filed for {company.name}.")
    return redirect(_back(request))


@require_POST
@permission_required("core.change_document", raise_exception=True)
def documents_file_suggested(request):
    """File the ticked documents (or the one whose ✓ was clicked) as suggested."""
    from .services import filing

    ids = [int(i) for i in request.POST.getlist("doc_ids") if i.isdigit()]
    done, missing = 0, 0
    for doc in filing.to_verify().filter(pk__in=ids).select_related("suggested_company"):
        if doc.suggested_company is None:
            missing += 1
            continue
        filing.file(doc, doc.suggested_company, doc.suggested_category or Document.Category.OTHER)
        done += 1
    if done:
        messages.success(request, f"{done} document{'s' if done != 1 else ''} filed as suggested.")
    if missing:
        messages.warning(request, f"{missing} without a suggested company: open {'it' if missing == 1 else 'them'} "
                                  "and choose it.")
    return redirect(_back(request))


@permission_required("core.view_document", raise_exception=True)
def filing_settings(request):
    """Automatic filing: on or off, and from which confidence."""
    from .services import filing

    if not request.user.is_superuser:
        raise Http404
    if request.method == "POST":
        try:
            threshold = min(100, max(50, int(request.POST.get("auto_threshold") or 90))) / 100
        except ValueError:
            threshold = 0.9
        filing.save_settings(auto_file=request.POST.get("auto_file") == "on", auto_threshold=threshold)
        messages.success(request, "Settings saved.")
        return redirect("filing_settings")
    values = filing.get_settings()
    return render(request, "app/filing_settings.html", {
        "values": values, "threshold_pct": round(values["auto_threshold"] * 100),
        "stats": filing.stats(values["auto_threshold"]), "pending": filing.to_verify().count(),
        "nav_section": "documents"})


# --- Questions asked to Claude, and what they cost ----------------------------------------------

def _cost_totals(jobs, start=None, end=None):
    from django.db.models import Sum

    if start is not None:
        jobs = jobs.filter(created_at__gte=start)
    if end is not None:
        jobs = jobs.filter(created_at__lt=end)
    jobs = jobs.annotate(cost=AiJob.cost_expression())
    questions = jobs.filter(kind=AiJob.Kind.DOCUMENT_QUESTION)
    return {"cost": jobs.aggregate(s=Sum("cost"))["s"] or 0,
            "questions": questions.count(),
            "questions_cost": questions.aggregate(s=Sum("cost"))["s"] or 0}


@permission_required("core.view_document", raise_exception=True)
def document_questions(request):
    """The questions you asked Claude about the documents, to read again, with what Claude cost."""
    from datetime import timedelta

    from django.utils import timezone

    now = timezone.localtime()
    this_month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    last_month = (this_month - timedelta(days=1)).replace(day=1)
    jobs = AiJob.objects.all()
    totals = [("This month", _cost_totals(jobs, this_month)),
              ("Last month", _cost_totals(jobs, last_month, this_month)),
              ("All time", _cost_totals(jobs))]
    q = (request.GET.get("q") or "").strip()[:200]
    mine = AiJob.objects.filter(kind=AiJob.Kind.DOCUMENT_QUESTION, requested_by=request.user, in_history=True)
    if q:
        mine = mine.filter(Q(params__question__icontains=q) | Q(summary__icontains=q))
    page = Paginator(mine.select_related("company").order_by("-created_at"), 50).get_page(request.GET.get("page"))
    for job in page:
        params = {"company": job.company_id or "", "category": job.params.get("category", ""),
                  "folder": job.params.get("folder", ""), "year": job.params.get("year", "")}
        link = reverse("documents") + _link(params, q=job.params.get("question", ""), ask=job.pk)
        job.url = link + "".join(f"&doc_ids={i}" for i in job.params.get("documents") or [])
        job.ticked = len(job.params.get("documents") or [])
    return render(request, "app/document_questions.html", {
        "totals": totals, "page": page, "q": q, "nav_section": "documents"})


@require_POST
@permission_required("core.view_document", raise_exception=True)
def document_question_remove(request, pk):
    """Removes the question from your list; what it cost still counts in the totals."""
    AiJob.objects.filter(pk=pk, kind=AiJob.Kind.DOCUMENT_QUESTION, requested_by=request.user).update(in_history=False)
    messages.success(request, "Question removed from the list.")
    return redirect(request.POST.get("next") if str(request.POST.get("next", "")).startswith("/documents/")
                    else reverse("document_questions"))
