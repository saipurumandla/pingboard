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

CMD ["./docker-start.sh"]
