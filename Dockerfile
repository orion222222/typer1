FROM alpine/git:latest AS source
WORKDIR /fluxtube
COPY upstream.json ./
COPY scripts/fetch.sh ./scripts/
RUN ./scripts/fetch.sh /src

FROM oven/bun:1-alpine AS build
WORKDIR /fluxtube
COPY upstream.json ./
COPY brand ./brand
COPY scripts ./scripts
COPY --from=source /src /src
RUN ./scripts/build.sh /src /dist

FROM python:3.13-alpine
ENV PYTHONUNBUFFERED=1 \
    PORT=8080
WORKDIR /app
RUN adduser -D -H -u 10001 app
COPY --from=build --chown=app:app /dist ./dist
COPY --chown=app:app serve.py ./
USER app
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s \
    CMD python -c "import urllib.request; urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:8080/', method='HEAD'), timeout=3)" || exit 1
CMD ["python", "serve.py"]
