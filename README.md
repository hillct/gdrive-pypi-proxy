# Google Drive PyPI Proxy

A lightweight proxy server that exposes Google Drive folder contents as a PyPI-compatible package index. This allows `pip` to install Python packages directly from Google Drive folders, which is particularly useful for private packages or when working in restricted environments.

## Features

- ✅ Serves Google Drive folders as PyPI-compatible indexes
- ✅ Supports wheel files (`.whl`), source distributions (`.tar.gz`), and zip files
- ✅ Minimal Alpine-based Docker container
- ✅ Health check endpoint
- ✅ Automatic package name extraction and grouping
- ✅ Non-root container execution for security

## Quick Start

### Using Docker (Recommended)

1. **Build the container:**
   ```bash
   docker build -t gdrive-pypi-proxy .
   ```

2. **Run with your Google Drive folder ID:**
   ```bash
   docker run -d \
     --name gdrive-pypi-proxy \
     -p 8080:8080 \
     -e GDRIVE_FOLDER_ID="1macyG38SGCiazkiVfvQDahkAHgjhT6Mi" \
     gdrive-pypi-proxy
   ```

3. **Test the proxy:**
   ```bash
   curl http://localhost:8080/
   curl http://localhost:8080/health
   ```

### Using Python Directly

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Run the proxy:**
   ```bash
   export GDRIVE_FOLDER_ID="1macyG38SGCiazkiVfvQDahkAHgjhT6Mi"
   python proxy.py
   ```

## Configuration

### Environment Variables

| Variable | Description | Default | Required |
|----------|-------------|---------|----------|
| `GDRIVE_FOLDER_ID` | Google Drive folder ID containing Python packages | None | Yes |
| `PROXY_PORT` | Port to run the proxy server on | 8080 | No |
| `PROXY_HOST` | Host to bind the proxy server to | 0.0.0.0 | No |

### Getting the Google Drive Folder ID

Extract the folder ID from your Google Drive URL:

- **From:** `https://drive.google.com/drive/folders/1macyG38SGCiazkiVfvQDahkAHgjhT6Mi`
- **Extract:** `1macyG38SGCiazkiVfvQDahkAHgjhT6Mi`

## Google Drive Setup

### 1. Prepare Your Package Folder

1. Create a Google Drive folder
2. Upload your Python packages (`.whl`, `.tar.gz`, or `.zip` files)
3. **Make the folder publicly viewable:**
   - Right-click the folder → "Share"
   - Change access to "Anyone with the link can view"
   - Click "Done"

### 2. Supported File Formats

The proxy automatically detects and serves:

- **Wheel files:** `package-1.0.0-py3-none-any.whl`
- **Source distributions:** `package-1.0.0.tar.gz`
- **Zip archives:** `package-1.0.0.zip`

## Using with pip

Once the proxy is running, you can install packages using:

```bash
# Install a specific package
pip install --index-url http://localhost:8080/ package-name

# Install with fallback to PyPI
pip install --extra-index-url http://localhost:8080/ package-name

# Install from requirements.txt
pip install -r requirements.txt --extra-index-url http://localhost:8080/
```

## API Endpoints

| Endpoint | Description |
|----------|-------------|
| `/` | Root PyPI index (lists all packages) |
| `/<package-name>/` | Package-specific index (lists all versions) |
| `/download/<file-id>/<filename>` | Direct file download |
| `/health` | Health check endpoint |

## Docker Compose

Create a `docker-compose.yml` file:

```yaml
version: '3.8'

services:
  gdrive-pypi-proxy:
    build: .
    ports:
      - "8080:8080"
    environment:
      - GDRIVE_FOLDER_ID=1macyG38SGCiazkiVfvQDahkAHgjhT6Mi
    healthcheck:
      test: ["CMD", "wget", "--no-verbose", "--tries=1", "--spider", "http://localhost:8080/health"]
      interval: 30s
      timeout: 10s
      retries: 3
    restart: unless-stopped
```

Run with:
```bash
docker-compose up -d
```

## Deployment Options

### Local Development
```bash
python proxy.py
```

### Docker
```bash
docker run -p 8080:8080 -e GDRIVE_FOLDER_ID="your_folder_id" gdrive-pypi-proxy
```

### Kubernetes
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: gdrive-pypi-proxy
spec:
  replicas: 2
  selector:
    matchLabels:
      app: gdrive-pypi-proxy
  template:
    metadata:
      labels:
        app: gdrive-pypi-proxy
    spec:
      containers:
      - name: proxy
        image: gdrive-pypi-proxy:latest
        ports:
        - containerPort: 8080
        env:
        - name: GDRIVE_FOLDER_ID
          value: "1macyG38SGCiazkiVfvQDahkAHgjhT6Mi"
        livenessProbe:
          httpGet:
            path: /health
            port: 8080
          initialDelaySeconds: 30
          periodSeconds: 30
```

## Limitations

1. **Google Drive Rate Limits:** Google Drive may rate limit requests. Consider caching for high-traffic usage.

2. **Large Files:** Very large packages may timeout. Increase timeout values if needed.

3. **Authentication:** Currently only supports public folders. For private folders, you'd need to implement OAuth2.

4. **Dynamic Content:** Google Drive uses dynamic loading, so some files might not be detected immediately.

## Troubleshooting

### Common Issues

1. **"No folder ID provided" error:**
   - Ensure `GDRIVE_FOLDER_ID` environment variable is set
   - Verify the folder ID is correct

2. **Empty package index:**
   - Ensure the Google Drive folder is publicly accessible
   - Check that files are valid Python packages (`.whl`, `.tar.gz`, `.zip`)
   - Verify folder contains files (not just subfolders)

3. **Download failures:**
   - Confirm files are not corrupted in Google Drive
   - Check Google Drive sharing permissions

### Debugging

Enable debug logging by modifying the proxy script:
```python
logging.basicConfig(level=logging.DEBUG)
```

Or run with verbose output:
```bash
docker run --rm -it -e GDRIVE_FOLDER_ID="your_folder_id" gdrive-pypi-proxy
```

## Security Considerations

- The container runs as a non-root user
- No authentication is implemented (suitable for internal networks)
- Consider running behind a reverse proxy with authentication for production use
- Google Drive folder must be publicly accessible

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## License

This project is provided as-is for educational and development purposes. Please ensure compliance with Google Drive's Terms of Service when using this proxy.
