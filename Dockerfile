FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
COPY app.py dashboard.html ./
COPY src ./src
COPY data ./data
RUN useradd --create-home appuser && chown -R appuser /app
USER appuser
ENV HOST=0.0.0.0 PORT=8000
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/api/health')"
CMD ["python", "app.py"]
