# Warehouse Simulation — convenience targets
# Run from ros2_ws/:  make <target>

SHELL := /bin/bash
WS    := $(shell pwd)
ROS2_SETUP := /opt/ros/humble/setup.bash
INSTALL_SETUP := $(WS)/install/setup.bash
MATRIX := scenarios/experiment_matrix.yaml
OUTPUT_DIR := /tmp/warehouse_runs

.PHONY: build test smoke experiments aggregate figures repro verify-repro all

build:
	source $(ROS2_SETUP) && \
	colcon build --symlink-install

test:
	source $(ROS2_SETUP) && \
	source $(INSTALL_SETUP) && \
	colcon test && colcon test-result --verbose

smoke:
	source $(INSTALL_SETUP) && \
	python3 scripts/run_experiments.py \
	  --matrix $(MATRIX) \
	  --smoke --resume

experiments:
	source $(INSTALL_SETUP) && \
	python3 scripts/run_experiments.py \
	  --matrix $(MATRIX) \
	  --resume

aggregate:
	python3 scripts/aggregate_results.py \
	  --input $(OUTPUT_DIR) \
	  --output $(OUTPUT_DIR)/aggregated.csv

figures:
	jupyter nbconvert --to notebook --execute analysis/figures.ipynb \
	  --output figures_executed.ipynb

repro:
	source $(INSTALL_SETUP) && \
	python3 scripts/repro_check.py \
	  --run_id full_medium_warehouse_a_s42 \
	  --output_dir $(OUTPUT_DIR)
	source $(INSTALL_SETUP) && \
	python3 scripts/repro_check.py \
	  --run_id whca_tokens_high_warehouse_b_s99 \
	  --output_dir $(OUTPUT_DIR)

verify-repro:
	python3 analysis/verify_repro.py

all: build test smoke aggregate figures repro
