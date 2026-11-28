#!/bin/bash
LOG=/d/misc/bench9_zcode/projects/2026-11_ru-terrorism/tasks/T14_governor_channels/search_work/pull_core.log
for i in $(seq 1 3600); do
  if grep -q "astrapress: страниц" "$LOG" 2>/dev/null; then
    echo "WATCHER: astrapress pull completed line detected"
    break
  fi
  if grep -q "=== VERIFY radar_plus_bpla" "$LOG" 2>/dev/null; then
    echo "WATCHER: loop advanced to channel 2 - killing"
    break
  fi
  if grep -q "=== CORE DONE" "$LOG" 2>/dev/null; then
    echo "WATCHER: loop finished on its own (obstacles worked)"
    break
  fi
  sleep 2
done
sleep 1
PID=$(powershell.exe -NoProfile -Command "(Get-CimInstance Win32_Process -Filter \"Name='bash.exe'\") | Where-Object {$_.CommandLine -like '*pull_core.sh*'} | Select-Object -ExpandProperty ProcessId" 2>/dev/null | tr -d '\r\n ')
if [ -n "$PID" ]; then
  echo "WATCHER: killing pull_core bash pid=$PID"
  taskkill //PID $PID //F
else
  echo "WATCHER: pull_core bash not found (already exited)"
fi
echo "WATCHER: done $(date +%H:%M:%S)"
