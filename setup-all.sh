#!/bin/bash

#############################################################################
# Enterprise Knowledge Assistant - Complete Auto Setup Script
# This script handles EVERYTHING: dependencies, Docker, ports, and deployment
#############################################################################

set -e  # Exit on any error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Logging functions
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Print banner
print_banner() {
    echo ""
    echo -e "${BLUE}╔════════════════════════════════════════════════════════════╗${NC}"
    echo -e "${BLUE}║                                                            ║${NC}"
    echo -e "${BLUE}║     Enterprise Knowledge Assistant - Auto Setup            ║${NC}"
    echo -e "${BLUE}║     Automated Installation & Deployment                    ║${NC}"
    echo -e "${BLUE}║                                                            ║${NC}"
    echo -e "${BLUE}╚════════════════════════════════════════════════════════════╝${NC}"
    echo ""
}

# Check if running as root (not recommended)
check_root() {
    if [ "$EUID" -eq 0 ]; then 
        log_warning "Running as root. This is not recommended."
        read -p "Continue anyway? (y/n) " -n 1 -r
        echo
        if [[ ! $REPLY =~ ^[Yy]$ ]]; then
            exit 1
        fi
    fi
}

# Detect OS
detect_os() {
    log_info "Detecting operating system..."
    if [[ "$OSTYPE" == "linux-gnu"* ]]; then
        OS="linux"
        if [ -f /etc/debian_version ]; then
            DISTRO="debian"
            PKG_MANAGER="apt-get"
        elif [ -f /etc/redhat-release ]; then
            DISTRO="redhat"
            PKG_MANAGER="yum"
        elif [ -f /etc/arch-release ]; then
            DISTRO="arch"
            PKG_MANAGER="pacman"
        fi
    elif [[ "$OSTYPE" == "darwin"* ]]; then
        OS="macos"
        PKG_MANAGER="brew"
    elif [[ "$OSTYPE" == "msys" ]] || [[ "$OSTYPE" == "win32" ]]; then
        OS="windows"
        PKG_MANAGER="choco"
    else
        OS="unknown"
    fi
    log_success "Detected OS: $OS ($DISTRO)"
}

# Install Docker Desktop
install_docker_desktop() {
    log_info "Checking Docker Desktop installation..."
    
    if command -v docker &> /dev/null && docker --version | grep -q "Docker version"; then
        log_success "Docker Desktop is already installed: $(docker --version)"
        return 0
    fi
    
    log_warning "Docker Desktop not found. Installing..."
    
    if [ "$OS" == "linux" ]; then
        if [ "$DISTRO" == "debian" ]; then
            # Install Docker Engine on Linux
            log_info "Installing Docker Engine..."
            sudo apt-get update
            sudo apt-get install -y ca-certificates curl gnupg lsb-release
            sudo mkdir -p /etc/apt/keyrings
            curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
            echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu $(lsb_release -cs) stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null
            sudo apt-get update
            sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin
            sudo usermod -aG docker $USER
            log_success "Docker installed. You may need to logout and login again."
        fi
    elif [ "$OS" == "macos" ]; then
        log_info "Please download Docker Desktop from: https://www.docker.com/products/docker-desktop"
        log_error "Manual installation required for macOS"
        exit 1
    elif [ "$OS" == "windows" ]; then
        log_info "Please download Docker Desktop from: https://www.docker.com/products/docker-desktop"
        log_error "Manual installation required for Windows"
        exit 1
    fi
}

# Install Docker Compose
install_docker_compose() {
    log_info "Checking Docker Compose..."
    
    if command -v docker-compose &> /dev/null; then
        log_success "Docker Compose is already installed: $(docker-compose --version)"
        return 0
    fi
    
    # Check if it's installed as a Docker plugin
    if docker compose version &> /dev/null; then
        log_success "Docker Compose (plugin) is installed"
        # Create alias
        echo 'alias docker-compose="docker compose"' >> ~/.bashrc
        return 0
    fi
    
    log_warning "Docker Compose not found. Installing..."
    
    if [ "$OS" == "linux" ]; then
        sudo curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
        sudo chmod +x /usr/local/bin/docker-compose
        log_success "Docker Compose installed"
    fi
}

