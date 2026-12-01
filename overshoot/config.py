"""Ajustes do piloto. As medidas do mundo são em blocos do mapa."""

import math

WIDTH, HEIGHT = 480, 270
FOV = math.radians(70)
PROJECTION = WIDTH / (2 * math.tan(FOV / 2))
MAX_DISTANCE = 25.0
PLAYER_RADIUS = 0.20
PLAYER_SPEED = 2.7
MOUSE_SENSITIVITY = 0.0026
FPS = 60

INK = (10, 16, 23)
PAPER = (230, 225, 206)
MUTED = (139, 160, 161)
ORANGE = (246, 109, 61)
CYAN = (88, 215, 202)
RED = (218, 61, 65)

WEAPONS = (
    {"name": "PISTOLA", "interval": 0.28, "damage": 24, "pellets": 1,
     "spread": 0.008, "range": 19.0},
    {"name": "ESCOPETA", "interval": 0.85, "damage": 16, "pellets": 7,
     "spread": 0.095, "range": 12.0},
)

ENEMIES = {
    "runner": {"name": "CORREDOR", "hp": 48, "speed": 1.05,
               "radius": 0.20, "damage": 9, "score": 100},
    "spitter": {"name": "CUSPIDOR", "hp": 72, "speed": 0.65,
                "radius": 0.23, "damage": 12, "score": 150},
    "brute": {"name": "BRUTAMONTE", "hp": 190, "speed": 0.48,
              "radius": 0.29, "damage": 20, "score": 300},
}
