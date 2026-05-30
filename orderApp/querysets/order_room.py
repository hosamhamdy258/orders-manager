from orderApp.models import OrderRoom


class OrderRoomQuerySet:
    @staticmethod
    def get_order_group_rooms(group):
        return OrderRoom.objects.filter(fk_order_group=group).order_by("-id")

    @staticmethod
    def get_order_room_by_number(room_number):
        return OrderRoom.objects.filter(room_number=room_number).first()

    @staticmethod
    def get_order_room_by_id(order_room_id):
        return OrderRoom.objects.filter(id=order_room_id).first()
