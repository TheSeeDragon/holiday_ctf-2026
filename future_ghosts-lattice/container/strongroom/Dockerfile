# Strongroom S2 update port (stage 5). One container on Ubuntu VM 1 per team range.
# After `python3 gen/build.py` (writes build/strongroom.json and copies lms_verify.py):
#   docker build -t ghosts-strongroom -f container/strongroom/Dockerfile container/strongroom
FROM python:3.12-slim
RUN useradd --uid 10002 --no-create-home --shell /usr/sbin/nologin strongroom && mkdir -p /srv/strongroom
COPY strongroom_update.py build/lms_verify.py build/strongroom.json /srv/strongroom/
RUN chmod 0444 /srv/strongroom/* && chmod 0755 /srv/strongroom
USER 10002
ENV STRONGROOM_CONFIG=/srv/strongroom/strongroom.json STRONGROOM_PORT=1844 PYTHONUNBUFFERED=1
EXPOSE 1844
CMD ["python3", "-I", "/srv/strongroom/strongroom_update.py"]
