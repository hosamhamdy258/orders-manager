from orderApp.models import OrderItem
from orderApp.querysets import order


class OrderItemQuerySet:
    @staticmethod
    def get_order_items(order_id):
        return OrderItem.objects.filter(fk_order_id=order_id)

    @staticmethod
    def get_order_item_by_id(order_item_id):
        return OrderItem.objects.filter(id=order_item_id).first()
