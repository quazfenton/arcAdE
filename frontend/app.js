/**
 * arcAdE Frontend Application
 * Production-ready implementation with validation, error handling, and retry logic
 */

// =============================================================================
// Configuration
// =============================================================================
const API_BASE_URL = window.location.origin + '/api';
const VNC_RECONNECT_ATTEMPTS = 3;
const VNC_RECONNECT_DELAY = 2000;
const API_TIMEOUT = 30000;

// State
let currentContainer = null;
let rfbConnection = null;
let authToken = null;
let refreshInterval = null;

// =============================================================================
// DOM Elements
// =============================================================================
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

// =============================================================================
// Validation Functions
// =============================================================================
function validateUserId(userId) {
    if (!userId || typeof userId !== 'string') {
        return { valid: false, message: 'User ID is required' };
    }
    
    const trimmed = userId.trim();
    
    if (trimmed.length < 3) {
        return { valid: false, message: 'User ID must be at least 3 characters' };
    }
    
    if (trimmed.length > 50) {
        return { valid: false, message: 'User ID must be less than 50 characters' };
    }
    
    if (!/^[a-zA-Z0-9_-]+$/.test(trimmed)) {
        return { valid: false, message: 'User ID must be alphanumeric (letters, numbers, underscore, hyphen)' };
    }
    
    return { valid: true, value: trimmed };
}

function validateRam(ram) {
    const value = parseInt(ram, 10);
    
    if (isNaN(value)) {
        return { valid: false, message: 'RAM must be a number' };
    }
    
    if (value < 16) {
        return { valid: false, message: 'RAM must be at least 16 MB' };
    }
    
    if (value > 4096) {
        return { valid: false, message: 'RAM must be less than 4096 MB' };
    }
    
    return { valid: true, value: value };
}

function validateCpuCores(cores) {
    const value = parseInt(cores, 10);
    
    if (isNaN(value)) {
        return { valid: false, message: 'CPU cores must be a number' };
    }
    
    if (value < 1) {
        return { valid: false, message: 'CPU cores must be at least 1' };
    }
    
    if (value > 8) {
        return { valid: false, message: 'CPU cores must be less than 8' };
    }
    
    return { valid: true, value: value };
}

function validateSnapshotName(name) {
    if (!name || typeof name !== 'string') {
        return { valid: false, message: 'Snapshot name is required' };
    }
    
    const trimmed = name.trim();
    
    if (trimmed.length < 1) {
        return { valid: false, message: 'Snapshot name cannot be empty' };
    }
    
    if (trimmed.length > 100) {
        return { valid: false, message: 'Snapshot name must be less than 100 characters' };
    }
    
    if (!/^[a-zA-Z0-9_-]+$/.test(trimmed)) {
        return { valid: false, message: 'Snapshot name must be alphanumeric' };
    }
    
    return { valid: true, value: trimmed };
}

// =============================================================================
// Utility Functions
// =============================================================================
function setButtonLoading(button, loading, text = '') {
    if (loading) {
        button.dataset.originalText = button.textContent;
        button.disabled = true;
        button.innerHTML = '<span class="spinner"></span> ' + (text || 'Loading...');
        button.classList.add('loading');
    } else {
        button.disabled = false;
        button.textContent = button.dataset.originalText || text;
        button.classList.remove('loading');
    }
}

function generateRequestId() {
    return 'req_' + Date.now() + '_' + Math.random().toString(36).substr(2, 9);
}

function getAuthToken() {
    return localStorage.getItem('arcade_auth_token');
}

function setAuthToken(token) {
    if (token) {
        localStorage.setItem('arcade_auth_token', token);
    } else {
        localStorage.removeItem('arcade_auth_token');
    }
}

