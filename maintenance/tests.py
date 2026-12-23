import datetime
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from locations.models import Building, Location
from machines.models import Machine, MachineStatus
from notifications.models import Notification
from users.models import Role

from .models import OrderStatus, Priority, WorkOrder

User = get_user_model()
PASSWORD = "a-long-test-password-123"  # test fixture only


class WorkOrderTestCase(TestCase):
    def setUp(self):
        location = Location.objects.create(name="Campus", timezone="Asia/Dili")
        building = Building.objects.create(location=location, name="Block A", code="A")
        self.machine = Machine.objects.create(
            building=building, name="Generator 1", machine_type="generator",
            rated_power_kw=Decimal("50"), status=MachineStatus.RUNNING,
        )
        self.admin = self.user("admin1", Role.ADMINISTRATOR)
        self.manager = self.user("manager1", Role.MANAGER)
        self.tech1 = self.user("tech1", Role.TECHNICIAN)
        self.tech2 = self.user("tech2", Role.TECHNICIAN)
        self.operator = self.user("op1", Role.OPERATOR)

    def user(self, username, role):
        return User.objects.create_user(username=username, password=PASSWORD, role=role)

    def order(self, **fields):
        values = dict(machine=self.machine, title="Replace filter", created_by=self.manager)
        values.update(fields)
        return WorkOrder.objects.create(**values)

    def form_data(self, **fields):
        data = {"machine": self.machine.pk, "title": "Check oil", "description": "", "priority": Priority.MEDIUM,
                "assigned_to": "", "scheduled_at": ""}
        data.update(fields)
        return data


class CreateAndNotifyTests(WorkOrderTestCase):
    def test_assigned_technician_is_notified(self):
        self.client.force_login(self.manager)
        self.client.post(reverse("maintenance:create"), self.form_data(assigned_to=self.tech1.pk))
        self.assertTrue(Notification.objects.filter(recipient=self.tech1, title_key="work_order_assigned").exists())

    def test_critical_order_notifies_administrators_and_managers(self):
        self.client.force_login(self.manager)
        self.client.post(reverse("maintenance:create"), self.form_data(priority=Priority.CRITICAL))
        for user in (self.admin, self.manager):
            self.assertTrue(Notification.objects.filter(recipient=user, title_key="work_order_critical").exists())
        self.assertFalse(Notification.objects.filter(recipient=self.tech1).exists())

    def test_only_technicians_can_be_assigned(self):
        self.client.force_login(self.manager)
        response = self.client.post(reverse("maintenance:create"), self.form_data(assigned_to=self.operator.pk))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors.get("assigned_to"))
        self.assertFalse(WorkOrder.objects.exists())

    def test_reassigning_notifies_the_new_technician_only(self):
        order = self.order(assigned_to=self.tech1)
        self.client.force_login(self.manager)
        self.client.post(reverse("maintenance:edit", args=[order.pk]), self.form_data(
            title=order.title, assigned_to=self.tech2.pk))
        self.assertTrue(Notification.objects.filter(recipient=self.tech2, title_key="work_order_assigned").exists())


class AccessTests(WorkOrderTestCase):
    def test_operator_can_read_but_not_create(self):
        self.client.force_login(self.operator)
        self.assertEqual(self.client.get(reverse("maintenance:list")).status_code, 200)
        self.assertEqual(self.client.get(reverse("maintenance:create")).status_code, 403)

    def test_technician_moves_only_orders_given_to_them(self):
        order = self.order(assigned_to=self.tech1)
        self.client.force_login(self.tech2)
        self.assertEqual(self.client.post(reverse("maintenance:move", args=[order.pk]), {"status": "in_progress"}).status_code, 403)
        order.refresh_from_db()
        self.assertEqual(order.status, OrderStatus.OPEN)

        self.client.force_login(self.tech1)
        self.client.post(reverse("maintenance:move", args=[order.pk]), {"status": "in_progress"})
        order.refresh_from_db()
        self.assertEqual(order.status, OrderStatus.IN_PROGRESS)

    def test_login_is_required(self):
        self.assertEqual(self.client.get(reverse("maintenance:list")).status_code, 302)


class TransitionTests(WorkOrderTestCase):
    def test_done_sets_completed_time_and_notifies_the_creator(self):
        order = self.order(assigned_to=self.tech1, status=OrderStatus.IN_PROGRESS)
        self.client.force_login(self.tech1)
        self.client.post(reverse("maintenance:move", args=[order.pk]), {"status": "done"})
        order.refresh_from_db()
        self.assertEqual(order.status, OrderStatus.DONE)
        self.assertIsNotNone(order.completed_at)
        self.assertTrue(Notification.objects.filter(recipient=self.manager, title_key="work_order_done").exists())

    def test_done_is_final(self):
        order = self.order(status=OrderStatus.DONE, completed_at=timezone.now())
        self.client.force_login(self.manager)
        self.client.post(reverse("maintenance:move", args=[order.pk]), {"status": "open"})
        order.refresh_from_db()
        self.assertEqual(order.status, OrderStatus.DONE)

    def test_skipping_a_step_is_refused(self):
        order = self.order()
        self.client.force_login(self.manager)
        self.client.post(reverse("maintenance:move", args=[order.pk]), {"status": "done"})
        order.refresh_from_db()
        self.assertEqual(order.status, OrderStatus.OPEN)

    def test_reopening_a_cancelled_order_clears_completed_time(self):
        order = self.order(status=OrderStatus.CANCELLED)
        self.client.force_login(self.manager)
        self.client.post(reverse("maintenance:move", args=[order.pk]), {"status": "open"})
        order.refresh_from_db()
        self.assertEqual(order.status, OrderStatus.OPEN)
        self.assertIsNone(order.completed_at)

    def test_overdue_only_while_open_or_in_progress(self):
        past = timezone.now() - datetime.timedelta(days=2)
        self.assertTrue(self.order(scheduled_at=past).is_overdue)
        self.assertFalse(self.order(scheduled_at=past, status=OrderStatus.DONE).is_overdue)
        self.assertFalse(self.order(scheduled_at=timezone.now() + datetime.timedelta(days=2)).is_overdue)

    def test_list_page_filters_by_status(self):
        self.order(title="Open one")
        self.order(title="Done one", status=OrderStatus.DONE, completed_at=timezone.now())
        self.client.force_login(self.operator)
        response = self.client.get(reverse("maintenance:list"), {"status": "done"})
        titles = [o.title for o in response.context["page_obj"]]
        self.assertEqual(titles, ["Done one"])


class DetailPageTests(WorkOrderTestCase):
    def test_detail_of_unassigned_order_renders(self):
        order = self.order()
        self.client.force_login(self.manager)
        response = self.client.get(reverse("maintenance:detail", args=[order.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Replace filter")
