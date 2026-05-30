from orderApp.models import MenuItem


class MenuItemQuerySet:
    @staticmethod
    def get_restaurant_menu_items(restaurant):
        return MenuItem.objects.filter(fk_restaurant=restaurant).prefetch_related("fk_restaurant").order_by("-id")

    @staticmethod
    def get_menu_item_by_id(menu_item_id):
        return MenuItem.objects.filter(id=menu_item_id).first()
