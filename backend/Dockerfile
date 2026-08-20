# Backend image. Includes LibreOffice (headless) for the optional PDF
# edit-and-export path. LibreOffice is large; remove it if you never edit PDFs.
FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

# System dependencies. `libreoffice` provides `soffice` for PDF conversion.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libreoffice \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt ./
RUN pip install -r requirements.txt

COPY . .

# Inside the container we bind 0.0.0.0; compose publishes only to host 127.0.0.1.
EXPOSE 9100
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "9100"]
