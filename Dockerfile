FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements-v4.txt .
RUN pip install --no-cache-dir -r requirements-v4.txt
COPY *.py adapter-prompt.json ./
RUN useradd --create-home --uid 10001 analytics && mkdir /cache && chown analytics:analytics /cache
USER analytics
EXPOSE 8000
CMD ["uvicorn","api_v4:app","--host","0.0.0.0","--port","8000"]

