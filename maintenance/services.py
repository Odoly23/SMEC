from notifications.services import notify, recipients_for_admins

from .models import Priority


def announce_new_order(order):
    """Tell the technician it was given to them, and the administrators if it is critical."""
    params = {"title": order.title, "machine": order.machine.name}
    if order.assigned_to_id:
        notify([order.assigned_to], "work_order_assigned", params, url=order.get_absolute_url())
    if order.priority == Priority.CRITICAL:
        notify(list(recipients_for_admins()), "work_order_critical", params, url=order.get_absolute_url())


def announce_reassignment(order, previous_assignee_id):
    if order.assigned_to_id and order.assigned_to_id != previous_assignee_id:
        notify(
            [order.assigned_to], "work_order_assigned",
            {"title": order.title, "machine": order.machine.name}, url=order.get_absolute_url(),
        )


def announce_done(order):
    notify(
        [order.created_by], "work_order_done",
        {"title": order.title, "machine": order.machine.name}, url=order.get_absolute_url(),
    )