// =============================================================================
// API Functions with Retry Logic
// =============================================================================
async function apiRequest(endpoint, options = {}) {
    const requestId = generateRequestId();
    const token = getAuthToken();
    
    const defaultOptions = {
        headers: {
            'Content-Type': 'application/json',
            'X-Request-ID': requestId,
            ...(token ? { 'Authorization': `Bearer ${token}` } : {})
        },
        timeout: API_TIMEOUT
    };
    
    const config = { ...defaultOptions, ...options };
    config.headers = { ...defaultOptions.headers, ...(options.headers || {}) };
    
    try {
        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), config.timeout);
        
        const response = await fetch(`${API_BASE_URL}${endpoint}`, {
            ...config,
            signal: controller.signal
        });
        
        clearTimeout(timeoutId);
        
        // Handle rate limiting
        if (response.status === 429) {
            const retryAfter = response.headers.get('Retry-After') || 60;
            throw new Error(`Rate limited. Please try again in ${retryAfter} seconds.`);
        }
        
        // Handle authentication errors
        if (response.status === 401) {
            setAuthToken(null);
            showStatus('Session expired. Please log in again.', 'error');
            throw new Error('Authentication required');
        }
        
        const data = await response.json();
        
        if (!response.ok) {
            throw new Error(data.detail || data.message || 'Request failed');
        }
        
        return data;
        
    } catch (error) {
        if (error.name === 'AbortError') {
            throw new Error('Request timeout. Please try again.');
        }
        throw error;
    }
}

async function apiRequestWithRetry(endpoint, options = {}, maxRetries = 3) {
    let lastError;
    
    for (let attempt = 1; attempt <= maxRetries; attempt++) {
        try {
            return await apiRequest(endpoint, options);
        } catch (error) {
            lastError = error;
            
            // Don't retry on client errors
            if (error.message.includes('Rate limited') || 
                error.message.includes('Authentication') ||
                error.message.includes('timeout')) {
                throw error;
            }
            
            // Wait before retry (exponential backoff)
            if (attempt < maxRetries) {
                const delay = Math.pow(2, attempt) * 1000;
                console.log(`Retry ${attempt}/${maxRetries} after ${delay}ms`);
                await new Promise(resolve => setTimeout(resolve, delay));
            }
        }
    }
    
    throw lastError;
}

// =============================================================================
// Event Listeners
// =============================================================================
launchBtn.addEventListener('click', launchVM);
stopBtn.addEventListener('click', stopVM);
snapshotBtn.addEventListener('click', createSnapshot);
refreshBtn.addEventListener('click', refreshContainers);
fullscreenBtn.addEventListener('click', toggleFullscreen);
keyboardBtn.addEventListener('click', toggleKeyboard);

// Keyboard shortcuts
document.addEventListener('keydown', (e) => {
    // Ctrl+L = Launch VM
    if (e.ctrlKey && e.key === 'l') {
        e.preventDefault();
        launchVM();
    }
    // Ctrl+S = Stop VM
    if (e.ctrlKey && e.key === 's' && currentContainer) {
        e.preventDefault();
        stopVM();
    }
    // Ctrl+R = Refresh
    if (e.ctrlKey && e.key === 'r') {
        e.preventDefault();
        refreshContainers();
    }
    // F11 = Fullscreen
    if (e.key === 'F11') {
        e.preventDefault();
        toggleFullscreen();
    }
});

// Global error handlers
window.addEventListener('error', (event) => {
    console.error('Global error:', event.error);
    showStatus('An unexpected error occurred. Please refresh the page.', 'error');
    event.preventDefault();
});

window.addEventListener('unhandledrejection', (event) => {
    console.error('Unhandled promise rejection:', event.reason);
    event.preventDefault();
});

// =============================================================================
// VM Management Functions
// =============================================================================
async function launchVM() {
    // Validate inputs
    const userIdValidation = validateUserId(userIdInput.value);
    if (!userIdValidation.valid) {
        showStatus(userIdValidation.message, 'error');
        userIdInput.focus();
        return;
    }
    
    const ramValidation = validateRam(ramSelect.value);
    if (!ramValidation.valid) {
        showStatus(ramValidation.message, 'error');
        return;
    }
    
    const cpuValidation = validateCpuCores(cpuSelect.value);
    if (!cpuValidation.valid) {
        showStatus(cpuValidation.message, 'error');
        return;
    }
    
    // Disable launch button
    setButtonLoading(launchBtn, true, 'Launching...');
    
    try {
        const data = await apiRequestWithRetry('/launch', {
            method: 'POST',
            body: JSON.stringify({
                os_type: osSelect.value,
                user_id: userIdValidation.value,
                ram: ramValidation.value,
                cpu_cores: cpuValidation.value
            })
        });
        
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
        
        // Connect to VNC after short delay
        setTimeout(() => connectToVNC(data.vnc_port), 2000);
        
        // Refresh container list
        refreshContainers();
        
    } catch (error) {
        console.error('Launch error:', error);
        showStatus(`❌ Launch failed: ${error.message}`, 'error');
    } finally {
        setButtonLoading(launchBtn, false);
    }
}

