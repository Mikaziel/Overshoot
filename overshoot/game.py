"""Jogo, renderização por raycasting e interface do piloto Overshoot."""

from collections import deque
from dataclasses import dataclass, replace
import math
import random
from pathlib import Path

import pygame

from . import __version__
from .art import Art
from .audio import Audio
from .cargo import CargoLevel, RailLevel, SortingLevel, YardLevel
from .checkpoints import (CHECKPOINT_LABELS, OVERLOAD_VARIANTS, Checkpoint,
                          load_checkpoint, write_checkpoint)
from .config import (BOSS_KINDS, CAMPAIGN_MODS, CYAN, DASH_RECHARGE, DISC, ENEMIES, ESCAPE_SECONDS, EXTRACTION_INTERVAL,
                     FAST_DASH_RECHARGE, FOV, FPS, GUARD_CONE, GUARD_RANGE, GUARD_SECONDS, HEIGHT, INK, MAGNETIC, MAGNETIC_MODS, MAX_DISTANCE,
                     MODS, MOUSE_SENSITIVITY, MUTED, ORANGE, OVERLOAD_COOLDOWN,
                     OVERLOAD_MAX, OVERLOAD_PER_HIT, PAPER, PLAYER_RADIUS, UPGRADED_OVERLOAD_PER_HIT,
                     PISTOL, PLAYER_SPEED, PROJECTION, PULSE, PULSE_MARK_BONUS, PULSE_MARK_SECONDS, PULSE_RIFLE,
                     RAM_GAUNTLET, RED, RETURN_RECHARGE, SCRAP_PLATE_CYCLE, SENTINEL_CRATE_WAVES, SENTINEL_KINDS, SENTINEL_REWARDS, SHOTGUN,
                     STARTER_WEAPONS, VIOLET, WEAPONS, WIDTH)
from .command import COMMAND_ENDINGS, COMMAND_ENDING_TITLES, COMMAND_OPTIONS, CommandLevel
from .cooling import CoolingLevel, DRAIN_AMOUNT, DRAIN_RANGE, DRAIN_TICK
from .contracts import (CARGO_TARGET_SECONDS, CONTRACTS, ESCAPE_CONTRACT_TIME,
                        ESCAPE_TARGET_HEALTH, ESCAPE_TARGET_KILLS, PRECISION_MIN_SHOTS,
                        PRECISION_PERCENT, SECTOR_TARGET_HEALTH, SECTOR_TARGET_SECONDS,
                        YARD_TARGET_SECONDS, ContractProgress)
from .disc import ReturningDisc
from .incursion import (ARENA_BETS, ARENA_IMPROVEMENTS, ARENA_TRADEOFFS, BET_POINTS, BET_TIME_LIMIT, CONTRACT_BY_KEY,
                        DASH_PULSE_CHARGE, DASH_PULSE_SECONDS, DEFENSE_SECONDS, ESCORT_BLOCK_RANGE,
                        ESCORT_PLAYER_RANGE, ESCORT_SPEED, HEAVY_FIRE_DAMAGE, HEAVY_FIRE_INTERVAL,
                        INCURSION_CONTRACTS, LIGHT_DASH_FACTOR, RELAY_SHELLS, RISK_CACHE_HEALTH,
                        RISK_CACHE_LABEL, RISK_CACHE_POINTS, RISK_CACHE_SHELLS, RISK_HEALTH_MULTIPLIER,
                        TERMINAL_HIT_DAMAGE,
                        TERMINAL_INTEGRITY, ArenaAttempt, ArenaBet, ArenaRun, CellEscort, IncursionBoard, TerminalDefense)
from .records import (format_duration, load_contract_progress, load_incursion_board, load_incursion_pin, load_rail_splits,
                      load_record, load_stage_times, load_stage_trail, load_unlock, record_path, save_contracts,
                      save_incursion_board, save_record, save_stage_time, write_json)
from .settings import Settings, load_settings, save_settings
from .settings_menu import SettingsMenu
from .stages import ArenaLevel, ReactorLevel, SwitchingArena, WAVE_SIZES, WarehouseArena
from .suspension import IncursionSuspension, load_suspension, save_suspension
from .training import (LAB_TARGETS, TRAINING_GROUP_HINT, TRAINING_GROUP_LIMIT, TRAINING_HINTS,
                       TRAINING_SPECIAL, TRAINING_TARGETS, TrainingAttempt, create_training_level)
from .world import Barrier, Enemy, Level, Pickup, Projectile, ReturnLevel, ray_circle


ARENA_LEVELS = (ArenaLevel, WarehouseArena, SwitchingArena)

