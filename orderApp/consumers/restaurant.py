from orderApp.consumers.base import BaseConsumer
from orderApp.contexts.orderRestaurantContext import RestaurantContext
from orderApp.enums import RESTAURANT_ROOM_CHANNEL_GROUP
from orderApp.enums import CurrentViews as CV
from orderApp.forms import MenuItemForm, RestaurantForm
from orderApp.querysets.menu_item import MenuItemQuerySet


class RestaurantConsumer(BaseConsumer):
    channel_group_name = RESTAURANT_ROOM_CHANNEL_GROUP
    view = CV.RESTAURANT
    body_template = "common/body.html"
    context_class = RestaurantContext

    def show_restaurant_items(self, event):
        templates, context = [], {}

        context.update({**self.get_context_builder().get_details_context(instance=event[self.message].get("item_id"))})
        context.update({"remove_errors": True})

        templates.append("restaurant/bodySection/detailsSectionBodyTable.html")
        context.update({"swap_method": "innerHTML"})
        templates.append("restaurant/bottomSection/form/formMenuItem.html")

        self.response_builder(templates, context)

    def add_restaurant(self, event):
        templates, context = [], {}
        #  TODO Make restaurant linked to group for approvement later
        restaurant_form = RestaurantForm(event[self.message])
        if restaurant_form.is_valid():
            instance = restaurant_form.save(True)
            context.update(**self.get_context_builder().get_list_context(instance=instance))
            templates.append("restaurant/bodySection/listSectionBodyTable.html")

            templates.append("base/bodySection/detailsSection.html")
            templates.append("restaurant/bottomSection/form/formMenuItem.html")
        else:
            context.update({"restaurant_form": restaurant_form})

        templates.append("restaurant/bottomSection/form/formRestaurant.html")

        self.response_builder(templates, context)

    def delete_menu_item(self, event):
        templates, context = [], {}
        menu_item_obj = MenuItemQuerySet.get_menu_item_by_id(event[self.message].get("item_id"))
        # TODO do checks for item belong to current user
        # TODO change to soft delete
        menu_item_obj.delete()

        context.update({"item_id": event[self.message].get("item_id")})
        templates.append("restaurant/bodySection/row_remove.html")

        self.response_builder(templates, context)

    def add_menu_item(self, event):
        templates, context = [], {}
        menu_item_form = MenuItemForm(event[self.message])
        if menu_item_form.is_valid():
            instance = menu_item_form.save(True)
            context.update({**self.get_context_builder().get_details_context(menu_item=instance)})
            context.update({"swap_method": "afterbegin"})
            templates.append("restaurant/bodySection/detailsSectionBodyTable.html")
            menu_item_form = MenuItemForm(initial={"fk_restaurant": event[self.message].get("fk_restaurant")})

        context.update({"menu_item_form": menu_item_form})
        templates.append("restaurant/bottomSection/form/formMenuItem.html")
        self.response_builder(templates, context)
