import datetime
import shutil
import tempfile
from decimal import Decimal
from io import BytesIO
from unittest import mock

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone, translation
from openpyxl import load_workbook

from locations.models import Building, Location
from machines.models import Machine, MachineStatus
from maintenance.models import OrderStatus, Priority, WorkOrder
from monitoring.models import EnergySummary, PeriodType
from users.models import Role

from .catalog import build_energy, build_work_orders
from .models import ExportJob, FileFormat, JobStatus, ReportType
from .services import purge_old_files, run_job

User = get_user_model()
PASSWORD = "a-long-test-password-123"  # test fixture only
DAY = datetime.date(2026, 12, 10)
UTC = datetime.timezone.utc


class ReportTestCase(TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root, True)
        override = override_settings(REPORTS_ROOT=self.root)
        override.enable()
        self.addCleanup(override.disable)

        self.loc_a = Location.objects.create(name="Campus", timezone="Asia/Dili")
        self.loc_b = Location.objects.create(name="Depot", timezone="Asia/Dili")
        block_a = Building.objects.create(location=self.loc_a, name="Block A", code="A")
        block_b = Building.objects.create(location=self.loc_b, name="Store", code="S")
        self.m_a = Machine.objects.create(building=block_a, name="Generator 1", machine_type="generator",
                                          rated_power_kw=Decimal("50"), status=MachineStatus.RUNNING)
        self.m_b = Machine.objects.create(building=block_b, name="Pump 2", machine_type="pump",
                                          rated_power_kw=Decimal("5"), status=MachineStatus.IDLE)
        start = datetime.datetime.combine(DAY, datetime.time.min, tzinfo=UTC) - datetime.timedelta(hours=9)
        EnergySummary.objects.create(machine=self.m_a, period_type=PeriodType.HOUR, period_start=start,
                                     energy_kwh=Decimal("5.0"), cost_usd=Decimal("1.25"))
        EnergySummary.objects.create(machine=self.m_b, period_type=PeriodType.HOUR, period_start=start,
                                     energy_kwh=Decimal("3.0"), cost_usd=None)

        self.admin = User.objects.create_user(username="admin1", password=PASSWORD, role=Role.ADMINISTRATOR, preferred_language="en")
        self.manager = User.objects.create_user(username="manager1", password=PASSWORD, role=Role.MANAGER, preferred_language="en")
        self.tech = User.objects.create_user(username="tech1", password=PASSWORD, role=Role.TECHNICIAN, preferred_language="en")
        self.operator = User.objects.create_user(username="op1", password=PASSWORD, role=Role.OPERATOR, preferred_language="en")
        self.other_operator = User.objects.create_user(username="op2", password=PASSWORD, role=Role.OPERATOR, preferred_language="en")

    def period(self, **extra):
        data = {"report_type": "energy", "date_from": DAY.isoformat(), "date_to": DAY.isoformat(),
                "language": "en", "file_format": "xlsx"}
        data.update(extra)
        return data

    def make(self, user, **extra):
        self.client.force_login(user)
        self.client.post(reverse("reports:create"), self.period(**extra))
        return ExportJob.objects.order_by("-id").first()


class EnergyContentTests(ReportTestCase):
    def test_totals_match_the_energy_page(self):
        params = {"date_from": DAY, "date_to": DAY}
        with translation.override("en"):
            report = build_energy(params)
        self.assertEqual(len(report.rows), 2)
        totals = dict(report.summary)
        self.assertEqual(totals["Total kWh"], 8.0)
        self.assertEqual(totals["Total cost (USD)"], 1.25)

    def test_location_filter_keeps_one_location(self):
        with translation.override("en"):
            report = build_energy({"date_from": DAY, "date_to": DAY, "location_id": self.loc_a.pk})
        self.assertEqual([row[2] for row in report.rows], ["Generator 1"])
        self.assertEqual(dict(report.summary)["Total kWh"], 5.0)

    def test_period_end_day_is_included(self):
        with translation.override("en"):
            report = build_energy({"date_from": DAY - datetime.timedelta(days=5), "date_to": DAY})
        self.assertEqual(dict(report.summary)["Total kWh"], 8.0)
        with translation.override("en"):
            report = build_energy({"date_from": DAY + datetime.timedelta(days=1), "date_to": DAY + datetime.timedelta(days=2)})
        self.assertEqual(report.rows, [])


