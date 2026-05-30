from orderApp.models import Order
from orderApp.querysets.order import OrderQuerySet
from orderApp.querysets.order_item import OrderItemQuerySet


class OrderService:

    @staticmethod
    def finish_order(order_id):
        error_msg = {"success": False, "reason": "add_items"}
        if not order_id:
            return error_msg

        order_items = OrderItemQuerySet.get_order_items(order).first()

        if order_items:
            order = OrderQuerySet.get_order_instance(order_id)
            order.finished_ordering = True
            order.save(update_fields=["finished_ordering"])
            return {"success": True}
        else:
            return error_msg

    @staticmethod
    def create_order(user, order_room):
        # * get last unfinished order or create new one
        order, created = Order.objects.get_or_create(fk_user=user, fk_order_room=order_room, finished_ordering=False)
        return {"order": order, "created": created}
