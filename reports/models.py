from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class ReportType(models.TextChoices):
    ENERGY = "energy", _("Energy per machine")
    ANOMALIES = "anomalies", _("Unusual energy use")
    WORK_ORDERS = "work_orders", _("Maintenance work orders")


class FileFormat(models.TextChoices):
    PDF = "pdf", _("PDF")
    XLSX = "xlsx", _("Excel")


class JobStatus(models.TextChoices):
    QUEUED = "queued", _("Queued")
    RUNNING = "running", _("Running")
    DONE = "done", _("Done")
    FAILED = "failed", _("Failed")


class ExportJob(models.Model):
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="report_jobs", verbose_name=_("requested by"),
    )
    report_type = models.CharField(_("report"), max_length=40, choices=ReportType.choices)
    file_format = models.CharField(_("format"), max_length=10, choices=FileFormat.choices)
    language = models.CharField(_("language"), max_length=10)
    # Dates are local (Asia/Dili) and inclusive: {"date_from", "date_to", "location_id"}.
    parameters = models.JSONField(_("parameters"), default=dict, blank=True)
    status = models.CharField(_("status"), max_length=20, choices=JobStatus.choices, default=JobStatus.QUEUED)
    # Relative to REPORTS_ROOT. Empty once the retention command has removed the file.
    file_path = models.CharField(_("file"), max_length=255, null=True, blank=True)
    error_message = models.CharField(_("error"), max_length=255, blank=True)
    created_at = models.DateTimeField(_("created at"), default=timezone.now)
    finished_at = models.DateTimeField(_("finished at"), null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name = _("export job")
        verbose_name_plural = _("export jobs")

    def __str__(self):
        return f"{self.get_report_type_display()} · {self.get_file_format_display()} · {self.get_status_display()}"

    @property
    def has_file(self):
        return bool(self.file_path) and self.status == JobStatus.DONE
