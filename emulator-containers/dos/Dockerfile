# arcAde DOS Emulator Dockerfile
# QEMU-based DOS emulation with NoVNC web interface

FROM debian:bookworm-slim

LABEL maintainer="arcAdE Team"
LABEL version="1.0.0"
LABEL description="MS-DOS 6.22 Emulator with NoVNC"

# Set environment variables
ENV DEBIAN_FRONTEND=noninteractive \
    LANG=C.UTF-8

# Install dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    qemu-system-x86 \
    qemu-utils \
    websockify \
    novnc \
    supervisor \
    procps \
    && rm -rf /var/lib/apt/lists/* \
    && apt-get clean

# Create non-root user for QEMU
RUN useradd --create-home --uid 1000 --shell /bin/bash qemu \
    && mkdir -p /opt/vm/images /var/log/supervisor /run/supervisor /var/run/supervisor \
    && chown -R qemu:qemu /opt/vm /var/log/supervisor /run/supervisor /var/run/supervisor

# Copy configuration files
COPY --chown=qemu:qemu supervisord.conf /etc/supervisor/conf.d/supervisord.conf
COPY --chown=qemu:qemu start-vm.sh /opt/vm/start-vm.sh
    && chown -R qemu:qemu /opt/vm /var/log/supervisor /run/supervisor

# Copy configuration files
COPY --chown=qemu:qemu supervisord.conf /etc/supervisor/conf.d/supervisord.conf
COPY --chown=qemu:qemu start-vm.sh /opt/vm/start-vm.sh

# Make startup script executable
RUN chmod +x /opt/vm/start-vm.sh

# Create health check script
COPY --chown=qemu:qemu healthcheck.sh /opt/vm/healthcheck.sh
RUN chmod +x /opt/vm/healthcheck.sh

# Expose VNC WebSocket port
EXPOSE 6080

# Switch to non-root user
USER qemu

# Set working directory
WORKDIR /opt/vm

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD /opt/vm/healthcheck.sh || exit 1

# Run supervisord
CMD ["/usr/bin/supervisord", "-c", "/etc/supervisor/conf.d/supervisord.conf", "-n"]
