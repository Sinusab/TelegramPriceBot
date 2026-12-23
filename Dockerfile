FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY bot bot
ENV DB_PATH=/app/data/alerts.db
RUN mkdir data && useradd app && chown app data
USER app
CMD ["python", "-m", "bot.main"]
