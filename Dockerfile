FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /code

COPY requirements.txt /code/requirements.txt
RUN pip install --upgrade pip && pip install -r /code/requirements.txt

COPY app /code/app
COPY data /code/data
COPY vectorstore /code/vectorstore
COPY README.md /code/README.md
COPY PRODUCTION_GUIDE.md /code/PRODUCTION_GUIDE.md

EXPOSE 7860

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "7860"]
