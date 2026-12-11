"""Painel de configurações, aberto pelo menu principal ou pela pausa."""

import pygame

from .config import CYAN, INK, MUTED, ORANGE, PAPER
from .settings import DAMAGE_STYLES, SENSITIVITY_MAX, SENSITIVITY_MIN, SENSITIVITY_STEP


SETTINGS_TABS = tuple(pygame.Rect(38 + index * 136, 52, 132, 24) for index in range(3))
SETTINGS_BACK = pygame.Rect(38, 232, 166, 25)
SENSITIVITY_MINUS = pygame.Rect(302, 199, 28, 22)
SENSITIVITY_PLUS = pygame.Rect(400, 199, 28, 22)
SOUND_MINUS = pygame.Rect(52, 132, 28, 25)
SOUND_PLUS = pygame.Rect(400, 132, 28, 25)
SOUND_LEVEL = pygame.Rect(88, 132, 304, 25)
SOUND_MUTE = pygame.Rect(52, 179, 180, 25)
SOUND_DIRECTION = pygame.Rect(246, 179, 182, 25)
INTERFACE_OPTIONS = (
    ("minimap", "Minimapa"),
    ("damage_numbers", "Números de dano"),
    ("damage_style", "Modo de exibição"),
    ("enemy_health", "Barras de vida dos inimigos"),
    ("show_fps", "Contador de FPS"),
    ("weapon_bob", "Balanço ao caminhar"),
    ("flashes", "Clarões de combate"),
    ("stage_timer", "Cronômetro das fases avulsas"),
)
INTERFACE_ROWS = tuple(pygame.Rect(48, 88 + index * 16, 384, 16)
                       for index in range(len(INTERFACE_OPTIONS)))
CONTROL_COLUMNS = (
    (("Mover", "W A S D"), ("Mirar", "Mouse / ← →"), ("Atirar", "Clique esquerdo"),
     ("Correr", "Shift"), ("Dash", "Espaço"), ("Sobrecarga", "Q"), ("Interagir", "E"),
     ("Mapa tático", "Segurar Tab")),
    (("Trocar arma", "1 / 2 / Roda"), ("Inventário", "I"), ("Equipar no slot", "1 / 2 no inventário"),
     ("Pausar", "Esc"), ("Confirmar saída", "Backspace / Delete na pausa"), ("Tela cheia", "F11"),
     ("Configurações", "O no menu ou pausa"), ("Silenciar", "M")),
)


