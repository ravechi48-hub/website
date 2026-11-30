"""
Copy the catalogue on this computer into the empty live database.

    python manage.py publish_catalogue --check    # only test the connection
    python manage.py publish_catalogue

Needs LIVE_DATABASE_URL in backend/.env. Creates the tables, then copies
everything in one transaction, so a failure leaves no half-copied catalogue.
User accounts are not copied. It refuses to touch a live catalogue that already
has data.
"""
from django.conf import settings
from django.core import serializers
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.core.management.color import no_style
from django.db import OperationalError, connections, transaction

from products.models import Brand, Category, Product, ProductImage, StoredFile

MODELS = [Category, Brand, Product, ProductImage, StoredFile]  # parents first


def rows(model, alias):
    return list(model.objects.using(alias).order_by('pk').values())


class Command(BaseCommand):
    help = 'Copy the local catalogue into the empty live database.'

    def add_arguments(self, parser):
        parser.add_argument('--check', action='store_true', help='Only test the connection')

    def handle(self, *args, **options):
        if 'live' not in settings.DATABASES:
            raise CommandError('LIVE_DATABASE_URL is not set in backend/.env.')
        live = connections['live']
        if live.vendor != 'postgresql':
            raise CommandError('LIVE_DATABASE_URL must be a PostgreSQL address.')
        if live.settings_dict['HOST'].endswith('.railway.internal'):
            raise CommandError(
                'That is Railway\'s private address, which only works inside Railway. '
                'Use DATABASE_PUBLIC_URL instead of DATABASE_URL.'
            )
        try:
            live.ensure_connection()
        except OperationalError as error:
            raise CommandError(f'Could not connect to the live database: {error}')
        self.stdout.write(self.style.SUCCESS('Connected to the live PostgreSQL database.'))
        if options['check']:
            return

        tables = live.introspection.table_names()
        if any(m._meta.db_table in tables and m.objects.using('live').exists() for m in MODELS):
            raise CommandError('The live catalogue already has data. Nothing was changed.')

        call_command('migrate', database='live', interactive=False, verbosity=0)

        with transaction.atomic(using='live'):
            for model in MODELS:
                data = serializers.serialize('python', model.objects.order_by('pk'))
                for item in serializers.deserialize('python', data, using='live'):
                    item.save(using='live')
            # Copied rows keep their ids, so tell PostgreSQL where to continue
            with live.cursor() as cursor:
                for sql in live.ops.sequence_reset_sql(no_style(), MODELS):
                    cursor.execute(sql)
            for model in MODELS:
                if rows(model, 'live') != rows(model, 'default'):
                    raise CommandError(f'{model.__name__} did not copy exactly. Nothing was saved.')

        for model in MODELS:
            count = model.objects.using('live').count()
            self.stdout.write(f'  {model._meta.verbose_name_plural}: {count}')
        self.stdout.write(self.style.SUCCESS('Published. Every row matches this computer.'))
