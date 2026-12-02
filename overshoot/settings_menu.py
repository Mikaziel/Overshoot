"""Painel de configurações, aberto pelo menu principal ou pela pausa."""

import pygame

from .config import CYAN, INK, MUTED, ORANGE, PAPER


SETTINGS_TABS = tuple(pygame.Rect(38 + index * 136, 52, 132, 24) for index in range(3))
SETTINGS_BACK = pygame.Rect(38, 232, 166, 25)
SOUND_MINUS = pygame.Rect(52, 132, 28, 25)
SOUND_PLUS = pygame.Rect(400, 132, 28, 25)
SOUND_LEVEL = pygame.Rect(88, 132, 304, 25)
SOUND_MUTE = pygame.Rect(52, 179, 180, 25)
MINIMAP_TOGGLE = pygame.Rect(52, 141, 252, 28)
CONTROL_COLUMNS = (
    (("Mover", "W A S D"), ("Mirar", "Mouse / ← →"), ("Atirar", "Clique esquerdo"),
     ("Correr", "Shift"), ("Dash", "Espaço"), ("Sobrecarga", "Q"), ("Interagir", "E"),
     ("Mapa tático", "Segurar Tab")),
    (("Trocar arma", "1 / 2 / Roda"), ("Inventário", "I"), ("Equipar no slot", "1 / 2 no inventário"),
     ("Pausar", "Esc"), ("Sair da partida", "Backspace / Delete"), ("Tela cheia", "F11"),
     ("Configurações", "O no menu ou pausa"), ("Silenciar", "M")),
)


class SettingsMenu:
    def __init__(self):
        self.section = 0

    def key(self, game, key):
        if pygame.K_1 <= key <= pygame.K_3:
            self.section = key - pygame.K_1
        elif self.section == 1:
            if key == pygame.K_LEFT:
                self.set_volume(game, game.settings.volume - 10)
            elif key == pygame.K_RIGHT:
                self.set_volume(game, game.settings.volume + 10)
        elif self.section == 2 and key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            game.update_settings(minimap=not game.settings.minimap)

    def click(self, game, cursor):
        for index, rect in enumerate(SETTINGS_TABS):
            if rect.collidepoint(cursor):
                self.section = index
                return
        if SETTINGS_BACK.collidepoint(cursor):
            game.close_settings()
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
        elif self.section == 2 and MINIMAP_TOGGLE.collidepoint(cursor):
            game.update_settings(minimap=not game.settings.minimap)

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
        for index, (label, rect) in enumerate(zip(("CONTROLES", "SONS", "MINIMAPA"), SETTINGS_TABS)):
            accent = CYAN if index == self.section else (113, 137, 140)
            game.menu_button(f"[{index + 1}] {label}", rect, accent)

        pygame.draw.rect(screen, (23, 34, 42), (38, 86, 404, 134))
        if self.section == 0:
            pygame.draw.line(screen, (72, 94, 98), (240, 95), (240, 211))
            for column, rows in enumerate(CONTROL_COLUMNS):
                left = 51 + column * 198
                for index, (action, key) in enumerate(rows):
                    y = 94 + index * 15
                    text(screen, action, (left, y), 9, PAPER)
                    text(screen, key, (left + 181, y), 8, CYAN, "right")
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
            text(screen, "← → AJUSTAR VOLUME", (428, 185), 9, MUTED, "right")
        else:
            text(screen, "Mostra os arredores no canto da tela.", (52, 105), 10, PAPER)
            label = "DESATIVAR MINIMAPA" if game.settings.minimap else "ATIVAR MINIMAPA"
            game.menu_button(f"[ENTER] {label}", MINIMAP_TOGGLE, CYAN)
            text(screen, "Segure Tab para consultar o mapa tático.", (52, 190), 9, MUTED)

        game.menu_button("[ESC] VOLTAR", SETTINGS_BACK, (140, 185, 181))
        if game.settings_write_failed:
            text(screen, "ERRO AO SALVAR CONFIGURAÇÕES", (442, 241), 9, ORANGE, "right")
