FROM python:3.12-slim
ENV TZ=Europe/Istanbul PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
RUN apt-get update && apt-get install -y --no-install-recommends tzdata \
 && rm -rf /var/lib/apt/lists/* \
 && pip install --no-cache-dir "flask==3.1.*" "waitress==3.*" "pillow==11.*" \
    "ctranslate2==4.*" "sentencepiece==0.2.*" "pyyaml==6.*" \
 && mkdir -m 777 /ceviri
WORKDIR /app
COPY app/ /app/
RUN python vendor.py
EXPOSE 8000
CMD ["waitress-serve", "--host=0.0.0.0", "--port=8000", "--threads=4", "app:app"]
