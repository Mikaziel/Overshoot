"""Ajustes do piloto. As medidas do mundo são em blocos do mapa."""

import math
from typing import NamedTuple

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
PULSE = (125, 245, 225)
VIOLET = (199, 120, 248)

OVERLOAD_MAX = 100
OVERLOAD_PER_HIT = 17
UPGRADED_OVERLOAD_PER_HIT = 25
OVERLOAD_COOLDOWN = 1.15
PULSE_MARK_SECONDS = 4
PULSE_MARK_BONUS = 25
GUARD_SECONDS = .9
GUARD_RANGE = 2.6
GUARD_CONE = math.cos(math.radians(55))
RETURN_RECHARGE = .65
DASH_RECHARGE = 1.6
FAST_DASH_RECHARGE = 1.15
ESCAPE_SECONDS = 30.0
EXTRACTION_INTERVAL = 5
SENTINEL_CRATE_WAVES = (5, 15)


PISTOL, SHOTGUN, PULSE_RIFLE, RAM_GAUNTLET, MAGNETIC, DISC = range(6)
STARTER_WEAPONS = (PISTOL, SHOTGUN)
SENTINEL_REWARDS = (PULSE_RIFLE, RAM_GAUNTLET)


class WeaponMod(NamedTuple):
    weapon: int
    name: str
    detail: str


MODS = {
    "ricochet": WeaponMod(PISTOL, "RICOCHETE", "A pistola reflete um tiro em metal."),
    "impact": WeaponMod(SHOTGUN, "IMPACTO", "A escopeta empurra criaturas próximas."),
    "quick_cycle": WeaponMod(SHOTGUN, "CICLO RAPIDO", "Escopeta com intervalo entre tiros de 0,65 s."),
    "concentrated": WeaponMod(SHOTGUN, "DISPARO CONCENTRADO", "Troca os sete fragmentos por um tiro preciso."),
    "recoil_jump": WeaponMod(SHOTGUN, "SALTO DE RECUO", "Acertar de perto impulsiona você para trás."),
    "rhythm_break": WeaponMod(PULSE_RIFLE, "QUEBRA DE RITMO", "Três pulsos no mesmo alvo interrompem o preparo."),
    "fourth_pulse": WeaponMod(PULSE_RIFLE, "QUARTO PULSO", "Carabina com quatro pulsos por rajada."),
    "pulse_marker": WeaponMod(PULSE_RIFLE, "PULSO MARCADOR", "Três pulsos marcam por 4 s. Outra arma causa +25."),
    "return": WeaponMod(RAM_GAUNTLET, "RETORNO", "Acertar a investida reduz em 0,65 s a recarga do dash."),
    "double_charge": WeaponMod(MAGNETIC, "CARGA DUPLA", "Fixe duas cargas menores e detone juntas."),
    "reinforced_magnet": WeaponMod(MAGNETIC, "ÍMÃ REFORÇADO", "A carga tem um raio de explosão maior."),
    "impact_brake": WeaponMod(RAM_GAUNTLET, "FREIO DE IMPACTO", "Clique de novo na investida para frear e emitir uma onda."),
    "shockwave": WeaponMod(RAM_GAUNTLET, "ABALO", "A Manopla atinge criaturas próximas do impacto."),
}
CAMPAIGN_MODS = ("ricochet", "impact")
MAGNETIC_MODS = ("reinforced_magnet", "double_charge")

WEAPONS = (
    {"name": "PISTOLA", "interval": 0.28, "damage": 24, "pellets": 1,
     "spread": 0.008, "range": 19.0, "detail": "Tiro preciso. Municao infinita."},
    {"name": "ESCOPETA", "interval": 0.85, "damage": 16, "pellets": 7,
     "spread": 0.095, "range": 12.0, "detail": "Sete fragmentos por disparo. Usa cartuchos."},
    {"name": "CARABINA SENTINELA", "interval": .64, "damage": 21, "pellets": 1,
     "spread": .02, "range": 16.0, "burst": 3, "spacing": .09,
     "detail": "Rajada de tres pulsos com recarga de energia."},
    {"name": "MANOPLA DE INVESTIDA", "interval": 1.05, "damage": 100, "duration": .21, "speed": 11,
     "detail": "Avanco curto. Causa dano no primeiro contato."},
    {"name": "LANÇADOR MAGNÉTICO", "interval": .35, "damage": 125, "range": 14, "radius": 2.6,
     "detail": "Um clique arma a carga na parede. Outro detona."},
    {"name": "DISCO DE RETORNO", "interval": .50, "damage": 32, "range": 6, "speed": 9,
     "detail": "Atravessa criaturas e volta para sua posição."},
)

SENTINEL_KINDS = ("sentinel", "mini_sentinel")
BOSS_KINDS = (*SENTINEL_KINDS, "machinist", "guardian")

SCRAP_LIFT_SECONDS = 1.35
SCRAP_PLATE_CYCLE = SCRAP_LIFT_SECONDS + 3.2

ENEMIES = {
    "guardian": {"name": "GUARDIÃO DA REFRIGERAÇÃO", "hp": 320, "speed": 0,
                 "radius": .42, "damage": 24, "score": 1600},
    "sentinel": {"name": "SENTINELA", "hp": 350, "speed": 1.02,
                 "radius": 0.39, "damage": 26, "score": 1000},
    "mini_sentinel": {"name": "MINISSENTINELA", "hp": 195, "speed": 1.48,
                      "radius": 0.32, "damage": 19, "score": 800},
    "runner": {"name": "CORREDOR", "hp": 48, "speed": 1.05,
               "radius": 0.20, "damage": 9, "score": 100},
    "spitter": {"name": "CUSPIDOR", "hp": 72, "speed": 0.65,
                "radius": 0.23, "damage": 12, "score": 150},
    "weaver": {"name": "TECELAO", "hp": 78, "speed": 0.72,
               "radius": 0.23, "damage": 8, "score": 200},
    "flanker": {"name": "FLANQUEADOR", "hp": 85, "speed": 1.42,
                "radius": 0.22, "damage": 11, "score": 220},
    "drainer": {"name": "DRENADOR", "hp": 98, "speed": .82,
                "radius": .25, "damage": 10, "score": 240},
    "digger": {"name": "ESCAVADOR", "hp": 95, "speed": .7,
               "radius": .25, "damage": 22, "score": 250},
    "saboteur": {"name": "SABOTADOR", "hp": 67, "speed": 1.4,
                 "radius": .22, "damage": 10, "score": 200},
    "machinist": {"name": "MAQUINISTA", "hp": 365, "speed": 0,
                  "radius": .42, "damage": 24, "score": 1500},
    "amplifier": {"name": "AMPLIFICADOR", "hp": 80, "speed": .57,
                  "radius": .23, "damage": 9, "score": 250},
    "scrapper": {"name": "SUCATEIRO", "hp": 122, "speed": .78,
                 "radius": .27, "damage": 14, "score": 275},
    "shield": {"name": "ESCUDEIRO", "hp": 115, "speed": .69,
               "radius": .29, "damage": 15, "score": 250},
    "brute": {"name": "BRUTAMONTE", "hp": 190, "speed": 0.48,
              "radius": 0.29, "damage": 20, "score": 300},
}
