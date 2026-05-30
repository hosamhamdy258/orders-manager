from django.urls import re_path

from .consumers import order_group, order_room, order_selection, restaurant

websocket_urlpatterns_order = [
    re_path(r"ws/index/", order_group.OrderGroupConsumer.as_asgi()),
    re_path(r"ws/room/(?P<group_name>\w+)/$", order_room.OrderRoomConsumer.as_asgi()),
    re_path(r"ws/order/(?P<group_name>\w+)/(?P<room_name>\w+)/$", order_selection.OrderSelectionConsumer.as_asgi()),
    re_path(r"ws/restaurant/", restaurant.RestaurantConsumer.as_asgi()),
]
