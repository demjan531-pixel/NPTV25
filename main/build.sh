#!/usr/bin/env bash
set -o errexit

pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py makemigrations --check --dry-run
python manage.py migrate --no-input
python manage.py createsuperuser --noinput || true
if [[ -n "${ADMIN_RESET_PASSWORD:-}" ]]; then
    python manage.py shell -c "import os; from django.contrib.auth import get_user_model; u = get_user_model().objects.get(username='xe4ot', is_superuser=True); u.set_password(os.environ['ADMIN_RESET_PASSWORD']); u.save()"
fi
