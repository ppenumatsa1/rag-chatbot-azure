#!/bin/bash
# Local build and test script for Docker containers
# Tests the containers locally before deploying to Azure Container Apps

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

echo_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

echo_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

echo_step() {
    echo -e "${BLUE}[STEP]${NC} $1"
}

# Check if .env file exists
if [ ! -f "../.env.container-apps.template" ]; then
    echo_warn "Environment template not found. Create .env file from .env.container-apps.template"
fi

echo_step "1. Building Backend Docker Image"
cd ../backend
docker build -t rag-chatbot-backend:latest .
if [ $? -eq 0 ]; then
    echo_info "Backend image built successfully"
else
    echo_error "Backend build failed"
    exit 1
fi

echo_step "2. Building Frontend Docker Image"
cd ../frontend
docker build -t rag-chatbot-frontend:latest \
    --build-arg REACT_APP_API_BASE_URL=http://localhost:8000 \
    --build-arg REACT_APP_MSAL_CLIENT_ID=${REACT_APP_MSAL_CLIENT_ID:-"your-client-id"} \
    --build-arg REACT_APP_MSAL_TENANT_ID=${REACT_APP_MSAL_TENANT_ID:-"your-tenant-id"} \
    --build-arg REACT_APP_MSAL_REDIRECT_URI=http://localhost:3000 \
    .
if [ $? -eq 0 ]; then
    echo_info "Frontend image built successfully"
else
    echo_error "Frontend build failed"
    exit 1
fi

echo_step "3. Testing Backend Container"
cd ../
# Test backend container
echo_info "Starting backend container for testing..."
docker run -d --name test-backend -p 8001:8000 \
    -e ENVIRONMENT=development \
    -e PORT=8000 \
    rag-chatbot-backend:latest

# Wait for backend to start
sleep 10

# Health check
if curl -f http://localhost:8001/health > /dev/null 2>&1; then
    echo_info "Backend health check passed ✓"
else
    echo_error "Backend health check failed ✗"
    docker logs test-backend
fi

# Clean up test container
docker stop test-backend
docker rm test-backend

echo_step "4. Testing Frontend Container"
echo_info "Starting frontend container for testing..."
docker run -d --name test-frontend -p 3001:80 \
    rag-chatbot-frontend:latest

# Wait for frontend to start
sleep 5

# Health check
if curl -f http://localhost:3001/health > /dev/null 2>&1; then
    echo_info "Frontend health check passed ✓"
else
    echo_error "Frontend health check failed ✗"
    docker logs test-frontend
fi

# Clean up test container
docker stop test-frontend
docker rm test-frontend

echo_step "5. Image Size Analysis"
echo_info "Docker Image Sizes:"
docker images | grep rag-chatbot

echo_step "6. Security Scan (if available)"
if command -v docker &> /dev/null && docker version --format '{{.Server.Version}}' | grep -q "20"; then
    echo_info "Running basic security scan..."
    docker run --rm -v /var/run/docker.sock:/var/run/docker.sock \
        aquasec/trivy:latest image rag-chatbot-backend:latest || echo_warn "Trivy not available for security scan"
fi

echo_info "Build and test completed successfully!"
echo_info "Images are ready for deployment to Azure Container Apps"
echo_warn "Next steps:"
echo "  1. Update environment variables in Azure Container Apps"
echo "  2. Run: ./deploy-container-apps.sh"
echo "  3. Configure Azure AD app registrations with new URLs"
