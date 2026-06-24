let map;
let markerGroup;
let pathLine;
let activeNodeId = null;
let viewer = null;
let allNodes = [];
let pollInterval = null;

// Initialize the dashboard
document.addEventListener('DOMContentLoaded', () => {
    initMap();
    fetchNodes();
    
    // Refresh button listener
    document.getElementById('btn-refresh').addEventListener('click', () => {
        fetchNodes();
    });

    // Collapsible drawer logic
    const rawHeader = document.querySelector('.raw-header');
    const rawPanel = document.querySelector('.raw-images-panel');
    rawHeader.addEventListener('click', () => {
        rawHeader.classList.toggle('expanded');
        rawPanel.classList.toggle('expanded');
    });
});

// Initialize Leaflet Map using L.CRS.Simple for arbitrary 2D Cartesian coordinates
function initMap() {
    map = L.map('map-container', {
        crs: L.CRS.Simple,
        minZoom: -3,
        maxZoom: 5,
        zoomControl: true,
        attributionControl: false
    });

    // Set map view to origin (0, 0)
    map.setView([0, 0], 1);

    // Grid layer simulation - Draw standard Cartesian grid lines
    drawCartesianGrid();

    markerGroup = L.layerGroup().addTo(map);
    pathLine = L.polyline([], {
        color: '#64748b',
        weight: 2,
        opacity: 0.5,
        dashArray: '4, 8',
        lineCap: 'round'
    }).addTo(map);

    // Track mouse coordinate movement
    const coordsDisplay = document.getElementById('map-coords-display');
    map.on('mousemove', (e) => {
        const x = e.latlng.lng.toFixed(2);
        const y = e.latlng.lat.toFixed(2);
        coordsDisplay.textContent = `Cursor: X: ${x}, Y: ${y}`;
    });
}

// Simple grid visualizer for custom Cartesian map
function drawCartesianGrid() {
    const gridColor = 'rgba(255, 255, 255, 0.03)';
    const axisColor = 'rgba(255, 255, 255, 0.15)';
    
    // Draw Grid lines from -500 to 500
    for (let i = -500; i <= 500; i += 50) {
        if (i === 0) continue; // Draw main axes later
        // Horizontal lines
        L.polyline([[i, -500], [i, 500]], { color: gridColor, weight: 1, interactive: false }).addTo(map);
        // Vertical lines
        L.polyline([[-500, i], [500, i]], { color: gridColor, weight: 1, interactive: false }).addTo(map);
    }
    
    // Main Axis (X-axis and Y-axis)
    L.polyline([[0, -500], [0, 500]], { color: axisColor, weight: 1.5, interactive: false }).addTo(map);
    L.polyline([[-500, 0], [500, 0]], { color: axisColor, weight: 1.5, interactive: false }).addTo(map);
}

// Fetch all waypoints from FastAPI backend
async function fetchNodes() {
    try {
        const response = await fetch('/api/nodes');
        const data = await response.json();
        allNodes = data.nodes;
        
        updateStats();
        renderMapElements();
        renderSidebarList();
        
        // Start or stop polling based on node statuses
        checkPollingNecessity();
        
    } catch (error) {
        console.error("Error fetching nodes:", error);
    }
}

// Update top navbar stats
function updateStats() {
    const count = allNodes.length;
    document.getElementById('processed-count').textContent = `${count} Waypoint${count !== 1 ? 's' : ''} Collected`;
}

