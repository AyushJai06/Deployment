"""
WSGI config for config project.

It exposes the WSGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/6.0/howto/deployment/wsgi/
"""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

application = get_wsgi_application()

if os.environ.get('DATABASE_URL') or os.environ.get('POSTGRES_URL'):
    try:
        from django.db import connection

        schema_ready = False
        try:
            with connection.cursor() as cursor:
                cursor.execute('SELECT 1 FROM store_mediafile LIMIT 1')
                cursor.execute('SELECT user_id FROM orders_order LIMIT 1')
                cursor.execute('SELECT 1 FROM axes_accessattempt LIMIT 1')
                cursor.execute('SELECT 1 FROM accounts_userprofile LIMIT 1')
            schema_ready = True
        except Exception:
            schema_ready = False

        if not schema_ready:
            from django.core.management import call_command
            from django.db.migrations.executor import MigrationExecutor

            executor = MigrationExecutor(connection)
            if executor.migration_plan(executor.loader.graph.leaf_nodes()):
                call_command('migrate', interactive=False)
    except Exception:
        pass

app = application
