#!/usr/bin/env python3
"""
Google Drive PyPI Proxy Server

A simple proxy server that exposes Google Drive folder contents as a PyPI-compatible index.
This allows pip to install packages directly from Google Drive folders.
"""

import os
import re
import json
import logging
from urllib.parse import urlparse, parse_qs, unquote
from flask import Flask, render_template_string, redirect, abort, Response
import requests
from bs4 import BeautifulSoup

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Google Drive folder ID - can be set via environment variable
GDRIVE_FOLDER_ID = os.environ.get('GDRIVE_FOLDER_ID', '')
PROXY_PORT = int(os.environ.get('PROXY_PORT', 8080))
PROXY_HOST = os.environ.get('PROXY_HOST', '0.0.0.0')

# PyPI index HTML template
PYPI_INDEX_TEMPLATE = """<!DOCTYPE html>
<html>
<head>
    <title>Links for {{ package_name }}</title>
</head>
<body>
    <h1>Links for {{ package_name }}</h1>
    {% for file in files %}
    <a href="{{ file.url }}">{{ file.name }}</a><br/>
    {% endfor %}
</body>
</html>"""

PYPI_ROOT_TEMPLATE = """<!DOCTYPE html>
<html>
<head>
    <title>Simple Index</title>
</head>
<body>
    <h1>Simple Index</h1>
    {% for package in packages %}
    <a href="{{ package.name }}/">{{ package.name }}</a><br/>
    {% endfor %}
</body>
</html>"""

class GoogleDriveFile:
    def __init__(self, name, file_id, download_url):
        self.name = name
        self.file_id = file_id
        self.download_url = download_url
        
    def __repr__(self):
        return f"GoogleDriveFile(name='{self.name}', file_id='{self.file_id}')"

class GoogleDriveProxy:
    def __init__(self, folder_id):
        self.folder_id = folder_id
        self.session = requests.Session()
        
    def extract_folder_id(self, url):
        """Extract folder ID from various Google Drive URL formats"""
        patterns = [
            r'/folders/([a-zA-Z0-9-_]+)',
            r'id=([a-zA-Z0-9-_]+)',
            r'/drive/folders/([a-zA-Z0-9-_]+)'
        ]
        
        for pattern in patterns:
            match = re.search(pattern, url)
            if match:
                return match.group(1)
        return None
    
    def get_folder_contents(self, folder_id=None):
        """Get contents of Google Drive folder"""
        if not folder_id:
            folder_id = self.folder_id
            
        if not folder_id:
            raise ValueError("No folder ID provided")
            
        # Use the public folder view URL
        url = f"https://drive.google.com/drive/folders/{folder_id}"
        
        try:
            response = self.session.get(url)
            response.raise_for_status()
            
            # Parse the HTML to extract file information
            soup = BeautifulSoup(response.text, 'html.parser')
            
            files = []
            
            # Look for file data in the page (this is a simplified approach)
            # In practice, you might need to handle Google's dynamic loading
            scripts = soup.find_all('script')
            
            for script in scripts:
                if script.string and 'drive.google.com/file/d/' in script.string:
                    # Extract file IDs from the script content
                    file_id_pattern = r'"([a-zA-Z0-9-_]{25,})"'
                    matches = re.findall(file_id_pattern, script.string)
                    
                    for file_id in matches:
                        if len(file_id) >= 25:  # Google Drive file IDs are typically 25+ chars
                            # Try to get file info
                            file_info = self.get_file_info(file_id)
                            if file_info:
                                files.append(file_info)
                    
            return files
            
        except requests.RequestException as e:
            logger.error(f"Error fetching folder contents: {e}")
            return []
    
    def get_file_info(self, file_id):
        """Get file information from Google Drive"""
        try:
            # Use the file view URL to get file name
            url = f"https://drive.google.com/file/d/{file_id}/view"
            response = self.session.get(url, timeout=10)
            
            if response.status_code == 200:
                soup = BeautifulSoup(response.text, 'html.parser')
                
                # Try to extract filename from title or meta tags
                title = soup.find('title')
                if title and title.string:
                    filename = title.string.replace(' - Google Drive', '').strip()
                    
                    # Only include Python package files
                    if filename.endswith(('.whl', '.tar.gz', '.zip')):
                        download_url = f"https://drive.google.com/uc?id={file_id}&export=download"
                        return GoogleDriveFile(filename, file_id, download_url)
                        
        except Exception as e:
            logger.debug(f"Could not get info for file {file_id}: {e}")
            
        return None

