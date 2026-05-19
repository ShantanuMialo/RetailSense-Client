#!/usr/bin/env bash
#sleep 10

python3 process_behaviours_data.py &
python3 process_feedbacks.py &
python3 process_data.py &
python3 main.py

