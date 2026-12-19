# Máy dựng chạy trên VPS/NAS bất kỳ có Docker. (CHƯA build thử trong môi trường của em.)
# Build từ thư mục tiem-vui-ve:   docker build -f web/may-dung/Dockerfile -t tvv-may-dung .
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg libgl1 libglib2.0-0 curl && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY studio-app/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt && python -m playwright install --with-deps chromium
RUN pip install --no-cache-dir vieneu || true
COPY studio-app /app/studio-app
COPY web/may-dung/agent.py /app/web/may-dung/agent.py
ENV TVV_STUDIO_APP=/app/studio-app/tiem-vui-ve-studio/app.py TVV_NO_SANDBOX=1 RN_TEMP_DIR=/tmp/tvv
CMD ["python", "/app/web/may-dung/agent.py"]
# Chạy: docker run -d --restart=always -e TVV_URL=... -e TVV_PASSWORD=... tvv-may-dung
