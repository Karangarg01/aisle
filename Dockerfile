# Build the React client.
FROM node:22-slim AS client
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY index.html vite.config.js tailwind.config.cjs postcss.config.cjs ./
COPY src ./src
RUN npm run build

# Serve the API and the compiled client from one Python process.
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY main.py auth.py events.py bookings.py database.py clock.py seed.py start.sh ./
COPY --from=client /app/dist ./dist
ENV AISLE_DB=/app/data/aisle.db
CMD ["sh", "start.sh"]
