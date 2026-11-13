# Freeside Declarative Installer tool targets
set dotenv-load := false

proj_dir := source_directory()
root_dir := proj_dir + "/.."
root_build := root_dir + "/build"

# Build the installer executable zipapp using PEX
build:
    @echo "=== [installer] Syncing Installer Virtual Environment ==="
    uv sync
    @echo "=== [installer] Building Installer Python ZipApp ==="
    mkdir -p "{{root_build}}"
    sudo chown "$(id -u):$(id -g)" "{{root_build}}" 2>/dev/null || true
    uvx pex \
        --venv-repository .venv \
        -c freeside-install \
        freeside-installer \
        --python-shebang "/usr/bin/env python3" \
        -o "{{root_build}}/freeside-install"
    @echo "=== Build Completed! ZipApp ready at build/freeside-install ==="

# Run installer unit and integration tests
test:
    @echo "=== [installer] Running Installer Tests ==="
    uv run --all-groups pytest

# Run the installer locally in development mode
run *args="":
    uv run freeside-install {{args}}

# Clean installer virtualenv and build artifacts
clean:
    @echo "=== [installer] Cleaning virtualenv and build outputs ==="
    rm -rf .venv .pytest_cache dist
    rm -f "{{root_build}}/freeside-install"
