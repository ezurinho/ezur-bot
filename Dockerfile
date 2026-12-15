# ezur bot dashboard in one image: the frontend is built with Node, the API and
# engine run with Python. The dashboard listens on 8765 inside the container;
# docker-compose publishes it on 127.0.0.1 only.
FROM node:22-alpine AS frontend
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    EZUR_PROFILE_DIR=/data
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY run.py ./
COPY server ./server
COPY config ./config
COPY profiles ./profiles
COPY --from=frontend /web/dist ./frontend/dist
RUN mkdir -p /data
VOLUME /data
EXPOSE 8765
CMD ["python", "run.py", "--profile", "/data", "--host", "0.0.0.0", "--allow-remote", "--port", "8765"]
