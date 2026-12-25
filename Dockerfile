# Dockerfile untuk menjalankan dashboard secara LOKAL dan membuktikan reprodusibilitas.
# Deploy publik memakai Streamlit Community Cloud, yang TIDAK membaca file ini
# (lihat docs/tutorial_deploy.md). Jika menambah paket sistem lewat apt-get di sini,
# tambahkan juga ke packages.txt agar tersedia di Streamlit Community Cloud.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# ca-certificates untuk koneksi HTTPS DuckDB ke hf://
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# menambah user "appuser" supaya kontainer tidak berjalan sebagai root (supaya lebih aman)
RUN useradd --create-home appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 8501

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s \
    CMD curl --fail http://localhost:8501/_stcore/health || exit 1

ENTRYPOINT ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0", "--server.headless=true"]
