FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY pyproject.toml .
RUN pip install "pywa[server]" python-dotenv httpx
COPY . .
RUN useradd -m bot && mkdir -p /app/data && chown -R bot /app/data
USER bot
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/', timeout=2)" || exit 1
# ONE process: the rate limiter and per-customer locks live in memory.
CMD ["pywa", "run", "--host", "0.0.0.0", "--port", "8000"]
