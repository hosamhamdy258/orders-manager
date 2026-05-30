from django.db.models import Count

from orderApp.models import OrderGroup


class OrderGroupQuerySet:
    @staticmethod
    def get_user_order_groups(user):
        # return OrderGroup.objects.filter(Q(m2m_users=user) | Q(fk_owner=user)).prefetch_related("m2m_users").order_by("-id").distinct() # TODO when invitation system ready
        return OrderGroup.objects.all().prefetch_related("m2m_users").annotate(members_count=Count("m2m_users")).order_by("-id")  # ! for testing

    @staticmethod
    def get_order_group_by_number(group_number):
        return OrderGroup.objects.get(group_number=group_number)

    @staticmethod
    def get_order_group_by_id(group_id):
        return OrderGroup.objects.filter(pk=group_id).first()
