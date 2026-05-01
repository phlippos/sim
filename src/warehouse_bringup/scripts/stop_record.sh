#!/bin/bash
# Usage: ./stop_record.sh <output_dir>/<run_id>
OUT=$1
if [ -f "${OUT}/bag.pid" ]; then
    kill $(cat ${OUT}/bag.pid) 2>/dev/null
    rm -f ${OUT}/bag.pid
fi
echo "[record] rosbag stopped"
