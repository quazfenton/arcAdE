/**
 * arcAdE Frontend Application
 * Manages VM launching, NoVNC connections, and UI interactions
 */

// Configuration
const API_BASE_URL = 'http://localhost:8000';
let currentContainer = null;
let rfbConnection = null;

// DOM Elements
const launchBtn = document.getElementById('launch-btn');
const stopBtn = document.getElementById('stop-btn');
const snapshotBtn = document.getElementById('snapshot-btn');
const refreshBtn = document.getElementById('refresh-btn');
const fullscreenBtn = document.getElementById('fullscreen-btn');
const keyboardBtn = document.getElementById('keyboard-btn');

const osSelect = document.getElementById('os-select');
const userIdInput = document.getElementById('user-id');
const ramSelect = document.getElementById('ram-select');
const cpuSelect = document.getElementById('cpu-select');

const statusInfo = document.getElementById('status-info');
const containersList = document.getElementById('containers-list');
const vncContainer = document.getElementById('vnc-container');
const connectionStatus = document.getElementById('connection-status');

// Event Listeners
launchBtn.addEventListener('click', launchVM);
stopBtn.addEventListener('click', stopVM);
snapshotBtn.addEventListener('click', createSnapshot);
refreshBtn.addEventListener('click', refreshContainers);
fullscreenBtn.addEventListener('click', toggleFullscreen);
keyboardBtn.addEventListener('click', toggleKeyboard);

// Initialize on load
document.addEventListener('DOMContentLoaded', () => {
    console.log('arcAdE frontend initialized');
    refreshContainers();
});

/**
 * Launch a new VM container
 */
async function launchVM() {
    const osType = osSelect.value;
    const userId = userIdInput.value.trim();
    const ram = parseInt(ramSelect.value);
    const cpuCores = parseInt(cpuSelect.value);

    if (!userId) {
        showStatus('Please enter a User ID', 'error');
        return;
    }

    // Disable launch button
    launchBtn.disabled = true;
    launchBtn.innerHTML = '<span class="spinner"></span> Launching...';

    try {
        const response = await fetch(`${API_BASE_URL}/launch`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                os_type: osType,
                user_id: userId,
                ram: ram,
                cpu_cores: cpuCores
            })
        });

        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || 'Launch failed');
        }

        const data = await response.json();
        currentContainer = data;

        showStatus(`
            <strong>✅ VM Launched Successfully!</strong><br>
            Container ID: ${data.container_id.substring(0, 12)}<br>
            OS: ${data.os_type}<br>
            RAM: ${data.ram_mb} MB<br>
            CPU: ${data.cpu_cores} cores<br>
            VNC Port: ${data.vnc_port}
        `, 'success');

        // Enable control buttons
        stopBtn.disabled = false;
        snapshotBtn.disabled = false;
        fullscreenBtn.disabled = false;
        keyboardBtn.disabled = false;

        // Connect to VNC
        setTimeout(() => connectToVNC(data.vnc_port), 2000);

        // Refresh container list
        refreshContainers();

    } catch (error) {
        console.error('Launch error:', error);
        showStatus(`❌ Launch failed: ${error.message}`, 'error');
    } finally {
        launchBtn.disabled = false;
        launchBtn.innerHTML = '🚀 Launch VM';
    }
}

/**
 * Stop the current VM
 */
async function stopVM() {
    if (!currentContainer) {
        showStatus('No active VM to stop', 'error');
        return;
    }

    stopBtn.disabled = true;
    stopBtn.innerHTML = '<span class="spinner"></span> Stopping...';

    try {
        const response = await fetch(`${API_BASE_URL}/stop/${currentContainer.container_id}`, {
            method: 'POST'
        });

        if (!response.ok) {
            throw new Error('Stop failed');
        }

        // Disconnect VNC
        if (rfbConnection) {
            rfbConnection.disconnect();
            rfbConnection = null;
        }

        showStatus('✅ VM stopped successfully', 'success');
        
        // Reset UI
        currentContainer = null;
        stopBtn.disabled = true;
        snapshotBtn.disabled = true;
        fullscreenBtn.disabled = true;
        keyboardBtn.disabled = true;
        
        connectionStatus.textContent = 'Not connected';
        connectionStatus.className = 'disconnected';
        
        vncContainer.innerHTML = '<div class="vnc-placeholder"><p>🖥️ Launch a VM to start emulation</p></div>';

        refreshContainers();

    } catch (error) {
        console.error('Stop error:', error);
        showStatus(`❌ Stop failed: ${error.message}`, 'error');
    } finally {
        stopBtn.disabled = false;
        stopBtn.innerHTML = '⏹️ Stop VM';
    }
}

/**
 * Create a snapshot of the current VM
 */
