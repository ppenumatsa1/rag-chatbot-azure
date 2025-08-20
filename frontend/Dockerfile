

# Multi-stage build for lightweight React production using Node and serve

FROM node:18-alpine AS builder

WORKDIR /app
COPY package*.json ./
RUN npm ci --silent
COPY . .

# Declare build args for all React env variables
ARG REACT_APP_API_BASE_URL
ARG REACT_APP_AZURE_CLIENT_ID
ARG REACT_APP_AZURE_TENANT_ID
ARG REACT_APP_AZURE_AUTHORITY
ARG REACT_APP_AZURE_REDIRECT_URI
ARG REACT_APP_AZURE_POST_LOGOUT_REDIRECT_URI
ARG REACT_APP_AZURE_SCOPES
ARG REACT_APP_DEBUG

# Set build args as environment variables for React build
ENV REACT_APP_API_BASE_URL=$REACT_APP_API_BASE_URL \
    REACT_APP_AZURE_CLIENT_ID=$REACT_APP_AZURE_CLIENT_ID \
    REACT_APP_AZURE_TENANT_ID=$REACT_APP_AZURE_TENANT_ID \
    REACT_APP_AZURE_AUTHORITY=$REACT_APP_AZURE_AUTHORITY \
    REACT_APP_AZURE_REDIRECT_URI=$REACT_APP_AZURE_REDIRECT_URI \
    REACT_APP_AZURE_POST_LOGOUT_REDIRECT_URI=$REACT_APP_AZURE_POST_LOGOUT_REDIRECT_URI \
    REACT_APP_AZURE_SCOPES=$REACT_APP_AZURE_SCOPES \
    REACT_APP_DEBUG=$REACT_APP_DEBUG \
    GENERATE_SOURCEMAP=false \
    NODE_ENV=production

RUN npm run build

FROM node:18-alpine AS production
WORKDIR /app
RUN npm install -g serve
COPY --from=builder /app/build ./build

EXPOSE 3000

# Health check (optional, for consistency)
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD wget -qO- http://localhost:3000/ || exit 1

CMD ["serve", "-s", "build", "-l", "3000"]
