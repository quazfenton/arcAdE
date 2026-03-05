# arcAdE Frontend Dockerfile
# Multi-stage build for production-ready Nginx serving static files

# Stage 1: Build stage (if build tools needed)
FROM node:18-alpine as builder

WORKDIR /app

# Copy frontend files
COPY . .

# Run any build steps if needed (minification, etc.)
# For now, we just validate the files exist
RUN ls -la

# Stage 2: Production stage
FROM nginx:alpine

# Set environment variables
ENV NGINX_HOST=localhost \
    NGINX_PORT=80

# Copy custom nginx configuration
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Copy frontend files
COPY index.html /usr/share/nginx/html/
COPY styles.css /usr/share/nginx/html/
COPY app.js /usr/share/nginx/html/

# Create non-root user directories
RUN mkdir -p /var/cache/nginx \
    && mkdir -p /var/log/nginx \
    && chown -R nginx:nginx /var/cache/nginx /var/log/nginx \
    && touch /var/run/nginx.pid \
    && chown nginx:nginx /var/run/nginx.pid

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD wget --no-verbose --tries=1 --spider http://localhost/ || exit 1

# Expose port
EXPOSE 8080

# Run nginx as root to bind to port, then drop privileges
CMD ["nginx", "-g", "daemon off; user nginx;"]

# Run nginx
CMD ["nginx", "-g", "daemon off;"]