async function createSnapshot() {
    if (!currentContainer) {
        showStatus('No active VM for snapshot', 'error');
        return;
    }

    const snapshotName = prompt('Enter snapshot name:', `snapshot_${Date.now()}`);
    if (!snapshotName) return;

    snapshotBtn.disabled = true;

    try {
        const response = await fetch(`${API_BASE_URL}/snapshot/${currentContainer.container_id}`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                snapshot_name: snapshotName
            })
        });

        if (!response.ok) {
            throw new Error('Snapshot creation failed');
        }

        showStatus(`✅ Snapshot "${snapshotName}" created successfully`, 'success');

    } catch (error) {
        console.error('Snapshot error:', error);
        showStatus(`❌ Snapshot failed: ${error.message}`, 'error');
    } finally {
        snapshotBtn.disabled = false;
    }
}

/**
 * Refresh the list of active containers
 */
async function refreshContainers() {
    try {
        const response = await fetch(`${API_BASE_URL}/list`);
        
        if (!response.ok) {
            throw new Error('Failed to fetch containers');
        }

        const data = await response.json();
        
        if (data.containers.length === 0) {
            containersList.innerHTML = '<p>No active containers</p>';
            return;
        }

        containersList.innerHTML = data.containers.map(container => `
            <div class="container-item">
                <div class="info">
                    <p><strong>OS:</strong> ${container.os_type}</p>
                    <p><strong>User:</strong> ${container.user_id}</p>
                    <p><strong>ID:</strong> ${container.container_id.substring(0, 12)}</p>
                    <p><strong>Port:</strong> ${container.vnc_port}</p>
                    <p><strong>Uptime:</strong> ${Math.floor(container.uptime_seconds / 60)} minutes</p>
                </div>
                <div class="actions">
                    <button class="btn btn-danger btn-sm" onclick="stopContainerById('${container.container_id}')">
                        Stop
                    </button>
                </div>
            </div>
        `).join('');

    } catch (error) {
        console.error('Refresh error:', error);
        containersList.innerHTML = '<p>❌ Failed to load containers</p>';
    }
}

/**
 * Stop a container by ID
 */
async function stopContainerById(containerId) {
    try {
        const response = await fetch(`${API_BASE_URL}/stop/${containerId}`, {
            method: 'POST'
        });

        if (!response.ok) {
            throw new Error('Stop failed');
        }

        showStatus('✅ Container stopped', 'success');
        refreshContainers();

    } catch (error) {
        console.error('Stop error:', error);
        showStatus(`❌ Stop failed: ${error.message}`, 'error');
    }
}

/**
 * Connect to VNC server
 */
function connectToVNC(port) {
    try {
        // Clear previous connection
        if (rfbConnection) {
            rfbConnection.disconnect();
        }

        // Clear container
        vncContainer.innerHTML = '';

        // Create RFB connection
        const vncUrl = `ws://${window.location.hostname}:${port}`;
        
        console.log('Connecting to VNC:', vncUrl);
        
        rfbConnection = new RFB(vncContainer, vncUrl, {
            credentials: { password: '' }
        });

        // Event handlers
        rfbConnection.addEventListener('connect', () => {
            console.log('VNC connected');
            connectionStatus.textContent = 'Connected';
            connectionStatus.className = 'connected';
            showStatus('✅ VNC connected successfully', 'success');
        });

        rfbConnection.addEventListener('disconnect', () => {
            console.log('VNC disconnected');
            connectionStatus.textContent = 'Disconnected';
            connectionStatus.className = 'disconnected';
        });

        rfbConnection.addEventListener('credentialsrequired', () => {
            console.log('VNC credentials required');
            const password = prompt('VNC Password:');
            rfbConnection.sendCredentials({ password: password });
        });

        // Scale viewport to fit
        rfbConnection.scaleViewport = true;
        rfbConnection.resizeSession = true;

    } catch (error) {
        console.error('VNC connection error:', error);
        showStatus(`❌ VNC connection failed: ${error.message}`, 'error');
        connectionStatus.textContent = 'Connection failed';
        connectionStatus.className = 'disconnected';
    }
}

/**
 * Toggle fullscreen mode
 */
function toggleFullscreen() {
    if (!document.fullscreenElement) {
        vncContainer.requestFullscreen();
        fullscreenBtn.textContent = '⛶ Exit Fullscreen';
    } else {
        document.exitFullscreen();
        fullscreenBtn.textContent = '⛶ Fullscreen';
    }
}

/**
 * Toggle virtual keyboard (placeholder)
 */
function toggleKeyboard() {
    alert('Virtual keyboard feature coming soon!');
}

/**
 * Show status message
 */
function showStatus(message, type = 'info') {
    statusInfo.innerHTML = `<p class="status-${type}">${message}</p>`;
}

// Auto-refresh containers every 30 seconds
setInterval(refreshContainers, 30000);
