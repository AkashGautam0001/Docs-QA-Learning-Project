#!/usr/bin/env pwsh
# Automatic File Reorganization Script for docs_qa_app
# This script moves all files from root to their organized locations

param(
    [switch]$DryRun = $false
)

$rootPath = (Get-Location).Path
Write-Host "Starting file reorganization from: $rootPath" -ForegroundColor Green

# Define file movements: @{ "SourceFile" = "DestinationFolder" }
$fileMappings = @{
    # Core business logic
    "chunker.py"          = "src\docs_qa\core"
    "embedder.py"         = "src\docs_qa\core"
    "pipeline.py"         = "src\docs_qa\core"
    "query.py"            = "src\docs_qa\core"
    
    # API Layer
    "app.py"              = "src\docs_qa\api"
    "main.py"             = "src\docs_qa\api"
    "api_client.py"       = "src\docs_qa\api"
    "ask.py"              = "src\docs_qa\api"
    
    # Data Access Layer
    "document_store.py"   = "src\docs_qa\data"
    "loader.py"           = "src\docs_qa\data"
    "vector_store.py"     = "src\docs_qa\data"
    
    # Models & Schemas
    "documents.py"        = "src\docs_qa\models"
    "schemas.py"          = "src\docs_qa\models"
    
    # Configuration
    "config.py"           = "src\docs_qa\config"
    "logging.py"          = "src\docs_qa\config"
    
    # Utilities
    "dependencies.py"     = "src\docs_qa\utils"
    "cost_tracker.py"     = "src\docs_qa\utils"
    "semantic_cache.py"   = "src\docs_qa\utils"
    
    # Admin
    "admin.py"            = "src\admin"
    
    # Tests
    "test_chunker.py"     = "tests"
    "test_pipeline.py"    = "tests"
    
    # Evaluation
    "eval.py"             = "tests\evaluation"
    "evaluation.py"       = "tests\evaluation"
    "ragas_eval.py"       = "tests\evaluation"
    "run_eval.py"         = "tests\evaluation"
    
    # Scripts
    "seed_db.py"          = "scripts"
    "upload.py"           = "scripts"
    
    # Docker files
    "Dockerfile.backend"  = "docker"
    "Dockerfile.frontend" = "docker"
    "docker-compose.yml"  = "docker"
    
    # Config files
    "questions.json"      = "config"
}

# Special handling for config.py → settings.py rename
$renames = @{
    "config.py" = "settings.py"
}

$movedCount = 0
$skippedCount = 0
$errorCount = 0

foreach ($file in $fileMappings.Keys) {
    $sourcePath = Join-Path $rootPath $file
    $destFolder = Join-Path $rootPath $fileMappings[$file]
    
    if (Test-Path $sourcePath) {
        # Check if file needs to be renamed
        $destFileName = $file
        if ($renames.ContainsKey($file)) {
            $destFileName = $renames[$file]
        }
        
        $destPath = Join-Path $destFolder $destFileName
        
        if ($DryRun) {
            Write-Host "  [DRY RUN] Would move: $file → $($fileMappings[$file])/$destFileName" -ForegroundColor Yellow
            $movedCount++
        } else {
            try {
                Write-Host "  Moving: $file → $($fileMappings[$file])/$destFileName" -ForegroundColor Cyan
                Move-Item -Path $sourcePath -Destination $destPath -Force
                $movedCount++
            } catch {
                Write-Host "  ❌ Error moving $file : $_" -ForegroundColor Red
                $errorCount++
            }
        }
    } else {
        Write-Host "  ⚠️  Skipped: $file (not found)" -ForegroundColor Gray
        $skippedCount++
    }
}

Write-Host ""
Write-Host "=" * 60
Write-Host "Reorganization Summary:" -ForegroundColor Green
Write-Host "  Moved:   $movedCount files"
Write-Host "  Skipped: $skippedCount files"
if ($errorCount -gt 0) {
    Write-Host "  Errors:  $errorCount files" -ForegroundColor Red
} else {
    Write-Host "  Errors:  0"
}
Write-Host "=" * 60

if ($DryRun) {
    Write-Host ""
    Write-Host "This was a DRY RUN. To actually move files, run:" -ForegroundColor Yellow
    Write-Host "  .\organize_files.ps1" -ForegroundColor Cyan
} else {
    Write-Host ""
    Write-Host "✓ File reorganization complete!" -ForegroundColor Green
    Write-Host ""
    Write-Host "Next steps:" -ForegroundColor Yellow
    Write-Host "  1. Check ORGANIZATION_GUIDE.md for import updates needed"
    Write-Host "  2. Update pyproject.toml package discovery"
    Write-Host "  3. Run: python -m pip install -e ."
    Write-Host "  4. Update Dockerfile and docker-compose.yml paths"
}
