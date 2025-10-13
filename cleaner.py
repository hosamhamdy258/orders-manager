from datetime import timedelta

from apscheduler.schedulers.background import BackgroundScheduler
from channels_presence.models import Room
from django.db import DatabaseError, transaction
from django.db.utils import OperationalError
from django.utils import timezone

from configuration.models import Configuration, configuration
from orderApp.models import Order

scheduler = BackgroundScheduler()
scheduler.start()


def archive_orders():
    try:
        Order.objects.filter(delete_timer__lte=timezone.now()).update(order_archived=True)
    except OperationalError as e:
        print(e)


def clean_rooms():
    try:
        Room.objects.prune_rooms()
    except OperationalError as e:
        print(e)


def clean_presences():
    try:
        Room.objects.prune_presences()
    except OperationalError as e:
        print(e)


def cleaner():
    try:
        scheduler.add_job(func=archive_orders)
        scheduler.add_job(func=archive_orders, trigger="interval", minutes=configuration().order_archive_delay)

        scheduler.add_job(func=clean_rooms)
        scheduler.add_job(func=clean_rooms, trigger="interval", minutes=1)

        scheduler.add_job(func=clean_presences)
        scheduler.add_job(func=clean_presences, trigger="interval", minutes=1)
    except OperationalError as e:
        print(e)


def startup():
    try:
        with transaction.atomic():
            config = Configuration.objects.select_for_update().get(pk=1)

            now = timezone.now()

            if config.startup_lock <= now:
                config.startup_lock = now + timedelta(seconds=configuration().startup_lock_limit)
                config.save(update_fields=["startup_lock"])

                cleaner()

            else:
                print("startup skipped — another instance holds the lock")

    except DatabaseError as e:
        print("Could not acquire DB lock:", e)
