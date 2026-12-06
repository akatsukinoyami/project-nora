FROM python:3.13-slim

WORKDIR /app

# all deps ship prebuilt wheels (pyaes is pure Python), so no compiler or system libs are needed
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["python", "app.py"]
