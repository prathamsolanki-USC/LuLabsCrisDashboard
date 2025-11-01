#!/bin/bash
# Script to start the dashboard
cd "$(dirname "$0")"
source venv/bin/activate
python manage.py runserver 8001
