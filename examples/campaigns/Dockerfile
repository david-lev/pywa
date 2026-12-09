FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
RUN pip install "pywa[server]" python-dotenv
COPY . .
RUN useradd -m bot && mkdir -p /app/data && chown -R bot /app/data
USER bot
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/', timeout=2)" || exit 1
# The webhook server. Send campaigns from the same image:
#   docker compose exec bot python campaigns.py send 1
CMD ["pywa", "run", "--host", "0.0.0.0", "--port", "8000"]
