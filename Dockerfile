FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app/ app/
COPY profiles/ profiles/
COPY samples/ samples/
COPY web/dist/ web/dist/
COPY web/semantic.html web/semantic.html
COPY web/custom.html web/custom.html
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
