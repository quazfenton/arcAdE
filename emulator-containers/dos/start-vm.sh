#!/bin/bash
# QEMU startup script for DOS

set -e

DISK_IMAGE="${DISK_IMAGE:-/opt/vm/images/dos.img}"
RAM="${RAM:-32}"
CPU_CORES="${CPU_CORES:-1}"
VNC_DISPLAY="${VNC_DISPLAY:-0.0.0.0:0}"

# Check if disk image exists, if not create a blank one
if [ ! -f "$DISK_IMAGE" ]; then
    echo "Creating blank disk image at $DISK_IMAGE"
    qemu-img create -f qcow2 "$DISK_IMAGE" 512M
fi

echo "Starting QEMU with:"
echo "  Disk: $DISK_IMAGE"
echo "  RAM: ${RAM}M"
echo "  CPU Cores: $CPU_CORES"
echo "  VNC: $VNC_DISPLAY"

# Start QEMU
exec qemu-system-i386 \
    -hda "$DISK_IMAGE" \
    -m "$RAM" \
    -smp "$CPU_CORES" \
    -vnc "$VNC_DISPLAY" \
    -k en-us \
    -boot order=c \
    -rtc base=localtime \
    -no-reboot \
    -device cirrus-vga
