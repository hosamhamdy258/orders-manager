from configuration.models import configuration
from orderApp.querysets.order import OrderQuerySet
from orderApp.services.order_room_user import OrderRoomUserService


class OrderValidator:
    @staticmethod
    def validate_order(order):
        if not order:
            raise ValueError("No order found for the user in the current order room.")
        if order.finished_ordering:
            raise ValueError("The order has already been finished.")

    @classmethod
    def get_order(cls, user, order_room):
        check = cls.create_order_checks(user, order_room)
        if check["disabled"]:
            return check

    @classmethod
    def create_order_checks(cls, user, order_room):
        check = cls.check_order_limit_per_room(user=user, order_room=order_room)
        if check["disabled"]:
            return check
        check = OrderRoomUserService.check_ordering_timeout(user=user, order_room=order_room)
        if check["disabled"]:
            return check
        check = {"disabled": False}
        return check

    @staticmethod
    def check_order_limit_per_room(user, order_room):
        disabled = OrderQuerySet.get_user_finished_orders(user, order_room).count() >= configuration().order_limit
        return {"disabled": disabled, "reason": "order_limit"}
