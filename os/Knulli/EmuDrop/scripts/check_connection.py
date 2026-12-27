import queue
import socket
import threading
import time

# Any one of these is enough. The last two need no name lookup, so that a slow DNS server does not look like no Wi-Fi.
SERVERS = [("github.com", 443), ("www.google.com", 443), ("1.1.1.1", 443), ("8.8.8.8", 53)]
ROUNDS = 3  # Wi-Fi that was asleep often misses the first try
TIMEOUT = 3

def try_server(server, results):
    try:
        socket.create_connection(server, timeout=TIMEOUT).close()
        results.put((server, None))
    except OSError as e:
        results.put((server, e))

def check_internet_connection():
    """True as soon as one server answers. A single ping is not enough: many networks drop those."""
    for number in range(ROUNDS):
        results = queue.Queue()
        for server in SERVERS:
            threading.Thread(target=try_server, args=(server, results), daemon=True).start()
        started = end = time.monotonic()
        end += TIMEOUT + 0.5
        for _ in SERVERS:
            try:
                server, error = results.get(timeout=max(0.01, end - time.monotonic()))
            except queue.Empty:
                print(f"Try {number + 1}: no answer in time")
                break
            if error is None:
                print(f"Online: {server[0]} answered")
                return True
            print(f"Try {number + 1}: {server[0]}: {error}")
        if number < ROUNDS - 1:
            time.sleep(max(0, 1 - (time.monotonic() - started)))  # errors can come at once while Wi-Fi reconnects
    return False

def run(infoScreen):
    infoScreen.show_message(message="Checking internet connection...")
    connection = check_internet_connection()
    if connection:
        infoScreen.show_message(message="Internet connection detected.", duration=0.25)
    else:
        infoScreen.show_message(message="No internet connection. Starting without checking for updates.", duration=1.5)
    
    return connection
