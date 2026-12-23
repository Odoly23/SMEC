"""List pages must not run one query per row. If a page runs more queries with 30 rows than with 3,
some template or view is looking up a related object inside the loop."""

from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from users.models import Role

User = get_user_model()
PASSWORD = "a-long-test-password-123"  # test fixture only


class ListQueryCountTests(TestCase):
    def setUp(self):
        from locations.models import Building, Location
        from machines.models import Machine
        from iot.models import Device
        from maintenance.models import WorkOrder, Priority

        self.user = User.objects.create_user(username="manager1", password=PASSWORD, role=Role.MANAGER, preferred_language="en")
        self.client.force_login(self.user)
        self.location = Location.objects.create(name="Campus", timezone="Asia/Dili")
        self.building = Building.objects.create(location=self.location, name="Block A", code="A")
        self.make_rows = self._maker(Machine, Device, WorkOrder, Priority, Building)

    def _maker(self, Machine, Device, WorkOrder, Priority, Building):
        state = {"n": 0}

        def add(count):
            for _ in range(count):
                state["n"] += 1
                n = state["n"]
                m = Machine.objects.create(building=self.building, name=f"Machine {n}", machine_type="generator",
                                           rated_power_kw=Decimal("10"))
                Device.objects.create(serial_number=f"SN-PERF-{n}", device_type="gateway", machine=m)
                WorkOrder.objects.create(machine=m, title=f"Order {n}", created_by=self.user, priority=Priority.LOW)

        return add

    def queries_for(self, name):
        with CaptureQueriesContext(connection) as ctx:
            response = self.client.get(reverse(name))
        self.assertEqual(response.status_code, 200, name)
        return len(ctx.captured_queries)

    def test_list_pages_do_not_grow_with_row_count(self):
        self.make_rows(3)
        small = {name: self.queries_for(name) for name in ["machines:list", "iot:list", "maintenance:list"]}
        self.make_rows(27)  # 30 rows in total
        large = {name: self.queries_for(name) for name in small}
        for name in small:
            with self.subTest(page=name):
                self.assertEqual(large[name], small[name], f"{name}: {small[name]} queries with 3 rows, {large[name]} with 30")
