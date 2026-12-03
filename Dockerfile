FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY api ./api
COPY pipelines ./pipelines
COPY models ./models
COPY app ./app
ENV PYTHONUNBUFFERED=1
ENV MODEL_PATH=/app/models/delivery_delay_model.joblib
EXPOSE 8000
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
