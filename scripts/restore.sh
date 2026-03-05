#!/bin/bash
# arcAdE Disaster Recovery Script
# Restore from backup and recover the system

set -e

# ==============================================================================
# Configuration
# ==============================================================================
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
BACKUP_DIR="${PROJECT_DIR}/backups"
VM_IMAGES_DIR="${PROJECT_DIR}/vm_images"

# ==============================================================================
# Colors for output
# ==============================================================================
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

# ==============================================================================
# Logging
# ==============================================================================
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

# ==============================================================================
# Functions
# ==============================================================================

list_backups() {
    log_info "Available backups:"
    echo ""
    echo "Daily backups:"
    ls -lh "${BACKUP_DIR}/daily"/*.tar.gz 2>/dev/null || echo "  None found"
    echo ""
    echo "Weekly backups:"
    ls -lh "${BACKUP_DIR}/weekly"/*.tar.gz 2>/dev/null || echo "  None found"
    echo ""
    echo "Monthly backups:"
    ls -lh "${BACKUP_DIR}/monthly"/*.tar.gz 2>/dev/null || echo "  None found"
}

select_backup() {
    log_info "Select a backup to restore from:" >&2
    echo "" >&2
    
    local backups=()
    local i=1
    
    while IFS= read -r file; do
        backups+=("$file")
        echo "  $i) $(basename "$file")" >&2
        ((i++))
    done < <(ls -t "${BACKUP_DIR}/daily"/*.tar.gz "${BACKUP_DIR}/weekly"/*.tar.gz "${BACKUP_DIR}/monthly"/*.tar.gz 2>/dev/null)
    
    if [ ${`#backups`[@]} -eq 0 ]; then
        log_error "No backups found"
        exit 1
    fi
    
    echo "" >&2
    read -r -p "Enter backup number: " choice
    
    if ! [[ "$choice" =~ ^[0-9]+$ ]] || (( choice < 1 || choice > ${`#backups`[@]} )); then
        log_error "Invalid selection"
        exit 1
    fi
    
    printf '%s\n' "${backups[$((choice-1))]}"
}
    if [ "$choice" -lt 1 ] || [ "$choice" -gt "${#backups[@]}" ]; then
        log_error "Invalid selection"
        exit 1
    fi
    
    echo "${backups[$((choice-1))]}"
}

stop_services() {
    log_info "Stopping arcAdE services..."
    
    if docker ps | grep -q arcade; then
        docker-compose -p arcade down
        log_success "Services stopped"
    else
        log_warning "No running services found"
    fi
}

restore_vm_images() {
    local backup_file="$1"
    
    log_info "Restoring VM images from: ${backup_file}"
    
    # Create backup of current state
    if [ -d "${VM_IMAGES_DIR}" ] && [ "$(ls -A ${VM_IMAGES_DIR} 2>/dev/null)" ]; then
        local timestamp=$(date +%Y%m%d_%H%M%S)
        local current_backup="${BACKUP_DIR}/pre_restore_${timestamp}.tar.gz"
        
        log_info "Creating backup of current state: ${current_backup}"
        tar -czf "${current_backup}" -C "$(dirname "${VM_IMAGES_DIR}")" "$(basename "${VM_IMAGES_DIR}")" 2>/dev/null || true
    fi
    
    # Remove current VM images
    log_info "Removing current VM images..."
    rm -rf "${VM_IMAGES_DIR}"
    mkdir -p "${VM_IMAGES_DIR}"
    
    # Extract backup
    log_info "Extracting backup..."
    tar -xzf "${backup_file}" -C "$(dirname "${VM_IMAGES_DIR}")"
    
    log_success "VM images restored"
}

verify_restoration() {
    log_info "Verifying restoration..."
    
    local image_count=$(find "${VM_IMAGES_DIR}" -name "*.img" 2>/dev/null | wc -l)
    log_info "Found ${image_count} disk images"
    
    # Verify each image
    local valid=0
    local invalid=0
    
    while IFS= read -r img; do
        if qemu-img check "${img}" > /dev/null 2>&1; then
            ((valid++))
        else
            ((invalid++))
            log_warning "Invalid image: ${img}"
        fi
    done < <(find "${VM_IMAGES_DIR}" -name "*.img" 2>/dev/null)
    
    log_info "Valid images: ${valid}"
    log_info "Invalid images: ${invalid}"
    
    if [ "${invalid}" -gt 0 ]; then
        log_warning "Some images are corrupted"
        return 1
    fi

    return 0
}

start_services() {
    log_info "Starting arcAdE services..."

    docker-compose -p arcade up -d

    # Wait for services to be healthy
    log_info "Waiting for services to be healthy..."
    sleep 30

    # Check health
    if curl -f http://localhost:8000/health > /dev/null 2>&1; then
        log_success "Services started and healthy"
        return 0
    else
        log_error "Services started but health check failed"
        return 1
    fi
}

restore_database() {
    local backup_file="$1"
    fi
}

restore_database() {
    local backup_file="$1"
    
    log_info "Restoring database from: ${backup_file}"
    
    if [ ! -f "${backup_file}" ]; then
        log_error "Database backup not found: ${backup_file}"
        return 1
    fi
    
    # Get database credentials
    local postgres_user="${POSTGRES_USER:-arcade}"
    local postgres_db="${POSTGRES_DB:-arcade}"
    
    # Restore
    gunzip -c "${backup_file}" | docker exec -i arcade-postgres psql -U "${postgres_user}" "${postgres_db}"
    
    log_success "Database restored"
}
# ==============================================================================
# Main
# ==============================================================================

main() {
    local action="${1:-interactive}"

    log_info "============================================"
    log_info "arcAdE Disaster Recovery Script"
    log_info "============================================"

    case "${action}" in
        list)
            list_backups
            ;;
        restore)
            local backup_file="$2"

            if [ -z "${backup_file}" ]; then
                backup_file=$(select_backup 2>/dev/null)
            fi

            if [ ! -f "${backup_file}" ]; then
                log_error "Backup file not found: ${backup_file}"
                exit 1
            fi
            
            if [ ! -f "${backup_file}" ]; then
                log_error "Backup file not found: ${backup_file}"
                exit 1
            fi
            
            echo ""
            log_warning "This will restore from: $(basename "${backup_file}")"
            read -p "Are you sure? (yes/no): " confirm
            
            if [ "${confirm}" != "yes" ]; then
                log_info "Restore cancelled"
                exit 0
            fi
            
            stop_services
            restore_vm_images "${backup_file}"
            
            if verify_restoration; then
                start_services
                log_success "Restoration completed successfully"
            else
                log_error "Restoration verification failed"
                exit 1
            fi
            ;;
        interactive)
            list_backups
            echo ""
            
            local backup_file=$(select_backup)
            
            echo ""
            log_warning "This will restore from: $(basename "${backup_file}")"
            read -p "Are you sure? (yes/no): " confirm
            
            if [ "${confirm}" != "yes" ]; then
                log_info "Restore cancelled"
                exit 0
            fi
            
            stop_services
            restore_vm_images "${backup_file}"
            
            if verify_restoration; then
                start_services
                log_success "Restoration completed successfully"
            else
                log_error "Restoration verification failed"
                exit 1
            fi
            ;;
        *)
            echo "Usage: $0 {list|restore [backup_file]|interactive}"
            echo ""
            echo "Commands:"
            echo "  list              - List available backups"
            echo "  restore [file]    - Restore from specified backup"
            echo "  interactive       - Interactive restore mode"
            exit 1
            ;;
    esac
}

main "$@"
