from datetime import timedelta

from django.utils import timezone

from configuration.models import configuration
from orderApp.models import OrderRoomUser
from orderApp.querysets.order_room_user import OrderRoomUserQuerySet


class OrderRoomUserService:

    @staticmethod
    def get_time_left(instance: OrderRoomUser):
        end_time = instance.joined + timedelta(minutes=configuration().order_time_limit)
        current_time = timezone.now()
        remaining_time = end_time - current_time
        return int(remaining_time.total_seconds())

    @classmethod
    def check_ordering_timeout(cls, user, order_room):
        instance = OrderRoomUserQuerySet.get_order_room_members(room=order_room, user=user)
        if not instance:
            raise ValueError("User is not part of the order room.")
        time_left = cls.get_time_left(instance)
        return {"disabled": time_left <= 0, "reason": "time_out", "time_left": time_left}
