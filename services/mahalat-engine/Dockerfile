FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends gdal-bin libgdal-dev && rm -rf /var/lib/apt/lists/*
WORKDIR /work
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir -e ".[all]"
COPY registry ./registry
COPY config ./config
COPY scripts ./scripts
COPY tests ./tests
COPY templates ./templates
EXPOSE 8000
CMD ["nscope", "serve", "--port", "8000"]
