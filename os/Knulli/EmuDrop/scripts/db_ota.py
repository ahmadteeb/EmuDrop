import requests
import shutil
from pathlib import Path

# Constants
REPO = "ahmadteeb/EmuDrop"
VERSION_FILE = "version.txt"
TIMEOUT = (5, 20)  # seconds to connect, and between two pieces of data
API_URL = f"https://api.github.com/repos/{REPO}/tags"
DB_FILE_NAME = "catalog.db"

def get_local_version():
    try:
        with open(VERSION_FILE, 'r') as f:
            lines = f.readlines()
            if len(lines) >= 2 and Path(f'assets/{DB_FILE_NAME}').exists():
                version = lines[1].strip()
                return version if version else "v0.0.0"
            return "v0.0.0"
    except FileNotFoundError:
        return "v0.0.0"

def get_latest_version():
    """The newest version, or None if it can't be looked up"""
    try:
        response = requests.get(API_URL, timeout=TIMEOUT)
        response.raise_for_status()
        tags = response.json()
        for tag in tags:
            version = tag['name']
            if version.endswith('-db'):
                version = version[:-3]  # Remove '-db' suffix
                if not version.startswith('v'):
                    version = f"v{version}"
                return version
        return None
    except Exception as e:
        print(f"Error getting latest version: {e}")
        return None

def download_latest_release(version):
    url = f"https://github.com/{REPO}/releases/download/{version}-db/catalog-{version}.db"
    try:
        response = requests.get(url, timeout=TIMEOUT, stream=True)
        response.raise_for_status()
        with open(DB_FILE_NAME, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)
        with open(DB_FILE_NAME, 'rb') as f:
            if f.read(15) != b'SQLite format 3':
                raise ValueError("this is not a catalog")
        return True
    except Exception as e:
        print(f"Error downloading release: {e}")
        return False

def clean_local_files():
    db_path = Path("assets") / DB_FILE_NAME
    if db_path.exists():
        db_path.unlink()

def move_db_file():
    assets_dir = Path("assets")
    assets_dir.mkdir(exist_ok=True)
    shutil.move(DB_FILE_NAME, assets_dir / DB_FILE_NAME)

def update_version_file(version):
    # Ensure the file exists and has at least 2 lines
    lines = []
    try:
        with open(VERSION_FILE, 'r') as f:
            lines = f.read().split('\n')
            lines[1] = f"{version}"
            
    except (FileNotFoundError, IndexError):
        lines.append(f"{version}")
        
    finally:
        with open(VERSION_FILE, 'w') as f:
            f.write('\n'.join(lines))
        

def run(infoScreen):
    
    infoScreen.show_message("Checking for update for database")
    
    local_version = get_local_version()
    latest_version = get_latest_version()
    
    print(f"Local version: {local_version}")
    print(f"Latest version: {latest_version}")
    
    if latest_version is None:
        infoScreen.show_message("Could not check for updates.", 1)
    elif local_version == latest_version:
        infoScreen.show_message(f"You are already on the latest version: {latest_version}", 0.25)
    else:
        infoScreen.show_message(f"New update available: {latest_version}", 0.5)
        infoScreen.show_message("Please wait, this may take a few moments...")
        
        if download_latest_release(latest_version):
            clean_local_files()
            move_db_file()
            update_version_file(latest_version)
            infoScreen.show_message("Database update complete.", 0.25)
        else:
            infoScreen.show_message("Error downloading update. Please try again later.", 1)