CHOICES = {
    "arena_map": tuple((level.name, level.description) for level in ARENA_LEVELS),
    "command_route": COMMAND_OPTIONS,
    "rail_route": (("RAMAL CURTO", "Corredor estreito e percurso direto."),
                   ("RAMAL LONGO", "Percurso maior com cobertura e suprimentos.")),
    "power": (("ILUMINACAO", "Enxergue mais longe e siga pela rota externa."),
              ("ELEVADOR", "Abra o atalho central com luz de emergência.")),
    "loadout": (("FENDA", "Atravessa criaturas alinhadas até atingir uma parede."),
                ("ONDA", "Atinge e empurra criaturas próximas ao seu redor."),
                ("REBOTE", "Concentra o dano em um alvo e reflete em metal."),
                ("GUARDA", "Dissipa projéteis que vêm pela frente por 0,9 s.")),
    "new_campaign": (("VOLTAR", "Mantenha o checkpoint salvo."),
                     ("NOVA CAMPANHA", "Substitua o checkpoint e comece no Setor 07.")),
    "endless": (("EXTRAIR", "Encerre a incursão e guarde o resultado."),
                ("CONTINUAR", "Escolha uma recompensa e encare outra onda.")),
}
ARENA_REWARDS = {
    "health": ("PRIMEIROS SOCORROS", "Recupere até 35 pontos de vida."),
    "shells": ("CARTUCHOS", "Receba até 10 cartuchos para a escopeta."),
    "supplies": ("RESERVA MISTA", "Recupere 18 de vida e receba 4 cartuchos."),
    "armament": ("MOD DE ARMA", "Escolha um de dois mods sorteados."),
    "charge": ("RECARGA", "Encha a barra de Sobrecarga."),
    "dash": ("DASH RAPIDO", "Recarga reduzida de 1,6 para 1,15 s."),
    "capacitor": ("CAPACITOR", "Cada acerto carrega 25 da Sobrecarga."),
    "dash_pulse": ("PULSO DO DASH", "1º acerto após o dash dá +12 de Sobrecarga."),
    "impact_swap": ("TROCA DE IMPACTO", "Acerte, troque de arma e acerte de novo: +25% de dano."),
    "light_dash": ("DASH LEVE", "Recarga do dash −25% | Carga por acerto −25%."),
    "shell_relay": ("ESTOQUE DE CAMPO", "+4 cartuchos por onda | Cura pela metade."),
    "heavy_fire": ("FOGO PESADO", "Dano das armas +20% | Intervalo +25%."),
    "sentinel_crate": ("CAIXA DA SENTINELA", "Carabina ou Manopla por esta incursão (50% cada)."),
}
ARENA_SUPPLIES = ("health", "shells", "supplies")
MENU_CAMPAIGN = pygame.Rect(23, 151, 138, 38)
MENU_ARENA = pygame.Rect(171, 151, 138, 38)
MENU_TRAINING = pygame.Rect(319, 151, 138, 38)
MENU_CHOICES = ("loadout", "new_campaign", "arena_map")
MENU_STAGES = pygame.Rect(23, 209, 138, 24)
MENU_LOADOUT = pygame.Rect(171, 209, 138, 24)
MENU_CONTRACTS = pygame.Rect(319, 209, 138, 24)
MENU_NEW_CAMPAIGN = pygame.Rect(23, 191, 138, 17)
MENU_SETTINGS = pygame.Rect(151, 237, 178, 23)
CONTRACT_BACK = pygame.Rect(63, 219, 166, 28)
CONTRACT_REFRESH = pygame.Rect(251, 219, 166, 28)
OVERLAY_BUTTON = pygame.Rect(130, 154, 220, 32)
INC_CONTRACT_ROWS = tuple(pygame.Rect(42, 49 + index * 27, 396, 24) for index in range(6))
INC_CONTRACTS_BUTTON = pygame.Rect(143, 224, 194, 24)
INC_SUSPEND_BUTTON = pygame.Rect(120, 12, 240, 23)
REWARD_REROLL_BUTTON = pygame.Rect(115, 12, 250, 23)
DEATH_STRIP = pygame.Rect(18, 0, WIDTH - 36, 32)
DEATH_BACK = pygame.Rect(151, 236, 178, 24)
ARENA_REMATCH_BUTTON = pygame.Rect(23, 204, 214, 26)
ARENA_REPORT_BUTTON = pygame.Rect(243, 204, 214, 26)
REPORT_TABS = (pygame.Rect(38, 62, 194, 24), pygame.Rect(248, 62, 194, 24))
REMATCH_REPORT_TABS = tuple(pygame.Rect(38 + index * 136, 62, 132, 24) for index in range(3))
REPORT_BACK = pygame.Rect(38, 231, 154, 25)
REPORT_PREVIOUS = pygame.Rect(334, 231, 46, 25)
REPORT_NEXT = pygame.Rect(396, 231, 46, 25)
REPORT_PAGE_SIZE = 6
PAUSE_SETTINGS = pygame.Rect(63, 196, 169, 28)
PAUSE_BACK_BUTTON = pygame.Rect(248, 196, 169, 28)
EXIT_CANCEL_BUTTON = pygame.Rect(64, 146, 170, 32)
EXIT_CONFIRM_BUTTON = pygame.Rect(246, 146, 170, 32)
MINIMAP_RECT = pygame.Rect(388, 86, 82, 82)
DAMAGE_POPUP_TIME = .75
DAMAGE_POPUP_OFFSETS = (0, -19, 19, -36, 36)
ENEMY_HEIGHTS = {"sentinel": 1.38, "machinist": 1.38, "mini_sentinel": 1.08, "guardian": 1.42, "brute": 1.04}
ENEMY_HEALTH_COLOR = (96, 224, 115)
FPS_RECT = pygame.Rect(413, 214, 57, 15)
CHOICE_KEYS = (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4)
CAMPAIGN_LEVELS = (Level, ReactorLevel, CargoLevel, YardLevel, SortingLevel, ReturnLevel, CoolingLevel, CommandLevel)
RETURN_STAGE = 5
NEXT_CHECKPOINT = ("sublevel", "cargo", "yard", "sorting", "return", "cooling", "command")
STAGE_RECORD_KEYS = ("sector", *NEXT_CHECKPOINT)
ENTRY_STAGES = {point: stage for stage, point in enumerate(NEXT_CHECKPOINT, start=1)}
STAGE_BRIEFINGS = (
    "Encontre o cartao e libere a saida.",
    "Derrote a Sentinela e fuja do subnivel.",
    "Escolte o vagao em dois trechos.",
    "Leve o vagao pelas curvas e limpe a plataforma.",
    "Escolha um ramal e entregue a carga.",
    "Retorne ao ponto de desembarque por novos acessos.",
    "Drene os corredores e interrompa o vínculo do Drenador.",
    "Decida o destino do Setor 07 e alcance a extração.",
)
STAGE_ROWS = tuple(pygame.Rect(44, 50 + stage * 20, 392, 19) for stage in range(len(CAMPAIGN_LEVELS)))
STAGE_KEYS = tuple(pygame.K_1 + stage for stage in range(len(CAMPAIGN_LEVELS)))
STAGE_BACK_BUTTON = pygame.Rect(44, 219, 152, 28)
STAGE_START_BUTTON = pygame.Rect(244, 219, 192, 28)
BENCH_START_BUTTON = pygame.Rect(290, 19, 146, 23)
TRAINING_ROWS = tuple(pygame.Rect(42 + index % 2 * 201, 50 + index // 2 * 20, 195, 18)
                      for index in range(len(TRAINING_TARGETS)))
TRAINING_RANDOM = pygame.Rect(147, 16, 133, 24)
TRAINING_GROUP = pygame.Rect(286, 16, 152, 24)
TRAINING_LAB = pygame.Rect(199, 234, 82, 25)
TRAINING_BACK = pygame.Rect(42, 234, 150, 25)
TRAINING_START = pygame.Rect(288, 234, 150, 25)
TRAINING_GAME_STATES = ("play", "win", "dead")
INVENTORY_ROWS = tuple(pygame.Rect(44, 52 + row * 34, 392, 31) for row in range(MAGNETIC))
BENCH_INVENTORY_ROWS = tuple(pygame.Rect(44, 47 + row * 24, 392, 23) for row in range(len(WEAPONS)))
INVENTORY_SLOTS = (pygame.Rect(44, 193, 190, 32), pygame.Rect(246, 193, 190, 32))
INVENTORY_BACK = pygame.Rect(156, 233, 168, 24)
INVENTORY_NEXT_WAVE = pygame.Rect(112, 233, 256, 24)


@dataclass
class DamageNumber:
    enemy: Enemy
    amount: float
    hit_at: float
    offset: int


class Game:
    def __init__(self, headless=False, mute=False, seed=None, score_path=None, persist_campaign=True):
        pygame.mixer.pre_init(22050, -16, 2, 512)
        pygame.init()
        self.headless = headless
        self.window = pygame.display.set_mode((1152, 648), pygame.RESIZABLE)
        pygame.display.set_caption(f"OVERSHOOT | {__version__}")
        icon = pygame.Surface((32, 32))
        icon.fill(INK)
        pygame.draw.rect(icon, ORANGE, (6, 5, 20, 22), 5)
        pygame.draw.rect(icon, INK, (0, 17, 15, 4))
        pygame.display.set_icon(icon)
        self.screen = pygame.Surface((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        self.art = Art()
        self.rng = random.Random(seed)
        self.running = True
        self.state = "menu"
        self.keys = set()
        self.fullscreen = False
        self.last_window_size = self.window.get_size()
        self.viewport = pygame.Rect(0, 0, *self.window.get_size())
        self.score_path = Path(score_path) if score_path is not None else (
            None if headless else record_path())
        self.settings_path = self.score_path.with_name("settings.json") if self.score_path else None
        self.settings = load_settings(self.settings_path) if self.settings_path else Settings()
        self.audio = Audio(enabled=not (mute or self.settings.muted), volume=self.settings.volume / 100)
        self.settings_menu = SettingsMenu()
        self.settings_parent = "menu"
        self.settings_write_failed = False
        self.arena_score_paths = tuple(
            self.score_path.with_name(f"{self.score_path.stem}{level.record_suffix}{self.score_path.suffix}")
            if self.score_path else None for level in ARENA_LEVELS
        )
        self.arena_records = [load_record(path) if path else (0, 0)
                              for path in self.arena_score_paths]
        self.incursion_medal_path = self.score_path.with_name("incursion-medals.json") if self.score_path else None
        self.incursion_board = (load_incursion_board(self.incursion_medal_path)
                                if self.incursion_medal_path else IncursionBoard())
        self.incursion_pin_path = self.score_path.with_name("incursion-pin.json") if self.score_path else None
        self.pinned_contract = (load_incursion_pin(self.incursion_pin_path, self.incursion_board)
                                if self.incursion_pin_path else None)
        self.incursion_board_notice = ""
        self.incursion_suspend_path = self.score_path.with_name("incursion-suspended.json") if self.score_path else None
        self.suspended_incursion = None
        self.suspension_notice = ""
        self.confirm_suspend_replace = False
        self.rail_splits_path = self.score_path.with_name("rail-splits.json") if self.score_path else None
        self.rail_records = load_rail_splits(self.rail_splits_path) if self.rail_splits_path else {}
        self.pulse_marker_path = self.score_path.with_name("pulse-marker.json") if self.score_path else None
        self.pulse_marker_unlocked = load_unlock(self.pulse_marker_path) if self.pulse_marker_path else False
        self.cooling_reward_path = self.score_path.with_name("cooling-reward.json") if self.score_path else None
        self.cooling_reward = load_unlock(self.cooling_reward_path) if self.cooling_reward_path else False
        self.selected_arena = 0
        self.contract_path = self.score_path.with_name("contracts.json") if self.score_path else None
        self.contract_progress = (
            load_contract_progress(self.contract_path) if self.contract_path else ContractProgress())
        self.contract_notice = ""
        self.campaign_path = (
            self.score_path.with_name("campaign.json") if persist_campaign and self.score_path else None)
        self.stage_times_path = self.campaign_path.with_name("stage-times.sqlite3") if self.campaign_path else None
        self.stage_times = {}
        self.stage_trails = {}
        self.ending_paths = {route: self.campaign_path.with_name(f"ending-{route}.json")
                             for route in CommandLevel.routes} if self.campaign_path else {}
        self.command_endings = {route for route, path in self.ending_paths.items() if load_unlock(path)}
        self.checkpoint = load_checkpoint(self.campaign_path) if self.campaign_path else None
        self.checkpoint_write_failed = False
        self.selected_stage = 0
        self.training_parent = self.bench_origin = "menu"
        self.training_selection = 0
        self.training_group = None
        self.training_history = {}
        self.lab_pair = ["brute", "spitter"]
        self.lab_rivals = True
        self.loadout = "fenda"
        self.reset()
        self.menu_time = 0.0

    def reset(self, mode="campaign", stage=0, *, arena=0, arena_seed=None, bench_target=None):
        self.mode = mode
        self.stage = stage
        self.bench_target = bench_target
        self.lab_active = self.lab_observing = False
        self.training_comparison = None
        self.stage_time_notice = ""
        self.stage_time_delta = None
        self.ending_write_failed = False
        if mode == "arena":
            self.selected_arena = arena
            self.arena_seed = self.rng.getrandbits(64) if arena_seed is None else arena_seed
            self.level = ARENA_LEVELS[arena](random.Random(self.arena_seed))
        elif mode == "bench":
            self.level = create_training_level(bench_target)
            if type(self.level) in CAMPAIGN_LEVELS:
                self.stage = stage = CAMPAIGN_LEVELS.index(type(self.level))
        else:
            self.level = CAMPAIGN_LEVELS[stage]()
        self.px, self.py, self.angle = self.level.spawn
        self.current_trail = {}
        if mode == "stage" and self.stage_times_path:
            key = STAGE_RECORD_KEYS[stage]
            self.stage_trails[key] = load_stage_trail(self.stage_times_path, key, self.level.width, self.level.height)
        self.health = 100
        self.shells = 12
        self.weapon = 0
        self.weapon_slots = [MAGNETIC, PISTOL] if mode == "bench" else list(STARTER_WEAPONS)
        self.bench_mods = {}
        self.bench_damage = 0.0
        self.magnetic_charges = []
        self.disc = None
        self.magnetic_mod = MAGNETIC_MODS[0]
        self.magnetic_claimed = False
        self.inventory_selection = PISTOL
        self.inventory_after_wave = False
        self.sentinel_reward = None
        self.reward_claimed = False
        self.arena_sentinel_weapons = []
        self.arena_run = ArenaRun() if mode == "arena" else None
        self.burst_remaining = 0
        self.burst_timer = 0.0
        self.burst_charged = False
        self.burst_target = None
        self.burst_hits = 0
        self.lunge_time = 0.0
        self.lunge_direction = (0.0, 0.0)
        self.has_key = False
        self.kills = 0
        self.score = 0
        self.medkits_used = 0
        self.completed_contracts = set()
        self.escape_time = None
        self.escape_kills = 0
        self.evacuation_checkpoint_pending = False
        self.elapsed = 0.0
        self.rail_split_start = 0.0
        self.last_rail_split = None
        self.cooldown = 0.0
        self.overload_charge = OVERLOAD_MAX if mode == "bench" and bench_target is not None else 0
        self.overload_per_hit = OVERLOAD_PER_HIT
        self.overload_variant = self.loadout
        self.overheat = 0.0
        self.pulse_time = 0.0
        self.guard_until = -1.0
        self.mod = None
        self.pump = 0.0
        self.wave = 0
        self.waves_cleared = 0
        self.reward_offers = ()
        self.arena_mod_offers = ()
        self.choice = None
        self.recoil = 0.0
        self.muzzle = 0.0
        self.hitmarker = 0.0
        self.damage_flash = 0.0
        self.recent_events = deque()
        self.death_page = 0
        self.pickup_flash = 0.0
        self.dash_cooldown = 0.0
        self.dash_recharge = DASH_RECHARGE
        self.dash_time = 0.0
        self.dash_direction = (0.0, 0.0)
        self.walk_phase = 0.0
        self.moving = False
        self.message = (
            "SETOR 07. Acerte criaturas para carregar a Sobrecarga.",
            "SUBNIVEL 03. Encontre o terminal de energia.",
            "ESTACAO DE CARGA. Limpe o setor para despachar o vagao.",
            "PATIO DE MANOBRAS. Limpe o setor para despachar o vagao.",
            "TRIAGEM. Use a alavanca para escolher o ramal.",
            "VOLTA AO SETOR 07. Retorne ao ponto de desembarque.",
            "CENTRAL. Abra as válvulas para drenar os corredores.",
            "CENTRO DE COMANDO. Limpe o setor e alcance o terminal.",
        )[stage]
        if mode == "bench":
            self.message = TRAINING_GROUP_HINT if isinstance(bench_target, tuple) else TRAINING_HINTS[bench_target]
        self.message_time = 4.5
        self.projectiles = []
        self.particles = []
        self.corpses = []
        self.damage_numbers = []
        self.discovered = set()
        self.flow = self.level.flow_field(self.px, self.py)
        self.flow_timer = 0.0
        self.zbuffer = [MAX_DISTANCE] * (WIDTH // 2)
        self.shots_fired = 0
        self.shots_hit = 0
        self.clear_play_input()
        self.discover()

    def clear_play_input(self):
        self.keys.clear()
        self.fire_held = False
        self.fire_pressed = False
        self.map_held = False

    def capture_mouse(self, capture):
        if self.headless:
            return
        if capture:
            if not pygame.key.get_focused():
                return
            if not pygame.mouse.get_focused():
                pygame.mouse.set_pos(self.window.get_rect().center)
        pygame.event.set_grab(capture)
        pygame.mouse.set_visible(not capture)
        pygame.mouse.get_rel()

    @property
    def best_run(self):
        return self.arena_records[self.selected_arena]

    def start(self, mode="campaign", stage=0, *, arena=0, arena_seed=None, bench_target=None):
        self.reset(mode, stage, arena=arena, arena_seed=arena_seed, bench_target=bench_target)
        self.state = "play"
        self.capture_mouse(True)
        if mode == "arena":
            self.start_wave()

    def open_submenu(self, state):
        if state == "stage_menu" and self.stage_times_path:
            self.stage_times = load_stage_times(self.stage_times_path)
        self.capture_mouse(False)
        self.clear_play_input()
        self.state = state

    def open_settings(self):
        self.settings_parent = self.state
        self.open_submenu("settings")

    def close_settings(self):
        self.open_submenu(self.settings_parent)

    def update_settings(self, **changes):
        previous = self.settings
        self.settings = self.settings._replace(**changes)
        if (self.settings.damage_numbers != previous.damage_numbers
                or self.settings.damage_style != previous.damage_style):
            self.damage_numbers.clear()
        self.audio.volume = self.settings.volume / 100
        self.settings_write_failed = bool(
            self.settings_path and not save_settings(self.settings_path, self.settings))

    def toggle_sound(self):
        self.audio.toggle()
        self.update_settings(muted=self.audio.muted)

    def sound_at(self, name, volume, x, y):
        pan = 0.0
        if self.settings.directional_audio:
            dx, dy = x - self.px, y - self.py
            pan = (dy * math.cos(self.angle) - dx * math.sin(self.angle)) / max(.01, math.hypot(dx, dy))
            pan = max(-1, min(1, pan))
        self.audio.play(name, volume, pan=pan)

    def weapon_mod(self, weapon):
        if self.mode == "bench":
            return self.bench_mods.get(weapon)
        if self.arena_run is not None:
            return self.arena_run.mods.get(weapon)
        if weapon == PULSE_RIFLE and self.pulse_marker_unlocked:
            return "pulse_marker"
        if weapon == MAGNETIC and self.cooling_reward:
            return self.magnetic_mod
        return self.mod if self.mod is not None and MODS[self.mod].weapon == weapon else None

    @property
    def active_weapon(self):
        return self.weapon_slots[self.weapon]

    @property
    def owned_weapons(self):
        if self.mode == "bench":
            return tuple(range(len(WEAPONS)))
        extra = (DISC,) if self.pulse_marker_unlocked or DISC in self.weapon_slots else ()
        if self.mode == "arena":
            return (*STARTER_WEAPONS, *self.arena_sentinel_weapons, *extra)
        owned = (*STARTER_WEAPONS, self.sentinel_reward) if self.reward_claimed else STARTER_WEAPONS
        if self.magnetic_claimed:
            owned = (*owned, MAGNETIC)
        return (*owned, *extra)

    def open_inventory(self, selected=None, *, after_wave=False):
        self.inventory_selection = self.active_weapon if selected is None else selected
        self.inventory_after_wave = after_wave
        self.open_submenu("inventory")

    def close_inventory(self):
        if self.inventory_after_wave:
            self.inventory_after_wave = False
            self.start_wave()
        else:
            self.resume_play()

    def equip_inventory_weapon(self, slot):
        selected = self.inventory_selection
        other = 1 - slot
        if self.weapon_slots[other] == selected:
            self.weapon_slots[other] = self.weapon_slots[slot]
        self.weapon_slots[slot] = selected
        self.switch_weapon(slot)
        self.burst_remaining = 0
        self.lunge_time = 0
        self.muzzle = 0
        self.save_equipment()

    def inventory_key(self, key):
        if key in CHOICE_KEYS[:2]:
            self.equip_inventory_weapon(CHOICE_KEYS.index(key))
        elif key in (pygame.K_UP, pygame.K_DOWN):
            owned = self.owned_weapons
            index = owned.index(self.inventory_selection)
            step = 1 if key == pygame.K_DOWN else -1
            self.inventory_selection = owned[(index + step) % len(owned)]
        elif key == pygame.K_i:
            self.close_inventory()
        elif self.inventory_after_wave and key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self.close_inventory()

    @property
    def inventory_rows(self):
        return BENCH_INVENTORY_ROWS if self.mode == "bench" or len(self.owned_weapons) > 4 else INVENTORY_ROWS

    def inventory_click(self, cursor):
        for weapon, rect in zip(self.owned_weapons, self.inventory_rows):
            if rect.collidepoint(cursor):
                self.inventory_selection = weapon
                return
        for slot, rect in enumerate(INVENTORY_SLOTS):
            if rect.collidepoint(cursor):
                self.equip_inventory_weapon(slot)
                return
        back = INVENTORY_NEXT_WAVE if self.inventory_after_wave else INVENTORY_BACK
        if back.collidepoint(cursor):
            self.close_inventory()

    def play_selected_stage(self, stage):
        self.selected_stage = stage
        self.start("stage", stage)

    def open_training_menu(self):
        self.training_parent = self.state
        current = self.bench_target if self.state in TRAINING_GAME_STATES else None
        self.training_group = list(current) if isinstance(current, tuple) else None
        self.training_selection = TRAINING_TARGETS.index(current[0] if self.training_group else current)
        self.open_submenu("training_menu")

    def close_training_menu(self):
        if self.training_parent == "play":
            self.resume_play()
        else:
            self.open_submenu(self.training_parent)

    def toggle_training_group(self):
        self.training_group = [] if self.training_group is None else None

    def roll_training_group(self):
        pool = [kind for kind in ENEMIES if kind not in TRAINING_SPECIAL]
        pool.append(self.rng.choice(TRAINING_SPECIAL))
        self.training_group = self.rng.sample(pool, self.rng.randint(2, TRAINING_GROUP_LIMIT))
        self.training_selection = TRAINING_TARGETS.index(self.training_group[0])

    def mark_training_target(self):
        target = TRAINING_TARGETS[self.training_selection]
        group = self.training_group
        if group is None or target is None:
            return
        if target in group:
            group.remove(target)
        elif len(group) < TRAINING_GROUP_LIMIT and (
                target not in TRAINING_SPECIAL or not any(kind in TRAINING_SPECIAL for kind in group)):
            group.append(target)

    def start_training_selection(self):
        target = TRAINING_TARGETS[self.training_selection]
        if self.training_group is not None:
            if len(self.training_group) < 2:
                return
            target = tuple(self.training_group)
        if self.training_parent in TRAINING_GAME_STATES:
            self.change_bench_trial(target)
        else:
            self.bench_origin = self.training_parent
            self.start("bench", bench_target=target)

    def start_lab(self):
        if self.state == "training_menu" and self.training_parent not in TRAINING_GAME_STATES:
            self.bench_origin = self.training_parent
        if self.mode == "bench":
            self.change_bench_trial(tuple(self.lab_pair))
        else:
            self.start("bench", bench_target=tuple(self.lab_pair))
        self.level.populate(((self.lab_pair[0], 12.5, 14.2), (self.lab_pair[1], 16.3, 14.2)))
        self.lab_active = self.lab_observing = True
        self.set_lab_sides()
        self.message_time = 0

    def set_lab_sides(self):
        self.projectiles.clear()
        for enemy in self.level.enemies:
            other = next((e for e in self.level.enemies if e is not enemy and e.hp > 0), None)
            enemy.rival = other if self.lab_rivals else None
            enemy.rival_until = math.inf
            enemy.attack = enemy.charge = 0
            enemy.alert = True

    def lab_key(self, key):
        if key in (pygame.K_1, pygame.K_2):
            slot = key - pygame.K_1
            self.lab_pair[slot] = LAB_TARGETS[(LAB_TARGETS.index(self.lab_pair[slot]) + 1) % len(LAB_TARGETS)]
            self.start_lab()
        elif key == pygame.K_g:
            self.lab_rivals = not self.lab_rivals
            self.set_lab_sides()
        elif key == pygame.K_r:
            self.start_lab()
        elif key == pygame.K_e:
            self.clear_play_input()
            self.lab_observing = False
            self.py -= .75
            self.notify("Você entrou no laboratório.", 2)

    def training_menu_key(self, key):
        steps = {pygame.K_LEFT: -1, pygame.K_RIGHT: 1, pygame.K_UP: -2, pygame.K_DOWN: 2}
        if key in steps:
            self.training_selection = (self.training_selection + steps[key]) % len(TRAINING_TARGETS)
        elif key == pygame.K_l:
            self.start_lab()
        elif key == pygame.K_g:
            self.toggle_training_group()
        elif key == pygame.K_r:
            self.roll_training_group()
        elif key == pygame.K_SPACE:
            self.mark_training_target()
        elif key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self.start_training_selection()

    def training_menu_click(self, cursor):
        if TRAINING_BACK.collidepoint(cursor):
            self.close_training_menu()
        elif TRAINING_LAB.collidepoint(cursor):
            self.start_lab()
        elif TRAINING_START.collidepoint(cursor):
            self.start_training_selection()
        elif TRAINING_RANDOM.collidepoint(cursor):
            self.roll_training_group()
        elif TRAINING_GROUP.collidepoint(cursor):
            self.toggle_training_group()
        else:
            for index, rect in enumerate(TRAINING_ROWS):
                if rect.collidepoint(cursor):
                    self.training_selection = index
                    self.mark_training_target()
                    break

    def stage_menu_key(self, key):
        if key == pygame.K_b:
            self.bench_origin = "stage_menu"
            self.start("bench")
        elif key in STAGE_KEYS:
            self.play_selected_stage(STAGE_KEYS.index(key))
        elif key in (pygame.K_UP, pygame.K_DOWN):
            direction = 1 if key == pygame.K_DOWN else -1
            self.selected_stage = (self.selected_stage + direction) % len(CAMPAIGN_LEVELS)
        elif key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self.play_selected_stage(self.selected_stage)

    def stage_menu_click(self, cursor):
        if BENCH_START_BUTTON.collidepoint(cursor):
            self.bench_origin = "stage_menu"
            self.start("bench")
            return
        for stage, rect in enumerate(STAGE_ROWS):
            if rect.collidepoint(cursor):
                self.play_selected_stage(stage)
                return
        if STAGE_BACK_BUTTON.collidepoint(cursor):
            self.back_to_menu()
        elif STAGE_START_BUTTON.collidepoint(cursor):
            self.play_selected_stage(self.selected_stage)

    def confirm_menu(self):
        if self.state == "pause":
            self.pause()
        elif self.state == "dead":
            self.retry()
        elif self.state == "win":
            if self.mode == "bench":
                self.repeat_bench_trial()
            elif self.mode == "stage":
                self.open_submenu("stage_menu")
            elif self.mode == "campaign" and self.stage < len(NEXT_CHECKPOINT) and self.checkpoint:
                self.resume_checkpoint()
            elif self.mode == "campaign":
                self.back_to_menu()
            else:
                self.retry()
        elif self.state == "menu":
            if self.checkpoint:
                self.resume_checkpoint()
            else:
                self.start()

    def rematch_arena(self):
        previous = ArenaAttempt(self.wave, self.waves_cleared, self.score, self.arena_run.entry_health.copy())
        self.start("arena", arena=self.selected_arena, arena_seed=self.arena_seed)
        self.arena_run.previous_attempt = previous

    def retry(self):
        if self.mode == "bench":
            self.repeat_bench_trial()
        elif self.mode == "campaign" and self.stage > 0 and self.checkpoint:
            self.resume_checkpoint()
        else:
            self.start(self.mode, self.stage, arena=self.selected_arena)

    def update_checkpoint(self, checkpoint):
        self.checkpoint = checkpoint
        self.checkpoint_write_failed = bool(
            self.campaign_path and not write_checkpoint(self.campaign_path, checkpoint))

    def save_checkpoint(self, point):
        if self.mode != "campaign":
            return
        entry_stage = ENTRY_STAGES.get(point)
        at_start = entry_stage is not None
        self.update_checkpoint(Checkpoint(
            point=point,
            position=(CAMPAIGN_LEVELS[entry_stage].spawn if at_start else
                      self.level.boss_entry if point in ("machinist", "guardian") else (self.px, self.py, self.angle)),
            health=max(self.health, 45 if at_start else 1),
            shells=max(self.shells, 8) if at_start else self.shells,
            weapon=self.weapon,
            weapon_slots=tuple(self.weapon_slots),
            sentinel_reward=self.sentinel_reward,
            reward_claimed=self.reward_claimed,
            magnetic_claimed=self.magnetic_claimed,
            magnetic_mod=self.magnetic_mod,
            charge=self.overload_charge,
            variant=self.overload_variant,
            mod=self.mod,
            score=self.score,
            elapsed=0 if at_start else self.elapsed,
            kills=0 if at_start else self.kills,
            shots=0 if at_start else self.shots_fired,
            hits=0 if at_start else self.shots_hit,
            power=self.level.power if point in ("sentinel", "evacuation") else None,
            rail_branch=self.level.branch if point == "machinist" else None,
            rail_data_delivered=point == "machinist" and self.level.data_status == "done",
            contracts=tuple(sorted(self.completed_contracts)),
            pickups=() if at_start else tuple(
                (item.kind, item.x, item.y) for item in self.level.pickups
                if not item.taken and item.kind != "key"),
            runners=tuple((enemy.x, enemy.y, enemy.hp) for enemy in self.level.enemies
                          if enemy.kind == "runner" and enemy.hp > 0) if point == "evacuation" else (),
            seen=() if at_start else tuple(sorted(self.discovered)),
        ))

    def resume_checkpoint(self):
        saved = self.checkpoint
        boss_stages = {"machinist": 4, "guardian": CAMPAIGN_LEVELS.index(CoolingLevel)}
        self.start(stage=boss_stages.get(saved.point, ENTRY_STAGES.get(saved.point, 1)))
        self.health, self.shells, self.weapon = saved.health, saved.shells, saved.weapon
        self.weapon_slots = list(saved.weapon_slots)
        self.sentinel_reward = saved.sentinel_reward
        self.reward_claimed = saved.reward_claimed
        self.magnetic_claimed = saved.magnetic_claimed
        self.magnetic_mod = saved.magnetic_mod
        if self.magnetic_claimed and isinstance(self.level, ReturnLevel):
            self.level.read_clue()
            self.flow_timer = 0
        self.mod, self.overload_charge = saved.mod, saved.charge
        self.overload_variant = saved.variant
        self.score, self.elapsed, self.kills = saved.score, saved.elapsed, saved.kills
        self.shots_fired, self.shots_hit = saved.shots, saved.hits
        self.completed_contracts = set(saved.contracts)
        self.rail_split_start = self.elapsed

        if saved.point == "machinist":
            self.level = SortingLevel(saved.rail_branch)
            self.level.restore_boss_arena()
            if saved.rail_data_delivered:
                self.level.open_maintenance(supplies=False)
            self.level.total_enemies = saved.kills + 1
            self.level.pickups = [Pickup(kind, x, y) for kind, x, y in saved.pickups]
            self.discovered = set(saved.seen)
            self.px, self.py, self.angle = saved.position
            self.flow_timer = 0
            self.discover()
        elif saved.point == "guardian":
            self.level.restore_guardian_room()
            self.level.total_enemies = saved.kills + 1
            self.level.pickups = [Pickup(kind, x, y) for kind, x, y in saved.pickups]
            self.discovered = set(saved.seen)
            self.px, self.py, self.angle = saved.position
            self.flow_timer = 0
            self.discover()
        elif saved.point not in ENTRY_STAGES:
            self.restore_reactor_checkpoint(saved)
        if saved.point == "evacuation" and self.sentinel_reward is None:
            self.sentinel_reward = self.rng.choice(SENTINEL_REWARDS)
            self.save_equipment()
        self.notify(f"CHECKPOINT | {CHECKPOINT_LABELS[saved.point]}", 3.5)

    def save_equipment(self):
        if self.mode == "campaign" and self.checkpoint:
            self.update_checkpoint(replace(self.checkpoint, weapon=self.weapon,
                                           weapon_slots=tuple(self.weapon_slots),
                                           sentinel_reward=self.sentinel_reward,
                                           reward_claimed=self.reward_claimed,
                                           magnetic_claimed=self.magnetic_claimed,
                                           magnetic_mod=self.magnetic_mod))

    def restore_reactor_checkpoint(self, saved):
        level = self.level
        level.set_power(saved.power, [])
        level.enemies.clear()
        level.open_gate()
        self.has_key = True
        self.px, self.py, self.angle = saved.position
        level.pickups = [Pickup(kind, x, y) for kind, x, y in saved.pickups if not level.solid(x, y)]
        if saved.point == "sentinel":
            if not level.can_stand(self.px, self.py, PLAYER_RADIUS) or not level.enter_sentinel_room(self.px, self.py):
                self.px, self.py, self.angle = level.arena_entry
                level.enter_sentinel_room(self.px, self.py)
        else:
            if not level.can_stand(self.px, self.py, PLAYER_RADIUS):
                self.px, self.py = level.shutdown_console
                self.angle = math.pi / 2
            level.sentinel_started = True
            level.sentinel.hp = 0
            level.enemies = [Enemy("runner", x, y, hp=hp, alert=True) for x, y, hp in saved.runners
                             if level.can_stand(x, y, ENEMIES["runner"]["radius"])]
        level.total_enemies = self.kills + len(level.enemies)
        self.flow = level.flow_field(self.px, self.py)
        self.discovered = set(saved.seen)
        self.discover()

    def select_new_campaign(self):
        if self.checkpoint:
            self.open_choice("new_campaign")
        else:
            self.start()

    def back_to_menu(self):
        self.capture_mouse(False)
        self.reset()
        self.state = "menu"

    def start_wave(self):
        self.disc = None
        self.wave += 1
        self.arena_run.entry_health[self.wave] = self.health
        self.arena_run.start_wave(self.elapsed)
        if self.has_tradeoff("shell_relay"):
            self.shells = min(60, self.shells + RELAY_SHELLS)
        self.reward_offers = ()
        self.arena_mod_offers = ()
        self.burst_remaining = 0
        self.level.barriers.clear()
        if isinstance(self.level, SwitchingArena) and self.wave % len(WAVE_SIZES) == 1:
            self.level.set_layout(self.wave, self.actors())
        self.level.spawn_wave(self.wave, self.px, self.py)
        if self.arena_run.risk_end is not None:
            for enemy in self.level.enemies:
                enemy.max_hp = math.ceil(enemy.max_hp * RISK_HEALTH_MULTIPLIER)
                enemy.hp = enemy.max_hp
        plan = self.level.wave_plan(self.wave)
        self.arena_run.defense = (TerminalDefense(self.elapsed + DEFENSE_SECONDS)
                                  if plan.objective == "defense" else None)
        self.arena_run.escort = (CellEscort(self.level.escort_route()) if plan.objective == "escort" else None)
        self.level.pickups[:] = [item for item in self.level.pickups if not item.taken][-10:]
        self.corpses.clear()
        self.damage_numbers.clear()
        self.projectiles.clear()
        self.flow_timer = 0
        self.resume_play()
        self.audio.play("door", .45)
        alert = plan.alert
        if isinstance(self.level, SwitchingArena) and self.wave % len(WAVE_SIZES) == 1:
            alert = self.level.layout_hint(self.wave)
        if plan.objective == "mini_sentinel":
            alert = "ATRAIA A INVESTIDA CONTRA A COBERTURA DE METAL"
        prefix = "RISCO | " if self.arena_run.risk_end is not None else ""
        self.notify(f"{prefix}{self.wave_label()} | {alert}", 3)

    @property
    def terminal_defense(self):
        return self.arena_run.defense if self.arena_run is not None else None

    @property
    def cell_escort(self):
        return self.arena_run.escort if self.arena_run is not None else None

    def update_cell_escort(self, dt):
        escort = self.cell_escort
        if escort is None or escort.delivered:
            return
        x, y = escort.position
        if not self.is_near((x, y), ESCORT_PLAYER_RANGE):
            escort.status = "APROXIME-SE DA CÉLULA"
        elif any(math.hypot(enemy.x - x, enemy.y - y) <= ESCORT_BLOCK_RANGE
                 and self.level.line_of_sight(x, y, enemy.x, enemy.y) for enemy in self.level.enemies):
            escort.status = "CÉLULA BLOQUEADA"
        else:
            escort.progress = min(len(escort.route) - 1, escort.progress + dt * ESCORT_SPEED)
            escort.status = "ELIMINE OS RESTANTES" if escort.delivered else "ACOMPANHE A CÉLULA"
            if escort.delivered:
                self.sound_at("key", .5, *escort.position)
                self.notify("CÉLULA ENTREGUE", 3)

    def update_terminal_defense(self):
        defense = self.terminal_defense
        if defense is not None and not defense.secured and self.elapsed >= defense.until:
            defense.secured = True
            self.audio.play("key", .45)
            if self.level.enemies:
                self.notify("TERMINAL SEGURO. Elimine as criaturas restantes.", 3)

    def wave_label(self):
        if self.wave <= len(WAVE_SIZES):
            return f"ONDA {self.wave}/{len(WAVE_SIZES)}"
        return f"ONDA EXTRA {self.wave}"

    def check_wave_end(self):
        defense, escort = self.terminal_defense, self.cell_escort
        if (self.mode == "arena" and self.wave > self.waves_cleared and not self.level.enemies
                and (defense is None or defense.secured) and (escort is None or escort.delivered)):
            self.waves_cleared = self.wave
            if escort is not None:
                self.arena_run.escorts_completed += 1
            if defense is not None:
                self.arena_run.best_defense = max(self.arena_run.best_defense, defense.integrity)
            self.resolve_arena_bet(completed=True)
            if self.arena_run.risk_end == self.wave:
                self.complete_risk_block()
            self.projectiles.clear()
            self.level.barriers.clear()
            if self.waves_cleared % EXTRACTION_INTERVAL == 0:
                self.arena_run.bet_offer = tuple(ARENA_BETS)[self.rng.randrange(len(ARENA_BETS))]
                self.open_choice("endless")
            else:
                self.open_wave_rewards()
            return True
        return False

    def complete_risk_block(self):
        run = self.arena_run
        run.risk_end = None
        run.risk_blocks += 1
        run.took_healing_reward = True
        self.score += RISK_CACHE_POINTS
        self.shells = min(60, self.shells + RISK_CACHE_SHELLS)
        self.heal(RISK_CACHE_HEALTH)
        run.history.append((self.wave, RISK_CACHE_LABEL))
        self.audio.play("key")

    def break_arena_bet(self, condition):
        if self.arena_run is not None and self.arena_run.bet is not None:
            bet = self.arena_run.bet
            if bet.kind == condition and bet.wave == self.wave:
                bet.failed = True

    def resolve_arena_bet(self, *, completed):
        run = self.arena_run
        bet = run.bet
        if bet is None:
            return
        won = completed and bet.wave == self.wave and bet.valid_at(self.elapsed)
        run.bet_outcome = won
        run.bet = None
        if won:
            run.bets_won += 1
            self.score += BET_POINTS
        else:
            run.bets_failed += 1

    def open_choice(self, choice):
        self.suspension_notice = ""
        self.confirm_suspend_replace = False
        if choice == "arena_map" and self.incursion_suspend_path:
            self.suspended_incursion = load_suspension(self.incursion_suspend_path, len(ARENA_LEVELS))
        self.choice = choice
        self.state = "choice"
        self.clear_play_input()
        self.capture_mouse(False)

    def suspend_incursion(self):
        if self.state != "choice" or self.choice != "endless" or not self.incursion_suspend_path:
            return
        path = self.incursion_suspend_path
        if path.exists() and not self.confirm_suspend_replace:
            self.confirm_suspend_replace = True
            self.suspension_notice = "JÁ HÁ UMA INCURSÃO SALVA. CONFIRME A TROCA."
            return
        if not save_suspension(path, IncursionSuspension.capture(self)):
            self.suspension_notice = "FALHA AO SALVAR. A INCURSÃO CONTINUA ABERTA."
            return
        self.return_from_attempt()
        self.suspension_notice = "INCURSÃO SALVA NESTE MAC"

    def resume_incursion(self):
        if self.state != "choice" or self.choice != "arena_map" or not self.incursion_suspend_path:
            return
        path = self.incursion_suspend_path
        saved = load_suspension(path, len(ARENA_LEVELS))
        if saved is None:
            self.suspended_incursion = None
            return
        try:
            path.unlink()
        except OSError:
            self.suspension_notice = "FALHA AO ABRIR A INCURSÃO SALVA."
            return
        self.suspended_incursion = None
        self.reset("arena", arena=saved.arena, arena_seed=saved.seed)
        self.wave = self.waves_cleared = saved.wave
        self.px, self.py, self.angle = saved.position
        if isinstance(self.level, SwitchingArena):
            self.level.set_layout(self.wave, self.actors())
        if not self.level.can_stand(self.px, self.py, PLAYER_RADIUS):
            self.px, self.py, self.angle = self.level.spawn
        self.flow = self.level.flow_field(self.px, self.py)
        self.health, self.shells = saved.health, saved.shells
        self.weapon_slots, self.weapon = list(saved.slots), saved.weapon
        self.arena_sentinel_weapons = list(saved.rewards)
        self.overload_charge, self.overload_variant = saved.charge, saved.variant
        self.cooldown, self.dash_cooldown, self.overheat, self.dash_time, dx, dy = saved.timers
        self.dash_direction = (dx, dy)
        self.score, self.elapsed, self.kills = saved.score, saved.elapsed, saved.kills
        self.shots_fired, self.shots_hit = saved.shots, saved.hits
        self.level.total_enemies = saved.total
        self.discovered = set(saved.seen)
        self.level.pickups = [Pickup(kind, x, y) for kind, x, y in saved.pickups if not self.level.solid(x, y)]
        self.arena_run = saved.run
        self.configure_arena_upgrades()
        self.rng.setstate(saved.rng_state)
        self.message_time = 0
        self.open_choice("endless")

    def resume_play(self):
        self.choice = None
        self.state = "play"
        self.capture_mouse(True)

    def has_tradeoff(self, key):
        return self.arena_run is not None and key in self.arena_run.tradeoffs

    def configure_arena_upgrades(self):
        upgrades = self.arena_run.upgrades
        self.dash_recharge = FAST_DASH_RECHARGE if "dash" in upgrades else DASH_RECHARGE
        if self.has_tradeoff("light_dash"):
            self.dash_recharge *= LIGHT_DASH_FACTOR
        self.dash_cooldown = min(self.dash_cooldown, self.dash_recharge)
        self.overload_per_hit = UPGRADED_OVERLOAD_PER_HIT if "capacitor" in upgrades else OVERLOAD_PER_HIT

    def available_arena_upgrades(self):
        upgrades = ["armament"]
        if self.arena_run.mods and (self.overload_charge < OVERLOAD_MAX or self.overheat > 0):
            upgrades.append("charge")
        if "dash" not in self.arena_run.upgrades and self.dash_recharge != FAST_DASH_RECHARGE:
            upgrades.append("dash")
        if self.overload_per_hit == OVERLOAD_PER_HIT:
            upgrades.append("capacitor")
        upgrades.extend(key for key in ("dash_pulse", "impact_swap") if key not in self.arena_run.upgrades)
        upgrades.extend(key for key in ARENA_TRADEOFFS if not self.has_tradeoff(key))
        return tuple(upgrades)

    def arena_crate_rewards(self):
        claimed = len(self.arena_sentinel_weapons)
        if claimed == len(SENTINEL_CRATE_WAVES):
            return ()
        if self.waves_cleared < SENTINEL_CRATE_WAVES[claimed] or self.waves_cleared % EXTRACTION_INTERVAL:
            return ()
        return tuple(weapon for weapon in SENTINEL_REWARDS if weapon not in self.arena_sentinel_weapons)

    def open_wave_rewards(self):
        supply = self.rng.choice(ARENA_SUPPLIES)
        pool = [key for key in (*ARENA_SUPPLIES, *self.available_arena_upgrades()) if key != supply]
        offers = [supply]
        if self.arena_crate_rewards():
            offers.append("sentinel_crate")
        offers.extend(self.rng.sample(pool, 3 - len(offers)))
        self.rng.shuffle(offers)
        self.reward_offers = tuple(offers)
        self.open_choice("reward")

    def reroll_wave_rewards(self):
        if self.state != "choice" or self.choice != "reward" or self.arena_run.reroll_used:
            return
        previous = self.reward_offers
        pool = [*ARENA_SUPPLIES, *self.available_arena_upgrades()]
        fresh_supplies = [key for key in ARENA_SUPPLIES if key not in previous]
        supply = self.rng.choice(fresh_supplies or ARENA_SUPPLIES)
        pool.remove(supply)
        self.rng.shuffle(pool)
        # O embaralhamento desempata entre recompensas com a mesma prioridade.
        pool.sort(key=lambda key: key in previous)
        crate = "sentinel_crate" in previous
        offers = [supply, *pool[:1 if crate else 2]]
        self.rng.shuffle(offers)
        if crate:
            offers.insert(previous.index("sentinel_crate"), "sentinel_crate")
        self.reward_offers = tuple(offers)
        self.arena_run.reroll_used = True

    def choice_options(self):
        if self.choice == "reward":
            return tuple(ARENA_REWARDS[key] for key in self.reward_offers)
        if self.choice == "mod":
            return tuple((MODS[key].name, MODS[key].detail) for key in self.mod_options())
        if self.choice == "endless":
            options = list(CHOICES["endless"])
            if self.arena_run.bet_offer is not None:
                title, detail = ARENA_BETS[self.arena_run.bet_offer]
                options.append((f"APOSTAR · {title} (+{BET_POINTS} PTS)", detail))
            options.append(("ROTA DE RISCO", "Vença cinco ondas mais difíceis para receber uma reserva."))
            return options
        return CHOICES[self.choice]

    def mod_options(self):
        return self.arena_mod_offers if self.mode == "arena" else CAMPAIGN_MODS

    def apply_arena_reward(self, reward):
        if reward == "sentinel_crate":
            weapon = self.rng.choice(self.arena_crate_rewards())
            self.arena_sentinel_weapons.append(weapon)
            self.arena_run.history.append((self.wave, WEAPONS[weapon]["name"]))
            self.audio.play("key")
            self.open_inventory(weapon, after_wave=True)
            return
        if reward == "armament":
            if not self.arena_mod_offers:
                eligible = [key for key, mod in MODS.items()
                            if mod.weapon in self.owned_weapons and key != self.weapon_mod(mod.weapon)]
                self.arena_mod_offers = tuple(self.rng.sample(eligible, 2))
            self.open_choice("mod")
            return
        if reward in ("health", "supplies"):
            self.arena_run.took_healing_reward = True
        if reward == "health":
            self.heal(35)
        elif reward == "shells":
            self.shells = min(60, self.shells + 10)
        elif reward == "supplies":
            self.heal(18)
            self.shells = min(60, self.shells + 4)
        elif reward == "charge":
            self.overload_charge = OVERLOAD_MAX
            self.overheat = 0
        if reward in ARENA_IMPROVEMENTS and reward not in self.arena_run.upgrades:
            self.arena_run.upgrades.add(reward)
            self.configure_arena_upgrades()
            self.arena_run.history.append((self.wave, ARENA_REWARDS[reward][0]))
        elif reward in ARENA_TRADEOFFS and not self.has_tradeoff(reward):
            self.arena_run.tradeoffs.add(reward)
            self.configure_arena_upgrades()
            self.arena_run.history.append((self.wave, ARENA_REWARDS[reward][0]))
        self.start_wave()

    def choose(self, index):
        if self.state != "choice" or not 0 <= index < len(self.choice_options()):
            return
        if self.choice == "arena_map":
            self.start("arena", arena=index)
        elif self.choice == "loadout":
            self.loadout = OVERLOAD_VARIANTS[index]
            self.choice = None
            self.state = "menu"
        elif self.choice == "new_campaign":
            if index == 1:
                self.update_checkpoint(None)
                self.start()
            else:
                self.back_to_menu()
        elif self.choice == "endless":
            if index == 0:
                self.finish("win")
            else:
                if index == 2 and self.arena_run.bet_offer is not None:
                    self.arena_run.bet = ArenaBet(self.arena_run.bet_offer, self.wave + 1)
                elif index >= 2:
                    self.arena_run.risk_end = self.wave + EXTRACTION_INTERVAL
                self.open_wave_rewards()
        elif self.choice == "command_route":
            self.level.choose_route(self.level.routes[index])
            self.flow_timer = 0
            self.resume_play()
            self.audio.play("door")
            self.notify("ARQUIVO OESTE ABERTO. Recupere os registros." if self.level.route == "data"
                        else "ENERGIA CORTADA. Saia pela manutenção a leste.", 4)
        elif self.choice == "rail_route":
            branch = SortingLevel.routes[index]
            self.level = SortingLevel(branch)
            self.rail_split_start = self.elapsed
            self.flow_timer = 0
            self.audio.play("door")
            self.notify("RAMAL " + ("CURTO" if branch == "short" else "LONGO") + " SELECIONADO. Limpe o setor.")
            self.resume_play()
        elif self.choice == "power":
            route = ("lights", "lift")[index]
            if self.level.set_power(route, self.actors()):
                self.notify("CIRCUITO ATIVO. " + ("Iluminacao ligada." if index == 0
                                                   else "Atalho aberto. Luz de emergencia."))
                self.flow_timer = 0
                self.audio.play("door")
            else:
                self.notify("ELEVADOR OCUPADO. Tente novamente quando estiver livre.")
            self.resume_play()
        elif self.choice == "mod":
            key = self.mod_options()[index]
            mod = MODS[key]
            if self.mode == "arena":
                self.arena_run.mods[mod.weapon] = key
                self.arena_run.history.append((self.wave, "MOD · " + mod.name))
                self.start_wave()
            else:
                self.mod = key
                if self.stage == 0:
                    self.award_contract("sector_mod", announce=False)
                self.resume_play()
            self.notify(f"MOD INSTALADO. {mod.name}.", 3.5)
            self.audio.play("key")
        elif self.choice == "reward":
            self.apply_arena_reward(self.reward_offers[index])

    def choice_rect(self, index):
        if self.choice == "loadout":
            return pygame.Rect(78, 86 + index * 38, 324, 34)
        if self.choice == "endless":
            if self.pinned_contract:
                return pygame.Rect(78, 101 + index * 28, 324, 27)
            return pygame.Rect(78, 88 + index * 32, 324, 30)
        return pygame.Rect(78, 97 + index * 42, 324, 36)

    def pause(self):
        if self.state == "play":
            self.state = "pause"
            self.clear_play_input()
            self.capture_mouse(False)
        elif self.state == "pause":
            self.state = "play"
            self.capture_mouse(True)

    @property
    def attempt_in_progress(self):
        return (self.state in ("play", "pause", "inventory")
                or self.state == "choice" and self.choice not in MENU_CHOICES
                or self.state == "settings" and self.settings_parent == "pause"
                or self.state == "training_menu" and self.training_parent == "play")

    def request_exit(self, *, close_window=False):
        self.exit_parent = "pause" if self.state == "play" else self.state
        self.exit_closes_window = close_window
        self.open_submenu("exit_confirm")

    def resolve_exit(self, confirmed):
        if not confirmed:
            self.state = self.exit_parent
        elif self.exit_closes_window:
            self.running = False
        else:
            self.return_from_attempt()

    def return_from_attempt(self):
        if self.mode == "bench":
            self.open_submenu(self.bench_origin)
        elif self.mode == "stage":
            self.open_submenu("stage_menu")
        elif self.mode == "arena":
            self.reset()
            self.open_choice("arena_map")
        else:
            self.back_to_menu()

    def notify(self, text, duration=3):
        self.message, self.message_time = text, duration

    def virtual_mouse(self):
        x, y = pygame.mouse.get_pos()
        return ((x - self.viewport.x) * WIDTH / max(1, self.viewport.w),
                (y - self.viewport.y) * HEIGHT / max(1, self.viewport.h))

    def events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                if self.attempt_in_progress:
                    self.request_exit(close_window=True)
                elif self.state != "exit_confirm":
                    self.running = False
            elif event.type == pygame.WINDOWFOCUSLOST:
                if self.state == "play":
                    self.pause()
            elif event.type in (pygame.WINDOWFOCUSGAINED, pygame.WINDOWENTER):
                if self.state == "play":
                    self.capture_mouse(True)
            elif event.type == pygame.KEYDOWN:
                self.keys.add(event.key)
                if event.key == pygame.K_m:
                    self.toggle_sound()
                elif event.key == pygame.K_F11:
                    self.toggle_fullscreen()
                elif event.key == pygame.K_o and self.state in ("menu", "pause"):
                    self.open_settings()
                elif self.state == "exit_confirm":
                    if event.key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_KP_ENTER):
                        self.resolve_exit(False)
                    elif event.key == pygame.K_s:
                        self.resolve_exit(True)
                elif event.key == pygame.K_ESCAPE:
                    if self.state in ("play", "pause"):
                        self.pause()
                    elif self.state == "settings":
                        self.close_settings()
                    elif self.state == "training_menu":
                        self.close_training_menu()
                    elif self.state == "inventory":
                        self.close_inventory()
                    elif self.state == "menu":
                        self.running = False
                    elif self.state == "choice":
                        if self.choice in MENU_CHOICES:
                            self.choice = None
                            self.state = "menu"
                        elif self.choice == "mod" and self.mode == "arena":
                            self.open_choice("reward")
                        elif self.mode != "arena":
                            self.resume_play()
                    elif self.state == "incursion_contracts":
                        self.open_choice("arena_map")
                    elif self.state == "death_report":
                        self.state = "dead"
                    elif self.state == "arena_report":
                        self.state = self.arena_result_state
                    elif self.state in ("win", "dead"):
                        self.return_from_attempt()
                    else:
                        self.back_to_menu()
                elif event.key in (pygame.K_BACKSPACE, pygame.K_DELETE) and self.state == "pause":
                    self.request_exit()
                elif self.state == "dead" and event.key == pygame.K_h:
                    self.open_death_report()
                elif self.state == "death_report":
                    if event.key in (pygame.K_h, pygame.K_RETURN):
                        self.state = "dead"
                    elif event.key in (pygame.K_LEFT, pygame.K_RIGHT):
                        self.move_death_page(1 if event.key == pygame.K_RIGHT else -1)
                elif self.state == "stage_menu":
                    self.stage_menu_key(event.key)
                elif self.state == "training_menu":
                    self.training_menu_key(event.key)
                elif self.state == "inventory":
                    self.inventory_key(event.key)
                elif self.state == "settings":
                    self.settings_menu.key(self, event.key)
                elif self.state == "incursion_contracts":
                    if event.key == pygame.K_r:
                        self.refresh_incursion_contracts()
                    elif pygame.K_1 <= event.key <= pygame.K_6:
                        self.toggle_incursion_pin(event.key - pygame.K_1)
                elif self.state == "arena_report":
                    if event.key in CHOICE_KEYS[:len(self.report_tabs)]:
                        self.arena_report_tab = CHOICE_KEYS.index(event.key)
                    elif self.arena_report_tab == 1 and event.key in (pygame.K_LEFT, pygame.K_RIGHT):
                        self.move_arena_report_page(1 if event.key == pygame.K_RIGHT else -1)
                elif self.mode == "arena" and self.state in ("win", "dead") and event.key in (pygame.K_b, pygame.K_v):
                    if event.key == pygame.K_v:
                        self.rematch_arena()
                    else:
                        self.open_arena_report()
                elif self.state == "choice":
                    if self.choice == "arena_map" and event.key == pygame.K_c:
                        self.open_submenu("incursion_contracts")
                    elif self.choice == "arena_map" and event.key == pygame.K_r:
                        self.resume_incursion()
                    elif self.choice == "reward" and event.key == pygame.K_r:
                        self.reroll_wave_rewards()
                    elif self.choice == "endless" and event.key == pygame.K_s:
                        self.suspend_incursion()
                    elif event.key in CHOICE_KEYS:
                        self.choose(CHOICE_KEYS.index(event.key))
                elif event.key == pygame.K_f and self.mode == "bench" and self.state in TRAINING_GAME_STATES:
                    self.open_training_menu()
                elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    self.confirm_menu()
                elif event.key == pygame.K_i and self.state == "menu":
                    self.open_choice("arena_map")
                elif event.key == pygame.K_t and self.state == "menu":
                    self.open_training_menu()
                elif event.key == pygame.K_f and self.state == "menu":
                    self.open_submenu("stage_menu")
                elif event.key == pygame.K_n and self.state == "menu":
                    self.select_new_campaign()
                elif event.key == pygame.K_v and self.state == "menu":
                    self.open_choice("loadout")
                elif event.key == pygame.K_c and self.state == "menu":
                    self.state = "contracts"
                elif event.key == pygame.K_r and self.state == "contracts":
                    self.refresh_contracts()
                elif event.key == pygame.K_r and self.state in ("win", "dead"):
                    if self.state == "dead" or self.mode == "bench":
                        self.retry()
                    else:
                        self.start(self.mode, self.stage, arena=self.selected_arena)
                elif self.state == "play":
                    if self.lab_observing:
                        self.lab_key(event.key)
                    elif event.key in (pygame.K_1, pygame.K_2):
                        self.switch_weapon(event.key - pygame.K_1)
                    elif event.key == pygame.K_e:
                        self.interact()
                    elif event.key == pygame.K_r and self.mode == "bench":
                        self.repeat_bench_trial()
                    elif event.key == pygame.K_v and self.mode == "bench":
                        self.cycle_bench_mod()
                    elif event.key == pygame.K_v and self.active_weapon == MAGNETIC and self.cooling_reward:
                        self.cycle_magnetic_mod()
                    elif event.key == pygame.K_i:
                        self.open_inventory()
                    elif event.key == pygame.K_SPACE:
                        self.dash()
                    elif event.key == pygame.K_q:
                        self.overload()
                    elif event.key == pygame.K_g and self.carrying_data:
                        self.level.carrying_data = False
                        self.level.data_position = (self.px, self.py)
                        self.notify("UNIDADE NO CHÃO. Use [E] para recolher.")
                    elif event.key == pygame.K_TAB:
                        self.map_held = True
            elif event.type == pygame.KEYUP:
                self.keys.discard(event.key)
                if event.key == pygame.K_TAB:
                    self.map_held = False
            elif event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1:
                    if self.state == "play":
                        self.fire_held = True
                        if (self.active_weapon == RAM_GAUNTLET and self.lunge_time > 0
                                and self.weapon_mod(RAM_GAUNTLET) == "impact_brake"):
                            self.brake_lunge()
                        else:
                            self.fire_pressed = True
                    elif self.state == "menu":
                        cursor = self.virtual_mouse()
                        if MENU_CAMPAIGN.collidepoint(cursor):
                            self.confirm_menu()
                        elif self.checkpoint and MENU_NEW_CAMPAIGN.collidepoint(cursor):
                            self.select_new_campaign()
                        elif MENU_ARENA.collidepoint(cursor):
                            self.open_choice("arena_map")
                        elif MENU_TRAINING.collidepoint(cursor):
                            self.open_training_menu()
                        elif MENU_STAGES.collidepoint(cursor):
                            self.open_submenu("stage_menu")
                        elif MENU_LOADOUT.collidepoint(cursor):
                            self.open_choice("loadout")
                        elif MENU_CONTRACTS.collidepoint(cursor):
                            self.state = "contracts"
                        elif MENU_SETTINGS.collidepoint(cursor):
                            self.open_settings()
                    elif self.state == "exit_confirm":
                        cursor = self.virtual_mouse()
                        if EXIT_CANCEL_BUTTON.collidepoint(cursor):
                            self.resolve_exit(False)
                        elif EXIT_CONFIRM_BUTTON.collidepoint(cursor):
                            self.resolve_exit(True)
                    elif self.state == "dead" and DEATH_STRIP.collidepoint(self.virtual_mouse()):
                        self.open_death_report()
                    elif self.state == "death_report":
                        cursor = self.virtual_mouse()
                        if DEATH_BACK.collidepoint(cursor):
                            self.state = "dead"
                        elif REPORT_PREVIOUS.collidepoint(cursor):
                            self.move_death_page(-1)
                        elif REPORT_NEXT.collidepoint(cursor):
                            self.move_death_page(1)
                    elif self.state == "stage_menu":
                        self.stage_menu_click(self.virtual_mouse())
                    elif self.state == "training_menu":
                        self.training_menu_click(self.virtual_mouse())
                    elif self.state == "inventory":
                        self.inventory_click(self.virtual_mouse())
                    elif self.state == "settings":
                        self.settings_menu.click(self, self.virtual_mouse())
                    elif self.state == "contracts":
                        cursor = self.virtual_mouse()
                        if CONTRACT_BACK.collidepoint(cursor):
                            self.back_to_menu()
                        elif CONTRACT_REFRESH.collidepoint(cursor):
                            self.refresh_contracts()
                    elif self.state == "incursion_contracts":
                        cursor = self.virtual_mouse()
                        if CONTRACT_BACK.collidepoint(cursor):
                            self.open_choice("arena_map")
                        elif CONTRACT_REFRESH.collidepoint(cursor):
                            self.refresh_incursion_contracts()
                        else:
                            for index, rect in enumerate(INC_CONTRACT_ROWS):
                                if rect.collidepoint(cursor):
                                    self.toggle_incursion_pin(index)
                                    break
                    elif self.state == "choice":
                        cursor = self.virtual_mouse()
                        if self.choice == "reward" and REWARD_REROLL_BUTTON.collidepoint(cursor):
                            self.reroll_wave_rewards()
                            continue
                        if INC_SUSPEND_BUTTON.collidepoint(cursor):
                            if self.choice == "arena_map" and self.suspended_incursion is not None:
                                self.resume_incursion()
                                continue
                            if self.choice == "endless" and self.incursion_suspend_path:
                                self.suspend_incursion()
                                continue
                        if self.choice == "arena_map" and INC_CONTRACTS_BUTTON.collidepoint(cursor):
                            self.open_submenu("incursion_contracts")
                            continue
                        for index in range(len(self.choice_options())):
                            if self.choice_rect(index).collidepoint(cursor):
                                self.choose(index)
                                break
                    elif self.state == "arena_report":
                        self.click_arena_report(self.virtual_mouse())
                    elif self.state in ("pause", "dead", "win"):
                        cursor = self.virtual_mouse()
                        if self.mode == "arena" and self.state != "pause":
                            if ARENA_REMATCH_BUTTON.collidepoint(cursor):
                                self.rematch_arena()
                                continue
                            if ARENA_REPORT_BUTTON.collidepoint(cursor):
                                self.open_arena_report()
                                continue
                        if self.state == "pause" and PAUSE_SETTINGS.collidepoint(cursor):
                            self.open_settings()
                        elif self.state == "pause" and PAUSE_BACK_BUTTON.collidepoint(cursor):
                            self.request_exit()
                        elif OVERLAY_BUTTON.collidepoint(cursor):
                            self.confirm_menu()
                elif (event.button == 3 and self.state == "play" and self.active_weapon == MAGNETIC
                      and self.weapon_mod(MAGNETIC) == "double_charge" and self.magnetic_charges):
                    self.shoot(detonate=True)
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                self.fire_held = False
            elif event.type == pygame.MOUSEWHEEL and self.state == "play":
                self.switch_weapon(1 - self.weapon)

    def toggle_fullscreen(self):
        self.fullscreen = not self.fullscreen
        if self.fullscreen:
            self.last_window_size = self.window.get_size()
            self.window = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            self.window = pygame.display.set_mode(self.last_window_size, pygame.RESIZABLE)
        self.capture_mouse(self.state == "play")

    def switch_weapon(self, index):
        if self.weapon != index:
            previous = self.active_weapon
            self.weapon = index
            if self.arena_run is not None and self.state == "play":
                self.arena_run.switch_weapon(previous, self.active_weapon, self.elapsed)
            self.burst_remaining = 0
            self.muzzle = 0
            self.cooldown = max(self.cooldown, .18)
            self.recoil = .3

    def movement_direction(self):
        forward = int(pygame.K_w in self.keys) - int(pygame.K_s in self.keys)
        strafe = int(pygame.K_d in self.keys) - int(pygame.K_a in self.keys)
        dx = math.cos(self.angle) * forward - math.sin(self.angle) * strafe
        dy = math.sin(self.angle) * forward + math.cos(self.angle) * strafe
        length = math.hypot(dx, dy)
        return (dx / length, dy / length) if length else (0.0, 0.0)

    def dash(self):
        if self.dash_cooldown > 0 or self.lunge_time > 0:
            return
        self.dash_direction = self.movement_direction()
        if self.dash_direction == (0.0, 0.0):
            self.dash_direction = (math.cos(self.angle), math.sin(self.angle))
        self.dash_time, self.dash_cooldown = .15, self.dash_recharge
        self.log_combat_event("DASH", 0, *self.dash_direction)
        run = self.arena_run
        if run is not None:
            if "dash" in run.upgrades:
                run.activations["dash"] += 1
            if "dash_pulse" in run.upgrades:
                run.dash_until = self.elapsed + DASH_PULSE_SECONDS
        self.audio.play("dash", .24)

    def actors(self):
        return [(self.px, self.py, PLAYER_RADIUS)] + [
            (e.x, e.y, ENEMIES[e.kind]["radius"]) for e in self.level.enemies]

    def is_near(self, point, distance):
        return point is not None and math.hypot(self.px - point[0], self.py - point[1]) < distance

    @property
    def reward_chest_position(self):
        if self.stage == 1 and self.sentinel_reward is not None and not self.reward_claimed:
            return self.level.reward_chest
        return None

    @property
    def magnetic_case_position(self):
        if isinstance(self.level, ReturnLevel) and self.level.clue_read and not self.magnetic_claimed:
            return self.level.magnetic_case
        return None

    def interaction(self):
        if isinstance(self.level, CommandLevel):
            return self.command_interaction()
        dx, dy = math.cos(self.angle), math.sin(self.angle)
        hit = self.level.raycast(self.px, self.py, dx, dy)
        if isinstance(self.level, RailLevel):
            return self.cargo_interaction(hit)
        if isinstance(self.level, CoolingLevel):
            valve = self.level.active_valve
            if self.is_near(valve, 1.25) and self.level.line_of_sight(self.px, self.py, *valve):
                return "cooling_valve", "[E] DRENAR CORREDORES"
            vent = self.level.active_vent
            if self.is_near(vent, 1.22) and self.level.line_of_sight(self.px, self.py, *vent):
                if self.level.guardian.pressurized:
                    return "cooling_vent", "[E] LIBERAR PRESSÃO"
                return None, "AGUARDE A PRESSÃO SUBIR"
            if self.is_near(self.level.exit, 1.4):
                return ("exit", "[E] EXTRAIR") if self.level.can_extract else (
                    "locked_exit", "LIBERE A CENTRAL E DERROTE O GUARDIÃO")
            if hit.tile == "F" and hit.distance < 1.55:
                return None, "CORREDOR INUNDADO. ABRA A VÁLVULA."
            return None, ""
        chest = self.reward_chest_position
        if self.is_near(chest, 1.18) and self.level.line_of_sight(self.px, self.py, *chest):
            return "reward_chest", "[E] ABRIR BAU DA SENTINELA"
        case = self.magnetic_case_position
        if self.is_near(case, 1.18) and self.level.line_of_sight(self.px, self.py, *case):
            return "magnetic_case", "[E] RECOLHER LANÇADOR MAGNÉTICO"
        if (isinstance(self.level, ReturnLevel) and not self.level.clue_read
                and hit.cell in self.level.workshop_doors and hit.distance < 1.45):
            return None, "OFICINA TRANCADA. LEIA O REGISTRO NO REATOR."
        if hit.tile == "X" and hit.distance < 1.45:
            return "sealed", "PASSAGEM SELADA. USE A ROTA PRINCIPAL."
        if isinstance(self.level, ReturnLevel) and self.is_near(self.level.clue, 1.15):
            return "return_clue", "[E] LER REGISTRO"
        if hit.tile == "S" and hit.distance < 1.45:
            if isinstance(self.level, ReturnLevel) and not self.level.clue_read:
                return None, "PAINEL TRAVADO. Procure um registro."
            return "secret", "[E] EXAMINAR PAREDE"
        if hit.tile == "D" and hit.distance < 1.65:
            if self.stage == 1 and self.level.power is None:
                return "no_power", "ATIVE O TERMINAL DE ENERGIA"
            if not self.has_key:
                return "no_key", "REQUER CARTAO VERMELHO"
            if self.stage == 1 and self.level.enemies:
                return "guarded", "ELIMINE AS CRIATURAS ANTES DE ABRIR A ARENA"
            return "gate", "[E] USAR CARTAO"
        if self.stage == 1 and self.is_near(self.level.shutdown_console, 1.3):
            if self.level.sentinel.hp > 0:
                return "locked_exit", "DERROTE A SENTINELA PARA DESLIGAR O REATOR"
            if self.escape_time is None:
                return "shutdown", "[E] DESLIGAR REATOR"
        if self.escape_time is None and self.is_near(self.level.power_station, 1.2):
            return "power", "[E] REDIRECIONAR ENERGIA" if self.level.power else "[E] ATIVAR TERMINAL"
        if self.mod is None and (self.level.secret_open or self.stage == 1):
            if self.is_near(self.level.mod_station, 1.15):
                return "mod", "[E] ESCOLHER MOD DE ARMA"
        if self.is_near(self.level.exit, 1.4):
            if self.stage == 1:
                if self.escape_time is None:
                    return "locked_exit", "DESLIGUE O REATOR PARA LIBERAR A EXTRACAO"
                if self.escape_time > 0:
                    return "exit", "[E] EXTRAIR"
            if self.level.gate_open:
                if self.kills < self.level.total_enemies:
                    return "locked_exit", "ELIMINE AS CRIATURAS RESTANTES"
                return "exit", "[E] EXTRAIR"
        return None, ""

    def command_interaction(self):
        level = self.level
        terminal = level.objective_terminal
        if self.is_near(terminal, 1.2) and level.line_of_sight(self.px, self.py, *terminal):
            if level.enemies:
                return "locked_exit", "LIMPE O SETOR PARA USAR O TERMINAL"
            if level.route is None:
                return "command_route", "[E] ACESSAR TERMINAL DE COMANDO"
            return "command_data", "[E] COPIAR REGISTROS"
        if self.is_near(level.exit, 1.3) and level.line_of_sight(self.px, self.py, *level.exit):
            if level.can_extract:
                return "exit", "[E] EXTRAIR PELA DOCA" if level.route == "data" else "[E] SAIR PELA MANUTENÇÃO"
            return "locked_exit", ("ELIMINE AS CRIATURAS RESTANTES" if level.enemies
                                   else "COPIE OS REGISTROS NO ARQUIVO")
        return None, ""

    @property
    def carrying_data(self):
        return isinstance(self.level, SortingLevel) and self.level.carrying_data

    def cargo_interaction(self, hit):
        level = self.level
        if isinstance(level, YardLevel):
            if level.can_divert and self.is_near(level.workshop_switch, 1.2):
                return "yard_workshop", "[E] DESVIAR PARA A OFICINA"
            if level.workshop_selected and self.is_near(level.workshop_locker, 1.2):
                if level.stop < 2 or any(enemy.hp > 0 for enemy in level.guards_by_stop[2]):
                    return None, "AGUARDE O VAGÃO E LIMPE A OFICINA"
                return "workshop_locker", "[E] LER REGISTRO" if level.workshop_looted else "[E] ABRIR ARMÁRIO"
        if isinstance(level, SortingLevel) and level.branch is not None:
            if self.is_near(level.data_terminal, 1.15):
                if level.carrying_data or level.data_status == "interrupted":
                    return "data_transfer", "[E] INICIAR TRANSFERÊNCIA"
                if level.data_status == "upload":
                    return None, f"PROTEJA O TERMINAL  {level.data_remaining:.1f} s"
            if self.is_near(level.data_position, .85):
                return "data_pickup", "[E] RECOLHER UNIDADE DE DADOS"
        if isinstance(level, SortingLevel) and level.branch is None:
            if self.is_near(level.switch, 1.25):
                return "rail_route", "[E] ESCOLHER RAMAL"
            if hit.tile == "W" and hit.distance < 1.65:
                return None, "USE A ALAVANCA PARA ESCOLHER O RAMAL"
        if self.is_near(level.exit, 1.3):
            if level.can_extract:
                return "exit", "[E] SAIR PELA PLATAFORMA"
            if level.delivered:
                if isinstance(level, SortingLevel) and level.arena_open:
                    return "locked_exit", "DERROTE O MAQUINISTA PARA SAIR"
                return "locked_exit", "LIMPE A PLATAFORMA ANTES DE SAIR [TAB]"
            return "locked_exit", "LEVE O VAGAO A PLATAFORMA"
        if hit.tile == "W" and hit.distance < 1.65:
            if level.cart_blocked:
                return None, "LIBERE O TRILHO"
            if level.cart_target is not None:
                return None, "VAGAO EM MOVIMENTO"
            if level.delivered:
                return None, "CARGA ENTREGUE. SIGA PARA A PLATAFORMA"
            if level.blocking_enemies:
                return "locked_cart", "VAGAO BLOQUEADO. LIMPE O SETOR [TAB]"
            return "cart", "[E] DESPACHAR VAGAO"
        if hit.tile == "X" and hit.distance < 1.45:
            return "sealed", "PASSAGEM SELADA. USE OUTRA ROTA."
        return None, ""

    def cycle_magnetic_mod(self):
        if self.magnetic_charges:
            self.notify("DETONE AS CARGAS ANTES DE TROCAR O MOD")
            return
        self.magnetic_mod = MAGNETIC_MODS[(MAGNETIC_MODS.index(self.magnetic_mod) + 1) % len(MAGNETIC_MODS)]
        self.save_equipment()
        self.notify(MODS[self.magnetic_mod].name)

    def cycle_bench_mod(self):
        if self.active_weapon == MAGNETIC and self.magnetic_charges:
            self.notify("DETONE AS CARGAS ANTES DE TROCAR O MOD")
            return
        modes = [None, *(key for key, mod in MODS.items() if mod.weapon == self.active_weapon)]
        if len(modes) == 1:
            self.notify("ESTA ARMA AINDA NÃO TEM MODS")
            return
        index = (modes.index(self.weapon_mod(self.active_weapon)) + 1) % len(modes)
        self.bench_mods[self.active_weapon] = modes[index]
        label = MODS[modes[index]].name if modes[index] is not None else "SEM MOD"
        self.notify("TREINO | " + label)

    def interact(self):
        action, hint = self.interaction()
        if self.mode == "bench" and action is None and not hint:
            self.cycle_bench_mod()
            return
        if action == "secret":
            self.level.open_secret()
            self.score += 500
            self.award_contract("secret", announce=False)
            self.audio.play("key")
            self.notify("PASSAGEM SECRETA! Suprimentos e um mod. +500", 4)
            self.flow_timer = 0
        elif action == "return_clue":
            self.level.read_clue()
            self.flow_timer = 0
            self.audio.play("ready")
            self.notify("OFICINA LIBERADA. Há uma parede falsa no depósito.", 6)
        elif action == "magnetic_case":
            self.magnetic_claimed = True
            self.save_equipment()
            self.audio.play("key")
            self.open_inventory(MAGNETIC)
        elif action == "cooling_valve":
            x, y = self.level.active_valve
            self.level.drain_section()
            self.flow_timer = 0
            self.sound_at("door", .55, x, y)
            self.notify(f"NÍVEL BAIXOU | {self.level.drained}/{len(self.level.valves)} SETORES DRENADOS", 3)
        elif action == "cooling_vent":
            if self.level.guardian.vent():
                self.audio.play("sentinel_crash", .5)
                self.notify("NÚCLEO EXPOSTO | ATAQUE AGORA", 3)
        elif action == "gate":
            self.level.open_gate()
            self.audio.play("door")
            self.notify("ARENA ABERTA. Entre para enfrentar a Sentinela." if self.stage
                        else "ACESSO LIBERADO. A saida fica ao norte.")
            self.flow_timer = 0
        elif action == "no_key":
            self.notify("ACESSO BLOQUEADO. Encontre o cartao vermelho.")
        elif action == "no_power":
            self.notify("SEM ENERGIA. Ative o terminal perto do ponto inicial.")
        elif action == "guarded":
            self.notify("ARENA BLOQUEADA. Elimine as criaturas do Subnivel.")
        elif action in ("power", "mod", "rail_route", "command_route"):
            self.open_choice(action)
        elif action == "command_data":
            self.level.data_recovered = True
            self.audio.play("key")
            self.notify("REGISTROS COPIADOS. EXTRAIA PELA DOCA [TAB].", 4)
        elif action in ("locked_cart", "locked_exit", "sealed"):
            self.notify(hint)
        elif action == "shutdown":
            self.start_escape()
        elif action == "reward_chest":
            self.claim_sentinel_reward()
        elif action == "data_pickup":
            self.level.carrying_data = True
            self.level.data_position = None
            self.burst_remaining = 0
            self.lunge_time = 0
            self.audio.play("pickup")
            self.notify("LEVE A UNIDADE ATÉ O TERMINAL. [G] LARGAR.", 4)
        elif action == "data_transfer":
            self.level.start_data_transfer()
            self.audio.play("ready")
            self.notify("TRANSFERÊNCIA INICIADA. Detenha o Sabotador!", 4)
        elif action == "yard_workshop":
            self.level.divert_to_workshop()
            self.audio.play("key")
            self.notify("RAMAL DA OFICINA. Despache o vagão para a doca leste.", 4)
        elif action == "workshop_locker":
            self.level.open_workshop_locker()
            if self.pulse_marker_unlocked:
                self.notify("REGISTRO 07: A última carga saiu vazia. A tripulação ficou.", 6)
            elif self.pulse_marker_path is None or write_json(self.pulse_marker_path, True):
                self.pulse_marker_unlocked = True
                self.audio.play("key")
                self.notify("Disco e Pulso Marcador liberados. [I] Inventário.", 6)
            else:
                self.notify("Falha ao salvar o mod. Pressione [E] para tentar de novo.", 5)
        elif action == "cart":
            if self.level.dispatch():
                self.flow_timer = 0
                self.audio.play("door", .55)
                self.notify("VAGAO DESPACHADO. Avance pelo trilho ou pelas laterais.", 3)
        elif action == "exit":
            self.finish("win")

    def claim_sentinel_reward(self):
        self.reward_claimed = True
        self.save_equipment()
        self.audio.play("key")
        self.open_inventory(self.sentinel_reward)

    def start_escape(self):
        self.save_checkpoint("evacuation")
        self.evacuation_checkpoint_pending = False
        self.escape_time = ESCAPE_SECONDS
        self.escape_kills = 0
        self.level.begin_escape(self.px, self.py)
        self.flow_timer = 0
        self.audio.play("sentinel_aim", .61)
        self.notify("REATOR DESLIGADO. Corra para o ponto inicial [TAB]!", 4)

    def update_escape(self, dt):
        self.escape_time = max(0.0, self.escape_time - dt)
        if self.escape_time == 0:
            self.notify("TEMPO ESGOTADO. O SUBNIVEL FOI SELADO.")
            self.finish("dead")
        elif self.level.update_escape_doors(ESCAPE_SECONDS - self.escape_time, self.actors()):
            self.flow_timer = 0
            self.audio.play("door", .57)
            self.notify("ATALHO FECHADO. A rota principal continua aberta.", 2.5)

    def targets_along_ray(self, x, y, dx, dy, distance, extra_radius=0):
        targets = []
        for enemy in self.level.enemies:
            if enemy.hp <= 0 or enemy.burrow_target is not None:
                continue
            radius = ENEMIES[enemy.kind]["radius"] + extra_radius
            hit = ray_circle(x, y, dx, dy, enemy.x, enemy.y, radius)
            if hit is not None and hit < distance:
                targets.append((hit, enemy))
        return sorted(targets, key=lambda pair: pair[0])

    def trace_shot(self, dx, dy, max_distance, can_bounce):
        x, y = self.px, self.py
        wall = self.level.raycast(x, y, dx, dy, max_distance)
        targets = self.targets_along_ray(x, y, dx, dy, wall.distance)
        if targets:
            return targets[0], None
        if wall.distance >= max_distance:
            return None, None
        if can_bounce and wall.tile in ("2", "C", "W", "H"):
            bounce_x = x + dx * (wall.distance - .025)
            bounce_y = y + dy * (wall.distance - .025)
            self.spark(bounce_x, bounce_y, PULSE, 5)
            self.audio.play("ricochet", .3)
            dx, dy = (-dx, dy) if wall.side == 0 else (dx, -dy)
            reflected_wall = self.level.raycast(bounce_x, bounce_y, dx, dy, max_distance - wall.distance)
            reflected = self.targets_along_ray(bounce_x, bounce_y, dx, dy, reflected_wall.distance)
            if reflected:
                return (wall.distance + reflected[0][0], reflected[0][1]), None
            return None, reflected_wall.cell if reflected_wall.tile == "B" else None
        self.spark(x + dx * (wall.distance - .025), y + dy * (wall.distance - .025), ORANGE, 2)
        return None, wall.cell if wall.tile == "B" else None

    def damage_enemy(self, enemy, amount, color, sparks, *, display=True, source=None, origin=None):
        if enemy.burrow_target is not None:
            return 0
        if enemy.lifting_plate or enemy.burrow_recovery > 0 or enemy.drain_recovery > 0:
            amount *= 1.25
        if isinstance(source, int) and self.has_tradeoff("heavy_fire"):
            amount *= HEAVY_FIRE_DAMAGE
        if enemy.shield_blocks(*(origin or (self.px, self.py))):
            enemy.alert = True
            if enemy.flash <= 0:
                self.spark(enemy.x, enemy.y, CYAN, 5)
                self.audio.play("ricochet", .3)
                enemy.flash = .12
                self.notify("ESCUDO FRONTAL. Use o dash para flanquear.", 1.8)
            return 0
        if enemy.kind in ("machinist", "guardian") and not enemy.exposed:
            self.spark(enemy.x, enemy.y, ORANGE, 2)
            return 0
        if (enemy.marked_until > self.elapsed and source in self.weapon_slots and source != PULSE_RIFLE
                and PULSE_RIFLE in self.weapon_slots and amount > 0 and enemy.hp > 0):
            enemy.marked_until = 0
            amount += PULSE_MARK_BONUS
            self.spark(enemy.x, enemy.y, VIOLET, 7)
        sentinel = enemy.kind in SENTINEL_KINDS
        shielded = sentinel and not enemy.exposed
        if shielded:
            amount *= .08
        elif sentinel:
            amount *= 1.25
            color = PULSE
        effective = min(max(0, enemy.hp), amount)
        if self.arena_run is not None and source is not None:
            self.arena_run.damage[source] += effective
        elif self.mode == "bench":
            self.bench_damage += effective
        enemy.hp -= amount
        if display:
            self.record_damage(enemy, amount)
        if shielded:
            if enemy.shield_feedback == 0:
                self.spark(enemy.x, enemy.y, VIOLET, 5)
                self.audio.play("ricochet", .32)
                enemy.shield_feedback = .18
        else:
            enemy.flash, enemy.alert = .14, True
            self.spark(enemy.x, enemy.y, color, sparks)
        if enemy.hp <= 0:
            self.kill(enemy)
        return amount

    def record_damage(self, enemy, amount):
        if not self.settings.damage_numbers or amount <= 0:
            return
        previous = [number for number in self.damage_numbers if number.enemy is enemy]
        if self.settings.damage_style == "total" and previous:
            number = previous[-1]
            number.amount += amount
            number.hit_at = self.elapsed
            return
        used = {number.offset for number in previous}
        offset = next((slot for slot in DAMAGE_POPUP_OFFSETS if slot not in used), 0)
        self.damage_numbers.append(DamageNumber(enemy, amount, self.elapsed, offset))

    def damage_barriers(self, cells):
        for cell in cells:
            barrier = self.level.barriers.get(cell)
            if barrier is not None:
                barrier.durability -= 1
                if barrier.durability <= 0:
                    del self.level.barriers[cell]
                    self.flow_timer = 0
                    self.spark(cell[0] + .5, cell[1] + .5, VIOLET, 12)
                    self.audio.play("ricochet", .37)

    def gain_overload(self, amount):
        if self.overload_charge >= OVERLOAD_MAX:
            return
        if self.has_tradeoff("light_dash"):
            amount = round(amount * LIGHT_DASH_FACTOR)
        self.overload_charge = min(OVERLOAD_MAX, self.overload_charge + amount)
        if self.overload_charge == OVERLOAD_MAX:
            self.audio.play("ready", .4)
            self.notify("SOBRECARGA PRONTA. Pressione [Q].", 3)

    def arena_weapon_landed(self, weapon, damage, multiplier):
        run = self.arena_run
        if run is None or damage <= 0:
            return
        run.last_hit_weapon, run.last_hit_at = weapon, self.elapsed
        if multiplier > 1:
            run.swap_weapon = None
            run.activations["impact_swap"] += 1
            self.notify("TROCA DE IMPACTO | DANO +25%", 1.4)
        if self.elapsed <= run.dash_until:
            run.dash_until = -1
            if self.overload_charge < OVERLOAD_MAX:
                run.activations["dash_pulse"] += 1
                self.notify("PULSO DO DASH | SOBRECARGA", 1.4)
                self.gain_overload(DASH_PULSE_CHARGE)

    def finish_shot(self, landed, charge=False):
        if landed:
            self.shots_hit += 1
            self.hitmarker = .16
            if charge:
                if (self.arena_run is not None and "capacitor" in self.arena_run.upgrades
                        and self.overload_charge + OVERLOAD_PER_HIT < OVERLOAD_MAX):
                    self.arena_run.activations["capacitor"] += 1
                self.gain_overload(self.overload_per_hit)
        self.level.enemies[:] = [e for e in self.level.enemies if e.hp > 0]
        if self.evacuation_checkpoint_pending:
            self.save_checkpoint("evacuation")
            self.evacuation_checkpoint_pending = False
        if self.mode == "bench" and self.bench_target is not None and not self.level.enemies:
            self.finish("win")

    def shoot(self, *, detonate=False):
        if self.carrying_data:
            return
        if self.cooldown > 0 or self.overheat > 0 or self.lunge_time > 0 or self.state != "play":
            return
        weapon = self.active_weapon
        if weapon == DISC and self.disc is not None:
            return
        if weapon == SHOTGUN and self.shells <= 0:
            self.cooldown = .35
            self.audio.play("empty", .25)
            self.notify("SEM CARTUCHOS. Troque de arma [1/2].", 2)
            return
        spec = WEAPONS[weapon]
        mod = self.weapon_mod(weapon)
        self.cooldown = .65 if mod == "quick_cycle" else spec["interval"]
        if self.has_tradeoff("heavy_fire"):
            self.cooldown *= HEAVY_FIRE_INTERVAL
        if weapon == DISC:
            self.disc = ReturningDisc(self.px, self.py, math.cos(self.angle), math.sin(self.angle))
            self.shots_fired += 1
            self.audio.play("ricochet", .34)
        elif weapon == MAGNETIC:
            self.use_magnetic_launcher(detonate=detonate)
        elif weapon == PULSE_RIFLE:
            self.burst_remaining = spec["burst"] + (mod == "fourth_pulse")
            self.burst_timer, self.burst_charged = 0.0, False
            self.burst_target, self.burst_hits = None, 0
            self.update_burst(0)
        elif weapon == RAM_GAUNTLET:
            self.lunge_time = spec["duration"]
            self.lunge_direction = (math.cos(self.angle), math.sin(self.angle))
            self.dash_time = 0
            self.shots_fired += 1
            self.audio.play("dash", .38)
        else:
            self.fire_round(weapon)

    def use_magnetic_launcher(self, *, detonate=False):
        spec = WEAPONS[MAGNETIC]
        mod = self.weapon_mod(MAGNETIC)
        capacity = 2 if mod == "double_charge" else 1
        if not detonate and len(self.magnetic_charges) < capacity:
            dx, dy = math.cos(self.angle), math.sin(self.angle)
            hit = self.level.raycast(self.px, self.py, dx, dy, spec["range"])
            self.shots_fired += 1
            if hit.distance >= spec["range"]:
                self.notify("SUPERFÍCIE FORA DO ALCANCE")
                return
            reach = max(0, hit.distance - .13)
            charge = (self.px + dx * reach, self.py + dy * reach)
            self.magnetic_charges.append(charge)
            self.muzzle = .09
            self.spark(*charge, VIOLET, 8)
            self.audio.play("key", .32)
            self.notify(f"CARGA FIXADA | {len(self.magnetic_charges)}/{capacity}")
            return

        if not self.magnetic_charges:
            return
        charges, self.magnetic_charges = self.magnetic_charges, []
        self.audio.play("pulse", .55)
        radius = {"reinforced_magnet": 3.4, "double_charge": 2.2}.get(mod, spec["radius"])
        power = spec["damage"] * (.65 if mod == "double_charge" else 1)
        hits = 0
        for x, y in charges:
            self.spark(x, y, VIOLET, 20 if capacity == 2 else 28)
            landed = False
            for enemy in self.level.enemies:
                distance = math.hypot(enemy.x - x, enemy.y - y)
                if enemy.hp > 0 and distance < radius and self.level.line_of_sight(x, y, enemy.x, enemy.y):
                    damage = power * (1 - .6 * distance / radius)
                    landed |= self.damage_enemy(enemy, damage, VIOLET, 9, source=MAGNETIC) > 0
            hits += landed
        self.shots_hit += max(0, hits - 1)
        self.finish_shot(bool(hits), charge=True)
        self.recoil = 1.4
        self.notify("CARGAS DETONADAS" if len(charges) > 1 else "CARGA DETONADA", 1.5)

    def repeat_bench_trial(self):
        if self.lab_active:
            self.start_lab()
        else:
            self.change_bench_trial(self.bench_target)

    def change_bench_trial(self, target):
        weapons, slot, mods = self.weapon_slots[:], self.weapon, self.bench_mods.copy()
        self.start("bench", bench_target=target)
        self.weapon_slots, self.weapon, self.bench_mods = weapons, slot, mods

    def update_burst(self, dt):
        if not self.burst_remaining:
            return
        self.burst_timer -= dt
        while self.burst_remaining and self.burst_timer <= 0 and self.state == "play":
            self.burst_remaining -= 1
            self.burst_timer += WEAPONS[PULSE_RIFLE]["spacing"]
            hit = self.fire_round(PULSE_RIFLE, charge=not self.burst_charged)
            self.burst_charged |= hit

    def register_burst_hit(self, enemy, mod):
        if enemy is None:
            self.burst_target, self.burst_hits = None, 0
            return
        if enemy is not self.burst_target:
            self.burst_target, self.burst_hits = enemy, 0
        self.burst_hits += 1
        if self.burst_hits != 3 or enemy.hp <= 0:
            return
        if mod == "pulse_marker":
            enemy.marked_until = self.elapsed + PULSE_MARK_SECONDS
            self.spark(enemy.x, enemy.y, VIOLET, 5)
        elif enemy.attack > 0:
            enemy.attack, enemy.web_cell = 0, None
            enemy.cooldown = max(1.25, enemy.cooldown)
            self.spark(enemy.x, enemy.y, VIOLET, 7)
            self.notify("QUEBRA DE RITMO | ATAQUE INTERROMPIDO", 2)

    def fire_round(self, weapon, charge=True):
        spec = WEAPONS[weapon]
        mod = self.weapon_mod(weapon)
        if mod == "concentrated":
            spec = dict(spec, pellets=1, damage=96, spread=.006, range=15.0)
        shotgun = weapon == SHOTGUN
        rifle = weapon == PULSE_RIFLE
        self.recoil = 2.15 if shotgun else 1.0
        self.muzzle = .115 if shotgun else .075
        self.shots_fired += 1
        if shotgun:
            self.shells -= 1
            self.pump = .62
        shot_sound = "sentinel_volley" if rifle else "shotgun" if shotgun else "pistol"
        self.audio.play(shot_sound, .3 if rifle else .58 if shotgun else .4)
        hit_color = PULSE if rifle else ORANGE if shotgun else RED
        for enemy in self.level.enemies:
            if math.hypot(enemy.x - self.px, enemy.y - self.py) < 7.5:
                enemy.alert = True
        impacted, barriers = {}, set()
        close_impact = False
        multiplier = self.arena_run.weapon_multiplier(weapon, self.elapsed) if self.arena_run else 1
        can_bounce = mod == "ricochet"
        for _ in range(spec["pellets"]):
            angle = self.angle + self.rng.uniform(-spec["spread"], spec["spread"])
            hit, barrier = self.trace_shot(math.cos(angle), math.sin(angle), spec["range"], can_bounce)
            if barrier is not None:
                barriers.add(barrier)
            if hit is not None:
                distance, enemy = hit
                damage = spec["damage"] * (max(.45, 1 - distance / 22) if shotgun else 1)
                applied = self.damage_enemy(enemy, damage * multiplier, hit_color, 3,
                                            display=not shotgun, source=weapon)
                if mod == "recoil_jump" and applied > 0 and distance <= 2.5:
                    close_impact = True
                target = id(enemy)
                _, previous_damage = impacted.get(target, (enemy, 0))
                impacted[target] = enemy, previous_damage + applied
        if shotgun and impacted:
            if sum(damage > 0 for _, damage in impacted.values()) >= 2:
                self.award_contract("scatter_pair")
            self.audio.play("hit", .28)
            for enemy, damage in impacted.values():
                self.record_damage(enemy, damage)
                if enemy.hp > 0:
                    self.shotgun_impact(enemy)
        if close_impact:
            dx, dy = -.08 * math.cos(self.angle), -.08 * math.sin(self.angle)
            for _ in range(12):
                x, y = self.px + dx, self.py + dy
                if not self.level.can_stand(x, y, PLAYER_RADIUS) or any(
                    e.hp > 0 and e.burrow_target is None and math.hypot(x - e.x, y - e.y) < PLAYER_RADIUS + ENEMIES[e.kind]["radius"]
                    for e in self.level.enemies
                ):
                    break
                self.px, self.py = x, y
            self.audio.play("dash", .25)
        if mod in ("rhythm_break", "pulse_marker"):
            target = next((enemy for enemy, damage in impacted.values() if damage > 0), None)
            self.register_burst_hit(target, mod)
        self.damage_barriers(barriers)
        self.finish_shot(bool(impacted), charge=charge)
        if self.arena_run is not None:
            self.arena_weapon_landed(weapon, sum(damage for _, damage in impacted.values()), multiplier)
        return bool(impacted)

    def advance_lunge(self, dt):
        x, y = self.px, self.py
        if dt <= 0:
            return x, y
        spec = WEAPONS[RAM_GAUNTLET]
        duration = min(dt, self.lunge_time)
        self.lunge_time -= duration
        distance = duration * spec["speed"]
        dx, dy = self.lunge_direction
        steps = max(1, math.ceil(distance / .08))
        step_x, step_y = dx * distance / steps, dy * distance / steps
        for _ in range(steps):
            nx, ny = x + step_x, y + step_y
            if not self.level.can_stand(nx, ny, PLAYER_RADIUS):
                self.lunge_time = 0
                self.recoil = 1.5
                self.audio.play("sentinel_crash", .3)
                self.spark(nx, ny, ORANGE, 6)
                break
            for enemy in self.level.enemies:
                reach = PLAYER_RADIUS + ENEMIES[enemy.kind]["radius"] + .06
                if (enemy.hp > 0 and enemy.burrow_target is None and math.hypot(enemy.x - nx, enemy.y - ny) <= reach
                        and self.level.line_of_sight(nx, ny, enemy.x, enemy.y)):
                    self.lunge_time = 0
                    self.recoil = 2.4
                    self.audio.play("sentinel_crash", .45)
                    multiplier = (self.arena_run.weapon_multiplier(RAM_GAUNTLET, self.elapsed)
                                  if self.arena_run else 1)
                    damage = self.damage_enemy(enemy, spec["damage"] * multiplier, PULSE, 12,
                                               source=RAM_GAUNTLET)
                    mod = self.weapon_mod(RAM_GAUNTLET)
                    if mod == "shockwave":
                        damage += self.gauntlet_shockwave(enemy.x, enemy.y, multiplier, exclude=enemy)
                    elif mod == "return" and damage > 0 and self.dash_cooldown > 0:
                        self.dash_cooldown = max(0, self.dash_cooldown - RETURN_RECHARGE)
                        self.notify("RETORNO | DASH RECARREGADO EM PARTE", 1.5)
                    self.finish_shot(True, charge=True)
                    self.arena_weapon_landed(RAM_GAUNTLET, damage, multiplier)
                    return x, y
            x, y = nx, ny
        return x, y

    def brake_lunge(self):
        self.lunge_time = 0
        self.fire_pressed = False
        self.recoil = 2
        self.audio.play("sentinel_crash", .45)
        multiplier = self.arena_run.weapon_multiplier(RAM_GAUNTLET, self.elapsed) if self.arena_run else 1
        damage = self.gauntlet_shockwave(self.px, self.py, multiplier)
        for i in range(12):
            angle = i * math.tau / 12
            self.spark(self.px + math.cos(angle), self.py + math.sin(angle), VIOLET, 2)
        self.finish_shot(damage > 0, charge=True)
        self.arena_weapon_landed(RAM_GAUNTLET, damage, multiplier)

    def gauntlet_shockwave(self, x, y, multiplier, *, exclude=None):
        damage = 0
        for enemy in self.level.enemies:
            if enemy is exclude or enemy.hp <= 0:
                continue
            if (math.hypot(enemy.x - x, enemy.y - y) <= 1.4
                    and self.level.line_of_sight(x, y, enemy.x, enemy.y)):
                damage += self.damage_enemy(enemy, 30 * multiplier, VIOLET, 6, source=RAM_GAUNTLET)
        return damage

    def shotgun_impact(self, enemy):
        if enemy.kind in BOSS_KINDS:
            return
        dx, dy = enemy.x - self.px, enemy.y - self.py
        distance = math.hypot(dx, dy)
        if distance < .01 or distance > 4:
            return
        impact = self.weapon_mod(SHOTGUN) == "impact"
        strength = (.9 if impact else .17) * (1 - distance / 5)
        if enemy.kind == "brute":
            strength *= .55
        enemy.x, enemy.y = self.level.move(enemy.x, enemy.y, dx / distance * strength,
            dy / distance * strength, ENEMIES[enemy.kind]["radius"])
        if impact:
            enemy.attack, enemy.charge, enemy.web_cell = 0, 0, None
            enemy.cooldown = max(.45, enemy.cooldown)

    def overload(self):
        if self.carrying_data:
            return
        if self.state != "play" or self.overheat > 0 or self.lunge_time > 0:
            return
        if self.overload_charge < OVERLOAD_MAX:
            self.notify("SOBRECARGA INCOMPLETA. Acerte mais criaturas.", 1.6)
            return
        self.break_arena_bet("no_overload")
        self.overload_charge = 0
        self.burst_remaining = 0
        self.overheat = OVERLOAD_COOLDOWN
        self.pulse_time = .24
        self.audio.play("pulse", .57)
        if self.overload_variant == "guarda":
            self.guard_until = self.elapsed + GUARD_SECONDS
            self.notify("GUARDA ATIVA | PROTEÇÃO FRONTAL", GUARD_SECONDS)
            return
        self.recoil = 2.7
        self.shots_fired += 1
        targets = self.fire_pulse()
        boss_defeated = any(e.kind in BOSS_KINDS and e.hp <= 0 for _, e in targets)
        if not boss_defeated and (self.mode == "arena" or self.kills < self.level.total_enemies):
            self.notify(f"{self.overload_variant.upper()} | {len(targets)} alvo(s) | Resfriando...", 1.6)
        if len(targets) >= 3:
            self.award_contract("triple", announce=not boss_defeated)
        self.finish_shot(bool(targets))

    def fire_pulse(self):
        if self.overload_variant == "onda":
            return self.radial_pulse()

        dx, dy = math.cos(self.angle), math.sin(self.angle)
        wall = self.level.raycast(self.px, self.py, dx, dy, 18)
        if self.overload_variant == "rebote":
            hit, _ = self.trace_shot(dx, dy, 18, can_bounce=True)
            targets = [hit] if hit is not None else []
            extent = min(wall.distance, hit[0]) if hit is not None else wall.distance
            damage, color = 105, VIOLET
        else:
            targets = self.targets_along_ray(self.px, self.py, dx, dy, wall.distance, .08)
            extent = wall.distance
            damage, color = 84, PULSE
        for _, enemy in targets:
            self.damage_enemy(enemy, damage, color, 12, source="overload")
        for step in range(1, math.ceil(extent * 3)):
            distance = step / 3
            self.spark(self.px + dx * distance, self.py + dy * distance, color, 2)
        return targets

    def radial_pulse(self):
        targets = []
        for enemy in self.level.enemies:
            dx, dy = enemy.x - self.px, enemy.y - self.py
            distance = math.hypot(dx, dy)
            if (enemy.burrow_target is not None or distance > 3.5
                    or not self.level.line_of_sight(self.px, self.py, enemy.x, enemy.y)):
                continue
            targets.append((distance, enemy))
            self.damage_enemy(enemy, 76 - distance * 5, PULSE, 10, source="overload")
            if enemy.hp > 0 and enemy.kind not in BOSS_KINDS and distance > .01:
                push = 1.15 - distance * .16
                enemy.x, enemy.y = self.level.move(enemy.x, enemy.y, dx / distance * push,
                    dy / distance * push, ENEMIES[enemy.kind]["radius"])
        for step in range(18):
            angle = step * math.tau / 18
            x, y = self.px + math.cos(angle) * 1.25, self.py + math.sin(angle) * 1.25
            if self.level.line_of_sight(self.px, self.py, x, y):
                self.spark(x, y, PULSE, 3)
        return targets

    def kill(self, enemy):
        self.kills += 1
        if self.escape_time is not None and self.escape_time > 0:
            self.escape_kills += 1
        self.score += ENEMIES[enemy.kind]["score"]
        self.audio.play("kill", .22)
        self.corpses.append((enemy.x, enemy.y, enemy.kind))
        if enemy.kind == "guardian":
            first_win = self.mode != "bench" and not self.cooling_reward
            if first_win:
                self.cooling_reward = True
                if self.cooling_reward_path:
                    write_json(self.cooling_reward_path, True)
            self.spark(enemy.x, enemy.y, CYAN, 26)
            self.audio.play("sentinel_crash", .6)
            label = "MODS DO LANÇADOR LIBERADOS" if first_win else "GUARDIÃO DERRUBADO"
            self.notify(label + " | SIGA PARA A SAÍDA", 5)
            return
        if enemy.kind == "machinist":
            self.projectiles[:] = [p for p in self.projectiles if p.appearance != "machinist"]
            self.notify("MAQUINISTA DERRUBADO. Siga para a saída.", 4)
        if enemy.kind == "mini_sentinel":
            if self.arena_run is not None:
                self.arena_run.killed_exposed_mini = enemy.exposed
            self.spark(enemy.x, enemy.y, PULSE, 24)
            self.audio.play("sentinel_crash", .58)
            self.notify("MINISSENTINELA DERRUBADA.", 3)
            return
        if enemy.kind == "sentinel":
            if enemy.exposed:
                self.award_contract("exposed_core", announce=False)
            if self.level.power == "lift":
                self.award_contract("sentinel_lift", announce=False)
            self.evacuation_checkpoint_pending = self.mode == "campaign"
            self.level.open_gate()
            self.flow_timer = 0
            self.projectiles[:] = [p for p in self.projectiles if p.appearance != "plasma"]
            self.spark(enemy.x, enemy.y, PULSE, 28)
            self.audio.play("sentinel_crash", .58)
            if self.mode in ("campaign", "stage"):
                self.sentinel_reward = self.rng.choice(SENTINEL_REWARDS)
                self.notify("SENTINELA DESATIVADA. Abra o bau ao lado do reator [E].", 5)
            return
        self.spark(enemy.x, enemy.y, (206, 88, 55), 9)
        for cell in [cell for cell, barrier in self.level.barriers.items() if barrier.owner is enemy]:
            del self.level.barriers[cell]
            self.flow_timer = 0
        if self.mode != "bench" and self.rng.random() < .3:
            self.level.pickups.append(Pickup("shells", enemy.x, enemy.y))
        if self.mode not in ("campaign", "stage") or isinstance(self.level, RailLevel):
            return
        if self.kills == self.level.total_enemies:
            self.notify("SETOR LIMPO! Desligue o reator na arena." if self.stage == 1
                        else "SETOR LIMPO! Use o cartao e alcance a saida.", 6)
            self.audio.play("key", .35)
        elif self.stage == 1 and len(self.level.enemies) == 1 and not self.level.sentinel_started:
            self.notify("ACESSO A ARENA LIBERADO. Use o cartao no portao.", 5)
        elif self.level.total_enemies - self.kills <= 3:
            self.notify("Ultimas criaturas marcadas no mapa [TAB].", 3)

    def spark(self, x, y, color, count):
        for _ in range(count):
            self.particles.append({"x": x, "y": y, "z": .48,
                                   "vx": self.rng.uniform(-.5, .5),
                                   "vy": self.rng.uniform(-.5, .5),
                                   "vz": self.rng.uniform(.1, 1.2),
                                   "life": self.rng.uniform(.18, .4), "color": color})

    def log_combat_event(self, label, damage, dx, dy):
        while self.recent_events and self.recent_events[0][0] < self.elapsed - 5:
            self.recent_events.popleft()
        direction = "NO LOCAL"
        if abs(dx) + abs(dy) > .001:
            angle = math.atan2(dy, dx) - self.angle
            direction = ("FRENTE", "DIREITA", "TRÁS", "ESQUERDA")[int(math.floor(angle / (math.pi / 2) + .5)) % 4]
        self.recent_events.append((self.elapsed, label, damage, direction))

    def hurt(self, amount, source="IMPACTO", origin=None):
        if self.state != "play":
            return
        if amount > 0:
            self.break_arena_bet("no_damage")
            x, y = origin or (self.px, self.py)
            label = ENEMIES[source]["name"] if source in ENEMIES else source
            self.log_combat_event(label, min(self.health, amount), x - self.px, y - self.py)
        self.health = max(0, self.health - amount)
        self.damage_flash = .30
        self.audio.play("hurt", .38)
        if self.health <= 0:
            self.finish("dead")

    @property
    def active_contracts(self):
        return self.contract_progress.active

    @property
    def contract_badges(self):
        return self.contract_progress.badges

    @property
    def can_refresh_contracts(self):
        return all(key in self.contract_progress.completed for key in self.active_contracts)

    def refresh_contracts(self):
        if not self.can_refresh_contracts:
            return
        progress = self.contract_progress
        available = [key for key in CONTRACTS if key not in progress.active]
        active = tuple(self.rng.sample(available, len(progress.active)))
        next_progress = ContractProgress(progress.board + 1, active, badges=progress.badges)
        if self.persist_contract_progress(next_progress):
            self.contract_progress = next_progress

    def persist_contract_progress(self, progress):
        if self.contract_path and not save_contracts(self.contract_path, progress):
            self.contract_notice = "ERRO AO SALVAR. TENTE NOVAMENTE."
            return False
        self.contract_notice = ""
        return True

    def award_contract(self, key, announce=True):
        if self.mode != "campaign" or key not in self.active_contracts:
            return
        progress = self.contract_progress
        if key not in progress.completed:
            self.contract_progress = progress._replace(
                completed=progress.completed | {key}, badges=progress.badges | {key})
            self.persist_contract_progress(self.contract_progress)
        if key in self.completed_contracts:
            return
        contract = CONTRACTS[key]
        self.completed_contracts.add(key)
        self.score += contract.points
        if announce:
            self.audio.play("ready", .4)
            self.notify(f"CONTRATO {contract.name}  +{contract.points}", 3.5)

    def award_stage_contracts(self):
        precise = (self.shots_fired >= PRECISION_MIN_SHOTS
                   and 100 * self.shots_hit >= PRECISION_PERCENT * self.shots_fired)
        if self.stage == 0:
            goals = (("no_medkits", self.medkits_used == 0),
                     ("precision", precise),
                     ("sector_speed", self.elapsed <= SECTOR_TARGET_SECONDS),
                     ("sector_health", self.health >= SECTOR_TARGET_HEALTH))
        elif self.stage == 1 and self.escape_time is not None and self.escape_time > 0:
            goals = (("escape", self.escape_time >= ESCAPE_CONTRACT_TIME),
                     ("escape_health", self.health >= ESCAPE_TARGET_HEALTH),
                     ("escape_hunt", self.escape_kills >= ESCAPE_TARGET_KILLS),
                     ("sentinel_chest", self.reward_claimed))
        elif self.stage == 2:
            goals = (("cargo_speed", self.elapsed <= CARGO_TARGET_SECONDS),
                     ("cargo_no_medkits", self.medkits_used == 0))
        elif self.stage == 3:
            goals = (("sentinel_arsenal", any(weapon in SENTINEL_REWARDS for weapon in self.weapon_slots)),
                     ("yard_speed", self.elapsed <= YARD_TARGET_SECONDS),
                     ("yard_precision", precise))
        else:
            return
        for key, complete in goals:
            if complete:
                self.award_contract(key, announce=False)

    @property
    def ending_count_label(self):
        return f"FINAIS {len(self.command_endings)}/{len(CommandLevel.routes)}"

    def record_command_ending(self, route):
        path = self.ending_paths.get(route)
        if route not in self.command_endings:
            self.ending_write_failed = path is not None and not write_json(path, True)
            if not self.ending_write_failed:
                self.command_endings.add(route)

    def record_stage_time(self):
        key = STAGE_RECORD_KEYS[self.stage]
        elapsed = max(1, round(self.elapsed * 100))
        if self.stage_times_path:
            result = save_stage_time(self.stage_times_path, key, elapsed, self.current_trail)
            if result is None:
                self.stage_time_notice = "FALHA AO SALVAR O TEMPO"
                return
            best, previous = result
        else:
            previous = self.stage_times.get(key)
            best = elapsed if previous is None else min(previous, elapsed)
        if previous is None or elapsed < previous:
            self.stage_trails[key] = self.current_trail.copy()
        if previous is not None:
            self.stage_time_delta = elapsed - previous
        self.stage_times[key] = best
        label = "NOVO RECORDE" if previous is None or elapsed < previous else "MELHOR TEMPO"
        self.stage_time_notice = f"{label} {format_duration(best)}"

    @property
    def accuracy(self):
        return round(self.shots_hit / max(1, self.shots_fired) * 100)

    def finish(self, state):
        if self.mode == "stage" and self.state in ("dead", "win"):
            return
        if self.mode == "bench" and self.bench_target is not None:
            if self.training_comparison is not None:
                return
            target = self.bench_target
            key = tuple(sorted(target)) if isinstance(target, tuple) else (target,)
            if self.lab_active:
                key = ("lab", self.lab_rivals, *key)
            current = TrainingAttempt(state, round(self.elapsed * 100), self.accuracy)
            self.training_comparison = current, self.training_history.get(key)
            self.training_history[key] = current
        self.state = state
        self.clear_play_input()
        self.capture_mouse(False)
        if state == "win":
            if self.mode in ("campaign", "stage") and isinstance(self.level, CommandLevel) and self.level.can_extract:
                self.record_command_ending(self.level.route)
            if self.mode == "stage" and self.elapsed > 0:
                self.record_stage_time()
            if self.mode == "campaign":
                self.award_stage_contracts()
            self.score += max(0, 1500 - int(self.elapsed * 3)) + self.health * 5
            self.audio.play("win", .4)
            if self.mode == "campaign":
                if self.stage < len(NEXT_CHECKPOINT):
                    self.save_checkpoint(NEXT_CHECKPOINT[self.stage])
                elif self.checkpoint:
                    self.update_checkpoint(None)
        if self.mode == "arena":
            self.resolve_arena_bet(completed=False)
            if state == "win":
                self.award_incursion_medals()
            result = (self.waves_cleared, self.score)
            if result > self.best_run:
                self.arena_records[self.selected_arena] = result
                path = self.arena_score_paths[self.selected_arena]
                if path:
                    save_record(path, result)

    @property
    def incursion_medals(self):
        return self.incursion_board.medals

    def toggle_incursion_pin(self, index):
        board = self.incursion_board
        key = board.active[index]
        if key in board.completed:
            self.incursion_board_notice = "CONTRATO JÁ CONCLUÍDO"
            return
        key = None if key == self.pinned_contract else key
        data = {"active": board.active, "key": key} if key else None
        if self.incursion_pin_path and not write_json(self.incursion_pin_path, data):
            self.incursion_board_notice = "FALHA AO SALVAR O CONTRATO FIXADO"
            return
        self.pinned_contract = key
        self.incursion_board_notice = "CONTRATO FIXADO" if key else "CONTRATO DESAFIXADO"

    def refresh_incursion_contracts(self):
        if not self.incursion_board.can_refresh:
            self.incursion_board_notice = "CONCLUA OS CONTRATOS ATIVOS PARA RENOVAR"
            return
        active = tuple(key for arena in range(len(ARENA_LEVELS)) for key in self.rng.sample(
            [contract.key for contract in INCURSION_CONTRACTS if contract.arena == arena], 2))
        if set(active) == set(self.incursion_board.active):
            spare = next(contract.key for contract in INCURSION_CONTRACTS
                         if contract.arena == 0 and contract.key not in active)
            active = (spare, *active[1:])
        board = IncursionBoard(active, frozenset(), self.incursion_board.medals)
        if self.store_incursion_board(board):
            self.incursion_board_notice = "NOVA LISTA DISPONÍVEL"
        else:
            self.incursion_board_notice = "FALHA AO SALVAR A LISTA"

    def store_incursion_board(self, board):
        if self.incursion_medal_path and not save_incursion_board(self.incursion_medal_path, board):
            return False
        if self.pinned_contract and (board.active != self.incursion_board.active
                                     or self.pinned_contract in board.completed):
            self.pinned_contract = None
            if self.incursion_pin_path:
                write_json(self.incursion_pin_path, None)
        self.incursion_board = board
        return True

    def award_incursion_medals(self):
        board = self.incursion_board
        earned = self.arena_run.earned_medals(self.selected_arena, self.waves_cleared)
        completed = board.completed.union(key for key in earned if key in board.active)
        if completed == board.completed:
            return
        medals = board.medals | completed
        if self.store_incursion_board(board._replace(completed=completed, medals=medals)):
            self.arena_run.new_medals = tuple(sorted(medals - board.medals))
        else:
            self.arena_run.medal_save_failed = True

    def discover(self):
        for y in range(max(0, int(self.py) - 4), min(self.level.height, int(self.py) + 5)):
            for x in range(max(0, int(self.px) - 4), min(self.level.width, int(self.px) + 5)):
                if math.hypot(x + .5 - self.px, y + .5 - self.py) < 4.5:
                    self.discovered.add((x, y))

    def update(self, dt):
        if self.state != "play":
            pygame.mouse.get_rel()
            self.menu_time += dt
            return
        self.elapsed += dt
        if self.damage_numbers:
            self.damage_numbers[:] = [number for number in self.damage_numbers
                                      if self.elapsed - number.hit_at < DAMAGE_POPUP_TIME]
        if self.lab_observing:
            self.update_enemies(dt)
            self.update_projectiles(dt)
            self.update_particles(dt)
            enemies = self.level.enemies
            if enemies:
                dx = sum(enemy.x - self.px for enemy in enemies)
                dy = sum(enemy.y - self.py for enemy in enemies)
                self.angle = math.atan2(dy, dx)
            return
        self.update_terminal_defense()
        if self.escape_time is not None:
            self.update_escape(dt)
            if self.state != "play":
                return
        if self.level.update_barriers(dt):
            self.flow_timer = 0
        for name in ("cooldown", "muzzle", "hitmarker", "damage_flash", "pickup_flash",
                     "dash_cooldown", "message_time", "overheat", "pulse_time", "pump"):
            setattr(self, name, max(0, getattr(self, name) - dt))
        self.recoil = max(0, self.recoil - dt * 6)
        if self.active_weapon == SHOTGUN and .27 <= self.pump < .27 + dt:
            self.audio.play("pump", .35)
        mouse_x, _ = pygame.mouse.get_rel()
        if not self.headless:
            sensitivity = MOUSE_SENSITIVITY * (self.settings.mouse_sensitivity / 100)
            self.angle += max(-300, min(300, mouse_x)) * sensitivity
        turn = int(pygame.K_RIGHT in self.keys) - int(pygame.K_LEFT in self.keys)
        self.angle = (self.angle + turn * 2.1 * dt) % math.tau
        dx, dy = self.movement_direction()
        speed = PLAYER_SPEED * (1.45 if pygame.K_LSHIFT in self.keys or pygame.K_RSHIFT in self.keys else 1)
        self.moving = bool(dx or dy or self.lunge_time)
        if self.lunge_time > 0:
            nx, ny = self.advance_lunge(dt)
        else:
            distance = dt * speed
            if self.dash_time > 0:
                dx, dy = self.dash_direction
                # Somente a parte do frame coberta pelo dash usa sua velocidade.
                dash_dt = min(dt, self.dash_time)
                self.dash_time = max(0, self.dash_time - dt)
                distance = dash_dt * 9 + (dt - dash_dt) * speed
            nx, ny = self.level.move(self.px, self.py, dx * distance, dy * distance, PLAYER_RADIUS)
        for enemy in self.level.enemies:
            if enemy.burrow_target is not None:
                continue
            ex, ey = nx - enemy.x, ny - enemy.y
            d = math.hypot(ex, ey)
            minimum = PLAYER_RADIUS + ENEMIES[enemy.kind]["radius"]
            if 0.001 < d < minimum:
                cx, cy = enemy.x + ex / d * minimum, enemy.y + ey / d * minimum
                if self.level.can_stand(cx, cy, PLAYER_RADIUS):
                    nx, ny = cx, cy
                else:
                    nx, ny = self.px, self.py
        if self.mode == "stage":
            old_cell, new_cell = (int(self.px), int(self.py)), (int(nx), int(ny))
            if max(abs(old_cell[0] - new_cell[0]), abs(old_cell[1] - new_cell[1])) == 1:
                edge = tuple(sorted((old_cell, new_cell)))
                self.current_trail[edge] = min(3, self.current_trail.get(edge, 0) + 1)
        self.px, self.py = nx, ny
        if isinstance(self.level, SwitchingArena) and self.level.pending_gates:
            if self.level.close_gates(self.actors()):
                self.flow_timer = 0
        if isinstance(self.level, RailLevel) and self.mode != "bench":
            self.update_cargo(dt)
        elif isinstance(self.level, CoolingLevel) and self.level.enter_guardian_room(ny):
            self.save_checkpoint("guardian")
            self.notify("GUARDIÃO ATIVO | ALTERNAR VÁLVULAS LATERAIS", 4)
        if self.stage == 1 and self.level.enter_sentinel_room(nx, ny):
            self.save_checkpoint("sentinel")
            self.flow_timer = 0
            self.audio.play("sentinel_aim", .65)
            self.notify("SENTINELA ATIVA. Use as colunas e desvie com o dash.", 4)
        self.walk_phase += dt * (12 if self.moving else 2)
        self.flow_timer -= dt
        if self.flow_timer <= 0:
            self.flow = self.level.flow_field(self.px, self.py)
            if self.terminal_defense is not None and not self.terminal_defense.secured:
                self.terminal_defense.flow = self.level.flow_field(*self.level.defense_terminal)
            self.flow_timer = .28
            self.discover()
        if self.disc is not None and not self.disc.advance(self, dt):
            self.disc = None
        self.update_burst(dt)
        if self.fire_pressed or (self.fire_held and self.active_weapon != MAGNETIC):
            self.fire_pressed = False
            self.shoot()
        if self.state != "play":
            return
        self.update_cell_escort(dt)
        if self.check_wave_end():
            return
        self.update_enemies(dt)
        if self.state != "play":
            return
        self.update_data_transfer(dt)
        self.update_projectiles(dt)
        if self.state != "play":
            return
        self.collect_pickups()
        self.update_particles(dt)
        if self.is_near(self.level.exit, .65):
            if isinstance(self.level, RailLevel) and self.level.can_extract:
                self.finish("win")
            elif self.stage == 1 and self.escape_time is not None:
                self.finish("win")
            elif self.stage in (0, RETURN_STAGE) and self.level.gate_open and self.kills == self.level.total_enemies:
                self.finish("win")

    def update_particles(self, dt):
        for p in self.particles:
            p["life"] -= dt
            p["x"] += p["vx"] * dt
            p["y"] += p["vy"] * dt
            p["z"] += p["vz"] * dt
            p["vz"] -= 3 * dt
        self.particles[:] = [p for p in self.particles if p["life"] > 0]

    def update_cargo(self, dt):
        level = self.level
        previous_stop = level.stop
        ambush_open = level.ambush_open
        if level.advance(dt, self.actors()):
            self.flow_timer = 0
        if level.stop != previous_stop:
            self.record_rail_split(level, previous_stop)
        if isinstance(level, SortingLevel) and level.delivered and not level.blocking_enemies:
            if not level.arena_open:
                level.open_boss_arena()
                self.flow_timer = 0
                self.audio.play("door")
                self.notify("ARENA ABERTA. Conduza o pulso do Maquinista a um receptor.", 5)
            if not level.boss_started and 18 <= self.px < 27 and 2 <= self.py < 12:
                level.start_boss()
                self.save_checkpoint("machinist")
        if level.ambush_open and not ambush_open:
            self.audio.play("door")
            self.notify("DOCA ABERTA! Use o vagão como cobertura.", 4)
        elif level.stop != previous_stop:
            self.sound_at("key", .55, level.cart_cell[0] + .5, level.cart_cell[1] + .5)
            if level.can_extract:
                message = "CARGA ENTREGUE. Alcance a plataforma ao norte."
            elif level.delivered:
                message = "CARGA ENTREGUE. Limpe a plataforma."
            elif isinstance(level, YardLevel) and level.can_divert:
                message = "PARADA 2. Alavanca a nordeste: desvio opcional para a oficina."
            elif isinstance(level, YardLevel) and level.workshop_selected and level.stop == 2:
                message = "OFICINA. Limpe a doca e examine o armário junto ao vagão."
            else:
                message = f"PARADA {level.stop + 1}. Use a passagem lateral aberta."
            self.notify(message, 4)

    def record_rail_split(self, level, trip):
        elapsed = round((self.elapsed - self.rail_split_start) * 1000)
        self.rail_split_start = self.elapsed
        if elapsed <= 0 or not level.split_route:
            return
        key = f"{level.split_route}:{trip}"
        best = self.rail_records.get(key)
        self.last_rail_split = (trip + 1, elapsed, best)
        if best is None or elapsed < best:
            self.rail_records[key] = elapsed
            if self.rail_splits_path:
                write_json(self.rail_splits_path, self.rail_records)

    def update_data_transfer(self, dt):
        level = self.level
        if not isinstance(level, SortingLevel) or level.data_status != "upload":
            return
        level.data_remaining -= dt
        if level.data_remaining <= 0:
            level.open_maintenance()
            self.flow_timer = 0
            self.audio.play("key")
            self.notify("TRANSFERÊNCIA CONCLUÍDA. Sala de manutenção aberta.", 4)

    def update_digger(self, enemy, dt, distance, los):
        if enemy.burrow_recovery > 0:
            enemy.burrow_recovery = max(0, enemy.burrow_recovery - dt)
            return True
        if enemy.burrow_target is not None:
            enemy.burrow_time = max(0, enemy.burrow_time - dt)
            if enemy.burrow_time == 0:
                x, y = enemy.burrow_target
                enemy.burrow_target = None
                enemy.burrow_recovery, enemy.cooldown = 1.65, 4.65
                if self.level.can_stand(x, y, ENEMIES["digger"]["radius"]):
                    enemy.x, enemy.y = x, y
                    if (math.hypot(self.px - x, self.py - y) < .8
                            and self.level.line_of_sight(x, y, self.px, self.py)):
                        self.hurt(ENEMIES["digger"]["damage"], enemy.kind, (x, y))
                self.spark(enemy.x, enemy.y, ORANGE, 9)
                self.audio.play("door", .45)
            return True
        if (los and 2.3 < distance < 7 and enemy.cooldown <= 0
                and self.level.can_stand(self.px, self.py, ENEMIES["digger"]["radius"])):
            enemy.burrow_target = (self.px, self.py)
            enemy.burrow_time = .95
            self.audio.play("sentinel_aim", .35)
            return True
        return False

    def update_drainer(self, enemy, dt, distance, los):
        if enemy.drain_recovery > 0:
            enemy.drain_recovery = max(0, enemy.drain_recovery - dt)
            return True
        if (enemy.charge > 0 or enemy.attack > 0) and (not los or distance > DRAIN_RANGE):
            enemy.attack = enemy.charge = 0
            enemy.drain_recovery, enemy.cooldown = 1.4, 3.0
            self.notify("VÍNCULO CORTADO | DRENADOR VULNERÁVEL", 1.4)
            return True
        if enemy.charge > 0:
            tick_time = min(dt, enemy.charge)
            enemy.charge -= tick_time
            enemy.drain_timer -= tick_time
            while enemy.drain_timer <= 0:
                self.overload_charge = max(0, self.overload_charge - DRAIN_AMOUNT)
                enemy.drain_timer += DRAIN_TICK
            if enemy.charge == 0:
                enemy.cooldown = 3.0
            return True
        if enemy.attack > 0:
            enemy.attack = max(0, enemy.attack - dt)
            if enemy.attack == 0:
                enemy.charge, enemy.drain_timer = 2.1, DRAIN_TICK
                self.sound_at("weave", .4, enemy.x, enemy.y)
            return True
        if los and 1.25 < distance <= DRAIN_RANGE and enemy.cooldown <= 0 and self.overload_charge > 0:
            enemy.attack = .7
            self.sound_at("ready", .28, enemy.x, enemy.y)
            self.notify("DRENADOR | QUEBRE A LINHA DE VISÃO", 2)
            return True
        return False

    def update_saboteur(self, enemy, dt):
        level = self.level
        if level.data_status != "upload":
            enemy.attack = 0
            return False
        tx, ty = level.data_terminal
        if math.hypot(enemy.x - tx, enemy.y - ty) <= .65:
            if enemy.attack <= 0:
                enemy.attack = 1.3
                self.audio.play("ready", .4)
                self.notify("SABOTADOR NO TERMINAL! Interrompa-o.", 2)
            else:
                enemy.attack = max(0, enemy.attack - dt)
                if enemy.attack == 0:
                    level.data_status = "interrupted"
                    self.notify("TRANSFERÊNCIA INTERROMPIDA. Reative o terminal [E].", 4)
            return True
        enemy.attack = 0
        flow = level.flow_field(tx, ty)
        wx, wy = level.waypoint(enemy, flow, tx, ty)
        dx, dy = wx - enemy.x, wy - enemy.y
        distance = math.hypot(dx, dy)
        if distance > 0:
            ratio = min(1, ENEMIES["saboteur"]["speed"] * dt / distance)
            enemy.x, enemy.y = level.move(enemy.x, enemy.y, dx * ratio, dy * ratio,
                                          ENEMIES["saboteur"]["radius"])
        return True

    def link_amplifiers(self):
        amplified = set()
        for source in self.level.enemies:
            if source.kind != "amplifier":
                continue
            candidates = (
                (math.hypot(ally.x - source.x, ally.y - source.y), index, ally)
                for index, ally in enumerate(self.level.enemies)
                if ally.hp > 0 and ally.kind not in ("amplifier", *BOSS_KINDS)
            )
            source.link = next((ally for distance, _, ally in sorted(candidates)
                                if distance <= 4 and self.level.line_of_sight(source.x, source.y, ally.x, ally.y)), None)
            if source.hp > 0 and source.link is not None:
                amplified.add(id(source.link))
        return amplified

    def monster_hit(self, attacker, target, damage):
        if target.hp <= 0 or target.shield_blocks(attacker.x, attacker.y):
            return
        if attacker.kind == "brute" and target.kind == "spitter":
            self.award_contract("brute_feud")
        target.hp -= damage
        target.flash, target.alert = .16, True
        self.record_damage(target, damage)
        self.spark(target.x, target.y, ORANGE, 4)
        if target.hp <= 0:
            self.kill(target)

    def update_enemies(self, dt):
        if self.mode == "bench" and self.bench_target is None:
            for enemy in self.level.enemies:
                enemy.flash = max(0, enemy.flash - dt)
                enemy.cooldown = max(0, enemy.cooldown - dt)
                if enemy.kind == "weaver" and enemy.cooldown == 0:
                    enemy.attack = .6
            return
        amplified = self.link_amplifiers()
        defense = self.terminal_defense
        for enemy in self.level.enemies:
            if self.state != "play":
                break
            if enemy.hp <= 0:
                continue
            enemy.cooldown -= dt * (1.6 if id(enemy) in amplified else 1)
            enemy.flash = max(0, enemy.flash - dt)
            if enemy.kind in BOSS_KINDS:
                enemy.update(self, dt)
                continue
            enemy.phase += dt * (7 if enemy.kind == "runner" else 4)
            if enemy.kind == "saboteur" and self.update_saboteur(enemy, dt):
                continue
            targets_terminal = defense is not None and not defense.secured and enemy.kind == "runner"
            tx, ty = self.level.defense_terminal if targets_terminal else (self.px, self.py)
            rival = enemy.rival
            if rival is not None and (rival.hp <= 0 or self.elapsed >= enemy.rival_until):
                enemy.rival = rival = None
            if rival is None and self.lab_observing:
                continue
            if rival is not None:
                tx, ty = rival.x, rival.y
            dx, dy = tx - enemy.x, ty - enemy.y
            distance = max(.001, math.hypot(dx, dy))
            los = self.level.line_of_sight(enemy.x, enemy.y, tx, ty)
            if enemy.kind == "digger" and self.update_digger(enemy, dt, distance, los):
                continue
            if enemy.kind == "drainer" and self.update_drainer(enemy, dt, distance, los):
                continue
            if los and distance < 8:
                enemy.alert = True
            if not enemy.alert:
                continue
            spec = ENEMIES[enemy.kind]
            if enemy.kind == "scrapper":
                enemy.plate_time = (enemy.plate_time + dt) % SCRAP_PLATE_CYCLE
                if enemy.lifting_plate:
                    continue
            if enemy.kind in ("shield", "scrapper") and los:
                enemy.turn_shield(dx, dy, dt)
            flank = None
            if enemy.kind == "flanker" and los:
                facing = (-dx * math.cos(self.angle) - dy * math.sin(self.angle)) / distance
                if facing > .5 and distance > 1.6:
                    flank = self.flank_position(enemy)
                elif .7 < distance < 6.8 and enemy.cooldown <= 0:
                    self.projectiles.append(Projectile(enemy.x, enemy.y, dx / distance * 4.1,
                                                       dy / distance * 4.1, spec["damage"], appearance="plasma", owner=enemy))
                    enemy.cooldown, enemy.flash = 1.65, .12
                    self.sound_at("sentinel_volley", .23, enemy.x, enemy.y)
            if enemy.kind == "weaver" and self.update_weaver(enemy, dt, dx / distance, dy / distance, distance, los):
                continue
            if enemy.charge > 0:
                enemy.charge -= dt
                enemy.x, enemy.y = self.level.move(enemy.x, enemy.y,
                    enemy.charge_dx * 4.5 * dt, enemy.charge_dy * 4.5 * dt, spec["radius"])
                if math.hypot(tx - enemy.x, ty - enemy.y) < .65:
                    if self.level.line_of_sight(enemy.x, enemy.y, tx, ty):
                        if rival is None:
                            self.hurt(spec["damage"], enemy.kind, (enemy.x, enemy.y))
                        else:
                            self.monster_hit(enemy, rival, spec["damage"])
                        enemy.charge, enemy.cooldown = 0, 2
                continue
            if enemy.attack > 0:
                enemy.attack -= dt
                if enemy.attack <= 0:
                    enemy.charge = .48
                    enemy.cooldown = 2.8
                continue
            if enemy.kind == "brute" and los and 1.5 < distance < 5 and enemy.cooldown <= 0:
                enemy.attack = .65
                enemy.charge_dx, enemy.charge_dy = dx / distance, dy / distance
                self.sound_at("ready", .24, enemy.x, enemy.y)
                continue
            reach = .84 if targets_terminal else .66
            if distance < reach and los and enemy.cooldown <= 0:
                if targets_terminal:
                    defense.integrity = max(0, defense.integrity - TERMINAL_HIT_DAMAGE)
                    self.spark(tx, ty, ORANGE, 5)
                    self.audio.play("hurt", .28)
                    if defense.integrity == 0:
                        self.finish("dead")
                elif rival is not None:
                    self.monster_hit(enemy, rival, spec["damage"])
                else:
                    self.hurt(spec["damage"], enemy.kind, (enemy.x, enemy.y))
                enemy.cooldown = 1.0 if enemy.kind == "runner" else 1.7
            elif enemy.kind == "spitter" and los and distance < 8 and enemy.cooldown <= 0:
                self.projectiles.append(Projectile(enemy.x, enemy.y,
                    dx / distance * 2.8, dy / distance * 2.8, spec["damage"], owner=enemy))
                enemy.cooldown = 2.3 + self.rng.random() * .5
                self.sound_at("spit", .16, enemy.x, enemy.y)
            if distance < (.70 if targets_terminal else .55) or (
                    enemy.kind in ("spitter", "weaver") and los and distance < 4):
                continue
            flow = defense.flow if targets_terminal else self.flow
            if rival is not None and not los:
                flow = self.level.flow_field(tx, ty)
            tx, ty = flank if flank is not None else self.level.waypoint(enemy, flow, tx, ty)
            mx, my = tx - enemy.x, ty - enemy.y
            length = math.hypot(mx, my)
            if length > .02:
                mx, my = mx / length, my / length
                for other in self.level.enemies:
                    if other is enemy:
                        continue
                    ox, oy = enemy.x - other.x, enemy.y - other.y
                    separation = math.hypot(ox, oy)
                    if .001 < separation < .57:
                        mx += ox / separation * .7
                        my += oy / separation * .7
                length = max(1, math.hypot(mx, my))
                enemy.x, enemy.y = self.level.move(enemy.x, enemy.y,
                    mx / length * spec["speed"] * dt,
                    my / length * spec["speed"] * dt, spec["radius"])

    def flank_position(self, enemy):
        forward_x, forward_y = math.cos(self.angle), math.sin(self.angle)
        radius = ENEMIES["flanker"]["radius"]
        candidates = []
        for side in (-1, 1):
            x = self.px - forward_x * .55 - forward_y * 2.25 * side
            y = self.py - forward_y * .55 + forward_x * 2.25 * side
            if self.level.can_stand(x, y, radius) and self.level.line_of_sight(enemy.x, enemy.y, x, y):
                candidates.append((x, y))
        return min(candidates, key=lambda p: math.hypot(p[0] - enemy.x, p[1] - enemy.y),
                   default=None)

    def can_place_barrier(self, cell):
        if self.level.tile(*cell) != "0" or cell in self.level.protected_cells():
            return False
        if self.cell_escort is not None and cell in self.cell_escort.route:
            return False
        tx, ty = cell
        actors = [(self.px, self.py, PLAYER_RADIUS)]
        actors.extend((e.x, e.y, ENEMIES[e.kind]["radius"]) for e in self.level.enemies)
        for x, y, radius in actors:
            if x + radius > tx and x - radius < tx + 1 and y + radius > ty and y - radius < ty + 1:
                return False
        return True

    def update_weaver(self, enemy, dt, dx, dy, distance, los):
        if enemy.attack > 0:
            enemy.attack = max(0, enemy.attack - dt)
            if enemy.attack == 0:
                cell, enemy.web_cell = enemy.web_cell, None
                if cell is not None and self.can_place_barrier(cell):
                    self.level.barriers[cell] = Barrier(enemy)
                    self.flow_timer = 0
                    self.sound_at("weave", .35, enemy.x, enemy.y)
                enemy.cooldown = 6.0
            return True
        if not los or not 2.5 < distance < 7 or enemy.cooldown > 0:
            return False
        for offset_x, offset_y in ((dx, dy), (-dy, dx), (dy, -dx), (-dx, -dy)):
            cell = (math.floor(self.px + offset_x * 1.45), math.floor(self.py + offset_y * 1.45))
            if self.can_place_barrier(cell):
                enemy.web_cell, enemy.attack = cell, .60
                self.sound_at("ready", .19, enemy.x, enemy.y)
                return True
        enemy.cooldown = 1.1
        return False

    @property
    def guard_active(self):
        return self.elapsed < self.guard_until

    def guard_intercepts(self, projectile):
        dx, dy = projectile.x - self.px, projectile.y - self.py
        distance = math.hypot(dx, dy)
        return (distance <= GUARD_RANGE
                and dx * math.cos(self.angle) + dy * math.sin(self.angle) >= distance * GUARD_CONE
                and dx * projectile.vx + dy * projectile.vy < 0)

    def update_projectiles(self, dt):
        alive = []
        for p in self.projectiles:
            p.age += dt
            # Teste varrido: projéteis não atravessam paredes nem o jogador.
            steps = max(1, math.ceil(math.hypot(p.vx, p.vy) * dt / .08))
            keep = p.age < 8
            for _ in range(steps):
                p.x += p.vx * dt / steps
                p.y += p.vy * dt / steps
                if self.level.solid(p.x, p.y):
                    self.spark(p.x, p.y, (168, 210, 82), 3)
                    keep = False
                    break
                if p.appearance == "machinist" and self.level.machinist.receive_pulse(self, p.x, p.y):
                    keep = False
                    break
                if p.owner is not None and (p.owner.kind == "spitter" or self.lab_active):
                    candidates = (p.owner.rival,) if self.lab_active else (e for e in self.level.enemies if e.kind == "brute")
                    target = next((e for e in candidates if e is not None and e.hp > 0
                                   and math.hypot(e.x - p.x, e.y - p.y) <= ENEMIES[e.kind]["radius"] + .08), None)
                    if target is not None:
                        self.monster_hit(p.owner, target, p.damage)
                        if target.hp > 0 and p.owner.hp > 0 and not self.lab_active:
                            if target.rival is not p.owner:
                                self.notify("BRIGA! O Bruto se virou contra o Cuspidor.", 2)
                            target.rival, target.rival_until = p.owner, self.elapsed + 5
                        keep = False
                        break
                if self.guard_active and self.guard_intercepts(p):
                    self.spark(p.x, p.y, CYAN, 8)
                    self.audio.play("ricochet", .38)
                    keep = False
                    break
                if not self.lab_observing and math.hypot(p.x - self.px, p.y - self.py) < PLAYER_RADIUS + .10:
                    source = p.owner.kind if p.owner is not None else "PROJÉTIL"
                    self.hurt(p.damage, source, (self.px - p.vx, self.py - p.vy))
                    keep = False
                    break
            if keep:
                alive.append(p)
        self.projectiles = alive
        self.level.enemies[:] = [enemy for enemy in self.level.enemies if enemy.hp > 0]

    def heal(self, amount):
        if self.has_tradeoff("shell_relay"):
            amount //= 2
        recovered = min(amount, 100 - self.health)
        self.health += recovered
        return recovered

    def collect_pickups(self):
        for item in self.level.pickups:
            if item.taken or math.hypot(item.x - self.px, item.y - self.py) > .52:
                continue
            if item.kind == "health":
                if self.health >= 100:
                    continue
                recovered = self.heal(30)
                self.medkits_used += 1
                self.notify(f"KIT MEDICO +{recovered}", 2)
            elif item.kind == "shells":
                if self.shells >= 60:
                    continue
                self.shells = min(60, self.shells + 6)
                self.notify("CARTUCHOS +6  |  [2] ESCOPETA", 2)
            else:
                self.has_key = True
                self.score += 250
                self.notify("CARTAO VERMELHO. Encontre o portao ao norte.", 5)
            item.taken = True
            self.pickup_flash = .13
            self.audio.play("key" if item.kind == "key" else "pickup", .3)

    def project(self, x, y):
        dx, dy = x - self.px, y - self.py
        c, s = math.cos(self.angle), math.sin(self.angle)
        return dx * c + dy * s, -dx * s + dy * c

    def floor_grid(self, horizon, emergency=False):
        old_clip = self.screen.get_clip()
        self.screen.set_clip((0, int(horizon) + 1, WIDTH, HEIGHT - int(horizon)))
        extent = 10
        grid_color = (40, 30, 37) if emergency else (44, 56, 57)
        for offset in range(-extent, extent + 1):
            x, y = int(self.px) + offset, int(self.py) + offset
            self.draw_floor_line((x, self.py - extent), (x, self.py + extent), horizon, grid_color)
            self.draw_floor_line((self.px - extent, y), (self.px + extent, y), horizon, grid_color)
        if isinstance(self.level, RailLevel):
            for rail in self.level.rails:
                for start, end in zip(rail, rail[1:]):
                    self.draw_floor_line(start, end, horizon, (108, 109, 91), 2)
        for enemy in self.level.enemies:
            if enemy.burrow_target is not None:
                self.draw_floor_line((enemy.x, enemy.y), enemy.burrow_target, horizon, ORANGE, 2)
            if enemy.kind == "drainer" and (enemy.attack > 0 or enemy.charge > 0):
                color = CYAN if enemy.charge > 0 else ORANGE
                self.draw_floor_line((enemy.x, enemy.y), (self.px, self.py), horizon, color, 2)
            if enemy.kind == "mini_sentinel" and enemy.pattern == "aim_charge":
                dx, dy = enemy.direction
                reach = enemy.charge_speed * enemy.charge_time
                hit = self.level.raycast(enemy.x, enemy.y, dx, dy, reach)
                end = (enemy.x + dx * hit.distance, enemy.y + dy * hit.distance)
                self.draw_floor_line((enemy.x, enemy.y), end, horizon, ORANGE, 3)
        if isinstance(self.level, CoolingLevel):
            guardian = self.level.guardian
            if guardian is not None and guardian.hp > 0 and guardian.pressurized:
                color = ORANGE if guardian.pattern == "aim_pressure" else RED
                for edge in (-1, 1):
                    x = guardian.lane + guardian.pressure_width * edge
                    self.draw_floor_line((x, 2.1), (x, 7.9), horizon, color, 3)
        if isinstance(self.level, SortingLevel):
            boss = self.level.machinist
            if self.level.boss_started and boss.hp > 0 and boss.pattern == "aim_volley":
                dx, dy = boss.aim[0] - boss.x, boss.aim[1] - boss.y
                distance = math.hypot(dx, dy)
                if distance > .01:
                    hit = self.level.raycast(boss.x, boss.y, dx / distance, dy / distance, 14)
                    end = (boss.x + dx / distance * hit.distance, boss.y + dy / distance * hit.distance)
                    self.draw_floor_line((boss.x, boss.y), end, horizon, ORANGE, 3)
        self.screen.set_clip(old_clip)

    def draw_floor_line(self, start, end, horizon, color, width=1):
        a, b = self.project(*start), self.project(*end)
        if a[0] < .12 and b[0] < .12:
            return
        if a[0] < .12:
            t = (.12 - a[0]) / (b[0] - a[0])
            a = (.12, a[1] + (b[1] - a[1]) * t)
        elif b[0] < .12:
            t = (.12 - b[0]) / (a[0] - b[0])
            b = (.12, b[1] + (a[1] - b[1]) * t)
        pa = (WIDTH / 2 + a[1] * PROJECTION / a[0], horizon + .55 * PROJECTION / a[0])
        pb = (WIDTH / 2 + b[1] * PROJECTION / b[0], horizon + .55 * PROJECTION / b[0])
        pygame.draw.line(self.screen, color, pa, pb, width)

    @property
    def emergency_lighting(self):
        if self.mode == "arena":
            return self.wave > 0 and self.level.wave_plan(self.wave).condition == "emergency"
        if isinstance(self.level, CommandLevel):
            return self.level.route == "power"
        return self.stage == 1 and (self.level.power != "lights" or self.escape_time is not None)

    def render_world(self):
        horizon = HEIGHT * .44 + (math.sin(self.walk_phase) * 1.1 if self.moving and self.settings.weapon_bob else 0)
        horizon -= self.recoil * 2
        emergency = self.emergency_lighting
        backdrop = self.art.emergency_background if emergency else self.art.background
        self.screen.blit(backdrop, (0, 0))
        self.floor_grid(horizon, emergency)
        c, s = math.cos(self.angle), math.sin(self.angle)
        plane = math.tan(FOV / 2)
        for column in range(WIDTH // 2):
            cam = ((column * 2 + 1) / WIDTH * 2 - 1) * plane
            hit = self.level.raycast(self.px, self.py, c - s * cam, s + c * cam)
            depth = max(.055, hit.distance)
            self.zbuffer[column] = depth
            height = max(1, int(1.15 * PROJECTION / depth))
            top = int(horizon - .60 * PROJECTION / depth)
            darkness = min(10, 2 + int(depth * 1.3)) if emergency else 0
            shade = max(0, min(15, int(15 / (1 + depth * .065)) - hit.side * 2 - darkness))
            texture_u = min(63, max(0, int((1 - hit.texture_u) * 64)))
            tex = self.art.wall_columns[hit.tile][shade][texture_u]
            strip = pygame.transform.scale(tex, (2, height))
            self.screen.blit(strip, (column * 2, top))
        sprites = []
        for enemy in self.level.enemies:
            if enemy.burrow_target is not None:
                sprites.append((*enemy.burrow_target, self.art.burrow_warning, .24, 0, False))
                continue
            tall = ENEMY_HEIGHTS.get(enemy.kind, .87)
            if enemy.kind == "sentinel":
                image = self.art.sentinel_sprites[enemy.pattern]
            elif enemy.kind == "mini_sentinel":
                image = self.art.mini_sentinel_sprites[enemy.pattern]
            elif enemy.kind == "machinist":
                image = self.art.machinist_sprites[enemy.pattern]
            elif enemy.kind == "guardian":
                image = self.art.guardian_sprites[enemy.pattern]
            else:
                frame = int(enemy.phase) % 4 if enemy.alert else 0
                if enemy.kind == "scrapper":
                    if enemy.lifting_plate:
                        stance = "lifting"
                    else:
                        stance = "front" if enemy.shield_blocks(self.px, self.py) else "back"
                    image = self.art.scrapper_sprites[stance][frame]
                elif enemy.kind == "shield":
                    image = self.art.shield_sprites[enemy.shield_blocks(self.px, self.py)][frame]
                else:
                    image = self.art.monsters[enemy.kind][frame]
            sprites.append((enemy.x, enemy.y, image, tall, 0,
                            enemy.flash > 0 or enemy.attack > 0 or enemy.burrow_recovery > 0, enemy))
        if self.disc is not None:
            sprites.append((self.disc.x, self.disc.y, self.art.disc, .28, .40, False))
        for charge in self.magnetic_charges:
            sprites.append((*charge, self.art.magnetic_charge, .24, .40, False))
        if self.terminal_defense is not None:
            sprites.append((*self.level.defense_terminal, self.art.defense_terminal, .72, 0, False))
        if self.cell_escort is not None:
            sprites.append((*self.cell_escort.position, self.art.escort_cell, .62, 0, False))
        for item in self.level.pickups:
            if not item.taken:
                bob = .025 + math.sin(self.elapsed * 3 + item.x) * .018
                sprites.append((item.x, item.y, self.art.pickups[item.kind], .28, bob, False))
        for p in self.projectiles:
            plasma = p.appearance in ("plasma", "machinist")
            image = self.art.plasma if plasma else self.art.projectile
            sprites.append((p.x, p.y, image, .20 if plasma else .22, .43, plasma))
        for x, y, kind in self.corpses:
            if kind == "sentinel":
                flattened = self.art.sentinel_sprites["patrol"]
            elif kind == "mini_sentinel":
                flattened = self.art.mini_sentinel_sprites["patrol"]
            elif kind == "machinist":
                flattened = self.art.machinist_sprites["patrol"]
            elif kind == "guardian":
                flattened = self.art.guardian_sprites["patrol"]
            elif kind == "scrapper":
                flattened = self.art.scrapper_sprites["back"][0]
            elif kind == "shield":
                flattened = self.art.shield_sprites[False][0]
            else:
                flattened = self.art.monsters[kind][0]
            corpse = pygame.transform.scale(flattened, (48, 12))
            corpse.fill((120, 75, 68), special_flags=pygame.BLEND_RGB_MULT)
            sprites.append((x, y, corpse, .13, 0, False))
        if self.level.exit is not None and (self.stage != 1 or self.escape_time is not None):
            ex, ey = self.level.exit
            sprites.append((ex, ey - .32, self.art.exit_sign, .38, .43, False))
        if isinstance(self.level, YardLevel):
            if self.level.can_divert:
                sprites.append((*self.level.workshop_switch, self.art.rail_switch, .65, 0, False))
            if self.level.workshop_selected:
                sprites.append((*self.level.workshop_locker, self.art.return_clue, .66, 0, False))
        if isinstance(self.level, SortingLevel):
            if self.level.branch is None:
                sprites.append((*self.level.switch, self.art.rail_switch, .63, 0, False))
            else:
                sprites.append((*self.level.data_terminal, self.art.data_terminal, .63, 0, False))
                if self.level.data_position is not None:
                    sprites.append((*self.level.data_position, self.art.data_drive, .34, .05, False))
            for position in self.level.receivers:
                sprites.append((*position, self.art.receiver, .64, 0, False))
        if isinstance(self.level, CoolingLevel):
            valve, vent = self.level.active_valve, self.level.active_vent
            if valve is not None:
                sprites.append((*valve, self.art.cooling_valve, .65, 0, False))
            if vent is not None:
                sprites.append((*vent, self.art.vent_ready, .65, 0, False))
        if isinstance(self.level, ReturnLevel):
            sprites.append((*self.level.clue, self.art.return_clue, .61, 0, False))
            case = self.magnetic_case_position
            if case is not None:
                sprites.append((*case, self.art.magnetic_case, .43, 0, False))
        if isinstance(self.level, CommandLevel) and self.level.objective_terminal is not None:
            terminal_sprite = self.art.terminal if self.level.route is None else self.art.data_terminal
            sprites.append((*self.level.objective_terminal, terminal_sprite, .66, 0, False))
        if self.level.power_station and self.escape_time is None:
            sprites.append((*self.level.power_station, self.art.terminal, .63, 0, False))
        if self.stage == 1:
            chest = self.reward_chest_position
            if chest is not None:
                sprites.append((*chest, self.art.reward_chest, .4, 0, False))
            if self.escape_time is None:
                sprites.append((*self.level.shutdown_console, self.art.reactor_terminal, .63, 0, False))
            else:
                for x, y in self.level.pending_doors:
                    sprites.append((x + .5, y + .5, self.art.shortcut_sign, .25, .78, False))
        if self.mod is None and self.level.mod_station and (self.level.secret_open or self.stage == 1):
            sprites.append((*self.level.mod_station, self.art.mod_station, .47, 0, False))
        for enemy in self.level.enemies:
            if enemy.web_cell is not None:
                tx, ty = enemy.web_cell
                sprites.append((tx + .5, ty + .5, self.art.web_warning, .17, .045, int(self.elapsed * 14) % 2 == 0))
        sprites.sort(key=lambda obj: self.project(obj[0], obj[1])[0], reverse=True)
        for sprite in sprites:
            self.draw_sprite(*sprite, horizon=horizon)
        for source in self.level.enemies:
            if source.link is not None and source.link.hp > 0:
                self.draw_amplifier_link(source, horizon)
        for p in self.particles:
            depth, lateral = self.project(p["x"], p["y"])
            if depth <= .1:
                continue
            sx = int(WIDTH / 2 + lateral * PROJECTION / depth)
            sy = int(horizon + (.55 - p["z"]) * PROJECTION / depth)
            if 0 <= sx < WIDTH and depth < self.zbuffer[sx // 2] + .05:
                size = max(1, min(5, int(PROJECTION * .015 / depth)))
                pygame.draw.rect(self.screen, p["color"], (sx, sy, size, size))
        if self.state == "play" and self.damage_numbers:
            self.draw_damage_numbers(horizon)
        if not self.lab_observing:
            self.draw_weapon()

    def draw_amplifier_link(self, source, horizon):
        endpoints = []
        for enemy in (source, source.link):
            depth, lateral = self.project(enemy.x, enemy.y)
            if depth < .12:
                return
            x = int(WIDTH / 2 + lateral * PROJECTION / depth)
            if not self.sprite_center_visible(x, depth):
                return
            endpoints.append((x, int(horizon - .03 * PROJECTION / depth), depth))
        (x1, y1, d1), (x2, y2, d2) = endpoints
        steps = max(1, min(80, abs(x2 - x1) // 2 + 1))
        for step in range(steps + 1):
            t = step / steps
            x, y = round(x1 + t * (x2 - x1)), round(y1 + t * (y2 - y1))
            depth = 1 / ((1 - t) / d1 + t / d2)
            if self.sprite_center_visible(x, depth):
                pygame.draw.circle(self.screen, VIOLET, (x, y), 1)

    def draw_sprite(self, x, y, image, tall, z, flash, enemy=None, *, horizon):
        depth, lateral = self.project(x, y)
        if depth < .12:
            return
        height = max(1, min(1600, int(PROJECTION * tall / depth)))
        width = max(1, int(height * image.get_width() / image.get_height()))
        center = WIDTH / 2 + lateral * PROJECTION / depth
        left = int(center - width / 2)
        if left >= WIDTH or left + width < 0:
            return
        top = int(horizon + (.55 - z) * PROJECTION / depth - height)
        scaled = pygame.transform.scale(image, (width, height))
        if flash:
            scaled.fill((100, 62, 35), special_flags=pygame.BLEND_RGB_ADD)
        else:
            attenuation = .13 if self.emergency_lighting else .045
            shade = max(65, min(255, int(255 / (1 + depth * attenuation))))
            scaled.fill((shade, shade, shade), special_flags=pygame.BLEND_RGB_MULT)
        self.blit_world_sprite(scaled, left, top, depth)
        if (enemy is not None and enemy.hp > 0 and self.state == "play"
                and self.sprite_center_visible(int(center), depth)):
            if self.settings.enemy_health:
                self.draw_enemy_health(enemy, int(center), top, width, depth)
            if enemy.marked_until > self.elapsed:
                cx, cy = int(center), max(77, top - 13)
                diamond = ((cx, cy - 3), (cx + 3, cy), (cx, cy + 3), (cx - 3, cy))
                pygame.draw.polygon(self.screen, VIOLET, diamond, 1)

    def blit_world_sprite(self, image, left, top, depth):
        width, height = image.get_size()
        start, end = max(0, left), min(WIDTH, left + width)
        for sx in range(start, end, 2):
            if depth < self.zbuffer[sx // 2] + .035:
                sw = min(2, end - sx)
                self.screen.blit(image, (sx, top), (sx - left, 0, sw, height))

    def sprite_center_visible(self, center, depth):
        return 0 <= center < WIDTH and depth < self.zbuffer[center // 2] + .035

    def draw_enemy_health(self, enemy, center, top, sprite_width, depth):
        width = max(9, min(28, sprite_width // 2))
        bar = pygame.Surface((width, 4))
        bar.fill(INK)
        bar.fill((38, 65, 47), (1, 1, width - 2, 2))
        health = min(1, enemy.hp / enemy.max_hp)
        bar.fill(ENEMY_HEALTH_COLOR, (1, 1, max(1, int((width - 2) * health)), 2))
        self.blit_world_sprite(bar, center - width // 2, max(83, top - 7), depth)

    def draw_damage_numbers(self, horizon):
        font = self.art.font(11)
        for number in self.damage_numbers:
            enemy = number.enemy
            depth, lateral = self.project(enemy.x, enemy.y)
            if depth < .12:
                continue
            center = int(WIDTH / 2 + lateral * PROJECTION / depth)
            if not self.sprite_center_visible(center, depth):
                continue
            height = ENEMY_HEIGHTS.get(enemy.kind, .87)
            head = horizon + (.55 - height) * PROJECTION / depth
            lift = int(18 * (self.elapsed - number.hit_at) / DAMAGE_POPUP_TIME)
            top = max(66, int(head) - 21 - lift)
            value = f"{number.amount:.1f}".removesuffix(".0").replace(".", ",")
            label = font.render(value, False, (255, 212, 141))
            shadow = font.render(value, False, INK)
            x = center + number.offset - label.get_width() // 2
            self.blit_world_sprite(shadow, x + 1, top + 1, depth)
            self.blit_world_sprite(label, x, top, depth)

    def draw_weapon(self):
        weapon = self.active_weapon
        bob_x = bob_y = 0
        if self.settings.weapon_bob:
            bob_x = math.sin(self.walk_phase * .5) * (2.5 if self.moving else .5)
            bob_y = abs(math.sin(self.walk_phase)) * (2 if self.moving else .5)
        image = self.art.weapons[weapon]
        image = pygame.transform.scale(image, (173, 132))
        x = int(WIDTH / 2 - 80 + bob_x + self.recoil * 3)
        y = int(HEIGHT - 157 + bob_y + self.recoil * 9)
        if weapon == SHOTGUN and 0 < self.pump < .45:
            y += int(14 * math.sin(math.pi * self.pump / .45))
        if weapon == RAM_GAUNTLET and self.lunge_time > 0:
            x -= 5
            y -= 16
        if self.overheat > 0:
            y += int(15 * min(1, self.overheat * 4))
        self.screen.blit(image, (x, y))
        if self.settings.flashes and self.pulse_time > 0 and self.overload_variant != "guarda":
            intensity = self.pulse_time / .24
            center = (WIDTH // 2, int(HEIGHT * .44))
            tip = (x + 79, y + 15)
            color = VIOLET if self.overload_variant == "rebote" else PULSE
            if self.overload_variant == "onda":
                radius = 14 + int((1 - intensity) * 66)
                for offset in (0, 5):
                    pygame.draw.ellipse(self.screen, color,
                        (center[0] - radius - offset, center[1] - radius // 3,
                         2 * (radius + offset), max(2, radius * 2 // 3)), 2)
            else:
                pygame.draw.line(self.screen, color, tip, center, max(2, int(7 * intensity)))
                pygame.draw.line(self.screen, PAPER, tip, center, 1)
                pygame.draw.circle(self.screen, color, center, int(9 + (1 - intensity) * 25), 1)
        if self.settings.flashes and self.muzzle > 0:
            mx, my = x + 79, y + (20 if weapon == PISTOL else 13)
            spread = 37 if weapon == SHOTGUN else 20
            points = [(mx + math.cos(i * math.pi / 5) * (spread if i % 2 == 0 else spread * .35),
                       my + math.sin(i * math.pi / 5) * (spread if i % 2 == 0 else spread * .35))
                      for i in range(10)]
            pygame.draw.polygon(self.screen, PULSE if weapon == PULSE_RIFLE else ORANGE, points)
            pygame.draw.circle(self.screen, (255, 222, 135), (mx, my), spread // 3)
            pygame.draw.rect(self.screen, PAPER, (mx - 2, my - 3, 4, 6))

    def draw_hud(self):
        d, text = pygame.draw, self.art.text
        if self.lab_observing:
            self.screen.fill(INK, (0, 0, WIDTH, 32))
            side = "RIVAIS" if self.lab_rivals else "ALIADAS"
            text(self.screen, f"LABORATÓRIO  |  [G] {side}", (12, 5), 12, CYAN)
            first, second = (ENEMIES[k]["name"] for k in self.lab_pair)
            text(self.screen, f"[1] {first}     [2] {second}", (12, 19), 9, PAPER)
            self.screen.fill(INK, (0, HEIGHT - 26, WIDTH, 26))
            text(self.screen, "[E] ENTRAR NA ARENA    [R] REPETIR    [F] ENCONTROS", (WIDTH // 2, HEIGHT - 19), 10, PAPER, "center")
            return
        # A moldura mantém as informações legíveis em qualquer fundo.
        d.rect(self.screen, INK, (0, HEIGHT - 35, WIDTH, 35))
        d.line(self.screen, (75, 91, 91), (0, HEIGHT - 35), (WIDTH, HEIGHT - 35))
        d.rect(self.screen, ORANGE, (0, HEIGHT - 35, 3, 35))
        text(self.screen, "INTEGRIDADE", (13, 239), 8, MUTED)
        text(self.screen, f"{self.health:03d}", (12, 246), 21, PAPER if self.health > 30 else RED)
        for i in range(10):
            color = (CYAN if self.health > 30 else RED) if i * 10 < self.health else (35, 46, 50)
            d.rect(self.screen, color, (66 + i * 5, 253, 3, 9))
        d.line(self.screen, (48, 62, 65), (125, 242), (125, 264))
        text(self.screen, "DASH", (140, 240), 8, MUTED)
        d.rect(self.screen, (33, 45, 49), (140, 253, 59, 5))
        d.rect(self.screen, CYAN if self.dash_cooldown == 0 else (87, 106, 108),
               (140, 253, int(59 * (1 - self.dash_cooldown / self.dash_recharge)), 5))
        text(self.screen, "[ESPACO]", (140, 261), 7, MUTED)
        pulse_ready = self.overload_charge == OVERLOAD_MAX
        pulse_color = ORANGE if self.overheat else (PULSE if pulse_ready else (76, 143, 143))
        text(self.screen, f"{self.overload_variant.upper()} [Q]", (210, 240), 8,
             PULSE if pulse_ready else MUTED)
        d.rect(self.screen, (33, 45, 49), (210, 253, 59, 5))
        fill = self.overheat / OVERLOAD_COOLDOWN if self.overheat else self.overload_charge / OVERLOAD_MAX
        d.rect(self.screen, pulse_color, (210, 253, int(59 * fill), 5))
        status = "RESFRIANDO" if self.overheat else ("PRONTO" if pulse_ready else f"{self.overload_charge:02d}%")
        if self.guard_active:
            status = "GUARDA ATIVA"
            pulse_color = CYAN
            length = int(59 * (self.guard_until - self.elapsed) / GUARD_SECONDS)
            d.rect(self.screen, (33, 45, 49), (210, 253, 59, 5))
            d.rect(self.screen, CYAN, (210, 253, length, 5))
            d.arc(self.screen, CYAN, (115, 70, 250, 165), .27, math.pi - .27, 2)
        text(self.screen, status, (210, 261), 7, pulse_color)
        weapon = self.active_weapon
        text(self.screen, WEAPONS[weapon]["name"], (283, 240), 8 if weapon in (*SENTINEL_REWARDS, MAGNETIC) else 9, MUTED)
        ammo = f"{self.shells:02d}" if weapon == SHOTGUN else "--"
        text(self.screen, ammo, (281, 248), 20, PAPER)
        ammo_label = ("INFINITA", "CARTUCHOS", "ENERGIA", "IMPACTO", "CARGA")[weapon]
        if weapon == MAGNETIC and self.magnetic_charges:
            ammo_label = f"{len(self.magnetic_charges)} ARMADA(S)"
        text(self.screen, ammo_label, (320, 256), 8, MUTED)
        d.line(self.screen, (48, 62, 65), (386, 242), (386, 264))
        if self.mode == "bench":
            text(self.screen, f"{self.bench_damage:.0f}", (466, 247), 16, VIOLET, "right")
            text(self.screen, "DANO NO TESTE", (466, 239), 8, MUTED, "right")
        else:
            text(self.screen, f"{self.score:05d}", (466, 247), 16, ORANGE, "right")
            text(self.screen, "PONTOS", (466, 239), 8, MUTED, "right")
        subtitle = self.level.name
        defense, escort = self.terminal_defense, self.cell_escort
        mini_sentinel = next((enemy for enemy in self.level.enemies if enemy.kind == "mini_sentinel"), None)
        if self.mode == "bench":
            subtitle = "TREINO"
            if isinstance(self.bench_target, tuple):
                subtitle = "ENCONTRO MISTO"
            elif self.bench_target is not None:
                subtitle = ENEMIES[self.bench_target]["name"]
            objective = f"{self.shots_fired} TIROS  |  [F] ENCONTROS"
        elif defense is not None and not defense.secured:
            objective = f"{self.wave_label()}  |  DEFENDA O TERMINAL"
        elif escort is not None:
            objective = f"{self.wave_label()}  |  {escort.status}"
        elif self.mode == "arena":
            objective = f"{self.wave_label()}  |  {len(self.level.enemies)} RESTANTES"
        elif self.escape_time is not None:
            objective = "CORRA PARA A EXTRACAO [TAB]"
        elif isinstance(self.level, RailLevel):
            guards = len(self.level.blocking_enemies)
            if isinstance(self.level, SortingLevel) and self.level.branch is None:
                objective = "ESCOLHA O RAMAL NA ALAVANCA [E]"
            elif isinstance(self.level, SortingLevel) and self.level.arena_open and self.level.machinist.hp > 0:
                objective = "CONDUZA O PULSO ATÉ UM RECEPTOR"
            elif guards:
                area = "A PLATAFORMA" if self.level.delivered else "O SETOR"
                count = f"FALTAM {guards}" if guards > 1 else "FALTA 1"
                objective = f"LIMPE {area}  |  {count}"
            else:
                objective = ("ALCANCE A PLATAFORMA" if self.level.delivered else
                             "LIBERE O TRILHO" if self.level.cart_blocked else
                             "ACOMPANHE O VAGAO" if self.level.cart_target is not None else "DESPACHE O VAGAO [E]")
        elif self.stage == 1 and self.level.power is None:
            objective = "ATIVE O TERMINAL DE ENERGIA"
        elif isinstance(self.level, CoolingLevel):
            if self.level.active_valve is not None:
                objective = f"ABRA A VÁLVULA {self.level.drained + 1}/{len(self.level.valves)}"
            elif self.level.active_vent is not None:
                objective = "LIBERE A PRESSÃO PELA VÁLVULA"
            else:
                objective = "ALCANCE A SAÍDA" if self.level.can_extract else "LIMPE A CÂMARA SUPERIOR"
        elif isinstance(self.level, CommandLevel):
            if self.level.route is None:
                objective = "LIMPE O CENTRO DE COMANDO" if self.level.enemies else "ACESSE O TERMINAL [E]"
            elif self.level.can_extract:
                objective = "EXTRAIA PELA DOCA" if self.level.route == "data" else "SAIA PELA MANUTENÇÃO"
            elif self.level.enemies:
                objective = "LIMPE O ARQUIVO" if self.level.route == "data" else "LIMPE A MANUTENÇÃO"
            else:
                objective = "COPIE OS REGISTROS [E]"
        elif self.stage == RETURN_STAGE:
            objective = "LIMPE A ROTA DE VOLTA" if self.level.enemies else "RETORNE AO DESEMBARQUE"
        elif not self.has_key:
            objective = "ENCONTRE O CARTAO"
        elif self.stage == 1 and self.level.sentinel_started and self.level.sentinel.hp > 0:
            objective = "DERROTE A SENTINELA"
        elif self.stage == 1 and self.level.sentinel_started and self.level.sentinel.hp <= 0:
            objective = "DESLIGUE O REATOR"
        elif self.stage == 1 and not self.level.sentinel_started and not self.level.enemies:
            objective = "ENTRE NA ARENA DA SENTINELA"
        elif self.kills < self.level.total_enemies:
            objective = "ELIMINE AS CRIATURAS"
        else:
            objective = "ALCANCE A SAIDA"
        if self.escape_time is not None:
            subtitle += " / EVACUACAO"
        elif self.stage == 1 and self.level.power:
            subtitle += " / " + ("ILUMINACAO" if self.level.power == "lights" else "ELEVADOR")
        if self.mode == "stage":
            subtitle += " / AVULSA"
        mod = self.weapon_mod(weapon)
        if mod:
            subtitle += " / " + MODS[mod].name
        d.rect(self.screen, INK, (10, 10, 235, 24))
        d.rect(self.screen, ORANGE, (10, 10, 2, 24))
        text(self.screen, subtitle, (18, 13), 8, MUTED)
        text(self.screen, objective, (18, 23), 9, PAPER)
        if self.arena_run is not None and self.arena_run.bet is not None:
            bet = self.arena_run.bet
            if bet.wave == self.wave:
                if not bet.valid_at(self.elapsed):
                    label = "APOSTA FALHOU"
                elif bet.kind == "speed":
                    left = max(0, BET_TIME_LIMIT - (self.elapsed - bet.started_at))
                    label = f"APOSTA | {left:.1f} s RESTANTES"
                else:
                    label = "APOSTA | " + ARENA_BETS[bet.kind][0]
                d.rect(self.screen, INK, (10, 35, 176, 11))
                text(self.screen, label, (18, 36), 8, ORANGE)
        elif self.arena_run is not None and self.arena_run.risk_end is not None:
            d.rect(self.screen, INK, (10, 35, 176, 11))
            text(self.screen, f"ROTA DE RISCO ATÉ A ONDA {self.arena_run.risk_end}", (18, 36), 8, ORANGE)
        stage_timer = self.mode == "stage" and self.settings.stage_timer
        d.rect(self.screen, INK, (366, 10, 104, 52 if stage_timer else 30))
        text(self.screen, f"BAIXAS {self.kills:02d}/{self.level.total_enemies}", (462, 13), 10, PAPER, "right")
        map_hint = "[TAB] MAPA"
        if stage_timer:
            best = self.stage_times.get(STAGE_RECORD_KEYS[self.stage])
            text(self.screen, "TEMPO " + format_duration(round(self.elapsed * 100)), (462, 26), 8, PAPER, "right")
            label = "SEM RECORDE" if best is None else "MELHOR " + format_duration(best)
            text(self.screen, label, (462, 38), 8, CYAN, "right")
        elif self.mode != "stage":
            minutes, seconds = divmod(int(self.elapsed), 60)
            map_hint = f"{minutes:02d}:{seconds:02d}  {map_hint}"
        text(self.screen, map_hint, (462, 50 if stage_timer else 28), 8, MUTED, "right")
        cx, cy = WIDTH // 2, int(HEIGHT * .44)
        color = ORANGE if self.hitmarker else PAPER
        gap = 4 + int(self.recoil * 3)
        for a, b in (((cx - gap - 4, cy), (cx - gap, cy)), ((cx + gap, cy), (cx + gap + 4, cy)),
                     ((cx, cy - gap - 4), (cx, cy - gap)), ((cx, cy + gap), (cx, cy + gap + 4))):
            d.line(self.screen, INK, (a[0] + 1, a[1] + 1), (b[0] + 1, b[1] + 1), 2)
            d.line(self.screen, color, a, b)
        if self.hitmarker:
            for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
                d.line(self.screen, ORANGE, (cx + sx * 7, cy + sy * 7), (cx + sx * 10, cy + sy * 10))
        sentinel = None
        if self.stage == 1 and self.level.sentinel_started and self.level.sentinel.hp > 0:
            sentinel = self.level.sentinel
        elif mini_sentinel is not None and mini_sentinel.hp > 0:
            sentinel = mini_sentinel
        if isinstance(self.level, CoolingLevel) and self.level.active_vent is not None:
            sentinel = self.level.guardian
        escape_active = self.escape_time is not None
        on_rails = isinstance(self.level, RailLevel)
        if self.message_time > 0:
            font_image = self.art.font(9).render(self.message, False, PAPER)
            lower = sentinel is not None or defense is not None or escort is not None or escape_active or on_rails
            banner_y = 78 if on_rails else 65 if lower else 48
            rect = font_image.get_rect(midtop=(WIDTH // 2, banner_y))
            d.rect(self.screen, INK, rect.inflate(12, 6))
            self.screen.blit(font_image, rect)
        if sentinel is not None:
            self.draw_sentinel_hud(sentinel)
        elif defense is not None:
            self.draw_terminal_hud(defense)
        elif escort is not None:
            self.draw_escort_hud(escort)
        elif escape_active:
            self.draw_escape_hud()
        elif isinstance(self.level, SortingLevel) and self.level.boss_started and self.level.machinist.hp > 0:
            self.draw_sentinel_hud(self.level.machinist)
        elif on_rails:
            self.draw_cargo_hud()
        _, hint = self.interaction()
        if self.carrying_data and not hint:
            hint = "UNIDADE DE DADOS  |  [G] LARGAR"
        if not hint and self.active_weapon == MAGNETIC:
            dual = self.weapon_mod(MAGNETIC) == "double_charge"
            if dual and len(self.magnetic_charges) == 1:
                hint = "CLIQUE PARA FIXAR OUTRA | DIREITO DETONA"
            elif self.magnetic_charges:
                hint = "CLIQUE PARA DETONAR"
            else:
                hint = "MIRE NA SUPERFÍCIE E CLIQUE PARA FIXAR"
                if self.mode == "bench" or self.cooling_reward:
                    hint += "  |  [V] TROCAR MOD"
        if not hint and self.mode == "bench":
            hint = "[V] MOD   [R] REPETIR"
        if hint:
            text(self.screen, hint, (WIDTH // 2, 204), 10, CYAN, "center", True)
        if self.health <= 25 and (not self.settings.flashes or int(self.elapsed * 3) % 2):
            text(self.screen, "INTEGRIDADE CRITICA", (WIDTH // 2, 220), 9, RED, "center", True)
        if self.settings.flashes and self.damage_flash > 0:
            layer = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            alpha = int(155 * self.damage_flash / .3)
            d.rect(layer, (210, 35, 35, alpha), (0, 0, WIDTH, HEIGHT), 9)
            self.screen.blit(layer, (0, 0))
        elif self.settings.flashes and self.pickup_flash > 0:
            d.rect(self.screen, CYAN, (0, 0, WIDTH, HEIGHT - 35), 1)

    def draw_sentinel_hud(self, sentinel):
        labels = {
            "aim_volley": "RAJADA | USE COBERTURA",
            "aim_charge": "INVESTIDA | DESVIE COM O DASH",
            "charge": "INVESTIDA",
            "aim_pressure": "ABRA A VÁLVULA",
            "pressure": "CORREDOR PRESSURIZADO",
            "exposed": "NUCLEO EXPOSTO | ATAQUE AGORA",
        }
        label = labels.get(sentinel.pattern, "BLINDAGEM ATIVA")
        color = PULSE if sentinel.exposed else ORANGE
        rect = pygame.Rect(114, 38, 252, 22)
        self.screen.fill(INK, rect)
        pygame.draw.rect(self.screen, (57, 63, 69), (122, 51, 236, 4))
        fraction = max(0, sentinel.hp / sentinel.max_hp)
        pygame.draw.rect(self.screen, color, (122, 51, int(236 * fraction), 4))
        text = self.art.text
        text(self.screen, ENEMIES[sentinel.kind]["name"], (122, 40), 9, PAPER)
        text(self.screen, label, (358, 41), 7, color, "right")

    def draw_escort_hud(self, escort):
        self.screen.fill(INK, (138, 38, 204, 22))
        percentage = int(100 * escort.progress / (len(escort.route) - 1))
        self.art.text(self.screen, f"ESCOLTA | {percentage}%", (145, 40), 9, PAPER)
        pygame.draw.rect(self.screen, (57, 63, 69), (145, 52, 190, 4))
        pygame.draw.rect(self.screen, ORANGE, (145, 52, 190 * percentage // 100, 4))

    def draw_terminal_hud(self, defense):
        color = (RED if defense.integrity <= 30 else CYAN) if not defense.secured else PULSE
        self.screen.fill(INK, (138, 38, 204, 22))
        text = self.art.text
        text(self.screen, f"TERMINAL | {defense.integrity}%", (145, 40), 9, PAPER)
        remaining = max(0, defense.until - self.elapsed)
        status = "SEGURO" if defense.secured else f"{remaining:.1f} s"
        text(self.screen, status, (335, 40), 9, color, "right")
        pygame.draw.rect(self.screen, (57, 63, 69), (145, 52, 190, 4))
        fill = 190 * defense.integrity // TERMINAL_INTEGRITY
        pygame.draw.rect(self.screen, color, (145, 52, fill, 4))

    def draw_escape_hud(self):
        rect = pygame.Rect(138, 38, 204, 22)
        self.screen.fill(INK, rect)
        color = RED if self.escape_time < 8 else ORANGE
        pygame.draw.rect(self.screen, (57, 63, 69), (145, 52, 190, 4))
        length = int(190 * self.escape_time / ESCAPE_SECONDS)
        pygame.draw.rect(self.screen, color, (145, 52, length, 4))
        self.art.text(self.screen, "EVACUACAO", (145, 41), 9, PAPER)
        self.art.text(self.screen, f"{self.escape_time:04.1f} s", (335, 41), 9, color, "right")

    def draw_cargo_hud(self):
        level = self.level
        rect = pygame.Rect(128, 38, 224, 34)
        self.screen.fill(INK, rect)
        stops = len(level.stops)
        step = 96 // stops
        self.art.text(self.screen, f"VAGAO  {level.stop + 1}/{stops}", (137, 41), 9, PAPER)
        for index in range(stops):
            color = CYAN if index <= level.stop else (57, 63, 69)
            if index == level.cart_target:
                color = ORANGE
            pygame.draw.rect(self.screen, color, (244 + index * step, 44, step - 4, 8))
        if self.last_rail_split is not None and (level.delivered or self.elapsed - self.rail_split_start < 4):
            trip, elapsed, best = self.last_rail_split
            label = f"TRECHO {trip}  {elapsed / 1000:.2f} s"
            if best is None:
                comparison = "PRIMEIRO TEMPO"
            else:
                comparison = f"{(elapsed - best) / 1000:+.2f} s"
            color = CYAN if best is None or elapsed <= best else ORANGE
        elif level.split_route and not level.delivered:
            label = f"TRECHO {level.stop + 1}  {self.elapsed - self.rail_split_start:.2f} s"
            best = self.rail_records.get(f"{level.split_route}:{level.stop}")
            comparison = f"MELHOR {best / 1000:.2f} s" if best is not None else "SEM TEMPO"
            color = MUTED
        else:
            return
        self.art.text(self.screen, label, (137, 58), 8, PAPER)
        self.art.text(self.screen, comparison, (339, 58), 8, color, "right")

    def draw_map(self):
        layer = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        layer.fill((6, 13, 20, 238))
        self.screen.blit(layer, (0, 0))
        self.art.text(self.screen, self.level.name + " / MAPA TATICO", (24, 17), 14, PAPER)
        size, ox, oy = 7, 138, 46
        bounds = pygame.Rect(0, 0, self.level.width, self.level.height)
        self.draw_map_area(self.screen, bounds, (ox, oy), size)
        if self.mode == "stage" and self.stage_trails.get(STAGE_RECORD_KEYS[self.stage]):
            self.art.text(self.screen, "RASTRO DO RECORDE", (24, 44), 9, VIOLET)
            for index, label in enumerate(("1x", "2x", "3x+"), start=1):
                x = 24 + (index - 1) * 32
                pygame.draw.line(self.screen, VIOLET, (x, 65), (x + 8, 65), index)
                self.art.text(self.screen, label, (x + 11, 60), 8, PAPER)
        elif self.mode == "stage":
            hint = "Supere seu tempo" if STAGE_RECORD_KEYS[self.stage] in self.stage_times else "Conclua a fase"
            self.art.text(self.screen, hint, (24, 44), 9, MUTED)
            self.art.text(self.screen, "para gravar o rastro.", (24, 59), 9, MUTED)
        self.art.text(self.screen, "N", (ox + self.level.width * size + 15, oy), 10, CYAN)
        self.art.text(self.screen, "VOCE", (24, 91), 9, PAPER)
        self.art.text(self.screen, "CRIATURAS", (24, 110), 9, RED)
        self.art.text(self.screen, "SUPRIMENTOS", (24, 129), 9, CYAN)
        if isinstance(self.level, RailLevel):
            self.art.text(self.screen, "VAGAO", (24, 148), 9, ORANGE)
            self.art.text(self.screen, "TRILHO", (24, 167), 9, (161, 137, 103))
            self.art.text(self.screen, "PLATAFORMA", (24, 186), 9, CYAN)
            if self.level.blocking_enemies:
                self.art.text(self.screen, "ALVOS DO SETOR", (24, 205), 9, ORANGE)
        elif self.cell_escort is not None:
            self.art.text(self.screen, "CÉLULA", (24, 148), 9, ORANGE)
            self.art.text(self.screen, "DESTINO", (24, 167), 9, CYAN)
        elif isinstance(self.level, CoolingLevel):
            self.art.text(self.screen, "VÁLVULA", (24, 148), 9, CYAN)
            self.art.text(self.screen, "INUNDADO", (24, 167), 9, (88, 157, 192))
        elif isinstance(self.level, CommandLevel):
            if self.level.objective_terminal is not None:
                self.art.text(self.screen, "TERMINAL", (24, 148), 9, VIOLET)
            if self.level.exit is not None:
                self.art.text(self.screen, "EXTRAÇÃO", (24, 167), 9, CYAN)
        elif isinstance(self.level, ReturnLevel):
            self.art.text(self.screen, "DESEMBARQUE", (24, 148), 9, CYAN)
            if self.magnetic_case_position is not None:
                self.art.text(self.screen, "OFICINA", (24, 167), 9, ORANGE)
        else:
            self.art.text(self.screen, "CARTAO", (24, 148), 9, ORANGE)
            if self.stage == 1:
                self.art.text(self.screen, "EXTRACAO", (24, 167), 9, CYAN)
                if self.escape_time is None:
                    self.art.text(self.screen, "REATOR", (24, 186), 9, VIOLET)
                if self.reward_chest_position is not None:
                    self.art.text(self.screen, "BAU", (24, 205), 9, VIOLET)
        self.art.text(self.screen, "Mantenha TAB pressionado. O combate continua.", (WIDTH // 2, 230), 9, MUTED, "center")

    def draw_minimap(self):
        self.screen.fill(INK, MINIMAP_RECT)
        pygame.draw.rect(self.screen, (75, 91, 91), MINIMAP_RECT, 1)
        view = self.screen.subsurface(MINIMAP_RECT.inflate(-4, -4))
        size = 6
        x, y = view.get_rect().center
        origin = (x - int(self.px * size), y - int(self.py * size))
        cells = pygame.Rect(int(self.px) - 7, int(self.py) - 7, 15, 15)
        bounds = pygame.Rect(0, 0, self.level.width, self.level.height)
        self.draw_map_area(view, cells.clip(bounds), origin, size, explored_only=True)

    def draw_map_area(self, target, bounds, origin, size, *, explored_only=False):
        ox, oy = origin
        remaining = self.level.total_enemies - self.kills
        on_rails = isinstance(self.level, RailLevel)
        track = self.level.track_cells if on_rails else ()
        guards = {id(enemy) for enemy in self.level.blocking_enemies} if on_rails else set()
        for y in range(bounds.top, bounds.bottom):
            for x in range(bounds.left, bounds.right):
                known = (x, y) in self.discovered
                if explored_only and not known:
                    continue
                tile = self.level.tile(x, y)
                color = (25, 36, 42) if tile != "0" else (13, 22, 29)
                if known:
                    color = (85, 107, 108) if tile != "0" else (34, 51, 57)
                    if tile == "0" and (x, y) in track:
                        color = (125, 102, 76)
                if tile in ("D", "L", "X") and known:
                    color = ORANGE
                if tile == "C" and known:
                    color = (222, 170, 87)
                if tile == "F" and known:
                    color = (88, 157, 192)
                if tile == "H" and known:
                    color = (75, 125, 130)
                if tile == "B" and known:
                    color = VIOLET
                if self.escape_time is not None and (x, y) in self.level.pending_doors:
                    color = CYAN
                pygame.draw.rect(target, color, (ox + x * size, oy + y * size, size - 1, size - 1))
        if self.mode == "stage" and not explored_only:
            trail = self.stage_trails.get(STAGE_RECORD_KEYS[self.stage], {})
            for ((ax, ay), (bx, by)), count in trail.items():
                start = (ox + ax * size + size // 2, oy + ay * size + size // 2)
                end = (ox + bx * size + size // 2, oy + by * size + size // 2)
                pygame.draw.line(target, VIOLET, start, end, count)
        for item in self.level.pickups:
            if not item.taken and (int(item.x), int(item.y)) in self.discovered:
                color = ORANGE if item.kind == "key" else CYAN
                pygame.draw.rect(target, color, (ox + int(item.x * size) - 1, oy + int(item.y * size) - 1, 3, 3))
        for enemy in self.level.enemies:
            center = (ox + int(enemy.x * size), oy + int(enemy.y * size))
            if id(enemy) in guards:
                pygame.draw.circle(target, ORANGE, center, 4, 1)
                pygame.draw.circle(target, RED, center, 2)
            elif (int(enemy.x), int(enemy.y)) in self.discovered or remaining <= 3:
                pygame.draw.circle(target, RED, center, 2)
        markers = [(self.level.exit, CYAN)]
        if isinstance(self.level, YardLevel):
            if self.level.can_divert:
                markers.append((self.level.workshop_switch, PULSE))
            if self.level.workshop_selected and not self.level.workshop_looted:
                markers.append((self.level.workshop_locker, VIOLET))
        if isinstance(self.level, CommandLevel):
            markers.append((self.level.objective_terminal, VIOLET))
        if isinstance(self.level, CoolingLevel):
            markers.append((self.level.active_valve, CYAN))
            markers.append((self.level.active_vent, ORANGE))
        case = self.magnetic_case_position
        if case is not None:
            markers.append((case, ORANGE))
        if self.terminal_defense is not None:
            markers.append((self.level.defense_terminal, PULSE))
        if self.cell_escort is not None:
            x, y = self.level.escort_destination
            markers.extend(((self.cell_escort.position, ORANGE), ((x + .5, y + .5), CYAN)))
        chest = self.reward_chest_position
        if chest is not None:
            markers.append((chest, VIOLET))
        if self.escape_time is None:
            markers.append((self.level.power_station, PAPER))
            if self.stage == 1:
                markers.append((self.level.shutdown_console, VIOLET))
        if track:
            x, y = self.level.cart_cell
            markers.append(((x + .5, y + .5), ORANGE))
        for location, color in markers:
            if location:
                ex, ey = location
                pygame.draw.rect(target, color, (ox + int(ex * size) - 2, oy + int(ey * size) - 2, 5, 5), 1)
        px, py = ox + self.px * size, oy + self.py * size
        pygame.draw.circle(target, PAPER, (int(px), int(py)), 2 if explored_only else 3)
        pygame.draw.line(target, PAPER, (px, py),
                         (px + math.cos(self.angle) * 8, py + math.sin(self.angle) * 8), 2)

    def menu_button(self, label, rect=OVERLAY_BUTTON, accent=ORANGE):
        hover = rect.collidepoint(self.virtual_mouse())
        fill = tuple(min(255, channel + 18) for channel in accent) if hover else accent
        pygame.draw.rect(self.screen, fill, rect)
        pygame.draw.rect(self.screen, INK, (rect.x, rect.bottom - 2, rect.w, 2))
        self.art.text(self.screen, label, (rect.centerx, rect.y + (rect.h - 12) // 2), 12, INK, "center")

    def draw_menu(self):
        layer = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        layer.fill((7, 12, 20, 190))
        self.screen.blit(layer, (0, 0))
        pygame.draw.line(self.screen, (91, 58, 47), (25, 29), (455, 29))
        self.art.logo(self.screen, 51, 54, 7)
        text = self.art.text
        if self.checkpoint:
            label = CHECKPOINT_LABELS[self.checkpoint.point]
            text(self.screen, label, (MENU_CAMPAIGN.centerx, 135), 8, PULSE, "center")
            self.menu_button("[ENTER] CONTINUAR", MENU_CAMPAIGN)
            self.menu_button("[N] NOVA CAMPANHA", MENU_NEW_CAMPAIGN, (157, 131, 103))
        else:
            self.menu_button("[ENTER] CAMPANHA", MENU_CAMPAIGN)
            text(self.screen, f"{len(NEXT_CHECKPOINT) + 1} FASES | {self.loadout.upper()}",
                 (MENU_CAMPAIGN.centerx, 196), 8, MUTED, "center")
        if self.checkpoint_write_failed:
            text(self.screen, "FALHA AO GRAVAR O CHECKPOINT", (WIDTH // 2, 119), 9, ORANGE, "center")
        self.menu_button("[I] INCURSAO", MENU_ARENA, CYAN)
        text(self.screen, "3 ARENAS | ONDAS EXTRAS", (MENU_ARENA.centerx, 196), 8, MUTED, "center")
        self.menu_button("[T] TREINO", MENU_TRAINING, VIOLET)
        text(self.screen, "ARMAS E ENCONTROS", (MENU_TRAINING.centerx, 196), 8, MUTED, "center")
        self.menu_button("[F] FASES", MENU_STAGES, CYAN)
        self.menu_button("[V] SOBRECARGA", MENU_LOADOUT, (140, 185, 181))
        self.menu_button("[C] CONTRATOS", MENU_CONTRACTS, (177, 142, 204))
        self.menu_button("[O] CONFIGURAÇÕES", MENU_SETTINGS, (140, 185, 181))
        text(self.screen, "M SOM " + ("OFF" if self.audio.muted or self.audio.volume == 0 else "ON"),
             (25, 256), 8, MUTED)
        text(self.screen, f"V{__version__}", (455, 256), 8, MUTED, "right")

    def draw_training_menu(self):
        self.screen.fill(INK)
        text = self.art.text
        cursor = self.virtual_mouse()
        text(self.screen, "TREINO", (42, 16), 23, PAPER)
        group = self.training_group
        group_label = "[G] GRUPO" if group is None else f"[G] GRUPO {len(group)}/{TRAINING_GROUP_LIMIT}"
        self.menu_button("[R] SORTEAR", TRAINING_RANDOM, CYAN)
        self.menu_button(group_label, TRAINING_GROUP, CYAN if group is None else VIOLET)
        for index, (target, rect) in enumerate(zip(TRAINING_TARGETS, TRAINING_ROWS)):
            selected = index == self.training_selection
            marked = group is not None and target in group
            self.screen.fill((43, 59, 65) if rect.collidepoint(cursor) or selected or marked else (24, 36, 45), rect)
            label = "ALVOS FIXOS" if target is None else ENEMIES[target]["name"]
            if marked:
                label = "+ " + label
            color = CYAN if selected else VIOLET if marked or target in BOSS_KINDS else PAPER
            if group is not None and target is None:
                color = MUTED
            if selected:
                pygame.draw.rect(self.screen, CYAN, rect, 1)
            text(self.screen, label, (rect.x + 8, rect.y + 3), 9, color)
        hint = TRAINING_HINTS[TRAINING_TARGETS[self.training_selection]]
        if group is not None:
            hint = "Clique ou Espaço: marque 2–4 criaturas. Máx. 1 chefe ou Sabotador."
        text(self.screen, hint, (WIDTH // 2, 215), 9, PAPER, "center")
        self.menu_button("[L] LAB", TRAINING_LAB, ORANGE)
        self.menu_button("[ESC] VOLTAR", TRAINING_BACK, CYAN)
        self.menu_button("[ENTER] INICIAR", TRAINING_START, VIOLET if group is None or len(group) >= 2 else MUTED)

    def draw_stage_menu(self):
        self.screen.fill(INK)
        draw, text = pygame.draw, self.art.text
        cursor = self.virtual_mouse()
        text(self.screen, "FASES", (44, 16), 24, PAPER)
        self.menu_button("[B] TREINO DE ARMAS", BENCH_START_BUTTON, VIOLET)
        draw.line(self.screen, (60, 82, 89), (44, 46), (436, 46))
        for index, (level, briefing, rect) in enumerate(zip(CAMPAIGN_LEVELS, STAGE_BRIEFINGS, STAGE_ROWS)):
            selected = index == self.selected_stage
            hover = rect.collidepoint(cursor)
            accent = ORANGE if selected else CYAN
            draw.rect(self.screen, (46, 56, 62) if hover else (26, 37, 46), rect)
            if selected or hover:
                draw.rect(self.screen, accent, rect, 1)
            text(self.screen, str(index + 1), (60, rect.y + 3), 12, accent, "center")
            text(self.screen, level.name, (80, rect.y + 1), 10, PAPER)
            best = self.stage_times.get(STAGE_RECORD_KEYS[index])
            label = f"MELHOR {format_duration(best)}" if best is not None else "SEM TEMPO"
            text(self.screen, label, (rect.right - 8, rect.y), 8, PULSE if best is not None else MUTED, "right")
            if level is CommandLevel:
                text(self.screen, self.ending_count_label, (223, rect.y + 1), 9, CYAN)
                briefing = "  /  ".join(COMMAND_ENDING_TITLES[route] if route in self.command_endings else "???"
                                       for route in CommandLevel.routes)
            text(self.screen, briefing, (80, rect.y + 10), 8, MUTED)
        self.menu_button("[ESC] VOLTAR", STAGE_BACK_BUTTON, (140, 185, 181))
        self.menu_button("[ENTER] JOGAR", STAGE_START_BUTTON)
        text(self.screen, f"SETAS ESCOLHER  |  1-{len(CAMPAIGN_LEVELS)} ABRIR FASE", (WIDTH // 2, 253), 8, MUTED, "center")

    def draw_inventory(self):
        self.screen.fill(INK)
        draw, text = pygame.draw, self.art.text
        cursor = self.virtual_mouse()
        text(self.screen, "INVENTARIO", (44, 17), 22, PAPER)
        text(self.screen, "SELECIONE UMA ARMA", (436, 28), 9, MUTED, "right")
        for weapon, rect in zip(self.owned_weapons, self.inventory_rows):
            spec = WEAPONS[weapon]
            draw.rect(self.screen, (41, 53, 63) if rect.collidepoint(cursor) else (26, 37, 46), rect)
            if self.inventory_selection == weapon:
                draw.rect(self.screen, ORANGE, rect, 1)
            text(self.screen, spec["name"], (rect.x + 12, rect.y + 5), 11, PAPER)
            mod = self.weapon_mod(weapon)
            detail = f"MOD · {MODS[mod].name}" if mod else spec["detail"]
            detail_y = 13 if rect.height < 30 else 19
            text(self.screen, detail, (rect.x + 12, rect.y + detail_y), 8, VIOLET if mod else MUTED)
            status = f"SLOT {self.weapon_slots.index(weapon) + 1}" if weapon in self.weapon_slots else "GUARDADA"
            text(self.screen, status, (rect.right - 10, rect.y + 7), 8, CYAN, "right")
        for slot, rect in enumerate(INVENTORY_SLOTS):
            self.menu_button(f"[{slot + 1}] EQUIPAR NO SLOT {slot + 1}", rect, ORANGE if slot == self.weapon else CYAN)
        if self.inventory_after_wave:
            self.menu_button(f"[ENTER] INICIAR ONDA {self.wave + 1}", INVENTORY_NEXT_WAVE, CYAN)
        else:
            self.menu_button("[ESC / I] VOLTAR", INVENTORY_BACK, (140, 185, 181))

    def draw_choice(self):
        d, text = pygame.draw, self.art.text
        title = {
            "mod": "ESCOLHA UM MOD",
            "power": "REDIRECIONE A ENERGIA",
            "rail_route": "ESCOLHA O RAMAL",
            "command_route": "DECIDA O DESTINO DO SETOR 07",
            "reward": f"ONDA {self.waves_cleared} CONCLUIDA",
            "endless": f"ONDA {self.waves_cleared} CONCLUIDA",
            "loadout": "SELECIONE A SOBRECARGA",
            "new_campaign": "INICIAR NOVA CAMPANHA",
            "arena_map": "ESCOLHA A ARENA",
        }[self.choice]
        text(self.screen, title, (WIDTH // 2, 48), 20, PAPER, "center")
        if self.choice == "reward":
            if self.arena_run.reroll_used:
                text(self.screen, "SORTEIO JÁ UTILIZADO", (WIDTH // 2, 19), 9, MUTED, "center")
            else:
                self.menu_button("[R] SORTEAR DE NOVO · 1 USO", REWARD_REROLL_BUTTON, CYAN)
        elif self.choice == "endless" and self.incursion_suspend_path:
            label = "[S] SUBSTITUIR PARTIDA SALVA" if self.confirm_suspend_replace else "[S] SUSPENDER INCURSÃO"
            self.menu_button(label, INC_SUSPEND_BUTTON, VIOLET)
        elif self.choice == "arena_map" and self.suspended_incursion is not None:
            saved = self.suspended_incursion
            self.menu_button(f"[R] RETOMAR · ONDA {saved.wave} CONCLUÍDA", INC_SUSPEND_BUTTON, VIOLET)
            text(self.screen, f"{ARENA_LEVELS[saved.arena].name}  |  VIDA {saved.health}",
                 (WIDTH // 2, 72), 9, PAPER, "center")
            weapons = "    ".join(f"{slot} · {WEAPONS[key]['name']}" for slot, key in enumerate(saved.slots, 1))
            text(self.screen, weapons, (WIDTH // 2, 84), 8, MUTED, "center")
        if self.choice in ("endless", "arena_map") and self.suspension_notice:
            text(self.screen, self.suspension_notice, (WIDTH // 2, 38), 8, ORANGE, "center")
        if self.choice == "command_route":
            text(self.screen, self.ending_count_label, (WIDTH // 2, 75), 9, CYAN, "center")
        elif self.choice == "power":
            route = {"lights": "ILUMINACAO", "lift": "ELEVADOR", None: "DESLIGADO"}[self.level.power]
            text(self.screen, f"CIRCUITO ATUAL  {route}", (WIDTH // 2, 75), 9, MUTED, "center")
        elif self.choice == "reward":
            text(self.screen, f"VIDA {self.health}  |  CARTUCHOS {self.shells}", (WIDTH // 2, 75), 9, MUTED, "center")
        elif self.choice == "endless":
            recovered = self.arena_run.history and self.arena_run.history[-1] == (self.wave, RISK_CACHE_LABEL)
            label = f"{self.score} PONTOS"
            if recovered:
                label += f"  |  RESERVA RECEBIDA (+{RISK_CACHE_POINTS} PTS)"
            text(self.screen, label, (WIDTH // 2, 73), 9, PULSE if recovered else MUTED, "center")
            self.draw_pinned_contract(87, extracting=True)
        elif self.choice == "loadout":
            text(self.screen, f"SELECIONADA  {self.loadout.upper()}", (WIDTH // 2, 75), 9, MUTED, "center")
        elif self.choice == "new_campaign":
            text(self.screen, "VOCE JA TEM UM CHECKPOINT SALVO", (WIDTH // 2, 75), 9, ORANGE, "center")
        elif self.choice == "mod" and self.mode == "arena":
            text(self.screen, "O MOD SUBSTITUI APENAS O DA MESMA ARMA",
                 (WIDTH // 2, 75), 9, MUTED, "center")
        accent = VIOLET if self.choice == "mod" else CYAN
        cursor = self.virtual_mouse()
        for index, (label, detail) in enumerate(self.choice_options()):
            rect = self.choice_rect(index)
            crate = self.choice == "reward" and self.reward_offers[index] == "sentinel_crate"
            tradeoff = self.choice == "reward" and self.reward_offers[index] in ARENA_TRADEOFFS
            risk = self.choice == "endless" and label == "ROTA DE RISCO"
            row_accent = ORANGE if tradeoff or risk else VIOLET if crate else accent
            d.rect(self.screen, (31, 48, 57) if rect.collidepoint(cursor) else (18, 30, 39), rect)
            d.rect(self.screen, row_accent, (rect.x, rect.y, 2, rect.h))
            title_y = 3 if self.choice == "endless" else 5
            text(self.screen, f"[{index + 1}] {label}", (rect.x + 13, rect.y + title_y), 11, row_accent)
            if self.choice == "mod" and self.mode == "arena":
                mod = MODS[self.arena_mod_offers[index]]
                active = self.weapon_mod(mod.weapon)
                if active:
                    text(self.screen, "ATUAL: " + MODS[active].name, (rect.right - 10, rect.y + 7),
                         8, MUTED, "right")
            if self.choice == "arena_map":
                waves, points = self.arena_records[index]
                record = f"{waves} ONDAS | {points} PTS" if waves or points else "SEM RECORDE"
                text(self.screen, record, (rect.right - 13, rect.y + 7), 8, MUTED, "right")
            if crate:
                rewards = self.arena_crate_rewards()
                if len(rewards) == 1:
                    detail = f"Receba {WEAPONS[rewards[0]]['name']} para esta incursão."
            detail_y = 16 if self.choice == "endless" else 21
            text(self.screen, detail, (rect.x + 13, rect.y + detail_y), 8, PAPER)
        if self.choice == "endless" and self.arena_crate_rewards():
            text(self.screen, "CAIXA DA SENTINELA DISPONÍVEL AO CONTINUAR",
                 (WIDTH // 2, 219), 8, VIOLET, "center")
        elif self.choice == "reward" and self.arena_run.bet_outcome is not None:
            label = f"APOSTA CUMPRIDA · +{BET_POINTS} PTS" if self.arena_run.bet_outcome else "APOSTA NÃO CUMPRIDA"
            text(self.screen, label, (WIDTH // 2, 219), 8, PULSE, "center")
        if self.choice in ("endless", "reward"):
            next_extraction = (self.waves_cleared // EXTRACTION_INTERVAL + 1) * EXTRACTION_INTERVAL
            next_label = f"PRÓXIMA EXTRAÇÃO NA ONDA {next_extraction}"
            if self.arena_run.risk_end is not None:
                next_label = f"ROTA DE RISCO ATÉ A ONDA {self.arena_run.risk_end} | INIMIGOS +25% VIDA"
            text(self.screen, next_label, (WIDTH // 2, 231), 9, MUTED, "center")
            next_wave = self.waves_cleared + 1
            alert = self.level.wave_plan(next_wave).alert
            if isinstance(self.level, SwitchingArena) and next_wave % len(WAVE_SIZES) == 1:
                alert = self.level.layout_hint(next_wave)
            text(self.screen, f"PROXIMA ONDA | {alert}", (WIDTH // 2, 247), 9, ORANGE, "center")
        elif self.choice == "arena_map":
            self.menu_button("[C] CONTRATOS DA INCURSÃO", INC_CONTRACTS_BUTTON, CYAN)
            text(self.screen, "[ESC] VOLTAR", (WIDTH // 2, 253), 8, MUTED, "center")
        elif self.mode != "arena" or self.choice == "mod":
            y = 249 if self.choice == "loadout" else 231
            text(self.screen, "[ESC] VOLTAR", (WIDTH // 2, y), 9, MUTED, "center")

    def draw_pinned_contract(self, y, *, extracting=False):
        if not self.pinned_contract:
            return
        contract = CONTRACT_BY_KEY[self.pinned_contract]
        run = self.arena_run
        color = CYAN
        if contract.arena != self.selected_arena:
            detail = "ARENA DO CONTRATO · " + ARENA_LEVELS[contract.arena].name
        elif extracting and contract.key in run.earned_medals(self.selected_arena, self.waves_cleared):
            detail, color = "EXTRAIA AGORA PARA CONCLUIR", PULSE
        elif contract.condition == "no_healing" and (run.took_healing_reward or self.wave > contract.waves):
            detail, color = "INDISPONÍVEL NESTA PARTIDA", ORANGE
        else:
            progress = {
                "": "",
                "defense": f"MELHOR DEFESA {run.best_defense}% / 70%",
                "no_healing": "CURA NÃO USADA",
                "core": "MINISSENTINELA EXPOSTA " + ("1/1" if run.killed_exposed_mini else "0/1"),
                "bet": f"APOSTAS VENCIDAS {min(1, run.bets_won)}/1",
                "escort": f"ESCOLTAS {min(1, run.escorts_completed)}/1",
                "mods": f"ARMAS COM MOD {min(2, len(run.mods))}/2",
            }[contract.condition]
            detail = f"ONDAS {min(self.waves_cleared, contract.waves)}/{contract.waves}"
            if progress:
                detail += " · " + progress
        self.art.text(self.screen, f"{contract.name}  |  {detail}", (WIDTH // 2, y), 9, color, "center")

    def draw_incursion_contracts(self):
        self.screen.fill(INK)
        text = self.art.text
        text(self.screen, "CONTRATOS DA INCURSÃO", (WIDTH // 2, 18), 19, PAPER, "center")
        board = self.incursion_board
        text(self.screen, "1–6 / CLIQUE PARA FIXAR OU SOLTAR", (42, 38), 8, MUTED)
        for index, (key, rect) in enumerate(zip(board.active, INC_CONTRACT_ROWS)):
            contract = CONTRACT_BY_KEY[key]
            y = rect.y
            complete = key in board.completed
            pinned = key == self.pinned_contract
            self.screen.fill((24, 42, 49), rect)
            if pinned:
                pygame.draw.rect(self.screen, VIOLET, rect, 1)
            text(self.screen, f"[{index + 1}] {contract.name}", (51, y + 2), 9, PULSE if complete else CYAN)
            text(self.screen, contract.goal, (51, y + 13), 8, PAPER)
            text(self.screen, ARENA_LEVELS[contract.arena].name, (429, y + 3), 8, MUTED, "right")
            status = "FIXADO" if pinned else "MEDALHA" if complete else "PENDENTE"
            text(self.screen, status, (429, y + 13), 8, VIOLET if pinned else PULSE if complete else MUTED, "right")
        self.menu_button("[ESC] VOLTAR", CONTRACT_BACK, CYAN)
        self.menu_button("[R] RENOVAR", CONTRACT_REFRESH, CYAN if board.can_refresh else MUTED)
        text(self.screen, f"{len(self.incursion_medals)}/{len(INCURSION_CONTRACTS)} MEDALHAS",
             (429, 38), 8, PAPER, "right")
        if self.incursion_board_notice:
            text(self.screen, self.incursion_board_notice, (WIDTH // 2, 251), 8, PAPER, "center")

    def draw_contracts(self):
        self.screen.fill(INK)
        d, text = pygame.draw, self.art.text
        text(self.screen, "CONTRATOS DA CAMPANHA", (WIDTH // 2, 27), 19, PAPER, "center")
        progress = self.contract_progress
        text(self.screen, f"LISTA {progress.board + 1}  |  "
             f"{len(progress.completed)}/{len(progress.active)} CONCLUIDOS", (WIDTH // 2, 57), 9, MUTED, "center")
        for index, key in enumerate(self.active_contracts):
            contract = CONTRACTS[key]
            y = 78 + index * 41
            done = key in progress.completed
            color = PULSE if done else VIOLET
            d.rect(self.screen, (25, 36, 47), (63, y, 354, 36))
            d.rect(self.screen, color, (63, y, 2, 36))
            text(self.screen, contract.name, (75, y + 5), 10, PAPER)
            status = "CONCLUIDO" if done else f"+{contract.points} PTS"
            text(self.screen, status, (405, y + 5), 8, color, "right")
            text(self.screen, contract.goal, (75, y + 21), 8, MUTED)
        if self.contract_notice:
            text(self.screen, self.contract_notice, (WIDTH // 2, 204), 8, ORANGE, "center")
        elif self.can_refresh_contracts:
            text(self.screen, "ATUALIZE PARA SORTEAR NOVOS CONTRATOS", (WIDTH // 2, 204), 8, PULSE, "center")
        else:
            text(self.screen, "CONCLUA OS TRES CONTRATOS PARA ATUALIZAR",
                 (WIDTH // 2, 204), 8, MUTED, "center")
        self.menu_button("[ESC] VOLTAR", CONTRACT_BACK, (140, 185, 181))
        self.menu_button("[R] ATUALIZAR", CONTRACT_REFRESH, CYAN if self.can_refresh_contracts else (101, 114, 119))

    def open_death_report(self):
        self.state = "death_report"
        self.death_page = 0

    def death_events(self):
        return [event for event in reversed(self.recent_events) if self.elapsed - event[0] <= 5]

    def move_death_page(self, step):
        last = max(0, (len(self.death_events()) - 1) // 6)
        self.death_page = max(0, min(last, self.death_page + step))

    def draw_death_timeline(self):
        text = self.art.text
        events = self.death_events()
        self.screen.fill(INK, DEATH_STRIP)
        text(self.screen, "[H] ÚLTIMOS 5 s", (22, 4), 10, PAPER)
        text(self.screen, "DANO", (22, 18), 8, ORANGE)
        text(self.screen, "DASH", (59, 18), 8, CYAN)
        left, right = 142, WIDTH - 30
        pygame.draw.line(self.screen, MUTED, (left, 16), (right, 16))
        for t, _, damage, _ in events:
            x = right - round((self.elapsed - t) * (right - left) / 5)
            y = 12 if damage else 20
            pygame.draw.circle(self.screen, ORANGE if damage else CYAN, (x, y), 2)
        text(self.screen, "−5 s", (left, 20), 8, MUTED)
        text(self.screen, "0 s", (right, 20), 8, MUTED, "right")

    def draw_death_report(self):
        self.screen.fill(INK)
        text = self.art.text
        self.draw_death_timeline()
        events = self.death_events()
        text(self.screen, "RESUMO DA DERROTA", (34, 45), 17, PAPER)
        if not events:
            text(self.screen, "Nenhum golpe ou dash nos últimos cinco segundos.", (34, 100), 10, MUTED)
        for i, (t, label, damage, direction) in enumerate(events[self.death_page * 6:self.death_page * 6 + 6]):
            y = 80 + i * 20
            text(self.screen, f"{self.elapsed - t:.1f} s antes", (34, y), 10, MUTED)
            text(self.screen, label, (119, y), 10, ORANGE if damage else CYAN)
            text(self.screen, direction, (329, y), 10, PAPER)
            if damage:
                text(self.screen, f"−{damage} PV", (449, y), 10, ORANGE, "right")
        if len(events) > 6:
            self.menu_button("<", REPORT_PREVIOUS, CYAN)
            self.menu_button(">", REPORT_NEXT, CYAN)
        self.menu_button("[ESC] VOLTAR", DEATH_BACK, CYAN)

    def draw_overlay(self):
        layer = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        layer.fill((7, 12, 20, 220))
        self.screen.blit(layer, (0, 0))
        if self.state == "choice":
            self.draw_choice()
            return
        if self.state == "exit_confirm":
            self.draw_exit_confirmation()
            return
        text = self.art.text
        next_stage = self.mode == "campaign" and self.stage < len(NEXT_CHECKPOINT) and self.state == "win"
        can_retry = (self.state == "dead" and self.mode == "campaign"
                     and self.stage > 0 and self.checkpoint is not None)
        if self.state == "pause":
            title, color, button = "PAUSA", PAPER, "CONTINUAR  >"
        elif self.state == "win":
            title = ("SETOR SOB CONTROLE", "EXTRACAO CONCLUIDA", "CARGA ENTREGUE",
                     "PATIO LIBERADO", "TRIAGEM CONCLUIDA", "RETORNO CONCLUIDO",
                     "CENTRAL LIBERADA", "CAMPANHA CONCLUÍDA")[self.stage]
            color = CYAN
            if next_stage:
                button = f"{CAMPAIGN_LEVELS[self.stage + 1].name}  >"
            elif self.mode == "campaign":
                button = "VOLTAR AO MENU  >"
            elif self.mode == "bench":
                title, button = "TREINO CONCLUÍDO", "REPETIR  >"
            elif self.mode == "stage":
                title, button = "FASE CONCLUIDA", "VOLTAR AS FASES  >"
            elif self.mode == "arena":
                title, button = "EXTRACAO CONCLUIDA", "[ENTER] NOVA INCURSÃO"
            else:
                button = "JOGAR NOVAMENTE  >"
        else:
            title = "TEMPO ESGOTADO" if self.escape_time == 0 else "SINAL PERDIDO"
            if self.terminal_defense is not None and self.terminal_defense.integrity == 0:
                title = "TERMINAL DESTRUÍDO"
            color = ORANGE
            button = "RETOMAR CHECKPOINT  >" if can_retry else "TENTAR NOVAMENTE  >"
            if self.mode == "arena":
                button = "[ENTER] NOVA INCURSÃO"
        text(self.screen, "OVERSHOOT / " + self.level.name, (WIDTH // 2, 37), 10, MUTED, "center")
        text(self.screen, title, (WIDTH // 2, 64), 24, color, "center")
        if self.mode == "arena":
            waves, points = self.best_run
            text(self.screen, f"RECORDE  {waves} ONDAS  |  {points} PTS",
                 (WIDTH // 2, 100), 9, MUTED, "center")
            status = f"{self.waves_cleared} ONDAS  |  {self.kills} BAIXAS"
        else:
            status = f"{self.kills:02d}/{self.level.total_enemies} BAIXAS"
        if self.state == "win" and isinstance(self.level, CommandLevel) and self.level.route is not None:
            label = COMMAND_ENDING_TITLES[self.level.route] + "  |  " + self.ending_count_label
            if self.ending_write_failed:
                label = "FALHA AO SALVAR O FINAL"
            text(self.screen, label, (WIDTH // 2, 94), 9, ORANGE if self.ending_write_failed else CYAN, "center")
            text(self.screen, COMMAND_ENDINGS[self.level.route], (WIDTH // 2, 107), 10, PULSE, "center")
        if can_retry:
            text(self.screen, CHECKPOINT_LABELS[self.checkpoint.point],
                 (WIDTH // 2, 100), 9, PULSE, "center")
        if self.state == "win" and self.stage and self.escape_time is not None:
            text(self.screen, f"{self.escape_time:.1f} s DE SOBRA",
                 (WIDTH // 2, 100), 10, PULSE, "center")
        minutes, seconds = divmod(int(self.elapsed), 60)
        if self.training_comparison:
            status_line = f"{status}   {self.score:05d} PONTOS"
        else:
            duration = format_duration(round(self.elapsed * 100)) if self.mode == "stage" else f"{minutes:02d}:{seconds:02d}"
            status_line = f"{status}   {duration}   {self.score:05d} PONTOS"
        text(self.screen, status_line, (WIDTH // 2, 125), 10, PAPER, "center")
        if self.state == "pause" and self.mode == "arena":
            self.draw_pinned_contract(140)
        if self.state == "dead":
            self.draw_death_timeline()
        self.menu_button(button)
        if self.state == "pause":
            label = {"stage": "VOLTAR AS FASES", "arena": "VOLTAR AS ARENAS"}.get(self.mode, "VOLTAR AO MENU")
            if self.mode == "bench" and self.bench_origin == "stage_menu":
                label = "VOLTAR AS FASES"
            self.menu_button("[O] CONFIGURAÇÕES", PAUSE_SETTINGS, CYAN)
            self.menu_button(label, PAUSE_BACK_BUTTON, (140, 185, 181))
            text(self.screen, "ESC / ENTER CONTINUAR     BACKSPACE / DELETE VOLTAR",
                 (WIDTH // 2, 236), 9, MUTED, "center")
        else:
            detail = f"PRECISAO {self.accuracy}%"
            if self.training_comparison:
                current, previous = self.training_comparison
                text(self.screen, f"ATUAL · {current.summary()}", (WIDTH // 2, 190), 9, PAPER, "center")
                detail = f"ANTERIOR · {previous.summary()}" if previous else "PRIMEIRA TENTATIVA NESTE ENCONTRO"
            elif self.stage_time_notice:
                detail += "   |   " + self.stage_time_notice
                delta = self.stage_time_delta
                if delta is not None:
                    change = "EMPATOU COM O RECORDE"
                    if delta:
                        seconds = f"{abs(delta) / 100:.2f}".replace(".", ",")
                        change = seconds + (" s MAIS RÁPIDO" if delta < 0 else " s MAIS LENTO")
                    text(self.screen, change, (WIDTH // 2, 215), 9, PULSE if delta < 0 else MUTED, "center")
            elif self.mode == "campaign":
                detail += f"   |   {len(self.completed_contracts)} CONTRATOS CONCLUIDOS"
            arena = self.mode == "arena"
            text(self.screen, detail, (WIDTH // 2, 191 if arena else 202), 9, MUTED, "center")
            if arena:
                self.menu_button("[V] REVANCHE · MESMAS ONDAS", ARENA_REMATCH_BUTTON, VIOLET)
                self.menu_button("[B] FICHA DA INCURSÃO", ARENA_REPORT_BUTTON, CYAN)
                medals = len(self.arena_run.new_medals)
                if self.arena_run.medal_save_failed:
                    text(self.screen, "FALHA AO SALVAR MEDALHAS", (WIDTH // 2, 143), 9, ORANGE, "center")
                elif medals:
                    text(self.screen, f"+{medals} MEDALHA" + ("S" if medals > 1 else ""),
                         (WIDTH // 2, 143), 9, PULSE, "center")
            shortcut = "R RETOMAR CHECKPOINT" if can_retry else "R REINICIAR"
            if arena:
                shortcut = "R NOVA INCURSÃO"
            elif self.mode == "bench":
                shortcut += "   F ENCONTROS"
            back = {"stage": "FASES", "arena": "ARENAS"}.get(self.mode, "MENU")
            text(self.screen, f"{shortcut}   ESC {back}", (WIDTH // 2, 241 if arena else 228), 9, MUTED, "center")

    def draw_exit_confirmation(self):
        text = self.art.text
        title = "FECHAR O JOGO?" if self.exit_closes_window else "SAIR DA PARTIDA?"
        if self.mode == "arena":
            detail = "A incursão atual será encerrada."
        elif self.mode == "campaign" and self.checkpoint:
            detail = "A campanha volta ao último checkpoint."
        else:
            detail = "O progresso desta partida será perdido."
        text(self.screen, title, (WIDTH // 2, 68), 23, PAPER, "center")
        text(self.screen, detail, (WIDTH // 2, 108), 11, PAPER, "center")
        self.menu_button("[ESC] CANCELAR", EXIT_CANCEL_BUTTON, CYAN)
        self.menu_button("[S] SAIR", EXIT_CONFIRM_BUTTON, ORANGE)
        text(self.screen, "ENTER TAMBÉM CANCELA", (WIDTH // 2, 194), 9, MUTED, "center")

    @property
    def report_tabs(self):
        return REMATCH_REPORT_TABS if self.arena_run.previous_attempt else REPORT_TABS

    def open_arena_report(self):
        self.arena_result_state = self.state
        self.arena_report_tab = 2 if self.arena_run.previous_attempt else 0
        self.arena_report_page = 0
        self.open_submenu("arena_report")

    def move_arena_report_page(self, step):
        last = max(0, (len(self.arena_run.history) - 1) // REPORT_PAGE_SIZE)
        self.arena_report_page = max(0, min(last, self.arena_report_page + step))

    def click_arena_report(self, cursor):
        if REPORT_BACK.collidepoint(cursor):
            self.state = self.arena_result_state
            return
        for index, tab in enumerate(self.report_tabs):
            if tab.collidepoint(cursor):
                self.arena_report_tab = index
                return
        if self.arena_report_tab == 1:
            if REPORT_PREVIOUS.collidepoint(cursor):
                self.move_arena_report_page(-1)
            elif REPORT_NEXT.collidepoint(cursor):
                self.move_arena_report_page(1)

    def draw_arena_report(self):
        self.screen.fill(INK)
        text = self.art.text
        text(self.screen, "FICHA DA INCURSÃO", (WIDTH // 2, 17), 20, PAPER, "center")
        text(self.screen, f"{self.level.name}  |  {self.waves_cleared} ONDAS  |  {self.score} PTS",
             (WIDTH // 2, 43), 9, MUTED, "center")
        for index, (name, rect) in enumerate(zip(("[1] COMBATE", "[2] HISTÓRICO", "[3] REVANCHE"), self.report_tabs)):
            self.menu_button(name, rect, CYAN if self.arena_report_tab == index else (113, 137, 140))
        run = self.arena_run
        if self.arena_report_tab == 0:
            text(self.screen, "DANO EFETIVO", (43, 99), 10, CYAN)
            text(self.screen, "ATIVAÇÕES DE MELHORIAS", (252, 99), 10, CYAN)
            weapons = (*STARTER_WEAPONS, *SENTINEL_REWARDS, DISC)
            sources = (*((key, WEAPONS[key]["name"]) for key in weapons), ("overload", "SOBRECARGA"))
            for row, (key, name) in enumerate(sources):
                y = 119 + row * 17
                text(self.screen, name, (43, y), 9, PAPER)
                text(self.screen, str(round(run.damage[key])), (222, y), 9, PAPER, "right")
            selected = [key for key in ARENA_IMPROVEMENTS if key in run.upgrades]
            if not selected:
                text(self.screen, "Nenhuma melhoria escolhida.", (252, 119), 9, MUTED)
            for row, key in enumerate(selected):
                y = 119 + row * 17
                text(self.screen, ARENA_REWARDS[key][0], (252, y), 9, PAPER)
                text(self.screen, str(run.activations[key]), (437, y), 9, PAPER, "right")
            text(self.screen, f"APOSTAS  {run.bets_won} CUMPRIDAS  |  {run.bets_failed} FALHAS"
                 f"  |  ROTAS DE RISCO: {run.risk_blocks}", (WIDTH // 2, 213), 9, MUTED, "center")
        elif self.arena_report_tab == 2:
            previous = run.previous_attempt
            shared = min(self.wave, previous.wave)
            text(self.screen, "ANTERIOR", (303, 95), 10, MUTED, "right")
            text(self.screen, "REVANCHE", (430, 95), 10, CYAN, "right")
            rows = (("Ondas concluídas", previous.cleared, self.waves_cleared),
                    ("Pontuação", previous.score, self.score),
                    (f"Vida ao entrar na onda {shared}", previous.entry_health.get(shared),
                     run.entry_health.get(shared)))
            for index, (label, old, current) in enumerate(rows):
                y = 121 + index * 27
                text(self.screen, label, (43, y), 10, PAPER)
                for x, value in ((303, old), (430, current)):
                    text(self.screen, str(value) if value is not None else "SEM DADO", (x, y), 10, PAPER, "right")
            text(self.screen, "Vida medida no início da última onda alcançada pelas duas tentativas.",
                 (WIDTH // 2, 212), 9, MUTED, "center")
        else:
            history = run.history[::-1]
            first = self.arena_report_page * REPORT_PAGE_SIZE
            if not history:
                text(self.screen, "Nenhuma aquisição após o início.", (43, 108), 9, MUTED)
            for row, (wave, name) in enumerate(history[first:first + REPORT_PAGE_SIZE]):
                y = 98 + row * 21
                pygame.draw.rect(self.screen, (25, 36, 47), (38, y, 404, 18))
                text(self.screen, f"ONDA {wave}", (48, y + 4), 9, CYAN)
                text(self.screen, name, (132, y + 4), 9, PAPER)
            if len(history) > REPORT_PAGE_SIZE:
                pages = (len(history) + REPORT_PAGE_SIZE - 1) // REPORT_PAGE_SIZE
                text(self.screen, f"{self.arena_report_page + 1}/{pages}", (312, 239), 9, MUTED, "right")
                self.menu_button("<", REPORT_PREVIOUS, CYAN)
                self.menu_button(">", REPORT_NEXT, CYAN)
        self.menu_button("[ESC] VOLTAR", REPORT_BACK, (140, 185, 181))

    def render(self):
        if self.state == "death_report":
            self.draw_death_report()
            return
        if self.state == "arena_report":
            self.draw_arena_report()
            return
        if self.state == "settings":
            self.settings_menu.draw(self)
            return
        if self.state == "inventory":
            self.draw_inventory()
            return
        if self.state == "stage_menu":
            self.draw_stage_menu()
            return
        if self.state == "training_menu":
            self.draw_training_menu()
            return
        if self.state == "contracts":
            self.draw_contracts()
            return
        if self.state == "incursion_contracts":
            self.draw_incursion_contracts()
            return
        self.render_world()
        if self.state == "menu":
            self.draw_menu()
        elif self.state == "choice" and self.choice in MENU_CHOICES:
            self.draw_overlay()
        else:
            self.draw_hud()
            if self.state == "play":
                if self.map_held:
                    self.draw_map()
                elif self.settings.minimap and not self.lab_observing:
                    self.draw_minimap()
                if self.settings.show_fps:
                    fps = round(self.clock.get_fps())
                    self.screen.fill(INK, FPS_RECT)
                    self.art.text(self.screen, f"{fps or '--'} FPS",
                                  (FPS_RECT.right - 5, FPS_RECT.top + 3), 8, PAPER, "right")
            if self.state in ("pause", "win", "dead", "choice", "exit_confirm"):
                self.draw_overlay()

    def present(self):
        ww, wh = self.window.get_size()
        scale = min(ww / WIDTH, wh / HEIGHT)
        size = (max(1, int(WIDTH * scale)), max(1, int(HEIGHT * scale)))
        self.viewport = pygame.Rect((ww - size[0]) // 2, (wh - size[1]) // 2, *size)
        self.window.fill((0, 0, 0))
        pygame.transform.scale(self.screen, size, self.window.subsurface(self.viewport))
        pygame.display.flip()

    def run(self):
        try:
            while self.running:
                dt = min(.05, self.clock.tick(FPS) / 1000)
                self.events()
                self.update(dt)
                self.render()
                self.present()
        finally:
            self.close()

    def screenshot(self, path):
        self.render()
        output = pygame.transform.scale(self.screen, (WIDTH * 3, HEIGHT * 3))
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        pygame.image.save(output, str(path))

    def close(self):
        self.capture_mouse(False)
        pygame.quit()
