from orderApp.models import OrderRoomUser


class OrderRoomUserQuerySet:
    @staticmethod
    def get_order_room_members(room, user):
        return OrderRoomUser.objects.filter(fk_order_room=room, fk_user=user).first()
