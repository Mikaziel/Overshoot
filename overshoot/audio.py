"""Efeitos sintetizados em memória, com funcionamento sem dispositivo de áudio."""

from array import array
import io
import math
import random
import wave

import pygame


class Audio:
    def __init__(self, enabled=True, volume=1.0):
        self.muted = not enabled
        self.volume = volume
        self.sounds = {}
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(22050, -16, 2, 512)
            for name, duration, frequency, noise in (
                ("pistol", .14, 140, .8), ("shotgun", .36, 66, .84),
                ("hurt", .17, 95, .5), ("hit", .065, 190, .65),
                ("pickup", .19, 660, .02), ("key", .40, 880, .02),
                ("door", .4, 72, .4), ("dash", .13, 260, .6),
                ("spit", .17, 210, .25), ("kill", .24, 105, .45),
                ("empty", .05, 380, .3), ("win", .65, 523, .01),
                ("pump", .17, 110, .7), ("pulse", .55, 195, .24),
                ("ready", .24, 760, .02), ("ricochet", .145, 1050, .26),
                ("weave", .27, 258, .20),
                ("sentinel_aim", .52, 105, .12),
                ("sentinel_volley", .19, 185, .48),
                ("sentinel_crash", .39, 56, .72),
            ):
                self.sounds[name] = self.synthesize(duration, frequency, noise, name)
        except (pygame.error, OSError):
            self.sounds.clear()

    def synthesize(self, duration, frequency, noise, name):
        rate = 22050
        rng = random.Random(name)
        samples = array("h")
        phase = 0.0
        for i in range(int(duration * rate)):
            t = i / rate
            envelope = (1 - t / duration) ** 2 * min(1, t * 900)
            pitch = frequency * (1 + (1 - t / duration) * 1.8)
            if name in ("key", "win", "ready"):
                pitch = frequency * (1, 1.25, 1.5, 2)[min(3, int(t / duration * 4))]
            phase += 2 * math.pi * pitch / rate
            value = math.sin(phase) * (1 - noise) + rng.uniform(-1, 1) * noise
            samples.append(int(value * envelope * 13000))
        stream = io.BytesIO()
        with wave.open(stream, "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(rate)
            wav.writeframes(samples.tobytes())
        stream.seek(0)
        return pygame.mixer.Sound(stream)

    def play(self, name, volume=.45, *, pan=0.0):
        if self.muted or self.volume <= 0 or name not in self.sounds:
            return
        channel = self.sounds[name].play()
        if channel is not None:
            gain = volume * self.volume
            channel.set_volume(gain * (1 - .8 * max(0, pan)),
                               gain * (1 + .8 * min(0, pan)))

    def toggle(self):
        self.muted = not self.muted
        if self.muted and pygame.mixer.get_init():
            pygame.mixer.stop()
