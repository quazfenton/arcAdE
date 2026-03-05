#!/bin/bash
# arcAdE Backup Script
# Comprehensive backup solution for VM images and configuration

set -euo pipefail

# ==============================================================================
# Configuration
# ==============================================================================
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
BACKUP_DIR="${PROJECT_DIR}/backups"
VM_IMAGES_DIR="${PROJECT_DIR}/vm_images"
CONFIG_DIR="${PROJECT_DIR}"

# Backup retention
DAILY_RETENTION=7
WEEKLY_RETENTION=4
MONTHLY_RETENTION=12

# S3 backup (optional)
AWS_BUCKET="${AWS_BUCKET:-}"
AWS_ACCESS_KEY_ID="${AWS_ACCESS_KEY_ID:-}"
AWS_SECRET_ACCESS_KEY="${AWS_SECRET_ACCESS_KEY:-}"
AWS_REGION="${AWS_REGION:-us-east-1}"

# ==============================================================================
# Colors for output
# ==============================================================================
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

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

create_backup_dir() {
    log_info "Creating backup directory: ${BACKUP_DIR}"
    mkdir -p "${BACKUP_DIR}/daily"
    mkdir -p "${BACKUP_DIR}/weekly"
    mkdir -p "${BACKUP_DIR}/monthly"
}

backup_vm_images() {
    local timestamp=$(date +%Y%m%d_%H%M%S)
    local backup_file="${BACKUP_DIR}/daily/vm_images_${timestamp}.tar.gz"
    
    log_info "Backing up VM images..."
    
    if [ ! -d "${VM_IMAGES_DIR}" ]; then
        log_warning "VM images directory does not exist: ${VM_IMAGES_DIR}"
        return 0
    fi
    
    # Count files to backup
    local file_count=$(find "${VM_IMAGES_DIR}" -type f 2>/dev/null | wc -l)
    log_info "Found ${file_count} files to backup"
    
    if [ "$file_count" -eq 0 ]; then
        log_warning "No VM image files found"
        return 0
    fi
    
    # Create backup
    tar -czf "${backup_file}" -C "$(dirname "${VM_IMAGES_DIR}")" "$(basename "${VM_IMAGES_DIR}")" 2>/dev/null || {
        log_warning "Backup completed with some warnings"
    }
    
    # Get backup size
    local backup_size=$(du -h "${backup_file}" | cut -f1)
    log_success "VM images backup created: ${backup_file} (${backup_size})"
    
    echo "${backup_file}"
}

backup_configuration() {
    local timestamp=$(date +%Y%m%d_%H%M%S)
    local backup_file="${BACKUP_DIR}/daily/config_${timestamp}.tar.gz"
    
    log_info "Backing up configuration..."
    
    # Create temporary directory for config files
    local temp_dir=$(mktemp -d)
    
    # Copy configuration files
    cp "${CONFIG_DIR}/docker-compose.yml" "${temp_dir}/" 2>/dev/null || true
    cp "${CONFIG_DIR}/docker-compose.prod.yml" "${temp_dir}/" 2>/dev/null || true
    cp "${CONFIG_DIR}/nginx.conf" "${temp_dir}/" 2>/dev/null || true
    cp -r "${CONFIG_DIR}/monitoring" "${temp_dir}/" 2>/dev/null || true
    
    # Copy .env.example files (not actual .env files for security)
    find "${CONFIG_DIR}" -name "*.env.example" -exec cp {} "${temp_dir}/" \; 2>/dev/null || true
    
    # Create backup
    tar -czf "${backup_file}" -C "${temp_dir}" . 2>/dev/null
    
    # Cleanup
    rm -rf "${temp_dir}"
    
    local backup_size=$(du -h "${backup_file}" | cut -f1)
    log_success "Configuration backup created: ${backup_file} (${backup_size})"
    
    echo "${backup_file}"
}

backup_database() {
    local timestamp=$(date +%Y%m%d_%H%M%S)
    local backup_file="${BACKUP_DIR}/daily/database_${timestamp}.sql.gz"
    
    log_info "Backing up database..."
    
    # Check if PostgreSQL is running
    if ! docker ps | grep -q arcade-postgres; then
        log_warning "PostgreSQL container not running, skipping database backup"
        return 0
    fi
    
    # Get database credentials from environment
    local postgres_user="${POSTGRES_USER:-arcade}"
    local postgres_db="${POSTGRES_DB:-arcade}"
    
    # Create backup
    docker exec arcade-postgres pg_dump -U "${postgres_user}" "${postgres_db}" | gzip > "${backup_file}"
    
    local backup_size=$(du -h "${backup_file}" | cut -f1)
    log_success "Database backup created: ${backup_file} (${backup_size})"
    
    echo "${backup_file}"
}

