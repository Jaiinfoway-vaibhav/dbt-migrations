# Intellibooks GPU & Performance Dependencies Installer
# =====================================================
# Run this script in PowerShell with your .venv activated
# Usage: .\scripts\install_gpu_dependencies.ps1

Write-Host "============================================" -ForegroundColor Cyan
Write-Host "Installing GPU & Performance Dependencies" -ForegroundColor Cyan
Write-Host "============================================" -ForegroundColor Cyan
Write-Host ""

# Step 1: Uninstall existing CPU PyTorch
Write-Host "[1/6] Removing existing PyTorch (CPU version)..." -ForegroundColor Yellow
pip uninstall torch torchvision torchaudio -y 2>$null

# Step 2: Install CUDA-enabled PyTorch
Write-Host ""
Write-Host "[2/6] Installing PyTorch with CUDA 12.4 support..." -ForegroundColor Yellow
Write-Host "      (This may take a few minutes)" -ForegroundColor Gray
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu124

# Step 3: Install Ray for parallel processing
Write-Host ""
Write-Host "[3/6] Installing Ray for distributed computing..." -ForegroundColor Yellow
pip install "ray[default]>=2.9.0"

# Step 4: Install base requirements
Write-Host ""
Write-Host "[4/6] Installing base requirements..." -ForegroundColor Yellow
pip install -r requirements.txt

# Step 5: Install enhanced document parsing
Write-Host ""
Write-Host "[5/6] Installing enhanced document parsing (OCR, tables)..." -ForegroundColor Yellow
pip install "unstructured[all-docs]" python-magic-bin

# Step 6: Download spaCy model
Write-Host ""
Write-Host "[6/6] Downloading spaCy NER model..." -ForegroundColor Yellow
python -m spacy download en_core_web_sm

# Verify installation
Write-Host ""
Write-Host "============================================" -ForegroundColor Green
Write-Host "Verifying Installation..." -ForegroundColor Green
Write-Host "============================================" -ForegroundColor Green

# Check GPU
Write-Host ""
python -c "import torch; print(f'PyTorch: {torch.__version__}'); print(f'CUDA available: {torch.cuda.is_available()}'); print(f'GPU: {torch.cuda.get_device_name(0) if torch.cuda.is_available() else \"None\"}'); print(f'Device: {\"cuda:0\" if torch.cuda.is_available() else \"cpu\"}')"

# Check Ray
Write-Host ""
python -c "import ray; print(f'Ray: {ray.__version__}')"

# Check Unstructured
Write-Host ""
python -c "import unstructured; print(f'Unstructured: OK')"

# Check spaCy
Write-Host ""
python -c "import spacy; nlp = spacy.load('en_core_web_sm'); print(f'spaCy: {spacy.__version__} (en_core_web_sm loaded)')"

Write-Host ""
Write-Host "============================================" -ForegroundColor Green
Write-Host "Installation Complete!" -ForegroundColor Green
Write-Host "============================================" -ForegroundColor Green
Write-Host ""
Write-Host "Next steps:" -ForegroundColor Cyan
Write-Host "1. Restart your RAG service" -ForegroundColor White
Write-Host "2. Look for: '🚀 GPU detected: NVIDIA GeForce RTX 3050'" -ForegroundColor White
Write-Host "3. Look for: '🚀 Started local Ray with X CPUs'" -ForegroundColor White
Write-Host ""

