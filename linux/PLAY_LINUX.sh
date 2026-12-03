#!/bin/sh
cd "$(dirname "$0")"
python3 -c "import pygame" 2>/dev/null || python3 -m pip install --user pygame-ce || python3 -m pip install --user --break-system-packages pygame-ce
python3 main.py
