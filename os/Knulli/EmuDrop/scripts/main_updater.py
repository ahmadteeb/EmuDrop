from infoscreen import InfoScreen
import check_connection, app_ota, db_ota
import shutil
import sys
import traceback
from pathlib import Path

def remove_leftovers():
    """Free the space of downloads that were cut off, for example by an empty battery"""
    for name in ("downloads", "temp_extract"):
        shutil.rmtree(name, ignore_errors=True)
    for name in ("latest_release.zip", "catalog.db"):  # the catalog in use is in assets
        try:
            Path(name).unlink()
        except OSError:
            pass

if __name__ == '__main__':
    remove_leftovers()
    infoScreen = InfoScreen()
    connection = check_connection.run(infoScreen=infoScreen)
    if not connection:
        # Finished downloads and a RomM server at home still work offline, but not without a catalog
        ready = Path("assets/catalog.db").exists()
        if not ready:
            infoScreen.show_message("The first start needs the internet. Turn on Wi-Fi and try again. Press any button to exit.", wait_for_button="any")
        infoScreen.quit()
        sys.exit(0 if ready else 1)
        
    for updater in (app_ota, db_ota):
        try:
            updater.run(infoScreen=infoScreen)
        except Exception:  # a failed update must not keep the app from starting
            traceback.print_exc()
            infoScreen.show_message("Could not update. Starting anyway.", 1)
    infoScreen.quit()
    sys.exit(0)