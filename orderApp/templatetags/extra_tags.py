from django import template

register = template.Library()


@register.filter
def can_join_order_group(order_group, user):
    return order_group.can_join_group(user)
