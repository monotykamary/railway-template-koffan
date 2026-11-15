# Keep the build toolchain and runtime distribution explicit so security updates
# are reviewable instead of depending on floating major-version tags.
# App VERSION and lockfiles remain unchanged; only supported runtime patches move.

# CSS stage: rebuild static/app.css so it always matches the templates.
FROM node:22-alpine@sha256:1314fb30ec37592d5845e5a160d522c0e680972aa534549940b8d73bde88481a AS css

WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY tailwind.config.js ./
COPY tailwind ./tailwind
COPY templates ./templates
COPY static ./static
RUN npm run build:css

# Build stage
FROM golang:1.26.11-alpine3.23@sha256:db99415e2625ce0ee03eed09edf7f32ae8c58dc399f28cc602a87fe7238119e4 AS builder

WORKDIR /app

# Install build dependencies for SQLite
RUN apk add --no-cache gcc musl-dev

# Copy go mod files
COPY go.mod go.sum ./
RUN go mod download

# Copy source code
COPY . .
COPY --from=css /app/static/app.css ./static/app.css

# Read version and build with ldflags
RUN VERSION=$(cat VERSION | tr -d '\n') && \
    CGO_ENABLED=1 go build -ldflags "-X shopping-list/handlers.AppVersion=$VERSION" -o shopping-list .

# Production stage
FROM alpine:3.23.8@sha256:469c9ea410b9215eaee7976ba6c0639039b444be8e5d638f7abbada189971eb2

LABEL org.opencontainers.image.source=https://github.com/PanSalut/Koffan
LABEL org.opencontainers.image.description="Open source self-hosted groceries list for families and shared households"
LABEL org.opencontainers.image.licenses=MIT

WORKDIR /app

# Install current runtime security updates and only the packages used by Koffan.
RUN apk upgrade --no-cache && \
    apk add --no-cache ca-certificates tzdata

# Copy binary from builder
COPY --from=builder /app/shopping-list .

# Create data directory for database
RUN mkdir -p /data

# Set environment variables
ENV APP_ENV=production
ENV PORT=8080
ENV DB_PATH=/data/shopping.db

# Expose port
EXPOSE 8080

# Health check (uses $PORT so custom port overrides still report healthy)
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD wget --no-verbose --tries=1 --spider "http://127.0.0.1:${PORT}/login" || exit 1

# Run the application
CMD ["./shopping-list"]
