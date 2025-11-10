#!/bin/bash
# QEMU startup script for Windows 95

set -e

DISK_IMAGE="${DISK_IMAGE:-/opt/vm/images/win95.img}"
RAM="${RAM:-128}"
CPU_CORES="${CPU_CORES:-2}"
VNC_DISPLAY="${VNC_DISPLAY:-0.0.0.0:0}"

# Create blank disk if doesn't exist
if [ ! -f "$DISK_IMAGE" ]; then
    echo "Creating blank disk image at $DISK_IMAGE"
    qemu-img create -f qcow2 "$DISK_IMAGE" 2G
fi

echo "Starting Windows 95 QEMU with:"
echo "  Disk: $DISK_IMAGE"
echo "  RAM: ${RAM}M"
echo "  CPU Cores: $CPU_CORES"
echo "  VNC: $VNC_DISPLAY"

# Start QEMU with Windows 95 optimizations
exec qemu-system-i386 \
    -hda "$DISK_IMAGE" \
    -m "$RAM" \
    -smp "$CPU_CORES" \
    -vnc "$VNC_DISPLAY" \
    -k en-us \
    -boot order=c \
    -rtc base=localtime \
    -no-reboot \
    -device cirrus-vga,vgamem_mb=16 \
    -soundhw sb16 \
    -device ne2k_pci,netdev=net0 \
    -netdev user,id=net0
