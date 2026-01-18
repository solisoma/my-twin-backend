FROM python:3.12-slim

RUN apt-get update && apt-get install -y \
    curl \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir uv


WORKDIR /usr/src/app

COPY requirements.txt .

RUN uv init --bare

RUN uv add -r requirements.txt

COPY . .

ARG SERVER_PORT

EXPOSE $SERVER_PORT

CMD sh -c "uvicorn index:app --host 0.0.0.0 --port ${SERVER_PORT}"