async function stopVM() {
    if (!currentContainer) {
        showStatus('No active VM to stop', 'error');
        return;
    }
    
    setButtonLoading(stopBtn, true, 'Stopping...');
    
    try {
        await apiRequestWithRetry(`/stop/${currentContainer.container_id}`, {
            method: 'POST'
        });
        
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
        setButtonLoading(stopBtn, false);
        if (!currentContainer) stopBtn.disabled = true;
    }
}

async function createSnapshot() {
    if (!currentContainer) {
        showStatus('No active VM for snapshot', 'error');
        return;
    }
    
    const snapshotName = prompt('Enter snapshot name:', `snapshot_${Date.now()}`);
    if (!snapshotName) return;
    
    const validation = validateSnapshotName(snapshotName);
    if (!validation.valid) {
        showStatus(validation.message, 'error');
        return;
    }
    
    setButtonLoading(snapshotBtn, true, 'Creating...');
    
    try {
        await apiRequestWithRetry(`/snapshot/${currentContainer.container_id}`, {
            method: 'POST',
            body: JSON.stringify({
                snapshot_name: validation.value
            })
        });
        
        showStatus(`✅ Snapshot "${validation.value}" created successfully`, 'success');
        
    } catch (error) {
        console.error('Snapshot error:', error);
        showStatus(`❌ Snapshot failed: ${error.message}`, 'error');
    } finally {
        setButtonLoading(snapshotBtn, false);
    }
}

