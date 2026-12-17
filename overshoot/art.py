"""Arte original desenhada em pixels; nenhum arquivo externo é necessário."""

import random

import pygame

from .config import CYAN, DISC, HEIGHT, INK, MAGNETIC, ORANGE, PAPER, PISTOL, PULSE, PULSE_RIFLE, SHOTGUN, VIOLET, WEAPONS, WIDTH


def surface(size):
    return pygame.Surface(size, pygame.SRCALPHA)


class Art:
    def __init__(self):
        self.fonts = {}
        self.wall_columns = {}
        for tile in ("1", "2", "S", "D", "L", "B", "C", "X", "W", "H", "F"):
            texture = self.wall_texture(tile)
            shades = []
            for shade in range(16):
                darkened = texture.copy()
                factor = 40 + int(215 * shade / 15)
                darkened.fill((factor, factor, factor), special_flags=pygame.BLEND_RGB_MULT)
                shades.append([darkened.subsurface((u, 0, 1, 64)).copy() for u in range(64)])
            self.wall_columns[tile] = shades
        self.monsters = {kind: [self.monster(kind, frame) for frame in range(4)]
                         for kind in ("runner", "spitter", "brute", "weaver", "flanker", "amplifier", "saboteur", "digger", "drainer")}
        self.shield_sprites = {front: [self.shield_sprite(frame, front) for frame in range(4)]
                               for front in (False, True)}
        self.sentinel_sprites = {state: self.sentinel_sprite(state) for state in (
            "patrol", "aim_volley", "aim_charge", "charge", "recover", "exposed")}
        self.mini_sentinel_sprites = {state: self.sentinel_sprite(state, compact=True)
                                      for state in self.sentinel_sprites}
        self.scrapper_sprites = {stance: [self.scrapper_sprite(frame, stance) for frame in range(4)]
                                 for stance in ("lifting", "front", "back")}
        self.defense_terminal = self.console(CYAN, "DEFESA")
        self.escort_cell = self.console(ORANGE, "CÉLULA")
        self.magnetic_charge = surface((24, 24))
        pygame.draw.circle(self.magnetic_charge, INK, (12, 12), 11)
        pygame.draw.circle(self.magnetic_charge, VIOLET, (12, 12), 8, 3)
        pygame.draw.rect(self.magnetic_charge, PAPER, (10, 10, 4, 4))
        self.pickups = {kind: self.pickup(kind) for kind in ("health", "shells", "key")}
        self.terminal = self.console(CYAN, "ENERGIA")
        self.machinist_sprites = {state: self.machinist_sprite(state)
                                  for state in ("patrol", "aim_volley", "exposed")}
        self.guardian_sprites = {state: self.guardian_sprite(state)
                                 for state in ("patrol", "aim_pressure", "pressure", "exposed")}
        self.vent_ready = self.console(ORANGE, "VENTILAR")
        self.receiver = self.console(CYAN, "RECEPTOR")
        self.return_clue = self.console(VIOLET, "REGISTRO")
        self.cooling_valve = self.console(CYAN, "VÁLVULA")
        self.burrow_warning = surface((32, 18))
        pygame.draw.ellipse(self.burrow_warning, (95, 41, 28), (0, 0, 32, 18))
        pygame.draw.ellipse(self.burrow_warning, ORANGE, (0, 0, 32, 18), 2)
        pygame.draw.line(self.burrow_warning, PAPER, (16, 4), (16, 12), 2)
        self.rail_switch = self.console(PULSE, "RAMAL")
        self.data_terminal = self.console(VIOLET, "DADOS")
        self.data_drive = surface((32, 24))
        pygame.draw.rect(self.data_drive, INK, (2, 4, 28, 18))
        pygame.draw.rect(self.data_drive, (93, 73, 137), (4, 6, 24, 14))
        pygame.draw.rect(self.data_drive, PULSE, (7, 9, 10, 6))
        pygame.draw.line(self.data_drive, PAPER, (21, 9), (24, 9), 2)
        self.reactor_terminal = self.console(ORANGE, "REATOR")
        self.shortcut_sign = self.console(CYAN, "ATALHO")
        self.mod_station = self.console(VIOLET, "MOD")
        self.web_warning = surface((32, 19))
        pygame.draw.polygon(self.web_warning, (54, 27, 69, 220), ((16, 0), (31, 9), (16, 18), (0, 9)))
        pygame.draw.lines(self.web_warning, VIOLET, True, ((16, 0), (31, 9), (16, 18), (0, 9)), 2)
        pygame.draw.line(self.web_warning, PAPER, (16, 4), (16, 10), 2)
        pygame.draw.rect(self.web_warning, PAPER, (16, 13, 2, 2))
        self.disc = surface((28, 15))
        pygame.draw.ellipse(self.disc, INK, (0, 0, 28, 15))
        pygame.draw.ellipse(self.disc, ORANGE, (1, 1, 26, 13), 3)
        pygame.draw.ellipse(self.disc, PULSE, (9, 5, 10, 5))
        self.weapons = [self.weapon(index) for index in range(len(WEAPONS))]
        self.reward_chest = self.chest()
        self.magnetic_case = self.chest(ORANGE)
        self.background = pygame.Surface((WIDTH, HEIGHT))
        for y in range(HEIGHT):
            if y < HEIGHT * .45:
                t = y / (HEIGHT * .45)
                color = (int(13 + t * 12), int(20 + t * 12), int(28 + t * 10))
            else:
                t = (y - HEIGHT * .45) / (HEIGHT * .55)
                color = (int(21 + t * 17), int(27 + t * 19), int(29 + t * 18))
            pygame.draw.line(self.background, color, (0, y), (WIDTH, y))
        self.emergency_background = self.background.copy()
        self.emergency_background.fill((147, 89, 114), special_flags=pygame.BLEND_RGB_MULT)
        self.projectile = surface((24, 24))
        for radius, color in ((10, (59, 75, 26, 70)), (7, (112, 175, 41)),
                              (4, (199, 244, 92)), (2, (255, 255, 206))):
            pygame.draw.circle(self.projectile, color, (12, 12), radius)
        self.plasma = surface((24, 24))
        pygame.draw.circle(self.plasma, (236, 98, 47, 75), (12, 12), 10)
        pygame.draw.circle(self.plasma, ORANGE, (12, 12), 7)
        pygame.draw.circle(self.plasma, (255, 206, 101), (12, 12), 4)
        pygame.draw.circle(self.plasma, PAPER, (12, 12), 2)
        self.exit_sign = surface((64, 35))
        pygame.draw.rect(self.exit_sign, (13, 37, 37), (0, 0, 64, 35))
        pygame.draw.rect(self.exit_sign, CYAN, (0, 0, 64, 35), 2)
        self.text(self.exit_sign, "SAIDA", (32, 5), 16, CYAN, "center")
        self.text(self.exit_sign, "[ E ]", (32, 23), 10, PAPER, "center")

    def font(self, size):
        if size not in self.fonts:
            path = pygame.font.match_font("menlo,dejavusansmono,consolas,courier")
            self.fonts[size] = pygame.font.Font(path, size)
        return self.fonts[size]

    def text(self, target, text, pos, size=12, color=PAPER, align="left", shadow=False):
        image = self.font(size).render(str(text), False, color)
        rect = image.get_rect()
        if align == "center":
            rect.midtop = pos
        elif align == "right":
            rect.topright = pos
        else:
            rect.topleft = pos
        if shadow:
            shade = self.font(size).render(str(text), False, INK)
            target.blit(shade, rect.move(1, 1))
        target.blit(image, rect)
        return rect

    def wall_texture(self, tile):
        rng = random.Random(17 + ord(tile))
        image = pygame.Surface((64, 64))
        if tile == "H":
            image.fill((47, 69, 78))
            pygame.draw.rect(image, (84, 113, 114), (2, 3, 60, 4))
            for x in range(5, 63, 8):
                pygame.draw.line(image, (36, 53, 62), (x, 7), (x, 55), 3)
                pygame.draw.line(image, (93, 123, 121), (x + 2, 7), (x + 2, 55))
            pygame.draw.rect(image, (29, 43, 52), (0, 56, 64, 8))
            pygame.draw.rect(image, (131, 87, 57), (0, 54, 64, 2))
            for x in (3, 57):
                for y in (4, 58):
                    pygame.draw.rect(image, (175, 143, 76), (x, y, 4, 3))
            pygame.draw.rect(image, (31, 48, 58), (17, 19, 30, 17))
            pygame.draw.rect(image, (113, 145, 137), (17, 19, 30, 17), 1)
            self.text(image, "CARGA", (32, 23), 8, (214, 211, 154), "center")
            return image
        if tile == "W":
            image.fill((27, 37, 42))
            pygame.draw.rect(image, (52, 90, 91), (2, 2, 60, 47))
            pygame.draw.rect(image, (103, 155, 148), (2, 2, 60, 2))
            for x in (4, 12, 22, 32, 42, 52, 59):
                pygame.draw.line(image, (34, 63, 66), (x, 5), (x, 46), 2)
                pygame.draw.line(image, (82, 126, 120), (x + 1, 5), (x + 1, 46))
            pygame.draw.rect(image, (22, 40, 43), (11, 17, 42, 18))
            pygame.draw.rect(image, (123, 165, 149), (11, 17, 42, 18), 1)
            self.text(image, "CARGA", (32, 20), 12, (220, 226, 174), "center")
            pygame.draw.rect(image, (160, 101, 47), (2, 48, 60, 6))
            for x in range(4, 62, 9):
                pygame.draw.line(image, (234, 173, 82), (x, 49), (x - 3, 53), 2)
            for x in (14, 50):
                pygame.draw.circle(image, (15, 22, 25), (x, 57), 6)
                pygame.draw.circle(image, (63, 80, 82), (x, 57), 3)
            pygame.draw.rect(image, (82, 98, 94), (26, 55, 12, 3))
            return image
        if tile == "F":
            image.fill((29, 56, 65))
            for y in (3, 16, 46, 60):
                pygame.draw.line(image, (78, 145, 143), (3, y), (61, y), 2)
            pygame.draw.rect(image, CYAN, (6, 20, 52, 24), 1)
            self.text(image, "INUNDADO", (32, 27), 9, CYAN, "center")
            return image
        if tile == "B":
            image.fill((44, 23, 56))
            for x in range(-64, 106, 11):
                pygame.draw.line(image, (110, 58, 138), (x, 0), (x + 45, 63), 3)
                pygame.draw.line(image, (154, 81, 179), (x + 35, 0), (x, 63), 2)
            pygame.draw.rect(image, (199, 120, 248), (0, 0, 64, 64), 2)
            return image
        base = (63, 78, 83) if tile in ("1", "S") else (94, 66, 55)
        if tile == "D":
            base = (69, 42, 46)
        for y in range(64):
            for x in range(64):
                n = rng.randrange(-8, 9)
                image.set_at((x, y), tuple(max(0, min(255, c + n)) for c in base))
        for x in (0, 31, 63):
            pygame.draw.line(image, (20, 29, 34), (x, 0), (x, 64), 2)
            pygame.draw.line(image, (98, 108, 105), (x + 2, 1), (x + 2, 62))
        for y in (0, 47, 63):
            pygame.draw.line(image, (23, 29, 32), (0, y), (64, y), 2)
        pygame.draw.rect(image, (35, 45, 49), (6, 8, 21, 29))
        pygame.draw.line(image, (111, 125, 120), (6, 8), (26, 8))
        for y in range(12, 34, 4):
            pygame.draw.line(image, (17, 25, 30), (9, y), (24, y))
        for x in (4, 28, 36, 59):
            for y in (4, 43, 59):
                pygame.draw.rect(image, (20, 28, 31), (x, y, 2, 2))
                image.set_at((x, y), (133, 139, 125))
        pygame.draw.rect(image, (141, 71, 44), (3, 49, 58, 5))
        pygame.draw.line(image, (212, 119, 62), (3, 49), (61, 49))
        if tile == "2":
            pygame.draw.rect(image, (49, 48, 43), (7, 8, 50, 31))
            for x in range(-20, 70, 14):
                pygame.draw.polygon(image, (169, 121, 56), ((x, 9), (x + 7, 9),
                                    (x + 35, 38), (x + 28, 38)))
            pygame.draw.rect(image, (32, 35, 35), (6, 7, 52, 33), 2)
        if tile == "C":
            pygame.draw.rect(image, (45, 38, 35), (6, 7, 52, 46))
            pygame.draw.rect(image, (247, 177, 89), (6, 7, 52, 46), 2)
            for x in (12, 50):
                pygame.draw.line(image, (248, 186, 98), (x, 13), (x, 47), 3)
            for y in (15, 22):
                pygame.draw.polygon(image, (230, 141, 66), ((22, y), (32, y + 6),
                                    (42, y), (42, y + 3), (32, y + 9), (22, y + 3)))
            self.text(image, "PILAR", (32, 36), 9, (249, 209, 132), "center")
        if tile == "S":
            for y in range(17, 38, 5):
                pygame.draw.line(image, (159, 109, 68), (43, y), (38, y + 6))
        if tile in ("D", "L", "X"):
            pygame.draw.rect(image, (25, 30, 35), (6, 5, 52, 53))
            for x in range(10, 57, 8):
                pygame.draw.line(image, (108, 61, 61), (x, 7), (x, 56), 3)
            pygame.draw.rect(image, (214, 75, 62), (10, 20, 44, 21), 2)
            title = {"D": "LOCK", "L": "LIFT", "X": "SELADO"}[tile]
            self.text(image, title, (32, 24), 12, (255, 144, 91), "center")
        return image

    def sentinel_sprite(self, state, *, compact=False):
        image = surface((76, 84))
        d = pygame.draw
        outline = (16, 21, 27)
        steel, edge, shade = (89, 111, 122), (147, 177, 174), (47, 57, 69)
        if compact:
            steel, edge, shade = (59, 129, 128), (139, 206, 191), (33, 65, 76)
        exposed = state == "exposed"
        warning = state in ("aim_charge", "charge", "aim_volley")
        light = PULSE if exposed else (ORANGE if warning else VIOLET)
        lean = 4 if state == "charge" else 0
        d.ellipse(image, (10, 13, 19, 135), (11, 73, 54, 8))
        for side in (-1, 1):
            mid = 38 + side * 14
            foot = mid + side * (6 + lean)
            d.line(image, outline, (mid, 54), (foot, 75), 12)
            d.line(image, steel, (mid, 55), (foot, 74), 7)
            d.line(image, edge, (mid - 2, 59), (foot - 2, 71), 2)
            d.rect(image, outline, (foot - 7, 72, 14, 7))
            d.rect(image, shade, (foot - 5, 72, 11, 3))
            d.rect(image, light, (foot - 3, 73, 5, 2))
        d.polygon(image, outline, ((13, 25), (24, 17), (52, 17), (63, 25), (59, 52),
                                   (49, 65), (27, 65), (17, 52)))
        d.polygon(image, steel, ((17, 27), (26, 21), (50, 21), (59, 27), (55, 50),
                                 (47, 61), (29, 61), (21, 50)))
        d.polygon(image, shade, ((20, 44), (56, 44), (53, 53), (47, 61), (29, 61), (23, 53)))
        d.lines(image, edge, False, ((18, 28), (27, 22), (49, 22), (58, 28)), 2)
        for side in (-1, 1):
            x = 38 + side * 27
            d.polygon(image, outline, ((x - 7, 24), (x + 7, 24), (x + 10, 33),
                                       (x + 8, 49), (x - 8, 49), (x - 10, 33)))
            d.rect(image, shade, (x - 6, 27, 12, 18))
            d.rect(image, edge, (x - 5, 27, 10, 3))
            d.rect(image, outline, (x - 4, 39, 8, 5))
            if state == "aim_volley":
                d.rect(image, ORANGE, (x - 3, 39, 6, 4))
        d.rect(image, outline, (25, 9, 26, 16))
        d.rect(image, steel, (27, 11, 22, 11))
        d.rect(image, edge, (28, 11, 20, 2))
        d.rect(image, outline, (30, 16, 16, 4))
        d.rect(image, light, (32, 17, 12, 2))
        if exposed:
            d.circle(image, outline, (38, 41), 13)
            d.circle(image, (39, 120, 114), (38, 41), 10)
            d.circle(image, PULSE, (38, 41), 7)
            d.circle(image, PAPER, (38, 41), 3)
            d.line(image, PULSE, (35, 40), (27, 33))
            d.line(image, PULSE, (41, 43), (49, 52))
        else:
            d.polygon(image, outline, ((23, 30), (53, 30), (52, 46), (46, 53), (30, 53), (24, 46)))
            d.polygon(image, (71, 79, 92), ((26, 33), (50, 33), (49, 45), (45, 50), (31, 50), (27, 45)))
            d.line(image, edge, (26, 33), (50, 33), 2)
            for y in (39, 44):
                d.rect(image, light, (33, y, 10, 2))
        return image

    def machinist_sprite(self, state):
        image = self.sentinel_sprite(state)
        width, height = image.get_size()
        pygame.draw.rect(image, INK, (width // 4, height // 4, width // 2, 10))
        color = PULSE if state == "exposed" else ORANGE
        for x in range(width // 4 + 4, width * 3 // 4 - 2, 7):
            pygame.draw.rect(image, color, (x, height // 4 + 2, 3, 6))
        return image

    def guardian_sprite(self, state):
        pattern = "aim_volley" if state in ("aim_pressure", "pressure") else state
        image = self.sentinel_sprite(pattern, compact=True)
        for x in (17, 53):
            pygame.draw.rect(image, INK, (x - 3, 9, 10, 43))
            pygame.draw.rect(image, (49, 110, 124), (x - 1, 11, 6, 38))
            color = ORANGE if state in ("aim_pressure", "pressure") else CYAN
            pygame.draw.rect(image, color, (x, 16, 4, 12))
        return image

    def scrapper_sprite(self, frame, stance):
        image = surface((48, 64))
        d = pygame.draw
        rust, steel, edge = (148, 73, 43), (83, 95, 103), (188, 160, 119)
        stride = (0, 2, 0, -2)[frame]
        for x, step in ((12, stride), (31, -stride)):
            d.rect(image, INK, (x, 39, 9, 21 + step))
            d.rect(image, steel, (x + 2, 43, 5, 13 + step))
            d.rect(image, rust, (x - 3, 57 + step, 13, 5))
        crouch = 5 if stance == "lifting" else 0
        d.polygon(image, rust, ((4, 21 + crouch), (29, 14 + crouch), (41, 24 + crouch),
                                (35, 46), (12, 48), (4, 38)))
        d.rect(image, INK, (16, 9 + crouch, 18, 13))
        d.rect(image, edge, (14, 7 + crouch, 22, 6))
        d.rect(image, ORANGE, (20, 16 + crouch, 12, 3))
        if stance == "back":
            d.rect(image, INK, (16, 25, 17, 16))
            for y in (27, 32, 37):
                d.rect(image, ORANGE, (19, y, 11, 2))
        else:
            y = 38 - frame * 2 if stance == "lifting" else 17
            d.polygon(image, INK, ((3, y + 3), (34, y), (42, y + 7), (36, y + 24), (4, y + 26)))
            d.polygon(image, steel, ((6, y + 5), (33, y + 3), (38, y + 8), (33, y + 21), (7, y + 23)))
            d.line(image, edge, (7, y + 8), (32, y + 5), 2)
            for x in (10, 30):
                d.rect(image, ORANGE, (x, y + 13, 3, 3))
        return image

    def shield_sprite(self, frame, front):
        image = self.monster("flanker", frame)
        draw = pygame.draw
        if front:
            draw.polygon(image, INK, ((5, 22), (40, 22), (40, 47), (23, 56), (5, 47)))
            draw.polygon(image, (56, 94, 106), ((8, 25), (37, 25), (37, 45), (23, 52), (8, 45)))
            draw.lines(image, CYAN, False, ((8, 44), (8, 25), (37, 25)), 2)
            draw.rect(image, PAPER, (19, 31, 8, 3))
        else:
            draw.rect(image, CYAN, (4, 26, 4, 20))
            draw.rect(image, ORANGE, (21, 32, 8, 9))
        return image

    def monster(self, kind, frame):
        image = surface((48, 64))
        draw = pygame.draw
        step = (0, 2, 0, -2)[frame]
        outline = (23, 20, 25)
        if kind == "runner":
            skin, light, dark = (156, 65, 57), (207, 108, 76), (94, 41, 44)
            # Pernas e garras.
            draw.polygon(image, outline, ((15, 39), (23, 40), (21, 59 + step),
                                         (8, 61 + step), (12, 54 + step)))
            draw.polygon(image, dark, ((17, 40), (21, 42), (18, 56 + step), (11, 58 + step)))
            draw.polygon(image, outline, ((25, 40), (33, 38), (36, 56 - step),
                                         (42, 61 - step), (28, 61 - step)))
            draw.polygon(image, skin, ((27, 42), (31, 42), (33, 56 - step), (30, 57 - step)))
            draw.polygon(image, outline, ((13, 22), (32, 20), (37, 35), (29, 47), (16, 45), (11, 32)))
            draw.polygon(image, skin, ((15, 24), (30, 23), (33, 34), (26, 44), (19, 41)))
            draw.polygon(image, light, ((16, 25), (24, 26), (21, 36), (17, 32)))
            for side in (-1, 1):
                x = 23 + side * 14
                draw.polygon(image, outline, ((x, 24), (x + side * 6, 30),
                                             (x + side * 4, 44), (x - side * 4, 39)))
                draw.line(image, skin, (x, 28), (x + side * 2, 39), 4)
                for offset in range(3):
                    draw.line(image, (223, 202, 149), (x + offset - 1, 40),
                              (x + side * 2 + offset - 1, 46))
            draw.polygon(image, (201, 174, 128), ((15, 15), (9, 2), (19, 9), (29, 9), (39, 2), (34, 19)))
            draw.polygon(image, outline, ((14, 10), (32, 10), (35, 20), (29, 27), (17, 25), (12, 19)))
            draw.polygon(image, light, ((16, 11), (29, 11), (32, 20), (26, 24), (18, 22)))
            draw.rect(image, outline, (17, 15, 6, 4))
            draw.rect(image, outline, (26, 15, 6, 4))
            draw.rect(image, (255, 221, 95), (18, 16, 4, 2))
            draw.rect(image, (255, 221, 95), (27, 16, 4, 2))
            draw.rect(image, (65, 25, 31), (21, 21, 7, 3))
            for x in (22, 25):
                draw.rect(image, (238, 214, 164), (x, 21, 2, 2))
        elif kind == "spitter":
            draw.ellipse(image, outline, (5, 15, 38, 42))
            draw.ellipse(image, (87, 112, 60), (8, 17, 32, 37))
            draw.ellipse(image, (124, 151, 72), (11, 20, 24, 27))
            for x, y, radius in ((13, 27, 4), (34, 35, 4), (20, 45, 3), (31, 21, 3)):
                draw.circle(image, (169, 181, 79), (x, y), radius)
                draw.circle(image, (75, 89, 50), (x + 1, y + 1), radius - 2)
            for x in (13, 29):
                draw.rect(image, outline, (x - 1, 49, 8, 12))
                draw.rect(image, (103, 124, 63), (x, 50, 5, 9 - abs(step)))
                draw.rect(image, (182, 183, 127), (x - 2, 58 - abs(step), 10, 3))
            draw.polygon(image, outline, ((13, 10), (17, 5), (31, 6), (37, 17), (31, 29), (15, 26), (10, 18)))
            draw.polygon(image, (142, 155, 89), ((15, 11), (19, 8), (29, 9), (33, 17), (29, 26), (17, 23)))
            draw.rect(image, (228, 76, 46), (16, 13, 5, 3))
            draw.rect(image, (228, 76, 46), (27, 13, 5, 3))
            draw.ellipse(image, (31, 43, 30), (17, 17, 15, 12))
            draw.ellipse(image, (184, 220, 87), (21, 22, 8, 6))
            draw.rect(image, (225, 233, 162), (20, 18, 2, 4))
            draw.rect(image, (225, 233, 162), (27, 18, 2, 3))
        elif kind == "flanker":
            steel, edge, shade = (91, 110, 157), (154, 175, 190), (57, 63, 103)
            for x, stride in ((17, step), (31, -step)):
                foot = x + stride
                draw.line(image, outline, (x, 41), (foot, 59), 8)
                draw.line(image, shade, (x, 43), (foot, 58), 4)
                draw.rect(image, outline, (foot - 5, 57, 10, 5))
                draw.rect(image, steel, (foot - 4, 57, 8, 2))
            draw.line(image, outline, (14, 24), (6, 42), 10)
            draw.line(image, steel, (14, 25), (6, 40), 5)
            draw.polygon(image, outline, ((14, 20), (33, 20), (37, 33), (30, 47), (18, 47), (10, 31)))
            draw.polygon(image, steel, ((16, 23), (31, 23), (33, 33), (28, 44), (20, 44), (14, 32)))
            draw.polygon(image, shade, ((15, 32), (32, 32), (28, 43), (21, 43)))
            draw.line(image, edge, (16, 25), (31, 25), 2)
            draw.rect(image, ORANGE, (22, 34, 5, 3))
            draw.line(image, outline, (34, 24), (41, 39), 12)
            draw.line(image, shade, (34, 25), (41, 40), 8)
            draw.rect(image, edge, (36, 33, 9, 3))
            draw.rect(image, ORANGE, (38, 39, 7, 3))
            draw.polygon(image, outline, ((15, 11), (23, 5), (32, 9), (36, 17), (29, 24), (18, 23)))
            draw.polygon(image, steel, ((18, 12), (24, 8), (30, 11), (32, 17), (27, 21), (20, 20)))
            draw.rect(image, outline, (19, 13, 13, 5))
            draw.line(image, (254, 197, 99), (21, 15), (30, 15), 2)
        elif kind == "digger":
            draw.polygon(image, outline, ((5, 49), (14, 21), (24, 9), (35, 21), (44, 49), (24, 58)))
            draw.polygon(image, (123, 72, 55), ((8, 47), (15, 24), (24, 12), (33, 24), (40, 47), (24, 54)))
            draw.lines(image, (186, 122, 74), False, ((11, 41), (24, 24), (37, 41)), 3)
            draw.line(image, ORANGE, (18, 31), (30, 31), 3)
            for x, y in ((12, 46), (34, 46)):
                draw.rect(image, PAPER, (x, y + step, 3, 7))
        elif kind == "saboteur":
            image = self.monster("flanker", frame)
            draw.rect(image, INK, (13, 9, 24, 14))
            draw.rect(image, (144, 87, 44), (15, 11, 20, 10))
            draw.rect(image, ORANGE, (18, 14, 13, 3))
            draw.line(image, PULSE, (11, 42), (4, 53), 3)
            draw.circle(image, CYAN, (4, 53), 3)
        elif kind == "drainer":
            draw.polygon(image, outline, ((7, 39), (8, 18), (21, 9), (36, 14),
                                          (42, 38), (36, 48), (11, 48)))
            draw.polygon(image, (50, 91, 86), ((11, 38), (13, 20), (23, 13), (33, 19),
                                                (38, 37), (35, 43), (13, 43)))
            draw.ellipse(image, INK, (14, 20, 21, 19))
            draw.circle(image, PULSE, (24, 29), 5 + abs(step), 2)
            for x in (13, 24, 34):
                draw.line(image, outline, (x, 43), (x + step, 61), 5)
                draw.line(image, CYAN, (x, 43), (x + step, 58), 1)
        elif kind == "amplifier":
            draw.ellipse(image, outline, (7, 14, 34, 43))
            draw.ellipse(image, (87, 42, 119), (10, 17, 28, 37))
            draw.circle(image, VIOLET, (24, 33), 11 + abs(step), 2)
            draw.circle(image, PAPER, (24, 33), 5)
            for x in (12, 35):
                draw.line(image, VIOLET, (x, 22), (x, 7 - step), 3)
                draw.circle(image, PULSE, (x, 7 - step), 3)
        elif kind == "weaver":
            body, shade = (117, 63, 147), (68, 40, 93)
            for side in (-1, 1):
                for y, spread in ((24, 19), (32, 22), (40, 19)):
                    points = ((24 + side * 8, y), (24 + side * spread, y + 5),
                              (24 + side * (spread - 3), y + 17 + step))
                    draw.lines(image, outline, False, points, 5)
                    draw.lines(image, body, False, points, 2)
            draw.polygon(image, outline, ((24, 3), (36, 17), (39, 39), (27, 57), (16, 54), (9, 36), (13, 16)))
            draw.polygon(image, shade, ((24, 7), (33, 19), (36, 38), (26, 54), (18, 50), (13, 36), (16, 18)))
            draw.polygon(image, body, ((24, 9), (29, 21), (32, 36), (23, 45), (17, 35), (18, 21)))
            draw.rect(image, VIOLET, (16, 24, 16, 7))
            for x in (18, 23, 28):
                draw.rect(image, (255, 220, 209), (x, 25, 3, 3))
            for x in (18, 26):
                draw.line(image, (207, 153, 213), (x, 40), (x + 3, 48), 2)
        else:
            for x in (11, 28):
                draw.rect(image, outline, (x - 2, 39, 13, 24))
                draw.rect(image, (78, 83, 89), (x, 42, 9, 16 - abs(step)))
                draw.rect(image, (36, 37, 45), (x - 2, 57 - abs(step), 14, 6))
            draw.polygon(image, outline, ((7, 19), (38, 19), (44, 40), (33, 50), (13, 48), (3, 35)))
            draw.polygon(image, (105, 108, 110), ((9, 22), (35, 22), (39, 38), (31, 46), (14, 44), (7, 33)))
            draw.polygon(image, (141, 138, 127), ((11, 23), (22, 25), (18, 37), (11, 34)))
            draw.polygon(image, (66, 67, 77), ((24, 25), (35, 23), (37, 36), (28, 38)))
            draw.rect(image, (240, 116, 58), (21, 29, 6, 13))
            draw.rect(image, (255, 210, 111), (23, 31, 2, 8))
            for x in (1, 36):
                draw.rect(image, outline, (x, 23, 11, 23))
                draw.rect(image, (112, 69, 64), (x + 2, 27, 7, 15))
                draw.rect(image, (51, 46, 52), (x, 39, 12, 10))
            draw.polygon(image, (179, 157, 120), ((14, 13), (6, 1), (18, 6), (30, 6), (41, 1), (34, 16)))
            draw.rect(image, outline, (12, 7, 24, 18))
            draw.rect(image, (175, 157, 131), (15, 9, 18, 13))
            draw.rect(image, (55, 40, 44), (16, 13, 16, 5))
            draw.rect(image, (255, 110, 61), (17, 14, 5, 2))
            draw.rect(image, (255, 110, 61), (27, 14, 4, 2))
            draw.rect(image, (45, 37, 42), (19, 20, 11, 5))
            for x in (20, 24, 28):
                draw.rect(image, (232, 215, 173), (x, 20, 2, 3))
        return image

    def console(self, accent, label):
        image = surface((48, 42))
        pygame.draw.polygon(image, (28, 36, 41), ((1, 7), (46, 7), (40, 42), (7, 42)))
        pygame.draw.rect(image, (54, 66, 71), (2, 3, 44, 27))
        pygame.draw.rect(image, accent, (4, 5, 40, 22), 2)
        pygame.draw.rect(image, (13, 25, 31), (6, 7, 36, 18))
        self.text(image, label, (24, 11), 8, accent, "center")
        for x in (12, 21, 30):
            pygame.draw.rect(image, accent, (x, 32, 4, 2))
        return image

    def pickup(self, kind):
        image = surface((24, 24))
        draw = pygame.draw
        if kind == "health":
            draw.rect(image, (13, 27, 28), (2, 7, 21, 16))
            draw.rect(image, (180, 197, 177), (3, 8, 18, 13))
            draw.rect(image, (229, 227, 200), (4, 9, 16, 3))
            draw.rect(image, (163, 42, 48), (10, 10, 4, 10))
            draw.rect(image, (163, 42, 48), (7, 13, 10, 4))
            draw.rect(image, (99, 117, 111), (8, 5, 8, 3), 1)
        elif kind == "shells":
            for x, y in ((4, 8), (10, 5), (16, 9)):
                draw.rect(image, (38, 24, 25), (x - 1, y - 1, 7, 15))
                draw.rect(image, (160, 48, 44), (x, y, 5, 10))
                draw.rect(image, (223, 177, 92), (x, y + 9, 5, 4))
                draw.line(image, (225, 101, 72), (x, y), (x, y + 8))
        else:
            draw.rect(image, (27, 35, 41), (1, 6, 22, 15))
            draw.rect(image, (219, 81, 65), (2, 7, 20, 13))
            draw.rect(image, (252, 164, 99), (3, 8, 18, 2))
            draw.rect(image, (47, 48, 46), (5, 12, 5, 5))
            draw.rect(image, (240, 215, 154), (6, 13, 3, 3))
            for y in (13, 16):
                draw.line(image, (255, 203, 147), (13, y), (19, y))
        return image

    @staticmethod
    def chest(stripe=VIOLET):
        image = surface((40, 28))
        d = pygame.draw
        d.polygon(image, (15, 21, 28), ((0, 9), (7, 2), (34, 2), (39, 9), (39, 26), (0, 26)))
        d.polygon(image, (127, 141, 153), ((3, 9), (8, 4), (33, 4), (36, 9)))
        d.rect(image, (63, 75, 91), (2, 10, 36, 14))
        d.line(image, stripe, (3, 11), (36, 11), 2)
        for x in (6, 30):
            d.rect(image, (35, 45, 57), (x, 9, 4, 15))
        d.rect(image, (26, 31, 46), (15, 10, 10, 10))
        d.rect(image, PULSE, (18, 12, 4, 6))
        d.rect(image, PAPER, (19, 13, 2, 3))
        return image

    def weapon(self, index):
        image = surface((144, 110))
        d = pygame.draw
        # Luva e manga do personagem.
        d.polygon(image, (17, 25, 30), ((76, 65), (106, 65), (137, 110), (65, 110)))
        d.polygon(image, (91, 77, 64), ((81, 68), (101, 69), (125, 110), (76, 110)))
        d.polygon(image, (129, 101, 75), ((81, 69), (91, 70), (101, 91), (84, 86)))
        d.polygon(image, (33, 48, 51), ((88, 89), (113, 86), (136, 110), (86, 110)))
        d.line(image, (90, 117, 111), (90, 91), (113, 89), 2)
        if index == DISC:
            d.ellipse(image, INK, (29, 33, 89, 40))
            d.ellipse(image, ORANGE, (31, 34, 85, 35), 7)
            d.ellipse(image, CYAN, (48, 41, 53, 18), 3)
            d.line(image, PAPER, (51, 40), (70, 37), 2)
        elif index == MAGNETIC:
            d.polygon(image, (14, 22, 30), ((48, 31), (58, 12), (81, 10), (112, 75), (98, 98), (64, 76)))
            d.polygon(image, (85, 101, 112), ((55, 32), (63, 18), (78, 16), (104, 74), (94, 89), (68, 73)))
            d.ellipse(image, (34, 24, 54), (52, 13, 34, 30))
            d.ellipse(image, VIOLET, (55, 15, 28, 25), 4)
            d.ellipse(image, PAPER, (66, 23, 8, 7))
            for x, y in ((68, 49), (72, 56), (76, 63)):
                d.line(image, VIOLET, (x, y), (x + 14, y - 5), 3)
        elif index == PISTOL:
            d.polygon(image, (12, 18, 24), ((54, 24), (75, 18), (100, 65), (85, 93), (62, 77)))
            d.polygon(image, (75, 91, 94), ((57, 25), (73, 22), (94, 63), (78, 74), (62, 60)))
            d.polygon(image, (132, 147, 140), ((57, 25), (72, 22), (78, 33), (62, 38)))
            d.polygon(image, (40, 55, 61), ((63, 39), (78, 34), (93, 62), (78, 68)))
            d.line(image, (166, 172, 148), (63, 39), (79, 67), 2)
            d.rect(image, (15, 26, 32), (61, 25, 11, 9))
            d.rect(image, (238, 146, 73), (65, 19, 3, 5))
            for y in (48, 52, 56):
                d.line(image, (13, 24, 31), (76, y), (84, y - 3), 2)
            d.polygon(image, (27, 36, 39), ((79, 70), (91, 67), (96, 82), (88, 91), (79, 83)))
        elif index == SHOTGUN:
            d.polygon(image, (13, 19, 24), ((54, 14), (77, 10), (111, 75), (94, 100), (64, 75)))
            d.polygon(image, (91, 104, 105), ((57, 15), (75, 13), (102, 65), (80, 75), (64, 47)))
            d.polygon(image, (146, 155, 145), ((58, 15), (74, 13), (81, 28), (65, 33)))
            d.rect(image, (18, 28, 34), (61, 17, 7, 9))
            d.rect(image, (18, 28, 34), (69, 15, 7, 9))
            d.line(image, (191, 194, 165), (66, 33), (85, 69), 2)
            d.polygon(image, (111, 60, 42), ((70, 47), (87, 40), (101, 66), (81, 77)))
            for offset in range(5):
                d.line(image, (48, 35, 30), (73 + offset * 3, 50 + offset * 4),
                       (87 + offset * 3, 45 + offset * 4), 2)
            d.polygon(image, (35, 44, 46), ((83, 78), (102, 70), (109, 87), (96, 100)))
        elif index == PULSE_RIFLE:
            d.polygon(image, (13, 21, 30), ((55, 10), (76, 4), (97, 46), (111, 68),
                                           (105, 88), (81, 97), (62, 76), (60, 40)))
            d.polygon(image, (69, 87, 103), ((58, 14), (74, 9), (93, 47), (102, 66),
                                            (98, 83), (81, 89), (66, 74), (65, 39)))
            d.polygon(image, (151, 174, 177), ((59, 14), (73, 10), (81, 27), (64, 33)))
            d.polygon(image, (33, 45, 59), ((64, 32), (80, 27), (92, 50), (74, 56)))
            d.line(image, CYAN, (67, 30), (77, 52), 2)
            d.line(image, PULSE, (73, 28), (84, 51), 2)
            d.rect(image, (21, 33, 43), (63, 12, 10, 8))
            d.rect(image, CYAN, (66, 13, 4, 3))
            d.polygon(image, (38, 46, 59), ((72, 57), (93, 51), (101, 69), (84, 79)))
            for x, y in ((80, 59), (84, 63), (88, 67)):
                d.rect(image, VIOLET, (x, y, 6, 2))
        else:
            d.polygon(image, (14, 22, 30), ((38, 37), (48, 18), (80, 15), (100, 35),
                                           (110, 67), (98, 90), (70, 95), (47, 75)))
            d.polygon(image, (81, 97, 114), ((42, 39), (51, 22), (78, 19), (95, 37),
                                            (106, 66), (95, 84), (72, 90), (52, 73)))
            d.polygon(image, (165, 177, 175), ((44, 39), (52, 24), (77, 21),
                                              (89, 33), (80, 47), (53, 48)))
            for x, y in ((48, 28), (58, 26), (68, 24), (78, 27)):
                d.rect(image, (35, 48, 60), (x, y, 7, 12))
                d.rect(image, VIOLET, (x + 1, y + 2, 5, 4))
            d.polygon(image, (39, 51, 66), ((53, 50), (79, 48), (96, 56), (102, 67),
                                            (92, 81), (73, 87), (56, 72)))
            d.circle(image, (69, 119, 124), (74, 63), 12)
            d.circle(image, PULSE, (74, 63), 8)
            d.circle(image, PAPER, (74, 63), 3)
        return image

    def logo(self, target, x, y, scale=6):
        glyphs = {
            "O": ("01110", "11011", "11011", "11011", "11011", "11011", "01110"),
            "V": ("11011", "11011", "11011", "11011", "11011", "01110", "00100"),
            "E": ("11111", "11000", "11000", "11110", "11000", "11000", "11111"),
            "R": ("11110", "11011", "11011", "11110", "11100", "11011", "11011"),
            "S": ("01111", "11000", "11000", "01110", "00011", "00011", "11110"),
            "H": ("11011", "11011", "11011", "11111", "11011", "11011", "11011"),
            "T": ("11111", "00110", "00110", "00110", "00110", "00110", "00110"),
        }
        for i, char in enumerate("OVERSHOOT"):
            for row, line in enumerate(glyphs[char]):
                for col, on in enumerate(line):
                    if on == "1":
                        rect = pygame.Rect(x + (i * 6 + col) * scale + (6 - row),
                                           y + row * scale, scale, scale)
                        pygame.draw.rect(target, (104, 36, 35), rect.move(2, 3))
                        color = PAPER if row < 4 else (211, 193, 157)
                        pygame.draw.rect(target, color, rect)
