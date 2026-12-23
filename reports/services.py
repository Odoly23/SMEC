import datetime
import logging
import uuid
from pathlib import Path

from django.conf import settings
from django.utils import timezone, translation

from .catalog import ALLOWED_ROLES, BUILDERS
from .models import ExportJob, FileFormat, JobStatus
from .render import render_pdf, render_xlsx

logger = logging.getLogger(__name__)
EXTENSIONS = {FileFormat.PDF: "pdf", FileFormat.XLSX: "xlsx"}
CONTENT_TYPES = {
    FileFormat.PDF: "application/pdf",
    FileFormat.XLSX: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}


def create_job(user, report_type, file_format, language, parameters):
    return ExportJob.objects.create(
        requested_by=user,
        report_type=report_type,
        file_format=file_format,
        language=language,
        parameters=parameters,
        status=JobStatus.QUEUED,
    )


def run_job(job):
    """Make the file for one job. A failure is recorded on the job, never raised to the caller."""
    job.status = JobStatus.RUNNING
    job.save(update_fields=["status"])
    try:
        params = dict(job.parameters)
        for key in ("date_from", "date_to"):
            params[key] = datetime.date.fromisoformat(params[key])
        with translation.override(job.language):
            report = BUILDERS[job.report_type](params)
        relative = Path(
            f"{job.created_at:%Y}", f"{job.created_at:%m}", f"{job.pk}-{uuid.uuid4().hex}.{EXTENSIONS[job.file_format]}",
        )
        target = Path(settings.REPORTS_ROOT) / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        with translation.override(job.language):
            if job.file_format == FileFormat.PDF:
                render_pdf(report, target)
            else:
                render_xlsx(report, target)
        job.file_path = relative.as_posix()
        job.status = JobStatus.DONE
        job.error_message = ""
    except Exception as exc:  # recorded on the job so the person can see it; details go to the log
        logger.exception("Report job %s failed", job.pk)
        job.status = JobStatus.FAILED
        job.error_message = type(exc).__name__[:255]
    job.finished_at = timezone.now()
    job.save(update_fields=["status", "file_path", "error_message", "finished_at"])
    return job


def absolute_path(job):
    """The file on disk, only if it is inside REPORTS_ROOT. Raises ValueError otherwise."""
    root = Path(settings.REPORTS_ROOT).resolve()
    target = (root / job.file_path).resolve()
    if not target.is_relative_to(root):
        raise ValueError("path outside the reports folder")
    return target


def download_name(job):
    params = job.parameters
    return f"smec-{job.report_type}-{params.get('date_from')}-{params.get('date_to')}.{EXTENSIONS[job.file_format]}"


def purge_old_files(days):
    """Delete report files finished more than `days` ago. The job record stays, without a file."""
    cutoff = timezone.now() - datetime.timedelta(days=days)
    removed = 0
    for job in ExportJob.objects.filter(status=JobStatus.DONE, finished_at__lt=cutoff).exclude(file_path__isnull=True):
        try:
            path = absolute_path(job)
            if path.exists():
                path.unlink()
                removed += 1
        except (OSError, ValueError):
            logger.warning("Could not remove report file for job %s", job.pk)
        job.file_path = None
        job.save(update_fields=["file_path"])
    return removed


def allowed_for(user, report_type):
    return user.role in ALLOWED_ROLES[report_type]
