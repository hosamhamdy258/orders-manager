from asgiref.sync import async_to_sync

from orderApp.consumers.base import BaseConsumer, GroupConsumerMixin, group_message
from orderApp.contexts.orderSelectionContext import OrderSelectionContext
from orderApp.enums import ORDER_ROOM_CHANNEL_GROUP, ORDER_SELECTION_CHANNEL_GROUP
from orderApp.enums import CurrentViews as CV
from orderApp.enums import ErrorMessage as EM
from orderApp.forms import OrderItemForm
from orderApp.querysets.order import OrderQuerySet
from orderApp.querysets.order_item import OrderItemQuerySet
from orderApp.querysets.order_room import OrderRoomQuerySet
from orderApp.services.order import OrderService
from orderApp.validators import OrderValidator


class OrderSelectionConsumer(GroupConsumerMixin, BaseConsumer):
    channel_group_name = ORDER_SELECTION_CHANNEL_GROUP
    view = CV.ORDER_SELECTION
    body_template = "orderSelection/body.html"
    context_class = OrderSelectionContext
    order_room = None

    def get_channel_group_name(self):
        return f"{self.channel_group_name}{self.get_order_room().pk}"

    def after_connect(self):
        # self.add_user_to_room()
        self.update_users_connected_count()
        super().after_connect()

    def get_context_builder_kwargs(self):
        kwargs = super().get_context_builder_kwargs()
        kwargs.update({"order_group.py": self.get_order_group(), "order_room": self.get_order_room()})
        return kwargs

    def get_order_room(self):
        if not self.order_room:
            self.order_room = OrderRoomQuerySet.get_order_room_by_number(self.scope["url_route"]["kwargs"]["room_name"])
        return self.order_room

    # def add_user_to_room(self):
    #     self.get_order_room().add_user_to_room(self.get_user())

    # def remove_user_from_room(self):
    #     self.get_order_room().remove_user_from_room(self.get_user())

    def after_disconnect(self):
        super().after_disconnect()
        # self.remove_user_from_room()
        self.update_users_connected_count()

    def add_order_item(self, event):
        templates, context = [], {}

        # TODO check order id is belong to this user and last order in room

        state = OrderValidator.get_order(user=self.get_user(), order_room=self.get_order_room())

        # TODO improve error msgs handling
        if state:
            if state.get("disabled") and state["reason"] == "time_out":
                context.update(EM.TIME_UP)
                templates.append("orderSelection/bottomSection/error_time_expired.html")
            elif state.get("disabled") and state["reason"] == "order_limit":
                context.update(EM.CREATE_ORDER)

        order = OrderService.create_order(user=self.get_user(), order_room=self.get_order_room())
        if order.get("created", False):
            event[self.message].update({"fk_order": order.get("order")})
            if not event[self.message].get("fk_order"):
                raise ValueError("fk_order")
            # TODO use form in template instead of manually render fields
            form = OrderItemForm(event[self.message])
            if form.is_valid():
                instance = form.save(True)
                form = OrderItemForm(initial={**form.cleaned_data, "fk_menu_item": None, "quantity": None})
                context.update({"form": form})
                context.update({"remove_errors": True})

                context.update(**self.get_context_builder().get_details_context(instance=instance))
                # TODO refactor body tables sections as they're so similar
                templates.append("orderSelection/bodySection/detailsSectionBodyTable.html")
                context.update({"swap_method": "afterbegin"})

            else:
                context.update({"form": form})

        templates.append("orderSelection/bottomSection/form/formOrderItem.html")
        context.update(**self.get_context_builder().get_form_context(restaurant_instance=event[self.message].get("fk_restaurant")))

        self.response_builder(templates, context)

    def finish_order(self, event):
        templates, context = [], {}
        order = OrderQuerySet.get_last_order(user=self.get_user(), order_room=self.get_order_room())
        if order:
            event[self.message].update({"fk_order": order.pk})

        state = OrderValidator.create_order_checks(user=self.get_user(), order_room=self.get_order_room())
        if state.get("disabled") and state["reason"] == "time_out":
            context.update(EM.TIME_UP)
            templates.append("orderSelection/bottomSection/error_time_expired.html")
        else:
            finished_state = OrderService.finish_order(event[self.message].get("fk_order"))

            if finished_state["success"]:
                context.update({"remove_errors": True})
                context.update(**self.get_context_builder().get_form_context())
                templates.append("orderSelection/bottomSection/form/formOrderItem.html")

                context.update(**self.get_context_builder().get_details_context())
                templates.append("base/bodySection/detailsSection.html")

                self.members_orders({"message": {"message_type": "members_orders", "instance": order.pk}})

            else:
                context.update(EM.FINISH_ORDER)

            templates.append("orderSelection/bottomSection/actions/finish_order.html")

        self.response_builder(templates, context)

    @group_message
    def members_orders(self, event):
        instance = OrderQuerySet.get_order_instance(event["message"].get("instance"))
        templates, context = [], {}
        context.update(**self.get_context_builder().get_list_context(instance=[instance]))
        templates.append("orderSelection/bodySection/listSectionBodyTable.html")
        self.response_builder(templates, context)

    def orders_list(self, event):
        templates, context = [], {}

        all_orders = bool(event[self.message].get("all_orders"))

        if all_orders:
            context.update(**self.get_context_builder().get_list_context(all_orders=all_orders))
            context.update(**self.get_context_builder().get_extra_context(all_orders=all_orders))
        else:
            order = OrderQuerySet.get_user_order(user=self.get_user(), order_room=self.get_order_room(), finished=True)
            context.update(**self.get_context_builder().get_list_context(instance=order, all_orders=all_orders))
            context.update(**self.get_context_builder().get_extra_context(all_orders=all_orders))
        # TODO make the update only on inner table
        templates.append("base/bodySection/listSectionBody.html")
        templates.append("orderSelection/bottomSection/actions/getOrderList.html")

        self.response_builder(templates, context)

    def delete_order_item(self, event):
        templates, context = [], {}

        order_item_obj = OrderItemQuerySet.get_order_item_by_id(event[self.message].get("item_id"))

        if order_item_obj.fk_order.fk_user != self.get_user():
            return
        # TODO validation for delete is on right order and can delete [finished orders]
        order_item_obj.delete()
        context.update({"item_id": event[self.message].get("item_id")})
        templates.append("orderSelection/bodySection/row_remove.html")

        self.response_builder(templates, context)

    def show_member_item_orders(self, event):
        templates, context = [], {}
        # TODO validate order_id in same room

        context.update({**self.get_context_builder().get_details_context(order_instance=event[self.message].get("item_id"), disable_remove_button=True)})

        templates.append("orderSelection/bodySection/order_items_modal.html")

        self.response_builder(templates, context)

    # ! did check this function yet
    def group_order_summary(self, event):
        templates, context = [], {}

        if self.get_context_builder().get_all_orders(order_room=self.get_order_room()).count() == 0:
            templates.append("orderSelection/bottomSection/actions/orderSummary.html")
            context.update(EM.ORDER_SUMMARY)
        else:
            context.update(**self.get_context_builder().group_order_summary())
            templates.append("orderSelection/bottomSection/actions/summaryTables.html")
        self.response_builder(templates, context)

    def update_users_connected_count(self):
        async_to_sync(self.channel_layer.group_send)(
            ORDER_ROOM_CHANNEL_GROUP,
            {
                "type": "update_connected_users",
                "message": {"message_type": "update_connected_users", "instance": self.get_order_room().pk},
            },
        )
