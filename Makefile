# 电商 ERP Demo —— Makefile
# 除 env/down 外，所有执行 Python 的目标都要求先激活 conda 环境 erp（见 check-env）。
# 注意：conda 在非交互 shell 里不可直接用，所以这里用绝对路径。

SHELL := /bin/bash

BACKEND_DIR := backend
CONDA := /opt/anaconda3/bin/conda

# pip 备用镜像：make setup PIP_INDEX=https://mirrors.aliyun.com/pypi/simple/
PIP_INDEX ?=
ifeq ($(PIP_INDEX),)
PIP_INDEX_FLAG :=
else
PIP_INDEX_FLAG := -i $(PIP_INDEX)
endif

.PHONY: env check-env setup dev worker test lint migrate seed seed-demo smoke mock-orders down

# 模拟订单数量：make mock-orders N=5
N ?= 5

env:
	$(CONDA) create -n erp python=3.12 -y --override-channels -c https://repo.anaconda.com/pkgs/main

check-env:
	@test "$$CONDA_DEFAULT_ENV" = "erp" || { echo "请先执行: source /opt/anaconda3/etc/profile.d/conda.sh && conda activate erp"; exit 1; }

# —— 以下目标都会执行 Python，必须先激活 erp 环境 ——

setup: check-env
	pip install -r $(BACKEND_DIR)/requirements.txt $(PIP_INDEX_FLAG)
	docker compose -f deploy/docker-compose.dev.yml up -d --wait --wait-timeout 180
	$(MAKE) migrate
	$(MAKE) seed

dev: check-env
	cd $(BACKEND_DIR) && uvicorn app.main:app --reload --port 8000

# Celery worker（内嵌 beat，每 60 秒拉一次平台订单）
worker: check-env
	cd $(BACKEND_DIR) && celery -A app.tasks.celery_app worker -B -l info

test: check-env
	cd $(BACKEND_DIR) && pytest

lint: check-env
	cd $(BACKEND_DIR) && ruff check . && ruff format --check .

migrate: check-env
	cd $(BACKEND_DIR) && alembic upgrade head

seed: check-env
	cd $(BACKEND_DIR) && python ../scripts/seed_data.py

# 演示数据（幂等：已存在自动跳过）
seed-demo: check-env
	cd $(BACKEND_DIR) && python ../scripts/seed_data.py --demo

# 冒烟脚本对「运行中的」服务发请求，需先另开终端执行 make dev
smoke: check-env
	python scripts/smoke.py

# 给模拟平台造 N 张订单，需 make dev 在运行
mock-orders: check-env
	python scripts/mock_orders.py $(N)

down:
	docker compose -f deploy/docker-compose.dev.yml down
