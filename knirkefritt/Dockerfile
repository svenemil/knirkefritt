ARG BUILD_FROM

# --- Steg 1: bygg webappen ---
FROM node:22-alpine AS frontend
WORKDIR /src
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# --- Steg 2: Home Assistant-tillegget ---
FROM ${BUILD_FROM}

WORKDIR /app
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/knirkefritt_app ./knirkefritt_app
COPY --from=frontend /src/dist ./static
COPY run.sh /run.sh
RUN chmod a+x /run.sh

ENV KNIRKEFRITT_DATA=/data \
    KNIRKEFRITT_STATIC=/app/static \
    PYTHONUNBUFFERED=1

CMD [ "/run.sh" ]
