import traceback
from functools import wraps

from asgiref.sync import async_to_sync
from channels.generic.websocket import JsonWebsocketConsumer
from channels_presence.models import Presence, Room
from django.contrib.auth import get_user_model

from orderApp.models import OrderGroup
from orderApp.utils import templates_builder

UserModel = get_user_model()


def group_message(fn):
    @wraps(fn)
    def wrapper(self, event, *args, **kwargs):
        if event.get("group", True):
            return self.self_dispatch(event)
        return fn(self, event, *args, **kwargs)

    return wrapper


class BaseConsumer(JsonWebsocketConsumer):
    message_type = "message_type"
    message = "message"
    channel_group_name = None
    user = None
    view = None
    group = None
    body_template = None
    context_class = None
    context_builder = None

    def get_user(self):
        if self.user is None:
            self.user = self.scope["user"]
        return self.user

    def connect(self):
        self.get_user()
        # ! used django-channels-presence for handle connect/disconnect properly
        # async_to_sync(self.channel_layer.group_add)(self.get_channel_group_name(), self.get_channel_name())
        Room.objects.add(self.get_channel_group_name(), self.get_channel_name(), self.scope["user"])
        self.accept()
        self.after_connect()

    def after_connect(self):
        self.get_context_builder()
        self.update_page_body()

    def after_disconnect(self):
        pass

    def disconnect(self, close_code):
        # ! used django-channels-presence for handle connect/disconnect properly
        # async_to_sync(self.channel_layer.group_discard)(self.get_channel_group_name(), self.get_channel_name())
        Room.objects.remove(self.get_channel_group_name(), self.get_channel_name())
        self.after_disconnect()

    def get_channel_name(self):
        if self.channel_name is None:
            raise NotImplementedError("Subclasses must define channel_name or implement get_channel_name()")
        return self.channel_name

    def get_channel_group_name(self):
        if self.channel_group_name is None:
            raise NotImplementedError("Subclasses must define channel_group_name or implement get_channel_group_name()")
        return self.channel_group_name

    def get_context_class(self):
        if self.context_class is None:
            raise NotImplementedError("Subclasses must define context_class or implement get_context_class()")
        return self.context_class

    def get_context_builder(self):
        if self.context_builder is None:
            self.context_builder = self.get_context_class()(**self.get_context_builder_kwargs())
        return self.context_builder

    def get_context_builder_kwargs(self):
        return {"user": self.get_user()}

    def receive_json(self, content, **kwargs):
        event_type = content.get(self.message_type, "")
        message = dict(message=content)
        handler = getattr(self, event_type, self.default_handler)
        try:
            handler(message)
        except Exception as e:
            print(e)

    @staticmethod
    def default_handler(message):
        print(f"Unknown event type received: {message}")

    def self_dispatch(self, event):
        # ! add handle for this 2 cases
        # ! from regular dispatch inside consumer
        #  ?{"message": {"message_type": "members_orders"}}
        # ! from outside consumers
        # ?{"type": "sendNotification", "message": {"message_type": "sendNotification"}}
        try:
            async_to_sync(self.channel_layer.group_send)(self.get_channel_group_name(), {"type": event[self.message][self.message_type], self.message: event[self.message], "group": False})
        except Exception as e:
            print(e)

    def update_page_body(self):
        templates, context = [], {}
        # TODO fix this as we build context already in build context
        context.update(**self.get_context_builder().get_full_context())
        templates.append(self.body_template)
        self.response_builder(templates, context)

    def response_builder(self, templates, context):
        try:
            response = templates_builder(context, templates)
            for part in response:
                self.send(text_data=part)
        except Exception as e:
            stack = traceback.format_exc()
            print(stack)
            print(e)

    def heartbeat(self, event):
        Presence.objects.touch(self.get_channel_name())


class GroupConsumerMixin:
    order_group = None
    scope = None

    def get_order_group(self):
        # TODO user has attr for check instead of None
        self.order_group = OrderGroup.objects.get(group_number=self.scope["url_route"]["kwargs"]["group_name"])
        return self.order_group