class FileTests(ReportTestCase):
    def test_excel_has_the_totals_and_english_headers(self):
        job = self.make(self.manager, file_format="xlsx")
        self.assertEqual(job.status, JobStatus.DONE)
        sheet = load_workbook(f"{self.root}/{job.file_path}").active
        self.assertEqual([c.value for c in sheet[4]], ["Location", "Building", "Machine", "Energy (kWh)", "Cost (USD)"])
        values = {sheet.cell(row=r, column=1).value: sheet.cell(row=r, column=2).value for r in range(1, sheet.max_row + 1)}
        self.assertEqual(values["Total kWh"], 8.0)

    def test_pdf_is_written(self):
        job = self.make(self.manager, file_format="pdf")
        self.assertEqual(job.status, JobStatus.DONE)
        with open(f"{self.root}/{job.file_path}", "rb") as handle:
            data = handle.read()
        self.assertTrue(data.startswith(b"%PDF"))
        self.assertGreater(len(data), 2000)

    def test_language_changes_the_headers(self):
        job = self.make(self.manager, language="pt", file_format="xlsx")
        sheet = load_workbook(f"{self.root}/{job.file_path}").active
        headers = [c.value for c in sheet[4]]
        with translation.override("pt"):
            expected = str(build_energy({"date_from": DAY, "date_to": DAY}).headers[3])
        self.assertEqual(headers[3], expected)
        self.assertNotEqual(headers[3], "Energy (kWh)")

    def test_work_order_report_counts_orders(self):
        WorkOrder.objects.create(machine=self.m_a, title="Replace filter", created_by=self.manager,
                                 priority=Priority.HIGH, status=OrderStatus.DONE, completed_at=timezone.now())
        with translation.override("en"):
            report = build_work_orders({"date_from": timezone.localdate(), "date_to": timezone.localdate()})
        summary = dict(report.summary)
        self.assertEqual(summary["Work orders"], 1)
        self.assertEqual(summary["Done"], 1)


class RequestTests(ReportTestCase):
    def test_login_is_required(self):
        self.assertEqual(self.client.get(reverse("reports:list")).status_code, 302)

    def test_operator_can_request_energy_but_not_work_orders(self):
        job = self.make(self.operator, report_type="energy")
        self.assertEqual(job.status, JobStatus.DONE)
        self.client.force_login(self.operator)
        self.client.post(reverse("reports:create"), self.period(report_type="work_orders"))
        self.assertEqual(ExportJob.objects.filter(report_type="work_orders").count(), 0)

    def test_technician_can_request_work_orders(self):
        job = self.make(self.tech, report_type="work_orders")
        self.assertEqual(job.status, JobStatus.DONE)

    def test_bad_periods_are_refused(self):
        self.client.force_login(self.manager)
        self.client.post(reverse("reports:create"), self.period(date_from="2026-12-10", date_to="2026-12-01"))
        self.client.post(reverse("reports:create"), self.period(date_from="2025-01-01", date_to="2026-12-10"))
        self.assertEqual(ExportJob.objects.count(), 0)

    def test_requester_downloads_their_own_file(self):
        job = self.make(self.operator, report_type="energy", file_format="pdf")
        self.client.force_login(self.operator)
        response = self.client.get(reverse("reports:download", args=[job.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertIn("attachment", response["Content-Disposition"])
        self.assertIn("smec-energy-2026-12-10-2026-12-10.pdf", response["Content-Disposition"])

    def test_other_operator_cannot_see_someone_elses_report(self):
        job = self.make(self.operator, report_type="energy")
        self.client.force_login(self.other_operator)
        self.assertEqual(self.client.get(reverse("reports:download", args=[job.pk])).status_code, 404)

    def test_manager_can_download_any_report(self):
        job = self.make(self.operator, report_type="energy")
        self.client.force_login(self.manager)
        response = self.client.get(reverse("reports:download", args=[job.pk]))
        self.assertEqual(response.status_code, 200)

    def test_path_outside_the_reports_folder_is_not_served(self):
        job = self.make(self.operator, report_type="energy")
        ExportJob.objects.filter(pk=job.pk).update(file_path="../outside.txt")
        self.client.force_login(self.manager)
        self.assertEqual(self.client.get(reverse("reports:download", args=[job.pk])).status_code, 404)

    def test_failure_is_recorded_and_no_file_is_kept(self):
        self.client.force_login(self.manager)
        with mock.patch.dict("reports.catalog.BUILDERS", {ReportType.ENERGY: mock.Mock(side_effect=RuntimeError("boom"))}):
            with self.assertLogs("reports.services", "ERROR"):  # the details go to the log, not to the user
                self.client.post(reverse("reports:create"), self.period(report_type="energy"))
        job = ExportJob.objects.get()
        self.assertEqual(job.status, JobStatus.FAILED)
        self.assertEqual(job.error_message, "RuntimeError")
        self.assertFalse(job.has_file)

    def test_reports_are_stored_outside_public_media(self):
        media, reports = str(settings.MEDIA_ROOT), str(settings.REPORTS_ROOT)
        self.assertFalse(reports.startswith(media))


class RetentionTests(ReportTestCase):
    def test_old_files_are_removed_and_recent_ones_kept(self):
        old = self.make(self.manager, report_type="energy")
        recent = self.make(self.manager, report_type="energy")
        ExportJob.objects.filter(pk=old.pk).update(finished_at=timezone.now() - datetime.timedelta(days=60))
        removed = purge_old_files(30)
        self.assertEqual(removed, 1)
        old.refresh_from_db()
        recent.refresh_from_db()
        self.assertIsNone(old.file_path)
        self.assertNotEqual(recent.file_path, None)
        self.client.force_login(self.manager)
        self.assertEqual(self.client.get(reverse("reports:download", args=[old.pk])).status_code, 404)

    def test_command_runs(self):
        from io import StringIO
        from django.core.management import call_command
        out = StringIO()
        call_command("purge_report_files", "--days", "30", stdout=out)
        self.assertIn("Removed 0", out.getvalue())
