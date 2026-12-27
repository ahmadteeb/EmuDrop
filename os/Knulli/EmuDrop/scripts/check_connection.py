import subprocess

def check_internet_connection():
    """
    Check internet connectivity by pinging 8.8.8.8
    Returns True if connection is available, False otherwise
    """
    try:
        subprocess.run(['ping', '-c', '1', '-W', '3', '8.8.8.8'],
                         stdout=subprocess.DEVNULL, 
                         stderr=subprocess.DEVNULL, 
                         check=True, timeout=5)
        return True
    except (subprocess.SubprocessError, OSError):
        return False

def run(infoScreen):
    infoScreen.show_message(message="Checking internet connection...")
    connection = check_internet_connection()
    if connection:
        infoScreen.show_message(message="Internet connection detected.", duration=0.25)
    else:
        infoScreen.show_message(message="No internet connection. Starting without checking for updates.", duration=1.5)
    
    return connection