# Install Python
install_python() {
    log_info "Checking Python installation..."
    
    if command -v python3 &> /dev/null; then
        PYTHON_VERSION=$(python3 --version | cut -d' ' -f2)
        log_success "Python is already installed: $PYTHON_VERSION"
        
        # Check if version is 3.8+
        PYTHON_MAJOR=$(echo $PYTHON_VERSION | cut -d'.' -f1)
        PYTHON_MINOR=$(echo $PYTHON_VERSION | cut -d'.' -f2)
        
        if [ "$PYTHON_MAJOR" -ge 3 ] && [ "$PYTHON_MINOR" -ge 8 ]; then
            return 0
        else
            log_warning "Python version is too old. Need 3.8+. Installing newer version..."
        fi
    fi
    
    log_info "Installing Python 3..."
    
    if [ "$DISTRO" == "debian" ]; then
        sudo apt-get update
        sudo apt-get install -y python3 python3-pip python3-venv
    elif [ "$OS" == "macos" ]; then
        brew install python3
    fi
    
    log_success "Python installed: $(python3 --version)"
}

# Install Node.js
install_nodejs() {
    log_info "Checking Node.js installation..."
    
    if command -v node &> /dev/null; then
        NODE_VERSION=$(node --version)
        log_success "Node.js is already installed: $NODE_VERSION"
        
        # Check if version is 16+
        NODE_MAJOR=$(echo $NODE_VERSION | cut -d'v' -f2 | cut -d'.' -f1)
        
        if [ "$NODE_MAJOR" -ge 16 ]; then
            return 0
        else
            log_warning "Node.js version is too old. Need 16+. Installing newer version..."
        fi
    fi
    
    log_info "Installing Node.js..."
    
    if [ "$DISTRO" == "debian" ]; then
        curl -fsSL https://deb.nodesource.com/setup_18.x | sudo -E bash -
        sudo apt-get install -y nodejs
    elif [ "$OS" == "macos" ]; then
        brew install node
    fi
    
    log_success "Node.js installed: $(node --version)"
    log_success "npm installed: $(npm --version)"
}

# Kill processes on ports
kill_port() {
    local PORT=$1
    log_info "Checking if port $PORT is in use..."
    
    if [ "$OS" == "linux" ] || [ "$OS" == "macos" ]; then
        PID=$(lsof -ti:$PORT 2>/dev/null || echo "")
        if [ ! -z "$PID" ]; then
            log_warning "Port $PORT is in use by PID $PID. Killing process..."
            kill -9 $PID 2>/dev/null || sudo kill -9 $PID 2>/dev/null || true
            sleep 2
            log_success "Port $PORT is now free"
        else
            log_success "Port $PORT is free"
        fi
    fi
}

# Free up required ports
free_ports() {
    log_info "Freeing up required ports..."
    kill_port 3000  # Frontend
    kill_port 8000  # Backend
    kill_port 5432  # PostgreSQL
    kill_port 6379  # Redis
}

# Setup environment file
setup_env() {
    log_info "Setting up environment configuration..."
    
    if [ ! -f .env ]; then
        if [ -f .env.example ]; then
            cp .env.example .env
            log_success "Created .env from .env.example"
            
            # Generate SECRET_KEY
            SECRET_KEY=$(openssl rand -hex 32 2>/dev/null || python3 -c "import secrets; print(secrets.token_hex(32))")
            
            # Update .env with generated secret
            if [ "$OS" == "macos" ]; then
                sed -i '' "s/your-secret-key-here/$SECRET_KEY/" .env
            else
                sed -i "s/your-secret-key-here/$SECRET_KEY/" .env
            fi
            
            log_warning "⚠️  IMPORTANT: Edit .env file and add at least ONE AI API key:"
            log_warning "   - OPENAI_API_KEY=sk-..."
            log_warning "   - ANTHROPIC_API_KEY=sk-ant-..."
            log_warning "   - GROQ_API_KEY=gsk_... (FREE - recommended)"
            echo ""
            read -p "Press Enter when you've added at least one API key to .env..." dummy
        else
            log_error ".env.example not found!"
            exit 1
        fi
    else
        log_success ".env file already exists"
        
        # Check if API keys are configured
        if ! grep -q "OPENAI_API_KEY=sk-" .env && \
           ! grep -q "ANTHROPIC_API_KEY=sk-ant-" .env && \
           ! grep -q "GROQ_API_KEY=gsk_" .env && \
           ! grep -q "OPENROUTER_API_KEY=sk-or-" .env; then
            log_warning "⚠️  No AI API keys found in .env!"
            log_warning "Please add at least ONE API key to .env file"
            read -p "Press Enter when ready..." dummy
        fi
    fi
}

