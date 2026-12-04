# The web app: built once, served by nginx. The nginx configuration (TLS, security headers) is mounted from deploy/nginx.conf.template.
FROM node:22-alpine AS build
WORKDIR /web
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:1.27-alpine
COPY --from=build /web/dist /usr/share/nginx/html
