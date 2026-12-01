FROM python:3.12-slim

WORKDIR /srv

COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt

COPY q1_api/app/ ./app/

COPY data/account_applications.csv ./data/
COPY q3_deploy/seed.py ./seed.py

CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
