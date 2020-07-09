FROM python:3.8.2-slim-buster

ENV LANG=C.UTF-8 \
    PYTHONUNBUFFERED=1 \
    FLASK_APP=pingboard \
    PINGBOARD_DB=/data/pingboard.db \
    PINGBOARD_CONFIG=/data/config.yaml

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY pingboard pingboard
COPY wsgi.py docker-start.sh ./

RUN useradd --uid 1000 --no-create-home pingboard \
    && mkdir /data \
    && chown pingboard /data
USER pingboard
VOLUME /data
EXPOSE 8000

HEALTHCHECK --interval=1m --timeout=5s --start-period=20s CMD \
    python -c "import requests; \
    requests.get('http://127.0.0.1:8000/health').raise_for_status()"

CMD ["./docker-start.sh"]
