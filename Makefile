# 电商 ERP Demo —— Makefile
# 除 env 外，所有执行 Python 的目标都要求先激活 conda 环境 erp（见 check-env）。
# 注意：conda 在非交互 shell 里不可直接用，所以这里用绝对路径。

CONDA := /opt/anaconda3/bin/conda

.PHONY: env

env:
	$(CONDA) create -n erp python=3.12 -y --override-channels -c https://repo.anaconda.com/pkgs/main
