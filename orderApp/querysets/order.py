from django.utils import timezone

from orderApp.models import Order


class OrderQuerySet:
    @staticmethod
    def orders_query():
        # TODO check this date condition is it valid for orders around midnight
        # Poor order check on the date parameter, need to check the created_at field of order is in the same day with timezone.now() or not
        return Order.objects.filter(created_at__date=timezone.now())

    @classmethod
    def get_last_order(cls, user, order_room, finished=False):
        return cls.orders_query().filter(fk_user=user, fk_order_room=order_room, finished_ordering=finished).last()

    @classmethod
    def get_user_order(cls, user, order_room, finished=False):
        return cls.orders_query().filter(fk_user=user, fk_order_room=order_room, finished_ordering=finished)

    @staticmethod
    def get_user_finished_orders(user, order_room):
        return Order.objects.filter(fk_user=user, fk_order_room=order_room, finished_ordering=True)

    @staticmethod
    def get_order_instance(order_id):
        return Order.objects.filter(id=order_id).first()
