# 后端镜像：python:3.12-slim + pip（索引走构建参数，默认阿里云源），非 root 运行
FROM python:3.12-slim

ARG PIP_INDEX=https://mirrors.aliyun.com/pypi/simple/
ENV PYTHONUNBUFFERED=1 \
    PIP_INDEX_URL=${PIP_INDEX}

WORKDIR /app

# 先装依赖再拷代码，充分利用构建缓存
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# 非 root 用户运行
RUN useradd -m appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