// =============================================================================
// Container List Functions
// =============================================================================
async function refreshContainers() {
    setButtonLoading(refreshBtn, true, 'Refreshing...');
    
    try {
        const data = await apiRequestWithRetry('/list');
        
        if (!data.containers || data.containers.length === 0) {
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
    } finally {
        setButtonLoading(refreshBtn, false);
    }
}

async function stopContainerById(containerId) {
    setButtonLoading(refreshBtn, true, 'Stopping...');
    
    try {
        await apiRequestWithRetry(`/stop/${containerId}`, {
            method: 'POST'
        });
        
        showStatus('✅ Container stopped', 'success');
        refreshContainers();
        
    } catch (error) {
        console.error('Stop error:', error);
        showStatus(`❌ Stop failed: ${error.message}`, 'error');
    } finally {
        setButtonLoading(refreshBtn, false);
    }
}

// =============================================================================
// VNC Connection Functions
// =============================================================================
async function connectToVNC(port, attempt = 1) {
    try {
        // Clear previous connection
        if (rfbConnection) {
            rfbConnection.disconnect();
            rfbConnection = null;
        }
        
        // Clear container
        vncContainer.innerHTML = '';
        
        // Create RFB connection
        const vncUrl = `ws://${window.location.hostname}:${port}`;
        
        console.log(`Connecting to VNC: ${vncUrl} (attempt ${attempt}/${VNC_RECONNECT_ATTEMPTS})`);
        
        rfbConnection = new RFB(vncContainer, vncUrl, {
            credentials: { password: '' },
            shared: true,
            wsProtocols: ['binary']
        });
        
        // Event handlers
        rfbConnection.addEventListener('connect', () => {
            console.log('VNC connected');
            connectionStatus.textContent = 'Connected';
            connectionStatus.className = 'connected';
            showStatus('✅ VNC connected successfully', 'success');
        });
        
        rfbConnection.addEventListener('disconnect', (e) => {
            console.log('VNC disconnected');
            connectionStatus.textContent = 'Disconnected';
            connectionStatus.className = 'disconnected';
            
            // Auto-reconnect if not manually stopped
            if (currentContainer && attempt < VNC_RECONNECT_ATTEMPTS) {
                console.log(`Attempting reconnect (${attempt + 1}/${VNC_RECONNECT_ATTEMPTS})`);
                setTimeout(() => connectToVNC(port, attempt + 1), VNC_RECONNECT_DELAY);
            }
        });
        
        rfbConnection.addEventListener('credentialsrequired', () => {
            console.log('VNC credentials required');
            const password = prompt('VNC Password:');
            if (password) {
                rfbConnection.sendCredentials({ password: password });
            } else {
                showStatus('Password required for VNC connection', 'error');
            }
        });
        
        // Scale viewport to fit
        rfbConnection.scaleViewport = true;
        rfbConnection.resizeSession = true;
        
    } catch (error) {
        console.error('VNC connection error:', error);
        
        if (attempt < VNC_RECONNECT_ATTEMPTS) {
            console.log(`Connection failed, retrying (${attempt + 1}/${VNC_RECONNECT_ATTEMPTS})`);
            setTimeout(() => connectToVNC(port, attempt + 1), VNC_RECONNECT_DELAY);
        } else {
            showStatus(`❌ VNC connection failed after ${VNC_RECONNECT_ATTEMPTS} attempts: ${error.message}`, 'error');
            connectionStatus.textContent = 'Connection failed';
            connectionStatus.className = 'disconnected';
        }
    }
}

// =============================================================================
// UI Functions
// =============================================================================
function toggleFullscreen() {
    if (!document.fullscreenElement) {
        vncContainer.requestFullscreen().then(() => {
            fullscreenBtn.textContent = '⛶ Exit Fullscreen';
        }).catch(err => {
            console.error('Fullscreen error:', err);
            showStatus('Fullscreen not supported', 'error');
        });
    } else {
        document.exitFullscreen().catch(err => {
            console.error('Exit fullscreen error:', err);
        });
        fullscreenBtn.textContent = '⛶ Fullscreen';
    }
}

function toggleKeyboard() {
    showStatus('Virtual keyboard feature coming soon!', 'info');
}

function escapeHtml(value) {
    return String(value)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}

function showStatus(message, type = 'info') {
    const className = `status-${type}`;
    statusInfo.innerHTML = `<p class="${className}">${escapeHtml(message)}</p>`;
    // Auto-clear success messages after 5 seconds
    if (type === 'success') {
        setTimeout(() => {
            if (statusInfo.innerHTML.includes(message)) {
                statusInfo.innerHTML = '';
            }
        }, 5000);
    }
}

// =============================================================================
// Initialization
// =============================================================================
document.addEventListener('DOMContentLoaded', () => {
    console.log('arcAdE frontend initialized');
    
    // Restore session from localStorage
    const savedContainer = localStorage.getItem('arcade_current_container');
    if (savedContainer) {
        try {
            currentContainer = JSON.parse(savedContainer);
            console.log('Restored container from session:', currentContainer.container_id);
            
            // Reconnect to VNC
            if (currentContainer.vnc_port) {
                setTimeout(() => connectToVNC(currentContainer.vnc_port), 1000);
            }
            stopBtn.disabled = false;
            snapshotBtn.disabled = false;
            fullscreenBtn.disabled = false;
            keyboardBtn.disabled = false;
        } catch (e) {
            console.error('Failed to restore session:', e);
            localStorage.removeItem('arcade_current_container');
        }
    }

    // Initial container list refresh
    refreshContainers();

    // Auto-refresh containers every 30 seconds
    refreshInterval = setInterval(refreshContainers, 30000);
});

// Save current container to localStorage when it changes
let _currentContainer = null;
Object.defineProperty(window, 'currentContainer', {
    get: function() {
        return _currentContainer;
    },
    set: function(value) {
        _currentContainer = value;
        if (value) {
            localStorage.setItem('arcade_current_container', JSON.stringify(value));
        } else {
            localStorage.removeItem('arcade_current_container');
        }
    }
});
Object.defineProperty(window, 'currentContainer', {
    get: function() {
        return window._currentContainer;
    },
    set: function(value) {
        window._currentContainer = value;
        if (value) {
            localStorage.setItem('arcade_current_container', JSON.stringify(value));
        } else {
            localStorage.removeItem('arcade_current_container');
        }
    }
});

// Cleanup on page unload
window.addEventListener('beforeunload', () => {
    if (refreshInterval) {
        clearInterval(refreshInterval);
    }
});
