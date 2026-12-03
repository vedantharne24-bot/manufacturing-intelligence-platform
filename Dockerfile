FROM node:22-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --legacy-peer-deps
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 libgl1 && rm -rf /var/lib/apt/lists/* && useradd -m app
WORKDIR /app
COPY backend/requirements.lock backend/
RUN pip install --no-cache-dir -r backend/requirements.lock
COPY backend backend
COPY ml ml
COPY data/processed data/processed
COPY data/documentation data/documentation
COPY --from=web /web/dist frontend/dist
RUN mkdir var && chown -R app var
USER app
ENV PORT=8000 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MALLOC_ARENA_MAX=2
EXPOSE 8000
HEALTHCHECK --interval=30s --start-period=40s CMD python -c "import urllib.request as u; import os; u.urlopen('http://127.0.0.1:'+os.environ['PORT']+'/api/health')"
CMD ["sh", "-c", "exec uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT"]
