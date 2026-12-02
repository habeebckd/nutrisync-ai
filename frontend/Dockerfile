# syntax=docker/dockerfile:1
FROM node:24-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
# Public build-time configuration only (no secrets).
ARG VITE_API_BASE_URL=/api/v1
ARG VITE_BRAND_NAME="NutriSync AI"
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL VITE_BRAND_NAME=$VITE_BRAND_NAME
RUN npm run build

FROM nginx:1.27-alpine AS runtime
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
HEALTHCHECK CMD wget -qO- http://localhost/ >/dev/null || exit 1
CMD ["nginx", "-g", "daemon off;"]
