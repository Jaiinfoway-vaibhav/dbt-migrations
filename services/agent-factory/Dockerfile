FROM python:3.12-slim

WORKDIR /app

# Copy packages, services, and mcp-servers folders
COPY packages ./packages
COPY services ./services


COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ ./src/

ENV PYTHONPATH=/app
ENV PORT=8007

EXPOSE 8007

CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8007"]
