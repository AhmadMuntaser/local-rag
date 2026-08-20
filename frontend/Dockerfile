# Multi-stage frontend build. The SPA is built with Vite and served via
# `vite preview`. VITE_API_BASE is baked in at build time.
FROM node:20-slim AS build
WORKDIR /app
ARG VITE_API_BASE=http://127.0.0.1:9100
ENV VITE_API_BASE=$VITE_API_BASE
COPY package.json package-lock.json* ./
RUN npm install
COPY . .
RUN npm run build

FROM node:20-slim AS serve
WORKDIR /app
COPY --from=build /app/dist ./dist
COPY --from=build /app/package.json ./package.json
COPY --from=build /app/vite.config.ts ./vite.config.ts
RUN npm install vite@^5.3.1
EXPOSE 5173
# Bind 0.0.0.0 inside the container; compose publishes only to host 127.0.0.1.
CMD ["npx", "vite", "preview", "--host", "0.0.0.0", "--port", "5173"]