// Render markers and path line on the map
function renderMapElements() {
    // Clear previous markers
    markerGroup.clearLayers();
    
    if (allNodes.length === 0) {
        return;
    }
    
    const latlngs = [];
    
    // Sort nodes chronologically by timestamp (or ID if timestamp is missing)
    const sortedNodes = [...allNodes].sort((a, b) => a.id - b.id);
    
    sortedNodes.forEach(node => {
        // In L.CRS.Simple, [Latitude, Longitude] maps directly to [Y, X]
        const latlng = L.latLng(node.y, node.x);
        latlngs.push(latlng);
        
        // Create custom glow marker
        const statusClass = node.status; // 'completed', 'processing', 'failed'
        const isActive = node.id === activeNodeId ? 'active' : '';
        
        const customIcon = L.divIcon({
            className: 'glow-marker',
            html: `<div id="marker-inner-${node.id}" class="glow-marker-inner ${statusClass} ${isActive}"></div>`,
            iconSize: [14, 14],
            iconAnchor: [7, 7]
        });
        
        const marker = L.marker(latlng, { icon: customIcon });
        
        // Popup and tooltip
        marker.bindTooltip(`<b>Waypoint #${node.id}</b><br>X: ${node.x}, Y: ${node.y}`, {
            direction: 'top',
            offset: [0, -5],
            className: 'custom-tooltip'
        });
        
        // Click action
        marker.on('click', () => {
            selectNode(node.id);
        });
        
        markerGroup.addLayer(marker);
    });
    
    // Draw route path
    pathLine.setLatLngs(latlngs);
    
    // Adjust map bounds if new nodes added and no active node zoom
    if (!activeNodeId) {
        const bounds = L.latLngBounds(latlngs);
        map.fitBounds(bounds, { padding: [50, 50], maxZoom: 2 });
    }
}

// Render sidebar list
function renderSidebarList() {
    const container = document.getElementById('waypoint-list-container');
    container.innerHTML = '';
    
    if (allNodes.length === 0) {
        container.innerHTML = `
            <div style="text-align: center; color: var(--text-muted); padding: 2rem; font-size: 0.9rem;">
                No data points collected yet.<br>Run the mock collector script to upload paths.
            </div>
        `;
        return;
    }
    
    // Sort in reverse order (newest first)
    const displayNodes = [...allNodes].sort((a, b) => b.id - a.id);
    
    displayNodes.forEach(node => {
        const item = document.createElement('div');
        item.className = `waypoint-item ${node.id === activeNodeId ? 'active' : ''}`;
        item.onclick = () => selectNode(node.id);
        
        item.innerHTML = `
            <div class="waypoint-info">
                <span class="waypoint-id">#${node.id}</span>
                <span class="waypoint-coords">(${node.x.toFixed(1)}, ${node.y.toFixed(1)})</span>
            </div>
            <span class="waypoint-status status-${node.status}">${node.status}</span>
        `;
        
        container.appendChild(item);
    });
}

// Select a waypoint and open its street view panorama
async function selectNode(nodeId) {
    if (activeNodeId === nodeId) return;
    
    // Update active marker styling
    if (activeNodeId) {
        const prevMarker = document.getElementById(`marker-inner-${activeNodeId}`);
        if (prevMarker) prevMarker.classList.remove('active');
    }
    
    activeNodeId = nodeId;
    const currMarker = document.getElementById(`marker-inner-${nodeId}`);
    if (currMarker) currMarker.classList.add('active');
    
    // Highlight list item
    document.querySelectorAll('.waypoint-item').forEach(el => el.classList.remove('active'));
    renderSidebarList(); // Quick refresh of sidebar items classes
    
    const node = allNodes.find(n => n.id === nodeId);
    if (!node) return;
    
    // Pan map to selected node
    map.panTo([node.y, node.x]);
    
    // Display in street view panel
    displayStreetView(node);
}