class SettingsMenu:
    def __init__(self):
        self.section = 0
        self.interface_row = 0

    def key(self, game, key):
        if pygame.K_1 <= key <= pygame.K_3:
            self.section = key - pygame.K_1
        elif self.section == 0 and key in (pygame.K_LEFT, pygame.K_RIGHT):
            self.adjust_sensitivity(game, -1 if key == pygame.K_LEFT else 1)
        elif self.section == 1:
            if key == pygame.K_LEFT:
                self.set_volume(game, game.settings.volume - 10)
            elif key == pygame.K_RIGHT:
                self.set_volume(game, game.settings.volume + 10)
            elif key == pygame.K_d:
                game.update_settings(directional_audio=not game.settings.directional_audio)
        elif self.section == 2:
            if key in (pygame.K_UP, pygame.K_DOWN):
                direction = 1 if key == pygame.K_DOWN else -1
                self.interface_row = (self.interface_row + direction) % len(INTERFACE_OPTIONS)
            elif key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.change_interface_option(game)

    def click(self, game, cursor):
        for index, rect in enumerate(SETTINGS_TABS):
            if rect.collidepoint(cursor):
                self.section = index
                return
        if SETTINGS_BACK.collidepoint(cursor):
            game.close_settings()
        elif self.section == 0:
            if SENSITIVITY_MINUS.collidepoint(cursor):
                self.adjust_sensitivity(game, -1)
            elif SENSITIVITY_PLUS.collidepoint(cursor):
                self.adjust_sensitivity(game, 1)
        elif self.section == 1:
            if SOUND_MINUS.collidepoint(cursor):
                self.set_volume(game, game.settings.volume - 10)
            elif SOUND_PLUS.collidepoint(cursor):
                self.set_volume(game, game.settings.volume + 10)
            elif SOUND_LEVEL.collidepoint(cursor):
                segment = int(10 * (cursor[0] - SOUND_LEVEL.x) / SOUND_LEVEL.w)
                self.set_volume(game, (segment + 1) * 10)
            elif SOUND_MUTE.collidepoint(cursor):
                game.toggle_sound()
            elif SOUND_DIRECTION.collidepoint(cursor):
                game.update_settings(directional_audio=not game.settings.directional_audio)
        elif self.section == 2:
            for index, rect in enumerate(INTERFACE_ROWS):
                if rect.collidepoint(cursor):
                    self.interface_row = index
                    self.change_interface_option(game)
                    return

    def change_interface_option(self, game):
        key = INTERFACE_OPTIONS[self.interface_row][0]
        value = getattr(game.settings, key)
        if key == "damage_style":
            value = "total" if value == "hit" else "hit"
        else:
            value = not value
        game.update_settings(**{key: value})

    @staticmethod
    def adjust_sensitivity(game, direction):
        current = game.settings.mouse_sensitivity
        value = max(SENSITIVITY_MIN, min(SENSITIVITY_MAX, current + direction * SENSITIVITY_STEP))
        if value != current:
            game.update_settings(mouse_sensitivity=value)

    @staticmethod
    def set_volume(game, volume):
        volume = max(0, min(100, volume))
        if game.settings.volume != volume:
            game.update_settings(volume=volume)
            game.audio.play("ready")

    def draw(self, game):
        screen, text = game.screen, game.art.text
        screen.fill(INK)
        text(screen, "CONFIGURAÇÕES", (38, 15), 23, PAPER)
        for index, (label, rect) in enumerate(zip(("CONTROLES", "SONS", "INTERFACE"), SETTINGS_TABS)):
            accent = CYAN if index == self.section else (113, 137, 140)
            game.menu_button(f"[{index + 1}] {label}", rect, accent)

        pygame.draw.rect(screen, (23, 34, 42), (38, 86, 404, 140))
        if self.section == 0:
            pygame.draw.line(screen, (72, 94, 98), (240, 93), (240, 193))
            for column, rows in enumerate(CONTROL_COLUMNS):
                left = 51 + column * 198
                for index, (action, key) in enumerate(rows):
                    y = 93 + index * 13
                    text(screen, action, (left, y), 9, PAPER)
                    text(screen, key, (left + 181, y), 8, CYAN, "right")
            pygame.draw.line(screen, (72, 94, 98), (51, 196), (428, 196))
            text(screen, "Sensibilidade do mouse  [← →]", (51, 204), 10, PAPER)
            text(screen, f"{game.settings.mouse_sensitivity}%", (365, 204), 11, CYAN, "center")
            game.menu_button("−", SENSITIVITY_MINUS, CYAN)
            game.menu_button("+", SENSITIVITY_PLUS, CYAN)
        elif self.section == 1:
            text(screen, "VOLUME DOS EFEITOS", (52, 104), 11, PAPER)
            text(screen, f"{game.settings.volume}%", (428, 104), 11, CYAN, "right")
            game.menu_button("−", SOUND_MINUS, (140, 185, 181))
            game.menu_button("+", SOUND_PLUS, (140, 185, 181))
            for index in range(10):
                lit = index * 10 < game.settings.volume
                pygame.draw.rect(screen, CYAN if lit else (56, 72, 79),
                                 (90 + index * 30, 137, 26, 13))
            label = "ATIVAR SOM [M]" if game.audio.muted else "SILENCIAR [M]"
            game.menu_button(label, SOUND_MUTE, CYAN)
            direction = "SIM" if game.settings.directional_audio else "NÃO"
            game.menu_button(f"[D] DIRECIONAL: {direction}", SOUND_DIRECTION, CYAN)
            text(screen, "← → AJUSTAR VOLUME", (428, 211), 8, MUTED, "right")
        else:
            self.draw_interface(game)

        game.menu_button("[ESC] VOLTAR", SETTINGS_BACK, (140, 185, 181))
        if game.settings_write_failed:
            text(screen, "ERRO AO SALVAR CONFIGURAÇÕES", (442, 241), 9, ORANGE, "right")

    def draw_interface(self, game):
        screen, text = game.screen, game.art.text
        for index, ((key, name), rect) in enumerate(zip(INTERFACE_OPTIONS, INTERFACE_ROWS)):
            if index == self.interface_row:
                pygame.draw.rect(screen, (46, 66, 72), rect)
            text(screen, name, (rect.x + 6, rect.y + 4), 10, PAPER)
            value = getattr(game.settings, key)
            label = DAMAGE_STYLES[value] if key == "damage_style" else ("LIGADO" if value else "DESLIGADO")
            button = pygame.Rect(rect.right - 127, rect.y + 1, 123, rect.h - 2)
            game.menu_button(label, button, CYAN if value else (113, 137, 140))
        text(screen, "↑ ↓ SELECIONAR   ENTER ALTERAR", (54, 218), 8, MUTED)
