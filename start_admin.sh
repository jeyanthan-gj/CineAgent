#!/usr/bin/env bash
# Render start command for the CineAgent Streamlit admin service.
# Ensures the SQLite schema exists and demo data is seeded (idempotent),
# then launches the Streamlit app bound to Render's assigned $PORT.
set -e

python init_db.py
python seed.py || true

exec streamlit run admin_app.py \
    --server.port "${PORT:-8501}" \
    --server.address 0.0.0.0 \
    --server.headless true \
    --server.enableCORS false \
    --server.enableXsrfProtection false
