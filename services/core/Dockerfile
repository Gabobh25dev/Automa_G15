FROM python:3.10-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/core:/

WORKDIR /core

# Dependencias del sistema
RUN apt-get update && apt-get install -y --no-install-recommends \
        curl \
        netcat-openbsd \
    && rm -rf /var/lib/apt/lists/*

# Dependencias Python
COPY requirements.txt /core/requirements.txt
RUN pip install --no-cache-dir -r /core/requirements.txt

# Código fuente
COPY main.py                /core/main.py
COPY core_auth_settings.py  /core/core_auth_settings.py
COPY herramientas           /core/herramientas
COPY prompts                /core/prompts
COPY customer_service       /core/customer_service
COPY admin_service          /core/admin_service
COPY docker-entrypoint.sh   /core/docker-entrypoint.sh

RUN chmod +x /core/docker-entrypoint.sh

EXPOSE 8080

ENTRYPOINT ["/core/docker-entrypoint.sh"]
