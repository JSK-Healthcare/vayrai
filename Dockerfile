FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt \
    && groupadd -r vayrai && useradd -r -g vayrai -d /app vayrai \
    && mkdir -p /data && chown vayrai:vayrai /data
COPY app /app/app
COPY scripts /app/scripts
USER vayrai
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
