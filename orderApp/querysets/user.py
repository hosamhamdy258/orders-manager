from orderApp.models import UserModel


class UserQuerySet:
    @staticmethod
    def get_order_group_members(group):
        return UserModel.objects.filter(group_members=group)

    @staticmethod
    def get_order_room_members(group):
        return UserModel.objects.filter(order_members=group)
