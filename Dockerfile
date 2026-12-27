FROM python:3.13-alpine

ENV PYTHONUNBUFFERED=1 \
    PORT=8080

WORKDIR /app

RUN adduser -D -H -u 10001 app

COPY --chown=app:app serve.py typetype.html ./

USER app

EXPOSE 8080

# serve.py answers HEAD cheaply, so the probe never pulls the 16 MB page.
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s \
    CMD python -c "import urllib.request; urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:8080/', method='HEAD'), timeout=3)" || exit 1

CMD ["python", "serve.py"]
