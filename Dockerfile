FROM node:22-slim AS frontend
WORKDIR /app/frontend
COPY Code/frontend/package*.json ./
RUN npm ci
COPY Code/frontend/ ./
ENV VITE_SIAZAR_PUBLIC_DEMO=true
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
COPY Code/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY Code/backend ./backend
COPY Code/fixtures ./fixtures
COPY --from=frontend /app/frontend/dist ./frontend/dist
RUN useradd --create-home siazar
USER siazar
ENV PYTHONUNBUFFERED=1
CMD ["sh", "-c", "exec uvicorn backend.public_demo:create_public_app --factory --host 0.0.0.0 --port ${PORT:-8000} --workers 1 --proxy-headers"]