# Clean up old Docker containers and volumes
cleanup_docker() {
    log_info "Cleaning up old Docker containers..."
    
    # Stop existing containers
    docker-compose down -v 2>/dev/null || true
    
    # Remove dangling images
    docker image prune -f &>/dev/null || true
    
    log_success "Docker cleanup complete"
}

# Build and start Docker containers
start_docker() {
    log_info "Building and starting Docker containers..."
    log_info "This may take a few minutes on first run..."
    
    # Build and start
    docker-compose up -d --build
    
    log_success "Docker containers started"
}

# Wait for services to be ready
wait_for_services() {
    log_info "Waiting for services to be ready..."
    
    local MAX_ATTEMPTS=60
    local ATTEMPT=0
    
    # Wait for backend
    while [ $ATTEMPT -lt $MAX_ATTEMPTS ]; do
        if curl -s http://localhost:8000/health &>/dev/null; then
            log_success "Backend is ready"
            break
        fi
        ATTEMPT=$((ATTEMPT + 1))
        sleep 2
        echo -n "."
    done
    echo ""
    
    if [ $ATTEMPT -eq $MAX_ATTEMPTS ]; then
        log_error "Backend failed to start"
        docker-compose logs backend
        exit 1
    fi
    
    # Wait for frontend
    ATTEMPT=0
    while [ $ATTEMPT -lt $MAX_ATTEMPTS ]; do
        if curl -s http://localhost:3000 &>/dev/null; then
            log_success "Frontend is ready"
            break
        fi
        ATTEMPT=$((ATTEMPT + 1))
        sleep 2
        echo -n "."
    done
    echo ""
    
    if [ $ATTEMPT -eq $MAX_ATTEMPTS ]; then
        log_error "Frontend failed to start"
        docker-compose logs frontend
        exit 1
    fi
}

# Display status and info
show_status() {
    echo ""
    echo -e "${GREEN}╔════════════════════════════════════════════════════════════╗${NC}"
    echo -e "${GREEN}║                                                            ║${NC}"
    echo -e "${GREEN}║          🎉 Setup Complete! 🎉                             ║${NC}"
    echo -e "${GREEN}║                                                            ║${NC}"
    echo -e "${GREEN}╚════════════════════════════════════════════════════════════╝${NC}"
    echo ""
    echo -e "${BLUE}📊 Service Status:${NC}"
    docker-compose ps
    echo ""
    echo -e "${BLUE}🌐 Access your application:${NC}"
    echo -e "   Frontend:  ${GREEN}http://localhost:3000${NC}"
    echo -e "   Backend:   ${GREEN}http://localhost:8000${NC}"
    echo -e "   API Docs:  ${GREEN}http://localhost:8000/docs${NC}"
    echo ""
    echo -e "${BLUE}📝 Next Steps:${NC}"
    echo "   1. Open http://localhost:3000 in your browser"
    echo "   2. Register a new account (first user becomes admin)"
    echo "   3. Upload documents to the knowledge base"
    echo "   4. Start asking questions in the chat"
    echo ""
    echo -e "${BLUE}🔧 Useful Commands:${NC}"
    echo "   View logs:       docker-compose logs -f"
    echo "   Stop services:   docker-compose down"
    echo "   Restart:         ./run.sh"
    echo "   Full reset:      docker-compose down -v && ./setup-all.sh"
    echo ""
}

# Main execution
main() {
    print_banner
    
    log_info "Starting automated setup..."
    echo ""
    
    # System checks
    check_root
    detect_os
    
    # Install dependencies
    install_docker_desktop
    install_docker_compose
    install_python
    install_nodejs
    
    # Setup environment
    cd "$(dirname "$0")"
    setup_env
    
    # Clean up ports and Docker
    free_ports
    cleanup_docker
    
    # Start application
    start_docker
    wait_for_services
    
    # Show status
    show_status
    
    log_success "All done! Your Enterprise Knowledge Assistant is ready to use! 🚀"
}

# Run main function
main "$@"
