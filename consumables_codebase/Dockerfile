FROM python:3.12.7-slim

WORKDIR /app

RUN apt-get update && apt-get install -y gcc g++ curl libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

# 优先离线wheels，失败则在线安装
COPY wheels/ /wheels/
RUN pip install --no-index --find-links=/wheels -r requirements.txt 2>/dev/null \
    || pip install --no-cache-dir -r requirements.txt

COPY . .

RUN mkdir -p data/csv data/db data/logs

EXPOSE 8501

HEALTHCHECK --interval=30s --timeout=10s \
    CMD curl -f http://localhost:8501/_stcore/health || exit 1

CMD ["streamlit", "run", "frontend/app.py", \
     "--server.port=8501", \
     "--server.address=0.0.0.0", \
     "--server.headless=true", \
     "--server.fileWatcherType=none"]
