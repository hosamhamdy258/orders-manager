from orderApp.consumers.base import BaseConsumer, GroupConsumerMixin, group_message
from orderApp.contexts.orderRoomContext import OrderRoomContext
from orderApp.enums import ORDER_ROOM_CHANNEL_GROUP
from orderApp.enums import CurrentViews as CV
from orderApp.forms import OrderRoomForm
from orderApp.querysets.order_room import OrderRoomQuerySet


class OrderRoomConsumer(GroupConsumerMixin, BaseConsumer):
    channel_group_name = ORDER_ROOM_CHANNEL_GROUP
    view = CV.ORDER_ROOM
    body_template = "common/body.html"
    context_class = OrderRoomContext

    @group_message
    def update_rooms_list(self, event):
        templates, context = [], {}
        instance = OrderRoomQuerySet.get_order_room_by_id(event["message"].get("instance"))
        context.update(**self.get_context_builder().get_list_context(instance=instance))
        templates.append("orderRoom/bodySection/listSectionBodyTable.html")
        self.response_builder(templates, context)

    def show_room_members(self, event):
        templates, context = [], {}
        context.update({**self.get_context_builder().get_details_context(instance=event[self.message].get("item_id"))})
        context.update({"remove_errors": True})
        templates.append("orderRoom/bodySection/detailsSectionBodyTable.html")
        context.update({"swap_method": "innerHTML"})
        self.response_builder(templates, context)

    def add_room(self, event):
        templates, context = [], {}
        event[self.message].update({"fk_order_group": self.get_order_group()})
        form = OrderRoomForm(event[self.message])
        if form.is_valid():
            instance = form.save(True)
            self.update_rooms_list({"message": {"message_type": "update_rooms_list", "instance": instance.pk}})
        else:
            context.update({"form": form})
        templates.append("orderRoom/bottomSection/form/formGroupItem.html")
        self.response_builder(templates, context)

    def get_context_builder_kwargs(self):
        kwargs = super().get_context_builder_kwargs()
        kwargs.update({"order_group.py": self.get_order_group()})
        return kwargs

    def update_connected_users(self, event):
        templates, context = [], {}
        context.update({"item": OrderRoomQuerySet.get_order_room_by_id(pk=event[self.message]["instance"])})
        templates.append("orderRoom/bodySection/connectedUsers.html")
        self.response_builder(templates, context)
