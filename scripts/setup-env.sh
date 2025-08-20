#!/bin/bash
# Simple Environment Setup Script

set -e

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

echo_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

show_usage() {
    echo "Usage: $0 [docker|clean]"
    echo ""
    echo "Commands:"
    echo "  docker  - Create .env file for Docker Compose"
    echo "  clean   - Remove .env file"
    echo ""
    echo "For local development: Keep using your existing backend/.env.local and frontend/.env.local files!"
    echo "For Container Apps: See .env.container-apps-simple.template"
}

setup_docker() {
    echo_info "Setting up Docker Compose environment..."
    
    if [ ! -f ".env" ]; then
        echo_info "Creating .env file for Docker Compose..."
        echo "# Docker Compose Environment Variables" > .env
        echo "# Copy your backend/.env.local variables below:" >> .env
        echo "" >> .env
        
        if [ -f "backend/.env.local" ]; then
            echo "# === From backend/.env.local ===" >> .env
            cat backend/.env.local >> .env
            echo "" >> .env
        fi
        
        if [ -f "frontend/.env.local" ]; then
            echo "# === From frontend/.env.local ===" >> .env  
            cat frontend/.env.local >> .env
        fi
        
        echo_info "Created .env file with your existing configuration"
        echo_warn "You can now run: docker-compose -f docker-compose.dev.yml up --build"
    else
        echo_warn ".env already exists, skipping..."
    fi
}

clean_env() {
    echo_info "Cleaning up .env file..."
    
    if [ -f ".env" ]; then
        rm ".env"
        echo_info "Removed .env file"
    else
        echo_info "No .env file to remove"
    fi
}

# Main script logic
case "${1:-}" in
    "docker")
        setup_docker
        ;;
    "clean")
        clean_env
        ;;
    *)
        show_usage
        exit 1
        ;;
esac