# Initialize the proxy
proxy = GoogleDriveProxy(GDRIVE_FOLDER_ID)

@app.route('/')
def root_index():
    """Root PyPI index - lists all available packages"""
    try:
        files = proxy.get_folder_contents()
        
        # Group files by package name
        packages = {}
        for file in files:
            package_name = extract_package_name(file.name)
            if package_name:
                if package_name not in packages:
                    packages[package_name] = []
                packages[package_name].append(file)
        
        package_list = [{'name': name} for name in sorted(packages.keys())]
        
        return render_template_string(PYPI_ROOT_TEMPLATE, packages=package_list)
        
    except Exception as e:
        logger.error(f"Error in root index: {e}")
        return "Error fetching package index", 500

@app.route('/<package_name>/')
def package_index(package_name):
    """Package-specific index - lists all files for a package"""
    try:
        files = proxy.get_folder_contents()
        
        # Filter files for this package
        package_files = []
        for file in files:
            if extract_package_name(file.name) == package_name:
                package_files.append({
                    'name': file.name,
                    'url': f"/download/{file.file_id}/{file.name}"
                })
        
        if not package_files:
            abort(404)
            
        return render_template_string(PYPI_INDEX_TEMPLATE, 
                                    package_name=package_name, 
                                    files=package_files)
        
    except Exception as e:
        logger.error(f"Error in package index for {package_name}: {e}")
        return f"Error fetching package {package_name}", 500

@app.route('/download/<file_id>/<filename>')
def download_file(file_id, filename):
    """Proxy download requests to Google Drive"""
    try:
        # Get the direct download URL
        download_url = f"https://drive.google.com/uc?id={file_id}&export=download"
        
        # Stream the file from Google Drive
        response = requests.get(download_url, stream=True)
        response.raise_for_status()
        
        # Return the file with appropriate headers
        def generate():
            for chunk in response.iter_content(chunk_size=8192):
                if chunk:
                    yield chunk
                    
        return Response(generate(), 
                       headers={
                           'Content-Type': response.headers.get('Content-Type', 'application/octet-stream'),
                           'Content-Disposition': f'attachment; filename="{filename}"'
                       })
        
    except requests.RequestException as e:
        logger.error(f"Error downloading file {file_id}: {e}")
        abort(404)

@app.route('/health')
def health_check():
    """Health check endpoint"""
    return {'status': 'healthy', 'folder_id': GDRIVE_FOLDER_ID}

def extract_package_name(filename):
    """Extract package name from wheel or sdist filename"""
    # Handle wheel files (.whl)
    if filename.endswith('.whl'):
        # Format: {package}-{version}-{python tag}-{abi tag}-{platform tag}.whl
        parts = filename.split('-')
        if len(parts) >= 2:
            return parts[0].lower().replace('_', '-')
    
    # Handle source distributions (.tar.gz)
    elif filename.endswith('.tar.gz'):
        # Format: {package}-{version}.tar.gz
        basename = filename[:-7]  # Remove .tar.gz
        parts = basename.split('-')
        if len(parts) >= 2:
            return parts[0].lower().replace('_', '-')
    
    # Handle zip files
    elif filename.endswith('.zip'):
        basename = filename[:-4]  # Remove .zip
        parts = basename.split('-')
        if len(parts) >= 2:
            return parts[0].lower().replace('_', '-')
    
    return None

def set_folder_id_from_url(url):
    """Set folder ID from Google Drive URL"""
    global proxy
    folder_id = proxy.extract_folder_id(url)
    if folder_id:
        proxy.folder_id = folder_id
        return folder_id
    return None

if __name__ == '__main__':
    if not GDRIVE_FOLDER_ID:
        print("Error: GDRIVE_FOLDER_ID environment variable not set")
        print("Usage: GDRIVE_FOLDER_ID=your_folder_id python proxy.py")
        exit(1)
    
    logger.info(f"Starting Google Drive PyPI Proxy on {PROXY_HOST}:{PROXY_PORT}")
    logger.info(f"Serving folder: {GDRIVE_FOLDER_ID}")
    
    app.run(host=PROXY_HOST, port=PROXY_PORT, debug=False)
