# Integrating Google Drive PyPI Proxy with Jetson Containers

This guide explains how to configure the [jetson-containers](https://github.com/dusty-nv/jetson-containers) build system to use the Google Drive PyPI proxy as an alternate source for Python package resources.

## Overview

The jetson-containers build system supports custom PyPI indexes through environment variables and configuration files. By integrating the Google Drive PyPI proxy, you can serve private or custom Python packages during container builds.

## Setup Process

### 1. Deploy the PyPI Proxy

First, ensure your Google Drive PyPI proxy is running and accessible:

```bash
# Using Docker
docker run -d \
  --name gdrive-pypi-proxy \
  -p 8080:8080 \
  -e GDRIVE_FOLDER_ID="your_folder_id_here" \
  gdrive-pypi-proxy

# Verify it's working
curl http://localhost:8080/health
```

### 2. Configure Jetson Containers

#### Method 1: Environment Variables (Recommended)

Set the proxy URL as an extra index for pip during builds:

```bash
# Set the proxy as an extra index URL
export PIP_EXTRA_INDEX_URL="http://localhost:8080/"

# Or as the primary index URL (with PyPI as fallback)
export PIP_INDEX_URL="http://localhost:8080/"
export PIP_EXTRA_INDEX_URL="https://pypi.org/simple/"

# Build your container
cd jetson-containers
./build.sh your-container-name
```

#### Method 2: Custom pip.conf

Create a custom pip configuration file:

```bash
# Create pip config directory
mkdir -p ~/.pip

# Create pip.conf with proxy configuration
cat > ~/.pip/pip.conf << EOF
[global]
extra-index-url = http://localhost:8080/
timeout = 60
trusted-host = localhost
EOF
```

#### Method 3: Container-Specific Configuration

For specific containers, modify the Dockerfile or package installation commands:

```dockerfile
# In your custom Dockerfile
RUN pip install --extra-index-url http://host.docker.internal:8080/ your-package

# Or for specific packages only
RUN pip install --index-url http://host.docker.internal:8080/ your-private-package
```

## Network Configuration

### Docker Network Access

When running both the proxy and jetson-containers builds in Docker:

#### Option 1: Use host networking
```bash
# Run proxy with host networking
docker run -d \
  --network host \
  --name gdrive-pypi-proxy \
  -e GDRIVE_FOLDER_ID="your_folder_id" \
  gdrive-pypi-proxy

# Use localhost in jetson-containers
export PIP_EXTRA_INDEX_URL="http://localhost:8080/"
```

#### Option 2: Use Docker's internal DNS
```bash
# Run proxy with a custom network
docker network create pypi-network
docker run -d \
  --network pypi-network \
  --name gdrive-pypi-proxy \
  -e GDRIVE_FOLDER_ID="your_folder_id" \
  gdrive-pypi-proxy

# Reference by container name in builds
export PIP_EXTRA_INDEX_URL="http://gdrive-pypi-proxy:8080/"
```

#### Option 3: Use host.docker.internal
```bash
# From within Docker containers, reference the host
export PIP_EXTRA_INDEX_URL="http://host.docker.internal:8080/"
```

## Integration Examples

### Example 1: Custom PyTorch Extension

If you have custom PyTorch extensions stored in Google Drive:

```bash
# 1. Upload your .whl files to Google Drive
# 2. Start the proxy
docker run -d -p 8080:8080 \
  -e GDRIVE_FOLDER_ID="1xyz_your_pytorch_extensions" \
  gdrive-pypi-proxy

# 3. Build jetson container with custom extensions
export PIP_EXTRA_INDEX_URL="http://localhost:8080/"
cd jetson-containers
./build.sh pytorch
```

### Example 2: Private ML Models Package

```bash
# Custom package with ML models
export GDRIVE_FOLDER_ID="1abc_your_ml_models_package"
export PIP_EXTRA_INDEX_URL="http://localhost:8080/"

# Build container that includes your private models
./build.sh your-ml-container
```

### Example 3: Development Dependencies

For development builds with additional dependencies:

```bash
# Create docker-compose.yml for development
cat > docker-compose.yml << EOF
version: '3.8'
services:
  pypi-proxy:
    image: gdrive-pypi-proxy
    ports:
      - "8080:8080"
    environment:
      - GDRIVE_FOLDER_ID=1def_your_dev_packages
    
  jetson-build:
    image: dustynv/jetson-containers:latest
    volumes:
      - ./:/workspace
    environment:
      - PIP_EXTRA_INDEX_URL=http://pypi-proxy:8080/
    depends_on:
      - pypi-proxy
EOF

docker-compose up -d pypi-proxy
# Now build containers with access to your private packages
```

## Advanced Configuration

### Custom Build Scripts

Create wrapper scripts that automatically configure the proxy:

```bash
#!/bin/bash
# build-with-proxy.sh

# Start proxy if not running
if ! docker ps | grep -q gdrive-pypi-proxy; then
    echo "Starting Google Drive PyPI proxy..."
    docker run -d \
        --name gdrive-pypi-proxy \
        -p 8080:8080 \
        -e GDRIVE_FOLDER_ID="${GDRIVE_FOLDER_ID:-$1}" \
        gdrive-pypi-proxy
    
    # Wait for proxy to be ready
    sleep 10
fi

# Set pip configuration
export PIP_EXTRA_INDEX_URL="http://localhost:8080/"
export PIP_TRUSTED_HOST="localhost"

# Build jetson container
cd jetson-containers
./build.sh "${@:2}"
```

Usage:
```bash
./build-with-proxy.sh 1xyz_your_folder_id pytorch
```

### Multi-Proxy Setup

For different package categories:

```bash
# Start multiple proxies for different package types
docker run -d --name ml-packages-proxy -p 8081:8080 \
  -e GDRIVE_FOLDER_ID="1abc_ml_packages" gdrive-pypi-proxy

docker run -d --name dev-tools-proxy -p 8082:8080 \
  -e GDRIVE_FOLDER_ID="1def_dev_tools" gdrive-pypi-proxy

# Use multiple extra indexes
export PIP_EXTRA_INDEX_URL="http://localhost:8081/ http://localhost:8082/ https://pypi.org/simple/"
```

### CI/CD Integration

For automated builds:

```yaml
# .github/workflows/jetson-build.yml
name: Jetson Container Build

on:
  push:
    branches: [main]

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
    - uses: actions/checkout@v3
    
    - name: Start PyPI Proxy
      run: |
        docker run -d \
          --name gdrive-pypi-proxy \
          -p 8080:8080 \
          -e GDRIVE_FOLDER_ID="${{ secrets.GDRIVE_FOLDER_ID }}" \
          gdrive-pypi-proxy
    
    - name: Build Jetson Container
      env:
        PIP_EXTRA_INDEX_URL: "http://localhost:8080/"
      run: |
        git clone https://github.com/dusty-nv/jetson-containers.git
        cd jetson-containers
        ./build.sh your-container
```

## Troubleshooting

### Common Issues

1. **Network connectivity:**
   ```bash
   # Test proxy accessibility from build container
   docker run --rm alpine/curl curl http://host.docker.internal:8080/health
   ```

2. **SSL/TLS issues:**
   ```bash
   # Add trusted host for local proxy
   export PIP_TRUSTED_HOST="localhost,host.docker.internal"
   ```

3. **Package not found:**
   ```bash
   # Verify package is in proxy index
   curl http://localhost:8080/your-package-name/
   ```

### Debug Mode

Enable verbose pip output during builds:

```bash
export PIP_VERBOSE=3
export PIP_DEBUG=1
./build.sh your-container
```

## Best Practices

1. **Use specific package versions** in your Google Drive folder to ensure reproducible builds

2. **Monitor proxy logs** during builds:
   ```bash
   docker logs -f gdrive-pypi-proxy
   ```

3. **Cache proxy responses** for faster subsequent builds:
   ```bash
   # Mount cache volume
   docker run -d \
     -v pypi-cache:/tmp/cache \
     --name gdrive-pypi-proxy \
     gdrive-pypi-proxy
   ```

4. **Use health checks** to ensure proxy availability:
   ```bash
   # Wait for proxy to be healthy before building
   while ! curl -f http://localhost:8080/health; do
     echo "Waiting for proxy to be ready..."
     sleep 5
   done
   ```

## Security Considerations

- Ensure your Google Drive folder is appropriately secured
- Use internal networks for proxy communication in production
- Consider implementing authentication for the proxy in production environments
- Regularly update packages in your Google Drive folder

This integration allows jetson-containers to seamlessly access private or custom Python packages during the build process, enabling more flexible and customized container deployments.