// Display panorama and fetch raw details
async function displayStreetView(node) {
    const placeholder = document.getElementById('viewer-placeholder');
    const pannellumDiv = document.getElementById('panorama-viewer');
    const statusText = document.getElementById('placeholder-status-text');
    const loadingSpinner = document.getElementById('placeholder-loader');
    const rawImagesGrid = document.getElementById('raw-images-grid');
    
    // Clean old pannellum instances
    if (viewer) {
        try {
            viewer.destroy();
        } catch (e) {}
        viewer = null;
    }
    pannellumDiv.innerHTML = '';
    
    // Fetch detailed node info to display raw images
    try {
        const response = await fetch(`/api/nodes/${node.id}`);
        const detailedNode = await response.json();
        
        // Fill raw images panel
        rawImagesGrid.innerHTML = `
            <div class="raw-card">
                <img src="${detailedNode.raw_images.img_0}" alt="Front 0°" onerror="this.src='https://placehold.co/400x300?text=Missing'">
                <div class="raw-label">FRONT (0°)</div>
            </div>
            <div class="raw-card">
                <img src="${detailedNode.raw_images.img_90}" alt="Right 90°" onerror="this.src='https://placehold.co/400x300?text=Missing'">
                <div class="raw-label">RIGHT (90°)</div>
            </div>
            <div class="raw-card">
                <img src="${detailedNode.raw_images.img_180}" alt="Back 180°" onerror="this.src='https://placehold.co/400x300?text=Missing'">
                <div class="raw-label">BACK (180°)</div>
            </div>
            <div class="raw-card">
                <img src="${detailedNode.raw_images.img_270}" alt="Left 270°" onerror="this.src='https://placehold.co/400x300?text=Missing'">
                <div class="raw-label">LEFT (270°)</div>
            </div>
        `;
    } catch (e) {
        console.error("Error fetching raw images:", e);
    }
    
    if (node.status === 'processing') {
        // Show processing status
        placeholder.style.display = 'flex';
        loadingSpinner.style.display = 'inline-block';
        statusText.innerHTML = `<h3>Processing Panoramic Image</h3><p>We are stitching 0°, 90°, 180°, and 270° camera views for Node #${node.id}...</p>`;
    } else if (node.status === 'failed') {
        // Show failed status
        placeholder.style.display = 'flex';
        loadingSpinner.style.display = 'none';
        statusText.innerHTML = `<h3 style="color: var(--accent-purple);">Stitching Failed</h3><p>Error details: ${node.error_message || 'Unknown processing error'}</p>`;
    } else if (node.status === 'completed' && node.panorama_url) {
        // Hide placeholder and launch Pannellum
        placeholder.style.display = 'none';
        
        viewer = pannellum.viewer('panorama-viewer', {
            type: 'equirectangular',
            panorama: node.panorama_url,
            autoLoad: true,
            compass: true,
            yaw: 0,
            pitch: 0,
            hfov: 100,
            showControls: true
        });
        
        // Add current marker details overlay info if desired
        logger(`Loaded panorama for waypoint #${node.id}`);
    } else {
        placeholder.style.display = 'flex';
        loadingSpinner.style.display = 'none';
        statusText.innerHTML = `<h3>Image Unretrievable</h3><p>The system could not retrieve the panorama for Node #${node.id}.</p>`;
    }
}

// Start polling backend if any node is processing
function checkPollingNecessity() {
    const hasProcessingNodes = allNodes.some(n => n.status === 'processing');
    
    if (hasProcessingNodes && !pollInterval) {
        console.log("Processing nodes found. Starting auto-polling...");
        pollInterval = setInterval(async () => {
            // Keep fetching nodes
            const response = await fetch('/api/nodes');
            const data = await response.json();
            allNodes = data.nodes;
            
            updateStats();
            renderMapElements();
            renderSidebarList();
            
            // If the selected node is active and was processing, refresh its view
            if (activeNodeId) {
                const activeNode = allNodes.find(n => n.id === activeNodeId);
                // If it transitioned from processing to completed/failed, refresh display
                const placeholder = document.getElementById('viewer-placeholder');
                if (activeNode && activeNode.status !== 'processing' && placeholder.style.display === 'flex') {
                    displayStreetView(activeNode);
                }
            }
            
            // Stop polling if done
            if (!allNodes.some(n => n.status === 'processing')) {
                clearInterval(pollInterval);
                pollInterval = null;
                console.log("No more processing nodes. Auto-polling stopped.");
            }
        }, 3000);
    } else if (!hasProcessingNodes && pollInterval) {
        clearInterval(pollInterval);
        pollInterval = null;
        console.log("No processing nodes. Polling stopped.");
    }
}

function logger(msg) {
    console.log(`[mapping-system] ${msg}`);
}
