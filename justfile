# Freeside Declarative Installer tool targets
set dotenv-load := false

proj_dir := source_directory()
root_dir := proj_dir + "/.."
root_build := root_dir + "/build"
packages_dir := root_dir + "/packages"

# Build the installer executable zipapp using PEX and sync with packages/freeside-installer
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
    @echo "=== [installer] Syncing freeside-install into packages/freeside-installer ==="
    cp "{{root_build}}/freeside-install" "{{packages_dir}}/freeside-installer/freeside-install"
    @python3 -c 'import hashlib, pathlib, re; p = pathlib.Path("{{packages_dir}}/freeside-installer"); h = hashlib.sha256((p / "freeside-install").read_bytes()).hexdigest(); m = p / "package.manifest"; m.write_text(re.sub(r"(file\s*=\s*\"freeside-install\"\s*\nchecksum\s*=\s*\{\s*algorithm\s*=\s*\"sha256\",\s*value\s*=\s*\")[0-9a-f]{64}(\")", rf"\g<1>{h}\2", m.read_text()))'
    rm -f "{{root_build}}/packages/freeside-installer-"*.tar.gz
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
