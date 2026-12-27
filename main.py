"""
Main entry point for the Game Downloader application.

This module initializes and runs the main application loop, handling any top-level
exceptions that might occur during execution.
"""
from typing import NoReturn
from app import GameDownloaderApp
from utils.logger import logger
import logging
import os
import sys

def main() -> NoReturn:
    """
    Main entry point for the game downloader application.
    
    Initializes the GameDownloaderApp and handles any uncaught exceptions,
    ensuring they are properly logged before the application exits.
    """
    try:
        #load .env file if in development
        if not getattr(sys, 'frozen', False):
            from dotenv import load_dotenv
            load_dotenv()
            logger.info("Environment variables have been loaded successfully from .env file")
            
        app = GameDownloaderApp()
        app.run()
    except KeyboardInterrupt:
        logger.info("Application terminated by user")
    except Exception as e:
        logger.error(f"Application failed to start: {e}", exc_info=True)
    finally:
        # Everything is saved and downloads are stopped by now. A plain exit would still wait, with a
        # black screen, for a cover search that can take half a minute.
        logging.shutdown()
        os._exit(0)

if __name__ == "__main__":
    main()