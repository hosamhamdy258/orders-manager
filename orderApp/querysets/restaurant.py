from django.utils import timezone

from orderApp.models import Restaurant


class RestaurantQuerySet:
    @staticmethod
    def get_restaurant_list():
        return Restaurant.objects.all().order_by("-id")

    @staticmethod
    def get_restaurant(restaurant_id):
        return Restaurant.objects.filter(id=restaurant_id).first()

    @staticmethod
    def get_order_room_ordered_menu_items(order_room):
        return Restaurant.objects.filter(menuitem__orderitem__fk_order__created_at__date=timezone.now(), menuitem__orderitem__fk_order__fk_order_room=order_room)
