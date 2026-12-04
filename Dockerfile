FROM python:3.12-slim

WORKDIR /app
COPY src ./src
COPY config ./config
RUN pip install --no-cache-dir "fastapi>=0.115" "uvicorn>=0.30" "jinja2>=3.1" "pyyaml>=6.0" "python-multipart>=0.0.20"

ENV PYTHONPATH=/app/src
ENV PORT=8010
EXPOSE 8010

CMD ["python", "-m", "emh.web"]