upload_to_s3() {
    local file="$1"
    local s3_path="$2"
    
    if [ -z "${AWS_BUCKET}" ]; then
        log_warning "AWS_BUCKET not set, skipping S3 upload"
        return 0
    fi
    
    log_info "Uploading to S3: s3://${AWS_BUCKET}/${s3_path}"
    
    aws s3 cp "${file}" "s3://${AWS_BUCKET}/${s3_path}" \
        --region "${AWS_REGION}" \
        --storage-class STANDARD_IA
    
    log_success "Uploaded to S3: s3://${AWS_BUCKET}/${s3_path}"
}

cleanup_old_backups() {
    log_info "Cleaning up old backups..."
    
    # Daily backups
    find "${BACKUP_DIR}/daily" -name "*.tar.gz" -mtime +${DAILY_RETENTION} -delete 2>/dev/null || true
    find "${BACKUP_DIR}/daily" -name "*.sql.gz" -mtime +${DAILY_RETENTION} -delete 2>/dev/null || true
    
    # Weekly backups
    find "${BACKUP_DIR}/weekly" -name "*.tar.gz" -mtime +$((WEEKLY_RETENTION * 7)) -delete 2>/dev/null || true
    
    # Monthly backups
    find "${BACKUP_DIR}/monthly" -name "*.tar.gz" -mtime +$((MONTHLY_RETENTION * 30)) -delete 2>/dev/null || true
    
    log_success "Cleanup completed"
}

rotate_weekly() {
    local day_of_week=$(date +%u)
    
    if [ "$day_of_week" -eq 7 ]; then  # Sunday
        log_info "Rotating weekly backup..."
        local week=$(date +%Y%m%d)
        
        # Copy latest daily to weekly
        local latest_daily=$(ls -t "${BACKUP_DIR}/daily"/vm_images_*.tar.gz 2>/dev/null | head -1)
        if [ -n "${latest_daily}" ]; then
            cp "${latest_daily}" "${BACKUP_DIR}/weekly/vm_images_weekly_${week}.tar.gz"
            log_success "Weekly backup created"
        fi
    fi
}

rotate_monthly() {
    local day_of_month=$(date +%d)
    
    if [ "$day_of_month" -eq "01" ]; then
        log_info "Rotating monthly backup..."
        local month=$(date +%Y%m)
        
        # Copy latest weekly to monthly
        local latest_weekly=$(ls -t "${BACKUP_DIR}/weekly"/vm_images_weekly_*.tar.gz 2>/dev/null | head -1)
        if [ -n "${latest_weekly}" ]; then
            cp "${latest_weekly}" "${BACKUP_DIR}/monthly/vm_images_monthly_${month}.tar.gz"
            log_success "Monthly backup created"
        fi
    fi
}

verify_backup() {
    local backup_file="$1"
    
    log_info "Verifying backup: ${backup_file}"
    
    if ! tar -tzf "${backup_file}" > /dev/null 2>&1; then
        log_error "Backup verification failed: ${backup_file}"
        return 1
    fi
    
    log_success "Backup verified: ${backup_file}"
    return 0
}

print_summary() {
    log_info "============================================"
    log_info "Backup Summary"
    log_info "============================================"
    
    # Count backups
    local daily_count=$(find "${BACKUP_DIR}/daily" -name "*.tar.gz" | wc -l)
    local weekly_count=$(find "${BACKUP_DIR}/weekly" -name "*.tar.gz" | wc -l)
    local monthly_count=$(find "${BACKUP_DIR}/monthly" -name "*.tar.gz" | wc -l)
    
    log_info "Daily backups: ${daily_count}"
    log_info "Weekly backups: ${weekly_count}"
    log_info "Monthly backups: ${monthly_count}"
    
    # Total size
    local total_size=$(du -sh "${BACKUP_DIR}" 2>/dev/null | cut -f1)
    log_info "Total backup size: ${total_size}"
    
    log_info "============================================"
}

# ==============================================================================
# Main
# ==============================================================================

main() {
    log_info "============================================"
    log_info "arcAdE Backup Script"
    log_info "Started: $(date)"
    log_info "============================================"
    
    # Create backup directory
    create_backup_dir
    
    # Perform backups
    backup_vm_images
    backup_configuration
    
    # Optional: backup database if running
    if [ "${BACKUP_DATABASE:-false}" = "true" ]; then
        backup_database
    fi
    
    # Verify latest backup
    local latest_backup=$(ls -t "${BACKUP_DIR}/daily"/vm_images_*.tar.gz 2>/dev/null | head -1)
    if [ -n "${latest_backup}" ]; then
        verify_backup "${latest_backup}"
    fi
    
    # Upload to S3 if configured
    if [ -n "${AWS_BUCKET}" ] && [ -n "${latest_backup}" ]; then
        local s3_path="daily/$(basename "${latest_backup}")"
        upload_to_s3 "${latest_backup}" "${s3_path}"
    fi
    
    # Rotate backups
    rotate_weekly
    rotate_monthly
    
    # Cleanup old backups
    cleanup_old_backups
    
    # Print summary
    print_summary
    
    log_info "============================================"
    log_success "Backup completed successfully"
    log_info "Finished: $(date)"
    log_info "============================================"
}

# Run main function
main "$@"
