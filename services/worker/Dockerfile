FROM python:3.12-slim
WORKDIR /dg/worker
COPY requirements.txt /dg/worker/requirements.txt
RUN pip install --no-cache-dir -r /dg/worker/requirements.txt
COPY . /dg/worker
CMD ["python", "worker.py"]