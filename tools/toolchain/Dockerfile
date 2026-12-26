# The binary only runs where glibc is at least as new as the one it was built with.
# TrimUI firmware is old, so build on Debian 10 (glibc 2.28).
# This image already contains binutils, which PyInstaller needs.
FROM python:3.11-buster

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

WORKDIR /root/workspace
CMD ["/bin/bash"]
