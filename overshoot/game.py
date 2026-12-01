"""Jogo, renderização por raycasting e interface do piloto Overshoot."""

import math
import random
from pathlib import Path

import pygame

from .art import Art
from .audio import Audio
from .config import (CYAN, ENEMIES, FOV, FPS, HEIGHT, INK, MAX_DISTANCE,
                     MOUSE_SENSITIVITY, MUTED, ORANGE, PAPER, PLAYER_RADIUS,
                     PLAYER_SPEED, PROJECTION, RED, WEAPONS, WIDTH)
from .world import Level, Pickup, Projectile, ray_circle


class Game:
    def __init__(self, headless=False, mute=False, seed=None):
        pygame.mixer.pre_init(22050, -16, 1, 512)
        pygame.init()
        self.headless = headless
        self.window = pygame.display.set_mode((1152, 648), pygame.RESIZABLE)
        pygame.display.set_caption("OVERSHOOT | Piloto 0.1")
        icon = pygame.Surface((32, 32))
        icon.fill(INK)
        pygame.draw.rect(icon, ORANGE, (6, 5, 20, 22), 5)
        pygame.draw.rect(icon, INK, (0, 17, 15, 4))
        pygame.display.set_icon(icon)
        self.screen = pygame.Surface((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        self.art = Art()
        self.audio = Audio(not mute)
        self.rng = random.Random(seed)
        self.running = True
        self.state = "menu"
        self.keys = set()
        self.fire_held = False
        self.map_held = False
        self.fullscreen = False
        self.last_window_size = self.window.get_size()
        self.viewport = pygame.Rect(0, 0, *self.window.get_size())
        self.sensitivity = MOUSE_SENSITIVITY
        self.reset()
        self.menu_time = 0.0

    def reset(self):
        self.level = Level()
        self.px, self.py, self.angle = self.level.spawn
        self.health = 100
        self.shells = 12
        self.weapon = 0
        self.has_key = False
        self.kills = 0
        self.score = 0
        self.elapsed = 0.0
        self.cooldown = 0.0
        self.recoil = 0.0
        self.muzzle = 0.0
        self.hitmarker = 0.0
        self.damage_flash = 0.0
        self.pickup_flash = 0.0
        self.dash_cooldown = 0.0
        self.dash_time = 0.0
        self.dash_direction = (0.0, 0.0)
        self.walk_phase = 0.0
        self.moving = False
        self.message = "SETOR 07. Encontre o cartao de acesso."
        self.message_time = 4.5
        self.projectiles = []
        self.particles = []
        self.corpses = []
        self.discovered = set()
        self.flow = self.level.flow_field(self.px, self.py)
        self.flow_timer = 0.0
        self.zbuffer = [MAX_DISTANCE] * (WIDTH // 2)
        self.shots_fired = 0
        self.shots_hit = 0
        self.fire_held = False
        self.map_held = False
        self.keys.clear()
        self.discover()

    def capture_mouse(self, capture):
        if self.headless:
            return
        pygame.event.set_grab(capture)
        pygame.mouse.set_visible(not capture)
        pygame.mouse.get_rel()

    def start(self):
        self.reset()
        self.state = "play"
        self.capture_mouse(True)

    def pause(self):
        if self.state == "play":
            self.state = "pause"
            self.keys.clear()
            self.fire_held = False
            self.map_held = False
            self.capture_mouse(False)
        elif self.state == "pause":
            self.state = "play"
            self.capture_mouse(True)

    def notify(self, text, duration=3):
        self.message, self.message_time = text, duration

    def virtual_mouse(self):
        x, y = pygame.mouse.get_pos()
        return ((x - self.viewport.x) * WIDTH / max(1, self.viewport.w),
                (y - self.viewport.y) * HEIGHT / max(1, self.viewport.h))

    def events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.WINDOWFOCUSLOST:
                if self.state == "play":
                    self.pause()
            elif event.type == pygame.KEYDOWN:
                self.keys.add(event.key)
                if event.key == pygame.K_m:
                    self.audio.toggle()
                elif event.key == pygame.K_F11:
                    self.toggle_fullscreen()
                elif event.key == pygame.K_ESCAPE:
                    if self.state in ("play", "pause"):
                        self.pause()
                    elif self.state == "menu":
                        self.running = False
                    else:
                        self.state = "menu"
                        self.reset()
                elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    if self.state in ("menu", "win", "dead"):
                        self.start()
                    elif self.state == "pause":
                        self.pause()
                elif event.key == pygame.K_r and self.state in ("win", "dead"):
                    self.start()
                elif self.state == "play":
                    if event.key in (pygame.K_1, pygame.K_2):
                        self.switch_weapon(event.key - pygame.K_1)
                    elif event.key == pygame.K_e:
                        self.interact()
                    elif event.key == pygame.K_SPACE:
                        self.dash()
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
                    elif self.state in ("menu", "pause", "dead", "win"):
                        if pygame.Rect(130, 154, 220, 32).collidepoint(self.virtual_mouse()):
                            self.pause() if self.state == "pause" else self.start()
                elif event.button in (4, 5) and self.state == "play":
                    self.switch_weapon(1 - self.weapon)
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
        pygame.mouse.get_rel()

    def switch_weapon(self, index):
        if self.weapon != index:
            self.weapon = index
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
        if self.dash_cooldown > 0:
            return
        self.dash_direction = self.movement_direction()
        if self.dash_direction == (0.0, 0.0):
            self.dash_direction = (math.cos(self.angle), math.sin(self.angle))
        self.dash_time, self.dash_cooldown = .15, 1.6
        self.audio.play("dash", .24)

    def interact(self):
        dx, dy = math.cos(self.angle), math.sin(self.angle)
        hit = self.level.raycast(self.px, self.py, dx, dy)
        if hit.distance < 1.45 and hit.tile == "S":
            if not self.level.secret_open:
                self.level.open_secret()
                self.score += 500
                self.audio.play("key")
                self.notify("PASSAGEM SECRETA! +500", 4)
                self.flow_timer = 0
        elif hit.distance < 1.65 and hit.tile == "D":
            if not self.has_key:
                self.notify("ACESSO BLOQUEADO. Encontre o cartao vermelho.")
            else:
                self.level.open_gate()
                self.audio.play("door")
                self.notify("ACESSO LIBERADO. A saida fica ao norte.")
                self.flow_timer = 0
        elif math.hypot(self.px - self.level.exit[0], self.py - self.level.exit[1]) < 1.6:
            if self.kills < self.level.total_enemies:
                self.notify("CONTENCAO ATIVA. Elimine as criaturas restantes.")
            else:
                self.finish("win")

    def shoot(self):
        if self.cooldown > 0 or self.state != "play":
            return
        if self.weapon == 1 and self.shells <= 0:
            self.cooldown = .35
            self.audio.play("empty", .25)
            self.notify("SEM CARTUCHOS. Use [1] para a pistola.", 2)
            return
        spec = WEAPONS[self.weapon]
        self.cooldown = spec["interval"]
        self.recoil = 1.0
        self.muzzle = .075
        self.shots_fired += 1
        if self.weapon == 1:
            self.shells -= 1
        self.audio.play("pistol" if self.weapon == 0 else "shotgun", .4)
        for enemy in self.level.enemies:
            if math.hypot(enemy.x - self.px, enemy.y - self.py) < 7.5:
                enemy.alert = True
        landed = False
        for _ in range(spec["pellets"]):
            angle = self.angle + self.rng.uniform(-spec["spread"], spec["spread"])
            dx, dy = math.cos(angle), math.sin(angle)
            wall = self.level.raycast(self.px, self.py, dx, dy, spec["range"])
            nearest, distance = None, wall.distance
            for enemy in self.level.enemies:
                if enemy.hp <= 0:
                    continue
                hit = ray_circle(self.px, self.py, dx, dy, enemy.x, enemy.y,
                                 ENEMIES[enemy.kind]["radius"])
                if hit is not None and hit < distance:
                    nearest, distance = enemy, hit
            if nearest is not None:
                landed = True
                nearest.hp -= spec["damage"] * (max(.45, 1 - distance / 22) if self.weapon else 1)
                nearest.flash, nearest.alert = .12, True
                self.spark(nearest.x, nearest.y, RED, 4)
                if nearest.hp <= 0:
                    self.kill(nearest)
            elif wall.distance < spec["range"]:
                self.spark(self.px + dx * (wall.distance - .03),
                           self.py + dy * (wall.distance - .03), ORANGE, 2)
        if landed:
            self.shots_hit += 1
            self.hitmarker = .16
        self.level.enemies[:] = [e for e in self.level.enemies if e.hp > 0]

    def kill(self, enemy):
        self.kills += 1
        self.score += ENEMIES[enemy.kind]["score"]
        self.audio.play("kill", .22)
        self.corpses.append((enemy.x, enemy.y, enemy.kind))
        self.spark(enemy.x, enemy.y, (206, 88, 55), 9)
        if self.rng.random() < .3:
            self.level.pickups.append(Pickup("shells", enemy.x, enemy.y))
        if self.kills == self.level.total_enemies:
            self.notify("SETOR LIMPO! Use o cartao e alcance a saida.", 6)
            self.audio.play("key", .35)
        elif self.level.total_enemies - self.kills <= 3:
            self.notify("Ultimas criaturas marcadas no mapa [TAB].", 3)

    def spark(self, x, y, color, count):
        for _ in range(count):
            self.particles.append({"x": x, "y": y, "z": .48,
                                   "vx": self.rng.uniform(-.5, .5),
                                   "vy": self.rng.uniform(-.5, .5),
                                   "vz": self.rng.uniform(.1, 1.2),
                                   "life": self.rng.uniform(.18, .4), "color": color})

    def hurt(self, amount):
        if self.state != "play":
            return
        self.health = max(0, self.health - amount)
        self.damage_flash = .30
        self.audio.play("hurt", .38)
        if self.health <= 0:
            self.finish("dead")

    def finish(self, state):
        self.state = state
        self.keys.clear()
        self.fire_held = False
        self.map_held = False
        self.capture_mouse(False)
        if state == "win":
            self.score += max(0, 1500 - int(self.elapsed * 3)) + self.health * 5
            self.audio.play("win", .4)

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
        for name in ("cooldown", "muzzle", "hitmarker", "damage_flash", "pickup_flash",
                     "dash_cooldown", "message_time"):
            setattr(self, name, max(0, getattr(self, name) - dt))
        self.recoil = max(0, self.recoil - dt * 6)
        mouse_x, _ = pygame.mouse.get_rel()
        if not self.headless:
            self.angle += max(-300, min(300, mouse_x)) * self.sensitivity
        turn = int(pygame.K_RIGHT in self.keys) - int(pygame.K_LEFT in self.keys)
        self.angle = (self.angle + turn * 2.1 * dt) % math.tau
        dx, dy = self.movement_direction()
        speed = PLAYER_SPEED * (1.45 if pygame.K_LSHIFT in self.keys or pygame.K_RSHIFT in self.keys else 1)
        self.moving = bool(dx or dy)
        if self.dash_time > 0:
            dx, dy = self.dash_direction
            # Somente a parte do frame coberta pelo dash usa sua velocidade.
            dash_dt = min(dt, self.dash_time)
            self.dash_time = max(0, self.dash_time - dt)
            distance = dash_dt * 9 + (dt - dash_dt) * speed
        else:
            distance = dt * speed
        nx, ny = self.level.move(self.px, self.py, dx * distance, dy * distance, PLAYER_RADIUS)
        for enemy in self.level.enemies:
            ex, ey = nx - enemy.x, ny - enemy.y
            d = math.hypot(ex, ey)
            minimum = PLAYER_RADIUS + ENEMIES[enemy.kind]["radius"]
            if 0.001 < d < minimum:
                cx, cy = enemy.x + ex / d * minimum, enemy.y + ey / d * minimum
                if self.level.can_stand(cx, cy, PLAYER_RADIUS):
                    nx, ny = cx, cy
                else:
                    nx, ny = self.px, self.py
        self.px, self.py = nx, ny
        self.walk_phase += dt * (12 if self.moving else 2)
        self.flow_timer -= dt
        if self.flow_timer <= 0:
            self.flow = self.level.flow_field(self.px, self.py)
            self.flow_timer = .28
            self.discover()
        if self.fire_held:
            self.shoot()
        self.update_enemies(dt)
        if self.state != "play":
            return
        self.update_projectiles(dt)
        if self.state != "play":
            return
        self.collect_pickups()
        for p in self.particles:
            p["life"] -= dt
            p["x"] += p["vx"] * dt
            p["y"] += p["vy"] * dt
            p["z"] += p["vz"] * dt
            p["vz"] -= 3 * dt
        self.particles[:] = [p for p in self.particles if p["life"] > 0]
        if self.kills == self.level.total_enemies and self.has_key and self.level.gate_open:
            if math.hypot(self.px - self.level.exit[0], self.py - self.level.exit[1]) < .65:
                self.finish("win")

    def update_enemies(self, dt):
        for enemy in self.level.enemies:
            if self.state != "play":
                break
            enemy.cooldown -= dt
            enemy.flash = max(0, enemy.flash - dt)
            enemy.phase += dt * (7 if enemy.kind == "runner" else 4)
            dx, dy = self.px - enemy.x, self.py - enemy.y
            distance = max(.001, math.hypot(dx, dy))
            los = self.level.line_of_sight(enemy.x, enemy.y, self.px, self.py)
            if los and distance < 8:
                enemy.alert = True
            if not enemy.alert:
                continue
            spec = ENEMIES[enemy.kind]
            if enemy.charge > 0:
                enemy.charge -= dt
                enemy.x, enemy.y = self.level.move(enemy.x, enemy.y,
                    enemy.charge_dx * 4.5 * dt, enemy.charge_dy * 4.5 * dt, spec["radius"])
                if math.hypot(self.px - enemy.x, self.py - enemy.y) < .65:
                    if self.level.line_of_sight(enemy.x, enemy.y, self.px, self.py):
                        self.hurt(spec["damage"])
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
                continue
            if distance < .66 and los and enemy.cooldown <= 0:
                self.hurt(spec["damage"])
                enemy.cooldown = 1.0 if enemy.kind == "runner" else 1.7
            elif enemy.kind == "spitter" and los and distance < 8 and enemy.cooldown <= 0:
                self.projectiles.append(Projectile(enemy.x, enemy.y,
                    dx / distance * 2.8, dy / distance * 2.8, spec["damage"]))
                enemy.cooldown = 2.3 + self.rng.random() * .5
                self.audio.play("spit", .16)
            if distance < .55 or (enemy.kind == "spitter" and los and distance < 4):
                continue
            tx, ty = self.level.waypoint(enemy, self.flow, self.px, self.py)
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
                if math.hypot(p.x - self.px, p.y - self.py) < PLAYER_RADIUS + .10:
                    self.hurt(p.damage)
                    keep = False
                    break
            if keep:
                alive.append(p)
        self.projectiles = alive

    def collect_pickups(self):
        for item in self.level.pickups:
            if item.taken or math.hypot(item.x - self.px, item.y - self.py) > .52:
                continue
            if item.kind == "health":
                if self.health >= 100:
                    continue
                self.health = min(100, self.health + 30)
                self.notify("KIT MEDICO +30", 2)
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

    def floor_grid(self, horizon):
        old_clip = self.screen.get_clip()
        self.screen.set_clip((0, int(horizon) + 1, WIDTH, HEIGHT - int(horizon)))
        extent = 10
        for axis in (0, 1):
            for line in range(-extent, extent + 1):
                if axis == 0:
                    a = self.project(int(self.px) + line, self.py - extent)
                    b = self.project(int(self.px) + line, self.py + extent)
                else:
                    a = self.project(self.px - extent, int(self.py) + line)
                    b = self.project(self.px + extent, int(self.py) + line)
                if a[0] < .12 and b[0] < .12:
                    continue
                if a[0] < .12:
                    t = (.12 - a[0]) / (b[0] - a[0])
                    a = (.12, a[1] + (b[1] - a[1]) * t)
                elif b[0] < .12:
                    t = (.12 - b[0]) / (a[0] - b[0])
                    b = (.12, b[1] + (a[1] - b[1]) * t)
                pa = (WIDTH / 2 + a[1] * PROJECTION / a[0], horizon + .55 * PROJECTION / a[0])
                pb = (WIDTH / 2 + b[1] * PROJECTION / b[0], horizon + .55 * PROJECTION / b[0])
                pygame.draw.line(self.screen, (44, 56, 57), pa, pb)
        self.screen.set_clip(old_clip)

    def render_world(self):
        horizon = HEIGHT * .44 + (math.sin(self.walk_phase) * 1.1 if self.moving else 0)
        horizon -= self.recoil * 2
        self.screen.blit(self.art.background, (0, 0))
        self.floor_grid(horizon)
        c, s = math.cos(self.angle), math.sin(self.angle)
        plane = math.tan(FOV / 2)
        for column in range(WIDTH // 2):
            cam = ((column * 2 + 1) / WIDTH * 2 - 1) * plane
            hit = self.level.raycast(self.px, self.py, c - s * cam, s + c * cam)
            depth = max(.055, hit.distance)
            self.zbuffer[column] = depth
            height = max(1, int(1.15 * PROJECTION / depth))
            top = int(horizon - .60 * PROJECTION / depth)
            shade = max(0, min(15, int(15 / (1 + depth * .065)) - hit.side * 2))
            texture_u = min(63, max(0, int(hit.texture_u * 64)))
            tex = self.art.wall_columns[hit.tile][shade][texture_u]
            strip = pygame.transform.scale(tex, (2, height))
            self.screen.blit(strip, (column * 2, top))
        sprites = []
        for enemy in self.level.enemies:
            frame = int(enemy.phase) % 4 if enemy.alert else 0
            image = self.art.monsters[enemy.kind][frame]
            tall = 1.04 if enemy.kind == "brute" else .87
            sprites.append((enemy.x, enemy.y, image, tall, 0,
                            enemy.flash > 0 or enemy.attack > 0))
        for item in self.level.pickups:
            if not item.taken:
                bob = .025 + math.sin(self.elapsed * 3 + item.x) * .018
                sprites.append((item.x, item.y, self.art.pickups[item.kind], .28, bob, False))
        for p in self.projectiles:
            sprites.append((p.x, p.y, self.art.projectile, .22, .43, False))
        for x, y, kind in self.corpses:
            corpse = pygame.transform.scale(self.art.monsters[kind][0], (48, 12))
            corpse.fill((120, 75, 68), special_flags=pygame.BLEND_RGB_MULT)
            sprites.append((x, y, corpse, .13, 0, False))
        sprites.append((24.5, 1.6, self.art.exit_sign, .38, .43, False))
        sprites.sort(key=lambda obj: self.project(obj[0], obj[1])[0], reverse=True)
        for x, y, image, tall, z, flash in sprites:
            self.draw_sprite(x, y, image, tall, z, flash, horizon)
        for p in self.particles:
            depth, lateral = self.project(p["x"], p["y"])
            if depth <= .1:
                continue
            sx = int(WIDTH / 2 + lateral * PROJECTION / depth)
            sy = int(horizon + (.55 - p["z"]) * PROJECTION / depth)
            if 0 <= sx < WIDTH and depth < self.zbuffer[sx // 2] + .05:
                size = max(1, min(5, int(PROJECTION * .015 / depth)))
                pygame.draw.rect(self.screen, p["color"], (sx, sy, size, size))
        self.draw_weapon()

    def draw_sprite(self, x, y, image, tall, z, flash, horizon):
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
            shade = max(75, min(255, int(255 / (1 + depth * .045))))
            scaled.fill((shade, shade, shade), special_flags=pygame.BLEND_RGB_MULT)
        start, end = max(0, left), min(WIDTH, left + width)
        for sx in range(start, end, 2):
            if depth < self.zbuffer[sx // 2] + .035:
                sw = min(2, end - sx)
                self.screen.blit(scaled, (sx, top), (sx - left, 0, sw, height))

    def draw_weapon(self):
        bob_x = math.sin(self.walk_phase * .5) * (2.5 if self.moving else .5)
        bob_y = abs(math.sin(self.walk_phase)) * (2 if self.moving else .5)
        image = self.art.weapons[self.weapon]
        image = pygame.transform.scale(image, (173, 132))
        x = int(WIDTH / 2 - 80 + bob_x + self.recoil * 3)
        y = int(HEIGHT - 157 + bob_y + self.recoil * 9)
        self.screen.blit(image, (x, y))
        if self.muzzle > 0:
            mx, my = x + 79, y + (20 if self.weapon == 0 else 13)
            spread = 20 if self.weapon == 0 else 28
            points = [(mx + math.cos(i * math.pi / 5) * (spread if i % 2 == 0 else spread * .35),
                       my + math.sin(i * math.pi / 5) * (spread if i % 2 == 0 else spread * .35))
                      for i in range(10)]
            pygame.draw.polygon(self.screen, ORANGE, points)
            pygame.draw.circle(self.screen, (255, 222, 135), (mx, my), spread // 3)
            pygame.draw.rect(self.screen, PAPER, (mx - 2, my - 3, 4, 6))

    def interaction_hint(self):
        hit = self.level.raycast(self.px, self.py, math.cos(self.angle), math.sin(self.angle))
        if hit.distance < 1.5:
            if hit.tile == "D":
                return "[E] USAR CARTAO" if self.has_key else "REQUER CARTAO VERMELHO"
            if hit.tile == "S":
                return "[E] EXAMINAR PAREDE"
        if math.hypot(self.px - self.level.exit[0], self.py - self.level.exit[1]) < 1.6:
            return "[E] EXTRAIR" if self.kills == self.level.total_enemies else "ELIMINE AS CRIATURAS RESTANTES"
        return ""

    def draw_hud(self):
        d, text = pygame.draw, self.art.text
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
               (140, 253, int(59 * (1 - self.dash_cooldown / 1.6)), 5))
        text(self.screen, "[ESPACO]", (140, 261), 7, MUTED)
        text(self.screen, "CARTAO", (219, 240), 8, MUTED)
        d.rect(self.screen, ORANGE if self.has_key else (43, 54, 58), (224, 252, 21, 12))
        d.rect(self.screen, INK, (227, 256, 5, 5))
        text(self.screen, WEAPONS[self.weapon]["name"], (283, 240), 9, MUTED)
        ammo = "--" if self.weapon == 0 else f"{self.shells:02d}"
        text(self.screen, ammo, (281, 248), 20, PAPER)
        text(self.screen, "INFINITA" if self.weapon == 0 else "CARTUCHOS", (320, 256), 8, MUTED)
        d.line(self.screen, (48, 62, 65), (386, 242), (386, 264))
        text(self.screen, f"{self.score:05d}", (466, 247), 16, ORANGE, "right")
        text(self.screen, "PONTOS", (466, 239), 8, MUTED, "right")
        objective = "ENCONTRE O CARTAO" if not self.has_key else "ELIMINE AS CRIATURAS"
        if self.kills == self.level.total_enemies:
            objective = "ALCANCE A SAIDA" if self.has_key else "ENCONTRE O CARTAO"
        d.rect(self.screen, INK, (10, 10, 235, 24))
        d.rect(self.screen, ORANGE, (10, 10, 2, 24))
        text(self.screen, "SETOR 07 / CONTENCAO", (18, 13), 8, MUTED)
        text(self.screen, objective, (18, 23), 9, PAPER)
        d.rect(self.screen, INK, (366, 10, 104, 30))
        text(self.screen, f"BAIXAS {self.kills:02d}/{self.level.total_enemies}", (462, 13), 10, PAPER, "right")
        seconds = int(self.elapsed)
        text(self.screen, f"{seconds // 60:02d}:{seconds % 60:02d}  [TAB] MAPA", (462, 28), 8, MUTED, "right")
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
        if self.message_time > 0:
            font_image = self.art.font(9).render(self.message, False, PAPER)
            rect = font_image.get_rect(midtop=(WIDTH // 2, 48))
            d.rect(self.screen, INK, rect.inflate(12, 6))
            self.screen.blit(font_image, rect)
        hint = self.interaction_hint()
        if hint:
            text(self.screen, hint, (WIDTH // 2, 204), 10, CYAN, "center", True)
        if self.health <= 25 and int(self.elapsed * 3) % 2:
            text(self.screen, "INTEGRIDADE CRITICA", (WIDTH // 2, 220), 9, RED, "center", True)
        if self.damage_flash > 0:
            layer = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            alpha = int(155 * self.damage_flash / .3)
            d.rect(layer, (210, 35, 35, alpha), (0, 0, WIDTH, HEIGHT), 9)
            self.screen.blit(layer, (0, 0))
        elif self.pickup_flash > 0:
            d.rect(self.screen, CYAN, (0, 0, WIDTH, HEIGHT - 35), 1)

    def draw_map(self):
        layer = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        layer.fill((6, 13, 20, 238))
        self.screen.blit(layer, (0, 0))
        self.art.text(self.screen, "SETOR 07 / MAPA TATICO", (24, 17), 14, PAPER)
        size, ox, oy = 7, 138, 46
        remaining = self.level.total_enemies - self.kills
        for y in range(self.level.height):
            for x in range(self.level.width):
                known = (x, y) in self.discovered
                tile = self.level.tile(x, y)
                color = (25, 36, 42) if tile != "0" else (13, 22, 29)
                if known:
                    color = (85, 107, 108) if tile != "0" else (34, 51, 57)
                if tile == "D" and known:
                    color = ORANGE
                pygame.draw.rect(self.screen, color, (ox + x * size, oy + y * size, size - 1, size - 1))
        for item in self.level.pickups:
            if not item.taken and (int(item.x), int(item.y)) in self.discovered:
                color = ORANGE if item.kind == "key" else CYAN
                pygame.draw.rect(self.screen, color, (ox + int(item.x * size) - 1, oy + int(item.y * size) - 1, 3, 3))
        for enemy in self.level.enemies:
            if (int(enemy.x), int(enemy.y)) in self.discovered or remaining <= 3:
                pygame.draw.circle(self.screen, RED, (ox + int(enemy.x * size), oy + int(enemy.y * size)), 2)
        ex, ey = self.level.exit
        pygame.draw.rect(self.screen, CYAN, (ox + int(ex * size) - 2, oy + int(ey * size) - 2, 5, 5), 1)
        px, py = ox + self.px * size, oy + self.py * size
        pygame.draw.circle(self.screen, PAPER, (int(px), int(py)), 3)
        pygame.draw.line(self.screen, PAPER, (px, py),
                         (px + math.cos(self.angle) * 8, py + math.sin(self.angle) * 8), 2)
        self.art.text(self.screen, "N", (ox + self.level.width * size + 15, oy), 10, CYAN)
        self.art.text(self.screen, "VOCE", (24, 91), 9, PAPER)
        self.art.text(self.screen, "CRIATURAS", (24, 110), 9, RED)
        self.art.text(self.screen, "SUPRIMENTOS", (24, 129), 9, CYAN)
        self.art.text(self.screen, "CARTAO", (24, 148), 9, ORANGE)
        self.art.text(self.screen, "Mantenha TAB pressionado. O combate continua.", (WIDTH // 2, 230), 9, MUTED, "center")

    def menu_button(self, label):
        rect = pygame.Rect(130, 154, 220, 32)
        hover = rect.collidepoint(self.virtual_mouse())
        pygame.draw.rect(self.screen, (255, 132, 77) if hover else ORANGE, rect)
        pygame.draw.rect(self.screen, (104, 44, 35), (rect.x, rect.bottom - 3, rect.w, 3))
        self.art.text(self.screen, label, (WIDTH // 2, 163), 12, INK, "center")

    def draw_menu(self):
        layer = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        layer.fill((7, 12, 20, 190))
        self.screen.blit(layer, (0, 0))
        d, text = pygame.draw, self.art.text
        d.line(self.screen, (91, 58, 47), (25, 29), (455, 29))
        d.rect(self.screen, ORANGE, (25, 19, 78, 19))
        text(self.screen, "SETOR 07", (64, 24), 10, INK, "center")
        text(self.screen, "INCIDENTE / 001", (455, 24), 9, MUTED, "right")
        self.art.logo(self.screen, 51, 65, 7)
        text(self.screen, "A CONTENCAO FALHOU. VOCE AINDA NAO.", (WIDTH // 2, 127), 10, MUTED, "center")
        self.menu_button("INICIAR INCURSAO  >")
        text(self.screen, "ENTER PARA INICIAR", (WIDTH // 2, 194), 8, MUTED, "center")
        text(self.screen, "WASD MOVER   MOUSE MIRAR   CLIQUE ATIRAR", (WIDTH // 2, 221), 9, PAPER, "center")
        text(self.screen, "1/2 ARMAS   SHIFT CORRER   ESPACO DASH   E INTERAGIR", (WIDTH // 2, 237), 8, MUTED, "center")
        text(self.screen, "M SOM " + ("OFF" if self.audio.muted else "ON"), (25, 256), 8, MUTED)
        text(self.screen, "PILOTO 0.1", (455, 256), 8, MUTED, "right")

    def draw_overlay(self):
        layer = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        layer.fill((7, 12, 20, 220))
        self.screen.blit(layer, (0, 0))
        text = self.art.text
        if self.state == "pause":
            title, color = "INCURSAO PAUSADA", PAPER
            subtitle = "Respire. O setor pode esperar."
            button = "CONTINUAR  >"
        elif self.state == "win":
            title, color = "SETOR SOB CONTROLE", CYAN
            subtitle = "Voce foi alem do limite. E voltou."
            button = "NOVA INCURSAO  >"
        else:
            title, color = "SINAL PERDIDO", ORANGE
            subtitle = "O setor ainda precisa ser contido."
            button = "TENTAR NOVAMENTE  >"
        text(self.screen, "OVERSHOOT / SETOR 07", (WIDTH // 2, 37), 10, MUTED, "center")
        text(self.screen, title, (WIDTH // 2, 64), 24, color, "center")
        text(self.screen, subtitle, (WIDTH // 2, 99), 10, MUTED, "center")
        minutes, seconds = divmod(int(self.elapsed), 60)
        text(self.screen, f"{self.kills:02d}/{self.level.total_enemies} BAIXAS   {minutes:02d}:{seconds:02d}   {self.score:05d} PONTOS",
             (WIDTH // 2, 125), 10, PAPER, "center")
        self.menu_button(button)
        if self.state == "pause":
            text(self.screen, "ESC OU ENTER PARA CONTINUAR", (WIDTH // 2, 202), 9, MUTED, "center")
            text(self.screen, "M SOM   F11 TELA CHEIA", (WIDTH // 2, 228), 9, MUTED, "center")
        else:
            accuracy = round(self.shots_hit / max(1, self.shots_fired) * 100)
            secret = "SIM" if self.level.secret_open else "NAO"
            text(self.screen, f"PRECISAO {accuracy}%   SEGREDO {secret}", (WIDTH // 2, 202), 9, MUTED, "center")
            text(self.screen, "R REINICIAR   ESC MENU", (WIDTH // 2, 228), 9, MUTED, "center")

    def render(self):
        self.render_world()
        if self.state == "menu":
            self.draw_menu()
        else:
            self.draw_hud()
            if self.map_held and self.state == "play":
                self.draw_map()
            if self.state in ("pause", "win", "dead"):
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
