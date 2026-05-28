# #!/usr/bin/env bash
# #sleep 10

python3 process_behaviours_data.py &
python3 process_data.py &
python3 process_feedbacks.py &
# python3 main.py

exec gunicorn \
    --bind 0.0.0.0:9990 \
    --workers 3 \
    --threads 4 \
    --worker-class gthread \
    --timeout 240 \
    --max-requests 2000 \
    --max-requests-jitter 200 \
    --backlog 4096 \
    --keep-alive 5 \
    --access-logfile /app/gunicorn_access.log \
    --error-logfile /app/gunicorn_error.log \
    --log-level info \
    "main:app"
