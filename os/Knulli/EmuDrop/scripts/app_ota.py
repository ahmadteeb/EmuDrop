import json
import re
import requests
import zipfile
import shutil
from pathlib import Path

# Constants
REPO = "ahmadteeb/EmuDrop"
VERSION_FILE = "version.txt"
TIMEOUT = (5, 20)  # seconds to connect, and between two pieces of data
API_URL = f"https://api.github.com/repos/{REPO}/tags"
ZIP_FILE_NAME = "EmuDropKnulli.zip"

def get_local_version():
    try:
        with open(VERSION_FILE, 'r') as f:
            version = f.readline().strip()
            return version if version else "v0.0.0"
    except FileNotFoundError:
        return "v0.0.0"

def version_key(version):
    """'v2.1.6-noggy5' -> ([2, 1, 6], 5), so that versions can be compared"""
    number, _, own = version.lstrip('v').partition('-')
    return [int(n) for n in re.findall(r'\d+', number)], int((re.findall(r'\d+', own) or [0])[0])

def get_latest_version():
    """The newest version, "" if there are none yet, or None if it can't be looked up"""
    try:
        response = requests.get(API_URL, timeout=TIMEOUT)
        response.raise_for_status()
        versions = [tag['name'] for tag in response.json() if not tag['name'].endswith('-db')]
        versions = [version if version.startswith('v') else f"v{version}" for version in versions]
        return max(versions, key=version_key, default="")
    except Exception as e:
        print(f"Error getting latest version: {e}")
        return None

def download_latest_release(version):
    url = f"https://github.com/{REPO}/releases/download/{version}/{ZIP_FILE_NAME}"
    try:
        response = requests.get(url, timeout=TIMEOUT, stream=True)
        response.raise_for_status()
        with open("latest_release.zip", 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)
        return True
    except Exception as e:
        print(f"Error downloading release: {e}")
        return False

def install_new_version():
    """Replace the app with the downloaded release. Nothing is deleted unless it is complete."""
    temp_dir = Path("temp_extract")
    try:
        shutil.rmtree(temp_dir, ignore_errors=True)
        with zipfile.ZipFile("latest_release.zip", 'r') as zip_ref:
            zip_ref.extractall(temp_dir)
        new_app = next(temp_dir.glob("*/EmuDrop")).parent
    except (OSError, zipfile.BadZipFile, StopIteration) as e:
        print(f"Error extracting files: {e!r}")
        shutil.rmtree(temp_dir, ignore_errors=True)
        return False
    finally:
        Path("latest_release.zip").unlink()
    
    keep_button_mapping(new_app)
    # Keep the downloaded catalog, its version, and the user's RomM login and language
    for kept in (Path("assets/catalog.db"), Path("assets/romm.json"), Path("assets/language.txt")):
        if kept.exists():
            shutil.move(str(kept), str(new_app / "assets"))
    for item in Path('.').iterdir():
        if item.name in (temp_dir.name, VERSION_FILE):
            continue
        shutil.rmtree(item) if item.is_dir() else item.unlink()
    for item in new_app.iterdir():
        if item.name != VERSION_FILE:
            shutil.move(str(item), item.name)
    shutil.rmtree(temp_dir)
    return True

def keep_button_mapping(new_app):
    """Carry the mapped buttons over, so they don't have to be set up again after every update"""
    try:
        old_settings = json.loads(Path("assets/settings.json").read_text())
        mapping = old_settings["keyMapping"]
        # Older versions saved a hat D-pad as a direction like [0, 1], which the app can't read
        directions = {(0, 1): 1, (1, 0): 2, (0, -1): 4, (-1, 0): 8}
        mapping = {key: directions[tuple(value)] if isinstance(value, list) else value
                   for key, value in mapping.items()}
        new_settings = new_app / "assets/settings.json"
        settings = json.loads(new_settings.read_text())
        if mapping and not settings["keyMapping"]:
            settings["keyMapping"] = mapping
            if old_settings.get("keyMappingFromKnulli"):
                settings["keyMappingFromKnulli"] = True
            new_settings.write_text(json.dumps(settings, indent=4))
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        print(f"Error keeping the button mapping: {e!r}")

def update_version_file(version):
    # Ensure the file exists and has at least 2 lines
    lines = []
    try:
        with open(VERSION_FILE, 'r') as f:
            lines = f.read().split('\n')
            lines[0] = f"{version}"
            
    except (FileNotFoundError, IndexError):
        lines.append(f"{version}")
        
    finally:
        with open(VERSION_FILE, 'w') as f:
            f.write('\n'.join(lines))

def run(infoScreen):
    infoScreen.show_message("Checking for update for EmuDrop")
    
    local_version = get_local_version()
    latest_version = get_latest_version()
    
    print(f"Local version: {local_version}")
    print(f"Latest version: {latest_version}")
    
    if latest_version is None:
        infoScreen.show_message("Could not check for updates.", 1)
    elif version_key(latest_version) <= version_key(local_version):  # never go back to an older one
        infoScreen.show_message(f"You are already on the latest version: {local_version}", 0.25)
    else:
        infoScreen.show_message(f"New update available: {latest_version}", 0.5)
        infoScreen.show_message("Please wait, this may take a few moments...")
        
        if download_latest_release(latest_version) and install_new_version():
            update_version_file(latest_version)
            infoScreen.show_message("EmuDrop update complete.", 0.25)
        else:
            infoScreen.show_message("Error downloading update. Please try again later.", 1)