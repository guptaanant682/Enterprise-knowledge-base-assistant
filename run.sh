#!/bin/bash

#############################################################################
# Enterprise Knowledge Assistant - Smart Run Script
# Handles port conflicts, resource cleanup, and ensures smooth startup
#############################################################################

set -e

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

# Logging
log_info() { echo -e "${BLUE}[INFO]${NC} $1"; }
log_success() { echo -e "${GREEN}[SUCCESS]${NC} $1"; }
log_warning() { echo -e "${YELLOW}[WARNING]${NC} $1"; }
log_error() { echo -e "${RED}[ERROR]${NC} $1"; }

# Print banner
echo ""
echo -e "${GREEN}╔════════════════════════════════════════════════════════════╗${NC}"
echo -e "${GREEN}║   Enterprise Knowledge Assistant - Smart Runner           ║${NC}"
echo -e "${GREEN}╚════════════════════════════════════════════════════════════╝${NC}"
echo ""

# Check if .env exists
if [ ! -f .env ]; then
    log_error ".env file not found! Run setup-all.sh first"
    exit 1
fi

# Function to kill process on port
kill_port() {
    local PORT=$1
    local NAME=$2
    log_info "Checking port $PORT ($NAME)..."
    
    if command -v lsof &> /dev/null; then
        PID=$(lsof -ti:$PORT 2>/dev/null || echo "")
        if [ ! -z "$PID" ]; then
            log_warning "Port $PORT is occupied by PID $PID. Terminating..."
            kill -9 $PID 2>/dev/null || sudo kill -9 $PID 2>/dev/null || true
            sleep 1
            log_success "Port $PORT freed"
        fi
    elif command -v netstat &> /dev/null; then
        PID=$(netstat -ano | grep ":$PORT" | awk '{print $5}' | head -1)
        if [ ! -z "$PID" ]; then
            log_warning "Port $PORT is occupied. Attempting to free..."
            taskkill //PID $PID //F 2>/dev/null || true
            sleep 1
        fi
    fi
}

# Free up all required ports
log_info "Freeing up required ports..."
kill_port 3000 "Frontend"
kill_port 8000 "Backend"
kill_port 5432 "PostgreSQL"
kill_port 6379 "Redis"
log_success "All ports are now available"

# Check Docker
if ! command -v docker &> /dev/null; then
    log_error "Docker is not installed! Please run setup-all.sh first"
    exit 1
fi

# Check if Docker daemon is running
if ! docker info &>/dev/null; then
    log_error "Docker daemon is not running!"
    log_info "Please start Docker Desktop and try again"
    exit 1
fi

# Stop existing containers
log_info "Stopping existing containers..."
docker-compose down 2>/dev/null || true

# Clean up Docker resources if needed
if [ "$1" == "--clean" ]; then
    log_info "Performing clean restart (removing volumes)..."
    docker-compose down -v
    
    # Remove uploaded files and ChromaDB
    log_warning "Cleaning uploaded files and vector database..."
    rm -rf backend/uploads/* 2>/dev/null || true
    rm -rf backend/chroma_db/* 2>/dev/null || true
    rm -rf backend/chroma_data/* 2>/dev/null || true
    
    log_success "Clean complete"
fi

# Check for updates in code (rebuild if needed)
REBUILD=""
if [ "$1" == "--rebuild" ] || [ "$1" == "--build" ]; then
    log_info "Forcing rebuild of Docker images..."
    REBUILD="--build"
fi

# Start services
log_info "Starting all services..."
if [ ! -z "$REBUILD" ]; then
    docker-compose up -d --build
else
    docker-compose up -d
fi

# Wait for services
log_info "Waiting for services to be healthy..."
sleep 5

# Check backend health
MAX_ATTEMPTS=30
ATTEMPT=0
log_info "Checking backend health..."
while [ $ATTEMPT -lt $MAX_ATTEMPTS ]; do
    if curl -s http://localhost:8000/health &>/dev/null; then
        log_success "✓ Backend is healthy"
        break
    fi
    ATTEMPT=$((ATTEMPT + 1))
    echo -n "."
    sleep 2
done
echo ""

if [ $ATTEMPT -eq $MAX_ATTEMPTS ]; then
    log_error "Backend failed to start!"
    log_info "Showing backend logs:"
    docker-compose logs --tail=50 backend
    exit 1
fi

# Check frontend
log_info "Checking frontend..."
ATTEMPT=0
while [ $ATTEMPT -lt $MAX_ATTEMPTS ]; do
    if curl -s http://localhost:3000 &>/dev/null; then
        log_success "✓ Frontend is ready"
        break
    fi
    ATTEMPT=$((ATTEMPT + 1))
    echo -n "."
    sleep 2
done
echo ""

if [ $ATTEMPT -eq $MAX_ATTEMPTS ]; then
    log_error "Frontend failed to start!"
    log_info "Showing frontend logs:"
    docker-compose logs --tail=50 frontend
    exit 1
fi

# Check PostgreSQL
log_info "Checking database..."
if docker-compose exec -T postgres pg_isready -U postgres &>/dev/null; then
    log_success "✓ PostgreSQL is ready"
else
    log_warning "PostgreSQL might not be fully ready yet"
fi

# Check Redis
log_info "Checking Redis..."
if docker-compose exec -T redis redis-cli ping &>/dev/null; then
    log_success "✓ Redis is ready"
else
    log_warning "Redis might not be fully ready yet"
fi

# Display status
echo ""
echo -e "${GREEN}════════════════════════════════════════════════════════════${NC}"
echo -e "${GREEN}  🚀 Application is Running Successfully! 🚀${NC}"
echo -e "${GREEN}════════════════════════════════════════════════════════════${NC}"
echo ""

# Show container status
docker-compose ps

echo ""
echo -e "${BLUE}📍 Access Points:${NC}"
echo -e "   🌐 Frontend:     ${GREEN}http://localhost:3000${NC}"
echo -e "   🔧 Backend API:  ${GREEN}http://localhost:8000${NC}"
echo -e "   📚 API Docs:     ${GREEN}http://localhost:8000/docs${NC}"
echo -e "   🗄️  Database:     ${GREEN}localhost:5432${NC}"
echo ""

echo -e "${BLUE}📊 Quick Commands:${NC}"
echo "   View all logs:        docker-compose logs -f"
echo "   View backend logs:    docker-compose logs -f backend"
echo "   View frontend logs:   docker-compose logs -f frontend"
echo "   Stop services:        docker-compose down"
echo "   Restart:              ./run.sh"
echo "   Clean restart:        ./run.sh --clean"
echo "   Rebuild:              ./run.sh --rebuild"
echo ""

echo -e "${BLUE}🔍 Health Check:${NC}"
echo "   Backend:  $(curl -s http://localhost:8000/health | python3 -m json.tool 2>/dev/null || echo 'Running')"
echo ""

log_success "Everything is ready! Open http://localhost:3000 in your browser 🎉"
