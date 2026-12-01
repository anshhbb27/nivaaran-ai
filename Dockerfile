FROM node:24-bookworm-slim AS frontend
WORKDIR /build
COPY web/package*.json ./
RUN --mount=type=secret,id=build_ca \
    if [ -r /run/secrets/build_ca ]; then export NODE_EXTRA_CA_CERTS=/run/secrets/build_ca; fi \
    && npm ci --no-fund
COPY web/ ./
RUN npm run build

FROM python:3.12-slim-bookworm
WORKDIR /app
COPY requirements.txt ./
RUN --mount=type=secret,id=build_ca \
    if [ -r /run/secrets/build_ca ]; then export PIP_CERT=/run/secrets/build_ca; fi \
    && pip install --no-cache-dir pip==26.3 \
    && pip install --no-cache-dir -r requirements.txt
COPY app ./app
COPY --from=frontend /build/dist ./web/dist
RUN groupadd --system nivaaran && useradd --system --gid nivaaran nivaaran \
  && chmod -R a+rX /app/app /app/web/dist \
  && install -d -o nivaaran -g nivaaran /data
USER nivaaran
ENV NIVAARAN_DB=/data/demo.sqlite3 PYTHONDONTWRITEBYTECODE=1
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=5s CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:3000/api/health', timeout=3).close()"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "3000"]
