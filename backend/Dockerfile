FROM python:3.11-slim

WORKDIR /app

# 依赖单独一层，利用构建缓存
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

EXPOSE 8000

# 评审/演示用：不热重载，启动更快更稳
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
