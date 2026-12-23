from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from users.models import Role

from .forms import ReportRequestForm
from .models import ExportJob, JobStatus
from .services import CONTENT_TYPES, absolute_path, create_job, download_name, run_job

SEE_ALL_ROLES = [Role.ADMINISTRATOR, Role.MANAGER]
LIST_LIMIT = 50


def _render_list(request, form):
    jobs = ExportJob.objects.select_related("requested_by")
    if request.user.role not in SEE_ALL_ROLES:
        jobs = jobs.filter(requested_by=request.user)
    context = {
        "group": request.user.role,
        "page": "list",
        "form": form,
        "jobs": jobs[:LIST_LIMIT],
        "title": _("Reports"),
        "legend": _("Reports"),
    }
    return render(request, "reports/reports.html", context)


@login_required
def report_list(request):
    return _render_list(request, ReportRequestForm(user=request.user))


@login_required
@require_POST
def report_create(request):
    form = ReportRequestForm(request.POST, user=request.user)
    if not form.is_valid():
        return _render_list(request, form)
    data = form.cleaned_data
    parameters = {"date_from": data["date_from"].isoformat(), "date_to": data["date_to"].isoformat()}
    if data["report_type"] == "energy":
        parameters["location_id"] = data["location"].pk if data["location"] else None
    job = create_job(request.user, data["report_type"], data["file_format"], data["language"], parameters)
    run_job(job)
    if job.status == JobStatus.DONE:
        messages.success(request, _("The report is ready to download."))
    else:
        messages.error(request, _("The report could not be made. Try a shorter period or contact the administrator."))
    return redirect("reports:list")


@login_required
def report_download(request, pk):
    job = get_object_or_404(ExportJob, pk=pk)
    # Someone else's report is "not found" for everyone except administrators and managers.
    if job.requested_by_id != request.user.pk and request.user.role not in SEE_ALL_ROLES:
        raise Http404
    if not job.has_file:
        raise Http404
    try:
        path = absolute_path(job)
    except ValueError:
        raise Http404
    if not path.exists():
        raise Http404
    return FileResponse(
        open(path, "rb"),
        as_attachment=True,
        filename=download_name(job),
        content_type=CONTENT_TYPES[job.file_format],
    )
