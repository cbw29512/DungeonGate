FROM python:3.12-slim

WORKDIR /dg

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

COPY requirements.txt /dg/requirements.txt
RUN pip install --no-cache-dir -r /dg/requirements.txt

COPY . /dg/app
WORKDIR /dg/app

EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]