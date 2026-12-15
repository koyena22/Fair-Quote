FROM python:3.12-slim
ENV MLFLOW_DISABLE_TELEMETRY=true
RUN pip install --no-cache-dir mlflow==3.18.1 psycopg2-binary==2.9.13 "boto3<1.44" \
 && useradd --uid 10001 mlflow
USER 10001
EXPOSE 5000
