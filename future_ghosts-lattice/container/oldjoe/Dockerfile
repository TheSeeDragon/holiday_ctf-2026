# Old Joe's quantum shop (stage 3). One container per team range.
# Build from the repo root after `python3 gen/build.py`, which writes secrets.json:
#   docker build -t ghosts-oldjoe -f container/oldjoe/Dockerfile container/oldjoe
FROM python:3.12-slim
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin oldjoe \
 && mkdir -p /srv/oldjoe
COPY oldjoe_qpu.py /srv/oldjoe/oldjoe_qpu.py
COPY build/secrets.json /srv/oldjoe/secrets.json
RUN chown -R root:root /srv/oldjoe && chmod 0444 /srv/oldjoe/* && chmod 0755 /srv/oldjoe
USER 10001
ENV OLDJOE_SECRETS=/srv/oldjoe/secrets.json OLDJOE_PORT=1843 PYTHONUNBUFFERED=1
EXPOSE 1843
CMD ["python3", "-I", "/srv/oldjoe/oldjoe_qpu.py"]
