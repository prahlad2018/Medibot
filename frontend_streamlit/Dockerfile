FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /ui

COPY frontend_streamlit/requirements.txt /ui/requirements.txt
RUN pip install --upgrade pip && pip install -r /ui/requirements.txt

COPY frontend_streamlit/app.py /ui/app.py

EXPOSE 8501

CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=8501"]
