# 前端镜像：第一阶段 Node 构建（npm 走 npmmirror），第二阶段 Nginx 托管 dist 并反代 /api
FROM node:24-alpine AS build
WORKDIR /app
COPY .npmrc package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:latest
COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
