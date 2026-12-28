# Start Qdrant in a persistent Python process (Windows)

Write-Host "========================================" -ForegroundColor Green
Write-Host "Starting Qdrant Vector Database" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green
Write-Host ""

# Set environment for in-memory mode
$env:QDRANT_IN_MEMORY = 'true'

# Keep Qdrant running
Write-Host "[QDRANT] Loading embeddings..." -ForegroundColor Yellow
python ingest\load_existing_embeddings.py

Write-Host ""
Write-Host "[QDRANT] Starting persistent server..." -ForegroundColor Yellow
Write-Host "Keeping Qdrant in memory. Press Ctrl+C to stop." -ForegroundColor Cyan
Write-Host ""

# Simple keep-alive loop
while ($true) {
    Start-Sleep -Seconds 60
    # Check status every 60 seconds
    $stats = python -c "
import os
os.environ['QDRANT_IN_MEMORY'] = 'true'
from ingest.qdrant_service import get_qdrant_service
q = get_qdrant_service()
s = q.get_stats()
print(f'[{(Get-Date).ToString(\"HH:mm:ss\")}] Qdrant OK - {s[\"point_count\"]} embeddings')
" 2>$null
}
