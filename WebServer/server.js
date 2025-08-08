const express = require('express');
const cors = require('cors');
const app = express();
const PORT = process.env.PORT || 3000;

// Middleware
app.use(cors());
app.use(express.json());
app.use(express.static('public')); // For serving a simple dashboard

// Global state - starts with Worker 1's turn
let globalState = {
    current_worker: 1,
    round: 1,
    last_updated: new Date().toISOString(),
    total_workers: 4,
    global_last_processed_index: 0,  // NEW: Track global progress
    activity_log: []
};

// Helper function to log activity
function logActivity(action, worker_id = null, details = '') {
    const logEntry = {
        timestamp: new Date().toISOString(),
        action: action,
        worker_id: worker_id,
        details: details,
        state_snapshot: { ...globalState }
    };

    globalState.activity_log.unshift(logEntry); // Add to beginning

    // Keep only last 50 activities
    if (globalState.activity_log.length > 50) {
        globalState.activity_log = globalState.activity_log.slice(0, 50);
    }

    console.log(`[${new Date().toLocaleTimeString()}] ${action}${worker_id ? ` (Worker ${worker_id})` : ''}${details ? `: ${details}` : ''}`);
}

// Routes

// GET /state - Get current global state
app.get('/state', (req, res) => {
    logActivity('STATE_READ', null, 'State requested');
    res.json({
        success: true,
        data: globalState
    });
});

// GET /my-turn/:worker_id - Check if it's a specific worker's turn
app.get('/my-turn/:worker_id', (req, res) => {
    const worker_id = parseInt(req.params.worker_id);
    const isMyTurn = globalState.current_worker === worker_id;

    logActivity('TURN_CHECK', worker_id, `Is my turn: ${isMyTurn}`);

    res.json({
        success: true,
        is_my_turn: isMyTurn,
        current_worker: globalState.current_worker,
        round: globalState.round,
        global_last_processed_index: globalState.global_last_processed_index  // NEW: Include global progress
    });
});

// POST /pass-turn - Pass turn to next worker
app.post('/pass-turn', (req, res) => {
    const { worker_id, last_processed_index, reason } = req.body;  // NEW: Accept progress info

    if (!worker_id) {
        return res.status(400).json({
            success: false,
            error: 'worker_id is required'
        });
    }

    // Verify it's actually this worker's turn
    if (globalState.current_worker !== worker_id) {
        return res.status(403).json({
            success: false,
            error: `Not your turn. Current turn: Worker ${globalState.current_worker}`
        });
    }

    // NEW: Update global progress if provided
    if (last_processed_index !== undefined && last_processed_index !== null) {
        globalState.global_last_processed_index = last_processed_index;
    }

    // Calculate next worker
    const nextWorker = (globalState.current_worker % globalState.total_workers) + 1;
    const oldRound = globalState.round;

    // If we're back to worker 1, increment round
    if (nextWorker === 1) {
        globalState.round += 1;
    }

    globalState.current_worker = nextWorker;
    globalState.last_updated = new Date().toISOString();

    const reasonText = reason ? ` (${reason})` : '';
    const progressText = last_processed_index !== undefined ? ` - Progress: ${last_processed_index + 1}` : '';

    logActivity('TURN_PASSED', worker_id,
        `Passed to Worker ${nextWorker}${globalState.round > oldRound ? ` (Round ${globalState.round})` : ''}${reasonText}${progressText}`);

    res.json({
        success: true,
        message: `Turn passed to Worker ${nextWorker}`,
        new_state: {
            current_worker: globalState.current_worker,
            round: globalState.round,
            global_last_processed_index: globalState.global_last_processed_index
        }
    });
});

// NEW: POST /update-progress - Update global progress without passing turn
app.post('/update-progress', (req, res) => {
    const { worker_id, last_processed_index } = req.body;

    if (!worker_id || last_processed_index === undefined) {
        return res.status(400).json({
            success: false,
            error: 'worker_id and last_processed_index are required'
        });
    }

    // Verify it's actually this worker's turn
    if (globalState.current_worker !== worker_id) {
        return res.status(403).json({
            success: false,
            error: `Not your turn. Current turn: Worker ${globalState.current_worker}`
        });
    }

    globalState.global_last_processed_index = last_processed_index;
    globalState.last_updated = new Date().toISOString();

    logActivity('PROGRESS_UPDATE', worker_id, `Updated progress to index ${last_processed_index}`);

    res.json({
        success: true,
        message: 'Progress updated',
        global_last_processed_index: globalState.global_last_processed_index
    });
});

