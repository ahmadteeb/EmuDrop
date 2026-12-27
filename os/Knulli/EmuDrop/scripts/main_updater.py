from infoscreen import InfoScreen
import check_connection, app_ota, db_ota
import sys
from pathlib import Path

if __name__ == '__main__':
    infoScreen = InfoScreen()
    connection = check_connection.run(infoScreen=infoScreen)
    if not connection:
        # Finished downloads and a RomM server at home still work offline, but not without a catalog
        ready = Path("assets/catalog.db").exists()
        if not ready:
            infoScreen.show_message("The first start needs the internet. Turn on Wi-Fi and try again. Press any button to exit.", wait_for_button="any")
        infoScreen.quit()
        sys.exit(0 if ready else 1)
        
    app_ota.run(infoScreen=infoScreen)
    db_ota.run(infoScreen=infoScreen)
    infoScreen.quit()
    sys.exit(0)