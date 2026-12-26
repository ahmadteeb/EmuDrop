import os
import sys
import json

class Config:
    """Application configuration settings"""
    # Application metadata
    APP_NAME = "EmuDrop" 
    
    # Layouts are written in units of a 960x720 screen, the narrowest shape we
    # support, and stretch to fill whatever extra width or height the device has.
    BASE_SCREEN_WIDTH = 960
    BASE_SCREEN_HEIGHT = 720
    SCREEN_WIDTH = 1280
    SCREEN_HEIGHT = 720
    SCALE_FACTOR = 1.0
    
    FPS_LIMIT_LOW_POWER = 30  # Lower FPS limit for devices like Trimui Smart Pro
    FRAME_TIME = int(1000 / FPS_LIMIT_LOW_POWER)  # Frame time in milliseconds (33.33ms for 30 FPS)

    # Directory paths
    BASE_DIR = os.path.abspath(os.path.dirname(sys.argv[0]))
    ASSETS_DIR = os.path.join(BASE_DIR, 'assets')
    DOWNLOAD_DIR = os.path.join(BASE_DIR, "downloads")  # For temporary downloads
    
    IMAGES_DIR = os.path.join(ASSETS_DIR, 'images')
    IMAGES_CONSOLES_DIR = os.path.join(IMAGES_DIR, 'consoles')
    IMAGES_CACHE_DIR = os.path.join(IMAGES_DIR, 'cache')
    FONTS_DIR = os.path.join(ASSETS_DIR, 'fonts')
    DEFAULT_IMAGE_PATH = os.path.join(IMAGES_DIR, 'default_image.png')

    # Load System OS
    with open(os.path.join(ASSETS_DIR, 'settings.json'), 'r') as f:
        SYSTEMS_OS = json.loads(f.read()).get('os', 'stock')
    
    # Load System Mapping
    with open(os.path.join(ASSETS_DIR, 'systems.json'), 'r', encoding='utf-8') as f:
        SYSTEMS_MAPPING = json.loads(f.read())
    
    # Load Scrapper Config
    with open(os.path.join(ASSETS_DIR, 'settings.json'), 'r') as f:
        scrapper = json.loads(f.read())['scrapper']
        SCRAPER_API_MEDIA_TYPE = scrapper['SCRAPER_API_MEDIA_TYPE']
        SCRAPER_API_MEDIA_WIDTH = scrapper['SCRAPER_API_MEDIA_WIDTH']
        SCRAPER_API_MEDIA_HEIGHT = scrapper['SCRAPER_API_MEDIA_HEIGHT']
        SCRAPER_API_SOFTNAME = scrapper['SCRAPER_API_SOFTNAME']
        SCRAPER_ENCODED_API_USERNAME = scrapper['SCRAPER_ENCODED_API_USERNAME']
        SCRAPER_ENCODED_API_PASSWORD = scrapper['SCRAPER_ENCODED_API_PASSWORD']
        SCRAPER_API_USERSSID = scrapper['SCRAPER_API_USERSSID']
        SCRAPER_API_SSPASS = scrapper['SCRAPER_API_SSPASS']
    
    # Font sizes, in layout units
    FONT_SIZES = {'title': 34, 'body': 25, 'small': 20}
    FONT_NAME = "arial.ttf"

    # Logging settings
    LOG_FILE = f'{APP_NAME}.log'
    LOG_LEVEL = 'INFO'
    
    # Image cache settings
    IMAGE_CACHE_MAX_SIZE_MB = 500
    IMAGE_DOWNLOAD_MAX_RETRIES = 3
    IMAGE_DOWNLOAD_RETRY_DELAYS = [1, 3, 5]  # Delays between retries in seconds
    IMAGE_DOWNLOAD_TIMEOUT = (3, 10)  # (connect timeout, read timeout)
    
    # Loading button mapping
    with open(os.path.join(ASSETS_DIR, 'settings.json'), 'r') as f:
        buttons = json.loads(f.read())['keyMapping']
        # Controller button mapping
        CONTROLLER_BUTTON_A = buttons['CONTROLLER_BUTTON_A']      
        CONTROLLER_BUTTON_B = buttons['CONTROLLER_BUTTON_B']     
        CONTROLLER_BUTTON_X = buttons['CONTROLLER_BUTTON_X']      
        CONTROLLER_BUTTON_Y = buttons['CONTROLLER_BUTTON_Y']    
        CONTROLLER_BUTTON_L = buttons['CONTROLLER_BUTTON_L']   
        CONTROLLER_BUTTON_R = buttons['CONTROLLER_BUTTON_R']     
        CONTROLLER_BUTTON_SELECT = buttons['CONTROLLER_BUTTON_SELECT'] 
        CONTROLLER_BUTTON_START = buttons['CONTROLLER_BUTTON_START']  
        
        # D-pad button mappings
        CONTROLLER_BUTTON_UP = buttons['CONTROLLER_BUTTON_UP']     
        CONTROLLER_BUTTON_DOWN = buttons['CONTROLLER_BUTTON_DOWN']   
        CONTROLLER_BUTTON_LEFT = buttons['CONTROLLER_BUTTON_LEFT']  
        CONTROLLER_BUTTON_RIGHT = buttons['CONTROLLER_BUTTON_RIGHT'] 

    # Holding a direction or L/R repeats after the delay (milliseconds)
    CONTROLLER_REPEAT_DELAY = 400
    CONTROLLER_REPEAT_RATE = 120
    
    # Animation settings
    ANIMATION_DURATION = 300  # milliseconds
    LOADING_ANIMATION_SPEED = 100  # milliseconds per frame
    IMAGE_LOAD_DELAY = 500  # milliseconds to wait before loading game images

    # Navigation constants
    VISIBLE_DOWNLOADS = 5
    MAX_CONCURRENT_DOWNLOADS = 4
    CARDS_PER_ROW = 3
    CARDS_PER_PAGE = 9  # 3x3 grid
    GAMES_PER_PAGE = 10
    
    # Animation timings
    LOADING_ANIMATION_SPEED = 100  # milliseconds per frame
    IMAGE_LOAD_DELAY = 500  # milliseconds to wait before loading new image
    
    # Network settings
    DOWNLOAD_CHUNK_SIZE = 8192
    TIMEOUT = 10  # seconds
    
    @classmethod
    def update_screen_size(cls, width, height):
        """Update the screen size and the scale every layout is computed from"""
        cls.SCREEN_WIDTH = width
        cls.SCREEN_HEIGHT = height
        cls.SCALE_FACTOR = min(width / cls.BASE_SCREEN_WIDTH, height / cls.BASE_SCREEN_HEIGHT)

    @classmethod
    def u(cls, units):
        """Convert layout units to pixels"""
        return int(units * cls.SCALE_FACTOR)

