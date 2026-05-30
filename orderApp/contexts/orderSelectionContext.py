from django.contrib.auth import get_user_model
from django.db.models import DecimalField, F, Sum
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from orderApp.contexts.base import BaseContext
from orderApp.enums import CurrentViews as CV
from orderApp.enums import GeneralContextKeys as GC
from orderApp.enums import OrderContextKeys as OC
from orderApp.enums import ViewContextKeys as VC
from orderApp.querysets.menu_item import MenuItemQuerySet
from orderApp.querysets.order import OrderQuerySet
from orderApp.querysets.order_item import OrderItemQuerySet
from orderApp.querysets.order_room_user import OrderRoomUserQuerySet
from orderApp.querysets.restaurant import RestaurantQuerySet
from orderApp.services.order_room_user import OrderRoomUserService
from orderApp.utils import calculate_totals, group_nested_data, spacial_rounder
from orderApp.validators import OrderValidator

UserModel = get_user_model()


class OrderSelectionContext(BaseContext):
    view_type = CV.ORDER_SELECTION
    room_user = None
    restaurant = None
    order_room = None

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.get_room_user()

    def get_order_room(self):
        if self.order_room is None:
            raise NotImplementedError("Subclasses must define order_room or implement get_order_room()")
        return self.order_room

    def get_room_user(self):
        if self.room_user is None:
            self.room_user = OrderRoomUserQuerySet.get_order_room_members(room=self.get_order_room(), user=self.get_user())
        return self.room_user

    def get_restaurant(self):
        if self.restaurant is None:
            raise KeyError("Did you forget to pass restaurant value to class")
        return self.restaurant

    def __check_order_limit_per_room(self):
        return OrderValidator.check_order_limit_per_room(user=self.get_user(), order_room=self.get_order_room())

    def __check_ordering_timeout(self):
        return OrderRoomUserService.check_ordering_timeout(user=self.get_user(), order_room=self.get_order_room())

    def get_last_order_items(self):
        order = OrderQuerySet.get_last_order(user=self.get_user(), order_room=self.get_order_room())
        items = self.__get_order_items(instance=order)
        return items

    @staticmethod
    def __get_order_items(instance):
        return OrderItemQuerySet.get_order_items(order=instance)

    @staticmethod
    def __get_restaurant_list():
        return RestaurantQuerySet().get_restaurant_list()

    def get_base_context(self):
        ctx = super().get_base_context()
        ctx.update(
            {
                VC.MAIN_TITLE: _("Orders"),
                VC.TITLE_ACTION: _("Add Restaurant"),
                GC.ROOM_NUMBER: self.get_order_room().name,
                OC.TIME_LEFT: OrderRoomUserService.get_time_left(self.get_room_user()),
                VC.TOP_SECTION_INFO: "orderSelection/topSection/middleTitle.html",
            }
        )
        return ctx

    def get_list_context(self, instance=None, all_orders=True):
        ctx = super().get_list_context()

        if instance:
            list_section_data = instance
        elif all_orders:
            list_section_data = self.get_all_orders(order_room=self.get_order_room())
        else:
            list_section_data = self.get_all_orders(user=self.get_user(), order_room=self.get_order_room())
        ctx.update(
            {
                VC.LIST_TABLE_BODY_ID: "group_table_body",
                VC.LIST_SECTION_TITLE: _("Members Orders"),
                VC.LIST_MESSAGE_TYPE: "show_member_item_orders",
                VC.LIST_SECTION_DATA: list_section_data,
                VC.LIST_TABLE_HEADERS: [_("User"), _("Total")],
                VC.LIST_SECTION_TEMPLATE: "base/bodySection/listSection.html",
                VC.LIST_SECTION_BODY_TEMPLATE: "base/bodySection/listSectionBody.html",
                VC.LIST_SECTION_TABLE_BODY_TEMPLATE: "orderSelection/bodySection/listSectionBodyTable.html",
            }
        )
        return ctx

    def get_details_context(self, instance=None, order_instance=None, disable_remove_button=False):
        ctx = super().get_details_context()
        ctx.update(
            {
                VC.DETAILS_SECTION_TITLE: _("Order Items"),
                VC.DETAILS_MESSAGE_TYPE: "delete_order_item",
                OC.DISABLE_REMOVE_BUTTON: disable_remove_button,
                VC.DETAILS_SECTION_DATA: ([instance] if instance else self.get_last_order_items() if not order_instance else self.__get_order_items(order_instance)),
                VC.DETAILS_TABLE_HEADERS: [_("Item"), _("Restaurant"), _("Quantity"), _("Price"), _("Total")],
                VC.DETAILS_SECTION_TEMPLATE: "base/bodySection/detailsSection.html",
                VC.DETAILS_SECTION_BODY_TEMPLATE: "base/bodySection/detailsSectionBody.html",
                VC.DETAILS_SECTION_TABLE_BODY_TEMPLATE: "orderSelection/bodySection/detailsSectionBodyTable.html",
            }
        )
        return ctx

    def get_form_context(self, restaurant_instance=None):
        ctx = super().get_form_context()

        disable = any(
            [
                self.__check_ordering_timeout()["disabled"],
                self.__check_order_limit_per_room()["disabled"],
            ]
        )
        order = None
        if not disable:
            order = OrderQuerySet.get_last_order(user=self.get_user(), order_room=self.get_order_room())
        ctx.update(
            {
                OC.RESTAURANTS: self.__get_restaurant_list(),
                OC.MENU_ITEMS: MenuItemQuerySet.get_restaurant_menu_items(restaurant=restaurant_instance) if restaurant_instance else [],
                OC.DISABLE_ORDER_ITEM_FORM: disable,
                OC.ORDER: order,
                OC.FORM_ORDER_ID: OC.FORM_ORDER_ID,
                VC.FORM_SECTION_TEMPLATE: "orderSelection/bottomSection/form/formOrderItem.html",
                VC.EXTRA_FORM_SECTION_TEMPLATE: "orderSelection/bottomSection/actions/orderActions.html",
            }
        )
        return ctx

    @staticmethod
    def get_all_orders(user=None, order_room=None):
        filter_kwargs = {"finished_ordering": True}
        if user:
            filter_kwargs.update({"fk_user": user})
        if order_room:
            filter_kwargs.update({"fk_order_room": order_room})
        orders = OrderQuerySet.orders_query().filter(**filter_kwargs)
        return orders

    def get_extra_context(self, all_orders=True):
        ctx = super().get_extra_context()
        ctx.update(
            {
                **({} if all_orders else {OC.ALL_ORDERS: OC.ALL_ORDERS}),
                **({OC.ALL_ORDERS_BUTTON: _("My Orders")} if all_orders else {OC.ALL_ORDERS_BUTTON: _("All Orders")}),
            }
        )
        return ctx

    def group_order_summary(self):
        order_total_summary = (
            RestaurantQuerySet.get_order_room_ordered_menu_items(self.get_order_room())
            .values(
                restaurant=F("name"),
                item=F("menuitem__name"),
                price=F("menuitem__price"),
                # user=F("menuitem__orderitem__fk_order__fk_user__username"),
            )
            .annotate(
                quantity=Sum("menuitem__orderitem__quantity"),
                total=Sum(F("menuitem__orderitem__quantity") * F("menuitem__price"), output_field=DecimalField(max_digits=9, decimal_places=2)),
            )
            .distinct()
        )
        order_total_summary2 = (
            RestaurantQuerySet.get_order_room_ordered_menu_items(self.get_order_room())
            .values(
                restaurant=F("name"),
                item=F("menuitem__name"),
                price=F("menuitem__price"),
                user=F("menuitem__orderitem__fk_order__fk_user__username"),
            )
            .annotate(
                quantity=Sum("menuitem__orderitem__quantity"),
                total=Sum(F("menuitem__orderitem__quantity") * F("menuitem__price"), output_field=DecimalField(max_digits=9, decimal_places=2)),
            )
            .distinct()
        )
        spacial_rounder(order_total_summary, ["total", "price"], 2)
        spacial_rounder(order_total_summary2, ["total", "price"], 2)

        grand_totals_order_total_summary = calculate_totals(order_total_summary, ["quantity", "total"])

        order_total_summary_grouped = group_nested_data(order_total_summary, ["restaurant"])

        totals_order_total_summary = {restaurant: calculate_totals(items, ["quantity", "total"]) for restaurant, items in order_total_summary_grouped.items()}

        order_users_total_summary_grouped = group_nested_data(order_total_summary2, ["restaurant", "user"])

        totals_order_users_total_summary_grouped = {
            restaurant: {user: calculate_totals(orders, ["quantity", "total"]) for user, orders in userItems.items()} for restaurant, userItems in order_users_total_summary_grouped.items()
        }

        order_users_summary = (
            UserModel.objects.filter(order__created_at__date=timezone.now(), order__finished_ordering=True, order__fk_order_room=self.get_order_room())
            .values(
                user=F("username"),
                restaurant=F("order__orderitem__fk_menu_item__fk_restaurant__name"),
                item=F("order__orderitem__fk_menu_item__name"),
                price=F("order__orderitem__fk_menu_item__price"),
            )
            .annotate(
                quantity=Sum("order__orderitem__quantity"),
                total=Sum(F("order__orderitem__quantity") * F("order__orderitem__fk_menu_item__price"), output_field=DecimalField(max_digits=9, decimal_places=2)),
            )
            .distinct()
        )
        spacial_rounder(order_users_summary, ["total", "price"], 2)

        order_users_restaurant_summary_grouped = group_nested_data(order_users_summary, ["user", "restaurant"])

        order_users_summary_grouped = group_nested_data(order_users_summary, ["user"])

        totals_order_users_summary_grouped = {user: calculate_totals(items, ["quantity", "total"]) for user, items in order_users_summary_grouped.items()}

        return {
            "order_total_summary_grouped": order_total_summary_grouped,
            "totals_order_total_summary": totals_order_total_summary,
            "grand_totals_order_total_summary": grand_totals_order_total_summary,
            "order_users_total_summary_grouped": order_users_total_summary_grouped,
            "totals_order_users_total_summary_grouped": totals_order_users_total_summary_grouped,
            "order_users_restaurant_summary_grouped": order_users_restaurant_summary_grouped,
            "totals_order_users_summary_grouped": totals_order_users_summary_grouped,
            "showTables": True,
            "table_headers": ["#", _("Item"), _("Price"), _("Quantity"), _("Total")],
        }
