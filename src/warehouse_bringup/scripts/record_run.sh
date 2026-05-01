#!/bin/bash
# Usage: ./record_run.sh <run_id> <output_dir>
RUN_ID=$1
OUT=$2/${RUN_ID}
mkdir -p ${OUT}

ros2 bag record \
  /clock \
  /map \
  /world/agents_state \
  /telemetry/kpis \
  /telemetry/run_metadata \
  /markers/reservations \
  /markers/corridor_tokens \
  --output ${OUT}/bag \
  --max-bag-size 512000000 &

echo $! > ${OUT}/bag.pid
echo "[record] rosbag started for run=${RUN_ID} → ${OUT}/bag"
