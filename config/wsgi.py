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
        from django.core.management import call_command
        from django.db import connection

        if 'store_mediafile' not in connection.introspection.table_names():
            call_command('migrate', interactive=False)
    except Exception:
        pass

app = application