// POST /reset - Reset the coordination state
app.post('/reset', (req, res) => {
    const oldState = { ...globalState };

    globalState = {
        current_worker: 1,
        round: 1,
        last_updated: new Date().toISOString(),
        total_workers: 4,
        global_last_processed_index: 0,  // NEW: Reset global progress
        activity_log: globalState.activity_log // Keep the log
    };

    logActivity('STATE_RESET', null, 'Coordination state reset to initial values');

    res.json({
        success: true,
        message: 'State reset successfully',
        old_state: oldState,
        new_state: globalState
    });
});

// POST /update-config - Update configuration
app.post('/update-config', (req, res) => {
    const { total_workers } = req.body;

    if (total_workers && total_workers > 0) {
        globalState.total_workers = total_workers;
        globalState.last_updated = new Date().toISOString();

        logActivity('CONFIG_UPDATE', null, `Total workers set to ${total_workers}`);

        res.json({
            success: true,
            message: 'Configuration updated',
            new_config: {
                total_workers: globalState.total_workers
            }
        });
    } else {
        res.status(400).json({
            success: false,
            error: 'Invalid total_workers value'
        });
    }
});

// GET /dashboard - Simple HTML dashboard
app.get('/dashboard', (req, res) => {
    const html = `
    <!DOCTYPE html>
    <html>
    <head>
        <title>Scraper Coordination Dashboard</title>
        <meta http-equiv="refresh" content="10">
        <style>
            body { font-family: Arial, sans-serif; margin: 20px; background: #f5f5f5; }
            .card { background: white; padding: 20px; margin: 10px 0; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }
            .status { font-size: 24px; margin-bottom: 20px; }
            .active { color: #28a745; font-weight: bold; }
            .waiting { color: #6c757d; }
            .progress { color: #007bff; font-weight: bold; }
            .log { max-height: 400px; overflow-y: auto; font-size: 12px; }
            .log-entry { padding: 5px; border-bottom: 1px solid #eee; }
            .timestamp { color: #666; }
            button { padding: 10px 20px; margin: 5px; border: none; border-radius: 4px; cursor: pointer; }
            .btn-danger { background: #dc3545; color: white; }
            .btn-info { background: #17a2b8; color: white; }
            .btn-warning { background: #ffc107; color: black; }
            .btn-success { background: #28a745; color: white; }
            .action-group { margin: 10px 0; padding: 10px; border: 1px solid #ddd; border-radius: 4px; }
            .action-group h4 { margin-top: 0; }
            input[type="number"] { padding: 5px; margin: 0 5px; width: 100px; border: 1px solid #ccc; border-radius: 3px; }
            .inline-form { display: flex; align-items: center; gap: 10px; margin: 10px 0; }
        </style>
        <script>
            // Function to show messages
            function showMessage(message, isError = false) {
                const existingMsg = document.getElementById('message');
                if (existingMsg) existingMsg.remove();
                
                const msgDiv = document.createElement('div');
                msgDiv.id = 'message';
                msgDiv.style.cssText = \`
                    position: fixed;
                    top: 20px;
                    right: 20px;
                    padding: 15px;
                    border-radius: 5px;
                    z-index: 1000;
                    \${isError ? 'background: #f8d7da; color: #721c24; border: 1px solid #f5c6cb;' : 'background: #d1edff; color: #0c5460; border: 1px solid #bee5eb;'}
                \`;
                msgDiv.textContent = message;
                document.body.appendChild(msgDiv);
                
                setTimeout(() => msgDiv.remove(), 5000);
            }
            
            // Function to update progress
            async function updateProgress() {
                const progressInput = document.getElementById('progressInput');
                const progressValue = parseInt(progressInput.value);
                
                if (isNaN(progressValue) || progressValue < 0) {
                    showMessage('Please enter a valid progress index (0 or greater)', true);
                    return;
                }
                
                try {
                    const response = await fetch('/update-progress', {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/json'
                        },
                        body: JSON.stringify({
                            worker_id: ${globalState.current_worker},
                            last_processed_index: progressValue
                        })
                    });
                    
                    const result = await response.json();
                    
                    if (result.success) {
                        showMessage(\`Progress updated to index \${progressValue}\`);
                        setTimeout(() => location.reload());
                    } else {
                        showMessage('Error: ' + result.error, true);
                    }
                } catch (error) {
                    showMessage('Network error: ' + error.message, true);
                }
            }
            
            // Function to pass turn
            async function passTurn() {
                try {
                    const response = await fetch('/pass-turn', {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/json'
                        },
                        body: JSON.stringify({
                            worker_id: ${globalState.current_worker},
                            reason: "manual override"
                        })
                    });
                    
                    const result = await response.json();
                    
                    if (result.success) {
                        showMessage(result.message);
                        setTimeout(() => location.reload());
                    } else {
                        showMessage('Error: ' + result.error, true);
                    }
                } catch (error) {
                    showMessage('Network error: ' + error.message, true);
                }
            }
        </script>
    </head>
    <body>
        <h1>🤖 Scraper Coordination Dashboard</h1>
        
        <div class="card">
            <h2>Current Status</h2>
            <div class="status">
                <div>🎯 <span class="active">Worker ${globalState.current_worker}</span> is currently active</div>
                <div>🔄 Round: ${globalState.round}</div>
                <div class="progress">📊 Global Progress: ${globalState.global_last_processed_index} URLs processed</div>
                <div>⏰ Last updated: ${new Date(globalState.last_updated).toLocaleString()}</div>
                <div>🖥️ Total Workers: ${globalState.total_workers}</div>
            </div>
            
            <div>
                ${Array.from({length: globalState.total_workers}, (_, i) => i + 1).map(i => 
                    `<span class="${i === globalState.current_worker ? 'active' : 'waiting'}">
                        Worker ${i}: ${i === globalState.current_worker ? '🟢 ACTIVE' : '⏸️ Waiting'}
                    </span>`
                ).join('<br>')}
            </div>
        </div>
        
        <div class="card">
            <h2>Actions</h2>
            
            <div class="action-group">
                <h4>📊 Change Progress</h4>
                <div class="inline-form">
                    <label>Set progress to index:</label>
                    <input type="number" id="progressInput" min="0" placeholder="e.g. 150" />
                    <button class="btn-warning" onclick="updateProgress()">
                        📊 Update Progress
                    </button>
                </div>
                <small>Current Worker: ${globalState.current_worker} | Current Progress: ${globalState.global_last_processed_index + 1}</small>
            </div>
            
            <div class="action-group">
                <h4>⏭️ Pass Turn</h4>
                <button class="btn-success" onclick="passTurn()">
                    ⏭️ Pass Turn to Next Worker
                </button>
                <small>This will pass the turn from Worker ${globalState.current_worker} to Worker ${(globalState.current_worker % globalState.total_workers) + 1}</small>
            </div>
            
            <div class="action-group">
                <h4>🔄 System Actions</h4>
                <button class="btn-danger" onclick="fetch('/reset', {method: 'POST'}).then(() => location.reload())">
                    🔄 Reset State
                </button>
                <button class="btn-info" onclick="location.reload()">
                    🔄 Refresh Dashboard
                </button>
            </div>
        </div>
        
        <div class="card">
            <h2>Recent Activity (Last ${globalState.activity_log.length} actions)</h2>
            <div class="log">
                ${globalState.activity_log.map(entry => `
                    <div class="log-entry">
                        <span class="timestamp">${new Date(entry.timestamp).toLocaleTimeString()}</span>
                        <strong>${entry.action}</strong>
                        ${entry.worker_id ? `(Worker ${entry.worker_id})` : ''}
                        ${entry.details ? `- ${entry.details}` : ''}
                    </div>
                `).join('')}
            </div>
        </div>
        
        <div class="card">
            <h2>API Endpoints</h2>
            <ul>
                <li><code>GET /state</code> - Get current state</li>
                <li><code>GET /my-turn/:worker_id</code> - Check if it's your turn</li>
                <li><code>POST /pass-turn</code> - Pass turn to next worker</li>
                <li><code>POST /update-progress</code> - Update progress without passing turn</li>
                <li><code>POST /reset</code> - Reset coordination state</li>
            </ul>
        </div>
    </body>
    </html>
    `;

    res.send(html);
});

app.get('/', (req, res) => {
    res.redirect('/dashboard');
});

// Health check
app.get('/health', (req, res) => {
    res.json({
        success: true,
        message: 'Coordination server is running',
        uptime: process.uptime(),
        timestamp: new Date().toISOString()
    });
});

// Error handling
app.use((err, req, res, next) => {
    console.error(err.stack);
    res.status(500).json({
        success: false,
        error: 'Something went wrong!'
    });
});

// 404 handler
app.use((req, res) => {
    res.status(404).json({
        success: false,
        error: 'Endpoint not found'
    });
});

// Start server
app.listen(PORT, () => {
    console.log(`🚀 Coordination server running on port ${PORT}`);
    console.log(`📊 Dashboard available at http://localhost:${PORT}/dashboard`);
    console.log(`🏥 Health check at http://localhost:${PORT}/health`);

    logActivity('SERVER_START', null, `Server started on port ${PORT}`);
});

// Graceful shutdown
process.on('SIGTERM', () => {
    console.log('👋 Server shutting down gracefully...');
    logActivity('SERVER_SHUTDOWN', null, 'Server shutting down');
    process.exit(0);
});