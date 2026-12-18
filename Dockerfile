FROM node:22-alpine AS frontend
WORKDIR /web
COPY web/package*.json ./
RUN npm ci
COPY web/ .
RUN npm run build

FROM docker:cli AS cli
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt fastembed
COPY --from=cli /usr/local/bin/docker /usr/local/bin/docker
COPY api api
COPY prompts prompts
COPY roles.json .
COPY --from=frontend /web/dist web/dist
RUN useradd -m relay
USER relay
CMD ["uvicorn","api.main:app","--host","0.0.0.0","--port","8000"]
