"""The fund's to-do list: add tasks, mark them done or not needed, snooze them; the page with all of them."""

from datetime import date, timedelta

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import permission_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .models import Company, Deal, Task
from .services import tasks as engine
from .widgets import IsoDateInput


class TaskForm(forms.ModelForm):
    class Meta:
        model = Task
        fields = ["title", "kind", "due_on", "company", "notes"]
        widgets = {"due_on": IsoDateInput(), "notes": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["title"].widget = forms.TextInput(attrs={"placeholder": "Sign the waiver, pay the Series C, send the proxy…"})
        self.fields["kind"].choices = [c for c in Task.Kind.choices if c[0] != Task.Kind.REPORT]
        self.fields["company"].queryset = Company.objects.exclude(status="archived").order_by("name")
        self.fields["company"].required = False
        self.fields["notes"].widget.attrs["placeholder"] = "Details, who to call, where the document is… (optional)"


def _next(request):
    nxt = request.POST.get("next") or "/"
    return nxt if nxt.startswith("/") and not nxt.startswith("//") else "/"


@require_POST
@permission_required("core.add_task", raise_exception=True)
def task_add(request):
    form = TaskForm(request.POST)
    if form.is_valid():
        task = form.save(commit=False)
        deal = Deal.objects.filter(pk=request.POST.get("deal") or 0).first() if str(request.POST.get("deal", "")).isdigit() else None
        task.deal = deal
        task.company = task.company or (deal.company if deal else None)
        task.created_by = request.user
        task.save()
        messages.success(request, f"Task added: {task.title}")
    else:
        messages.error(request, "Write what has to be done.")
    return redirect(_next(request))


@require_POST
@permission_required("core.change_task", raise_exception=True)
def task_action(request, pk, action):
    task = get_object_or_404(Task, pk=pk)
    today = timezone.localdate()
    note = (request.POST.get("note") or "").strip()
    if action == "done":
        if task.rule == "report":
            engine.mark_report_received(task, request.user)
        else:
            engine.close(task, Task.Status.DONE, request.user, note)
        messages.success(request, f"Done: {task.title}")
    elif action == "not_needed":
        engine.close(task, Task.Status.NOT_NEEDED, request.user, note or "Not needed.")
        messages.success(request, f"Not needed: {task.title}")
    elif action == "snooze":
        try:
            until = date.fromisoformat(request.POST.get("until") or "")
        except ValueError:
            until = today + timedelta(days=int(request.POST.get("days") or 7))
        engine.snooze(task, max(until, today + timedelta(days=1)))
        messages.success(request, f"Snoozed until {task.snoozed_until:%Y-%m-%d}: {task.title}")
    elif action == "reopen":
        engine.reopen(task)
        if task.rule == "report":
            req = engine.report_request_for(task)
            req.received_on = None
            req.save()
        messages.success(request, f"Open again: {task.title}")
    return redirect(_next(request))


@permission_required("core.view_task", raise_exception=True)
def task_list(request):
    engine.sync()
    show = request.GET.get("show", "open")
    today = timezone.localdate()
    qs = Task.objects.select_related("company", "deal", "closed_by", "created_by")
    if show == "snoozed":
        qs = qs.filter(status=Task.Status.OPEN, snoozed_until__gt=today)
    elif show == "closed":
        qs = qs.exclude(status=Task.Status.OPEN).order_by("-closed_at")
    else:
        show, qs = "open", engine.visible(qs, today)
    counts = {"open": engine.visible(today=today).count(),
              "snoozed": Task.objects.filter(status=Task.Status.OPEN, snoozed_until__gt=today).count()}
    return render(request, "app/tasks.html", {"tasks": qs[:300], "show": show, "counts": counts, "today": today,
                                              "task_form": TaskForm(), "nav_section": "tasks"})


def tasks_for(company=None, deal=None, today=None):
    """The tasks of a company or deal page: open ones (snoozed ones last), and the last ones closed."""
    today = today or timezone.localdate()
    qs = Task.objects.select_related("company", "deal")
    qs = qs.filter(company=company) if company is not None else qs.filter(deal=deal)
    open_ = list(qs.filter(status=Task.Status.OPEN))
    open_.sort(key=lambda t: (t.snoozed(today), t.due_on or date.max))
    return {"open": open_, "today": today, "closed": list(qs.exclude(status=Task.Status.OPEN).order_by("-closed_at")[:5]),
            "form": TaskForm(initial={"company": company or (deal.company if deal else None)})}
