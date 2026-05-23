# #!/usr/bin/env bash
# #sleep 10

# python3 process_behaviours_data.py &
# python3 process_feedbacks.py &
# python3 process_data.py &
# python3 main.py


#!/usr/bin/env bash

run_with_restart() {
    local script=$1
    while true; do
        echo "[$(date '+%Y-%m-%d %H:%M:%S')] Starting $script..."
        python3 "$script"
        EXIT_CODE=$?
        echo "[$(date '+%Y-%m-%d %H:%M:%S')] $script exited with code $EXIT_CODE. Restarting in 3s..."
        sleep 3
    done
}

# Run these in background with auto-restart
run_with_restart process_behaviours_data.py &
run_with_restart process_feedbacks.py &
run_with_restart process_data.py &

# main.py runs in foreground (keeps container alive)
run_with_restart main.py