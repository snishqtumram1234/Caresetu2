# CareSetu 2.0 web app for Render (or any Docker host).
# The official H2 pack (data/) is NOT in the repository: it is downloaded here at build time from the official URL.
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /srv

COPY FULL_CODE/requirements-lock.txt FULL_CODE/requirements-lock.txt
RUN pip install -r FULL_CODE/requirements-lock.txt

COPY . .
RUN python FULL_CODE/scripts/get_pack.py && test -f data/drug_reference.csv

# outputs/ holds approvals, reviewer PIN hashes, family links and audio. Mount a disk here to keep them.
RUN mkdir -p outputs
EXPOSE 10000
# --proxy-headers: Render's proxy tells the app the page was opened over https
CMD ["sh", "-c", "exec uvicorn app.main:app --app-dir FULL_CODE --host 0.0.0.0 --port ${PORT:-10000} --proxy-headers --forwarded-allow-ips='*'"]
