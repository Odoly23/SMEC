from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.test import TestCase
from django.urls import reverse

from iot.models import Device, DeviceStatus
from locations.models import Building, Location
from machines.models import Machine, MachineStatus
from notifications.models import Notification
from users.models import Role

from .models import Command, ControlCommand, RequestStatus, ResultCode
from .services import approve, reject

User = get_user_model()
PASSWORD = "a-long-test-password-123"  # test fixture only


class ControlTestCase(TestCase):
    def setUp(self):
        location = Location.objects.create(name="Campus", timezone="Asia/Dili")
        building = Building.objects.create(location=location, name="Block A", code="A")
        self.machine = Machine.objects.create(
            building=building, name="Generator 1", machine_type="generator",
            rated_power_kw=Decimal("50"), status=MachineStatus.IDLE,
        )
        self.device = Device.objects.create(
            serial_number="EM-C", machine=self.machine, control_allowed=True, status=DeviceStatus.ONLINE,
        )
        self.admin = self.user("admin1", Role.ADMINISTRATOR)
        self.manager = self.user("manager1", Role.MANAGER)
        self.tech = self.user("tech1", Role.TECHNICIAN)
        self.operator = self.user("op1", Role.OPERATOR)

    def user(self, username, role):
        # English, so the assertions read the source text (the default language is Tetun).
        return User.objects.create_user(username=username, password=PASSWORD, role=role, preferred_language="en")

    def request_command(self, requester, command=Command.START):
        return ControlCommand.objects.create(
            device=self.device, machine=self.machine, requested_by=requester,
            command=command, reason="Test",
        )

    def post_request(self, **fields):
        data = {"device": self.device.pk, "command": Command.START, "reason": "Test"}
        data.update(fields)
        return self.client.post(reverse("control:request"), data)


class RequestTests(ControlTestCase):
    def test_device_not_allowed_by_administrator_is_refused(self):
        self.device.control_allowed = False
        self.device.save(update_fields=["control_allowed"])
        self.client.force_login(self.tech)
        response = self.post_request()
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors)
        self.assertFalse(ControlCommand.objects.exists())

    def test_command_that_does_not_fit_the_machine_state_is_refused(self):
        self.machine.status = MachineStatus.RUNNING
        self.machine.save(update_fields=["status"])
        self.client.force_login(self.tech)
        response = self.post_request(command=Command.START)
        self.assertTrue(response.context["form"].errors)
        self.assertFalse(ControlCommand.objects.exists())

    def test_valid_request_waits_for_approval_and_notifies_approvers_only(self):
        self.client.force_login(self.tech)
        self.post_request()
        command = ControlCommand.objects.get()
        self.assertEqual(command.status, RequestStatus.REQUESTED)
        self.assertEqual(self.machine.__class__.objects.get(pk=self.machine.pk).status, MachineStatus.IDLE)
        for user in (self.admin, self.manager):
            self.assertTrue(Notification.objects.filter(recipient=user, title_key="control_requested").exists())
        self.assertFalse(Notification.objects.filter(recipient=self.tech).exists())

    def test_operator_cannot_request(self):
        self.client.force_login(self.operator)
        self.assertEqual(self.post_request().status_code, 403)
        self.assertFalse(ControlCommand.objects.exists())

    def test_page_states_it_is_only_a_simulation(self):
        self.client.force_login(self.operator)
        response = self.client.get(reverse("control:list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Simulation only.")


class DecisionTests(ControlTestCase):
    def test_approval_changes_the_machine_in_simulation(self):
        command = self.request_command(self.tech)
        self.client.force_login(self.manager)
        self.client.post(reverse("control:decide", args=[command.pk]), {"decision": "approve"})
        command.refresh_from_db()
        self.machine.refresh_from_db()
        self.assertEqual(command.status, RequestStatus.ACKNOWLEDGED)
        self.assertEqual(command.result_code, ResultCode.OK)
        self.assertEqual(command.decided_by, self.manager)
        self.assertIsNotNone(command.executed_at)
        self.assertEqual(self.machine.status, MachineStatus.RUNNING)
        self.assertTrue(Notification.objects.filter(recipient=self.tech, title_key="control_done").exists())

    def test_requester_cannot_approve_their_own_request(self):
        command = self.request_command(self.manager)
        self.client.force_login(self.manager)
        self.client.post(reverse("control:decide", args=[command.pk]), {"decision": "approve"})
        command.refresh_from_db()
        self.assertEqual(command.status, RequestStatus.REQUESTED)
        with self.assertRaises(PermissionDenied):
            approve(command.pk, self.manager)

    def test_technician_cannot_approve(self):
        command = self.request_command(self.manager)
        self.client.force_login(self.tech)
        self.assertEqual(self.client.post(reverse("control:decide", args=[command.pk]), {"decision": "approve"}).status_code, 403)
        command.refresh_from_db()
        self.assertEqual(command.status, RequestStatus.REQUESTED)

    def test_rejection_changes_nothing_and_tells_the_requester(self):
        command = self.request_command(self.tech)
        reject(command.pk, self.admin)
        command.refresh_from_db()
        self.machine.refresh_from_db()
        self.assertEqual(command.status, RequestStatus.REJECTED)
        self.assertEqual(self.machine.status, MachineStatus.IDLE)
        self.assertTrue(Notification.objects.filter(recipient=self.tech, title_key="control_failed").exists())

    def test_machine_changed_before_approval_fails_safely(self):
        command = self.request_command(self.tech, Command.START)
        self.machine.status = MachineStatus.RUNNING
        self.machine.save(update_fields=["status"])
        approve(command.pk, self.manager)
        command.refresh_from_db()
        self.machine.refresh_from_db()
        self.assertEqual(command.status, RequestStatus.FAILED)
        self.assertEqual(command.result_code, ResultCode.WRONG_STATE)
        self.assertEqual(self.machine.status, MachineStatus.RUNNING)

    def test_device_disabled_before_approval_fails(self):
        command = self.request_command(self.tech)
        self.device.status = DeviceStatus.DISABLED
        self.device.save(update_fields=["status"])
        approve(command.pk, self.manager)
        command.refresh_from_db()
        self.assertEqual(command.result_code, ResultCode.DISABLED)

    def test_a_decided_request_cannot_be_decided_again(self):
        command = self.request_command(self.tech)
        approve(command.pk, self.manager)
        self.client.force_login(self.admin)
        self.client.post(reverse("control:decide", args=[command.pk]), {"decision": "reject"})
        command.refresh_from_db()
        self.assertEqual(command.status, RequestStatus.ACKNOWLEDGED)

    def test_reset_fault_only_from_fault(self):
        self.machine.status = MachineStatus.FAULT
        self.machine.save(update_fields=["status"])
        command = self.request_command(self.tech, Command.RESET_FAULT)
        approve(command.pk, self.manager)
        self.machine.refresh_from_db()
        self.assertEqual(self.machine.status, MachineStatus.IDLE)


class DeviceFlagTests(ControlTestCase):
    def test_only_administrators_see_the_control_switch(self):
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse("iot:create")), 'name="control_allowed"')
        self.client.force_login(self.manager)
        self.assertNotContains(self.client.get(reverse("iot:create")), 'name="control_allowed"')
