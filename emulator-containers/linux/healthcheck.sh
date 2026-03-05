#!/bin/bash
# Health check script for Linux emulator container

set -e

# Check if QEMU process is running
if ! pgrep -x "qemu-system-i386" > /dev/null; then
    echo "ERROR: QEMU process not running"
    exit 1
fi

# Check if websockify is running
if ! pgrep -x "websockify" > /dev/null; then
    echo "ERROR: Websockify process not running"
    exit 1
fi

# Check if port 6080 is listening (fallback to netstat if ss is not available)
if command -v ss > /dev/null; then
    if ! ss -tln | grep -q ":6080"; then
        echo "ERROR: Port 6080 not listening"
        exit 1
    fi
elif command -v netstat > /dev/null; then
    if ! netstat -tln | grep -q ":6080"; then
        echo "ERROR: Port 6080 not listening"
        exit 1
    fi
else
    echo "ERROR: Neither ss nor netstat available to check port 6080"
    exit 1
fi

# Check disk image exists
fi

# Check disk image exists
if [ -n "$DISK_IMAGE" ] && [ ! -f "$DISK_IMAGE" ]; then
    echo "WARNING: Disk image not found at $DISK_IMAGE"
fi

echo "OK: All health checks passed"
exit 0
