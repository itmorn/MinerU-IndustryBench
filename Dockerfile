FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY teaching_chain /app/teaching_chain
COPY teaching_resource_pipeline.py /app/teaching_resource_pipeline.py

EXPOSE 8000

CMD ["uvicorn", "teaching_chain.api:app", "--host", "0.0.0.0", "--port", "8000"]
