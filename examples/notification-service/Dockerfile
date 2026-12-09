FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
RUN pip install "pywa[server,fastapi]" python-dotenv uvicorn
COPY . .
RUN useradd -m bot && mkdir -p /app/data && chown -R bot /app/data
USER bot
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/health', timeout=2)" || exit 1
# The retry loop claims rows atomically, so several workers would not double-send; one is plenty for most loads.
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
