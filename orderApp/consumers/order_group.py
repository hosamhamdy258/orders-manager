from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from invitations.utils import get_invitation_model

from invitation.forms import CustomInviteForm
from orderApp.consumers.base import BaseConsumer, group_message
from orderApp.contexts.orderGroupContext import OrderGroupContext
from orderApp.enums import ORDER_GROUP_CHANNEL_GROUP
from orderApp.enums import CurrentViews as CV
from orderApp.forms import OrderGroupForm
from orderApp.models import GroupRetries
from orderApp.querysets.order_group import OrderGroupQuerySet


class OrderGroupConsumer(BaseConsumer):
    channel_group_name = ORDER_GROUP_CHANNEL_GROUP
    view = CV.ORDER_GROUP
    body_template = "common/body.html"
    context_class = OrderGroupContext

    @group_message
    def send_update_groups_list(self, event):
        self.update_groups_list_builder(event)

    def update_groups_list(self, event):
        self.update_groups_list_builder(event)

    def update_groups_list_builder(self, event):
        templates, context = [], {}
        instance = OrderGroupQuerySet.get_order_group_by_id(event[self.message].get("instance"))
        if instance:
            kwargs = {"instance": instance}
            context.update({"swap_method": "afterbegin"})
            templates.append("orderGroup/bodySection/listSectionBodyTable.html")
        else:
            kwargs = {}
            templates.append("base/bodySection/listSectionBody.html")
        context.update(**self.get_context_builder().get_list_context(**kwargs))
        self.response_builder(templates, context)

    def show_group_members(self, event):
        templates, context = [], {}
        order_group = OrderGroupQuerySet.get_order_group_by_id(event[self.message].get("item_id"))
        if self.get_user() != order_group.fk_owner:
            return
        context.update({**self.get_context_builder().get_details_context(instance=event[self.message].get("item_id"))})
        context.update({"remove_errors": True})
        templates.append("orderGroup/bodySection/detailsSectionBodyTable.html")
        context.update({"swap_method": "innerHTML"})
        self.response_builder(templates, context)

    def add_group(self, event):
        templates, context = [], {}
        event[self.message].update({"fk_owner": self.get_user()})
        form = OrderGroupForm(event[self.message])
        if form.is_valid():
            instance = form.save(True)
            instance.add_user_to_group(user=self.get_user())
            self.send_update_groups_list({"message": {"message_type": "send_update_groups_list", "instance": instance.pk}})
        else:
            context.update({"form": form})
        templates.append("orderGroup/bottomSection/form/formGroupItem.html")
        self.response_builder(templates, context)

    def enter_group(self, event):
        templates, context = [], {}
        user = self.get_user()

        order_group = OrderGroupQuerySet.get_order_group_by_id(event[self.message].get("item_id"))
        can_join = order_group.can_join_group(user)
        if can_join:
            context.update({"url": reverse("order_room", args=[order_group.group_number])})
            templates.append("base/helpers/redirector.html")
        else:
            context.update({"group_number": order_group.group_number})
            templates.append("orderGroup/bodySection/show_join_form.html")

        self.response_builder(templates, context)

    def enter_group_pin(self, event):
        # TODO enter valid pin will make pending join request to group
        templates, context = [], {}
        user = self.get_user()

        # ! when join the room remove the enter pin as user registered in room or invited by email
        # ! when enter the room rest te retries

        order_group = OrderGroupQuerySet.get_order_group_by_id(event[self.message].get("item_id"))
        pin = event[self.message].get("pin")
        valid_pin = pin.isdigit()
        if not valid_pin:
            # self.send_join_form(templates, context, order_group, error_msg="PIN must contain numbers")
            return
        retry_instance, created = GroupRetries.objects.get_or_create(fk_user=user, fk_order_group=order_group)
        block_msg = lambda: f"You're Blocked Try Again after {retry_instance.get_lock_time_left()} Min"
        kwargs = {
            "templates": templates,
            "context": context,
            "order_group.py": order_group,
            "template": "orderGroup/bodySection/joinForm.html",
        }
        if not retry_instance.can_retry():
            self.send_join_form(**kwargs, error_msg=block_msg())
        else:
            if order_group.pin == pin:
                context.update({"url": reverse("order_room", args=[order_group.group_number])})
                templates.append("base/helpers/redirector.html")
                order_group.add_user_to_group(self.get_user())
                self.update_connected_users({"message": {"message_type": "update_connected_users", "instance": order_group.pk}})
            else:
                retry_instance.failed_retry()
                if retry_instance.can_retry():
                    self.send_join_form(**kwargs, error_msg=f"Invalid Pin Retries left {retry_instance.retry}")
                else:
                    self.send_join_form(**kwargs, error_msg=block_msg())

        self.response_builder(templates, context)

    def send_join_form(self, templates, context, order_group, template, error_msg=""):
        context.update(**self.get_context_builder().get_list_context(instance=order_group))
        context.update({"item": order_group})
        context.update({"join_form_error": _(error_msg)})
        templates.append(template)

    @group_message
    def update_connected_users(self, event):
        templates, context = [], {}
        context.update({"item": OrderGroupQuerySet.get_order_group_by_id(event[self.message]["instance"])})
        templates.append("orderGroup/bodySection/connectedUsers.html")
        self.response_builder(templates, context)

    def send_invite(self, event):
        templates, context = [], {}
        host = ""
        for head in self.scope.get("headers"):
            if head[0].decode() == "host":
                host = head[1].decode()
                break

        order_group = OrderGroupQuerySet.get_order_group_by_id(event[self.message].get("item_id"))

        kwargs = {
            "templates": templates,
            "context": context,
            "order_group.py": order_group,
            "template": "orderGroup/bodySection/inviteForm.html",
        }

        invitation = get_invitation_model()

        form = CustomInviteForm(event[self.message])
        if form.is_valid():
            email = form.cleaned_data.get("email")
            invitation = invitation.create(email=email, group=order_group, inviter=self.get_user())
            invitation.send_invitation(host)
            context.update({"message": _("Email Send Successfully")})
        else:
            context.update({"form": form})

        self.send_join_form(**kwargs)
        self.response_builder(templates, context)
