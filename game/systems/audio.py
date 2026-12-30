"""Procedural 16-bit PCM sound effects and background music."""

from array import array
import math
import os
import random
from typing import Dict, List, Optional, Tuple

import pygame

from game.constants import AUDIO_SAMPLE_RATE
from game.systems.settings import GameSettings
from game.systems.web import IS_WEB


class AudioManager:
    """Generates procedural sound effects and plays the music tracks."""

    def __init__(self, settings: GameSettings, music_dir: str) -> None:
        """Initialize pygame.mixer safely and synthesize all sound buffers."""
        self.settings: GameSettings = settings
        self.available: bool = False
        self.sounds: Dict[str, pygame.mixer.Sound] = {}
        self.music_dir: str = music_dir
        self.music_name: str = ""
        self._init_mixer()

    def _init_mixer(self) -> None:
        """Attempt to initialize pygame.mixer; degrade gracefully if no audio device exists."""
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=AUDIO_SAMPLE_RATE, size=-16, channels=1, buffer=512)
            self.available = True
            self._generate_all_sounds()
            self.apply_volume()
        except pygame.error:
            self.available = False

    def _make_sound(self, samples: array) -> Optional[pygame.mixer.Sound]:
        """Create a pygame.mixer.Sound from a 16-bit signed PCM array."""
        if not self.available:
            return None
        try:
            init_info = pygame.mixer.get_init()
            channels = init_info[2] if init_info else 1
            # The browser mixer runs at 44100 Hz: repeat samples, or the sound plays twice as fast
            repeat = max(1, round(init_info[0] / AUDIO_SAMPLE_RATE)) if init_info else 1
            if repeat > 1:
                samples = array("h", [s for s in samples for _ in range(repeat)])
            if channels == 2:
                stereo = array("h")
                for s in samples:
                    stereo.append(s)
                    stereo.append(s)
                return pygame.mixer.Sound(buffer=stereo.tobytes())
            return pygame.mixer.Sound(buffer=samples.tobytes())
        except pygame.error:
            return None

    def _generate_all_sounds(self) -> None:
        """Synthesize click, stamp, success, error, page_turn, and coin."""
        self.sounds["click"] = self._synth_click()
        self.sounds["stamp"] = self._synth_stamp()
        self.sounds["success"] = self._synth_arpeggio([(523.25, 0.08), (659.25, 0.08), (783.99, 0.09), (1046.5, 0.18)])
        self.sounds["error"] = self._synth_error()
        self.sounds["page"] = self._synth_page_turn()
        self.sounds["whoosh"] = self._synth_whoosh()
        self.sounds["heartbeat"] = self._synth_heartbeat()
        self.sounds["alarm"] = self._synth_arpeggio([(622.25, 0.13), (440.0, 0.13), (622.25, 0.13), (440.0, 0.24)])
        self.sounds["coin"] = self._synth_arpeggio([(987.77, 0.05), (1318.51, 0.14)])

    def _synth_click(self) -> Optional[pygame.mixer.Sound]:
        """Short crisp UI button click."""
        n = int(AUDIO_SAMPLE_RATE * 0.035)
        buf = array("h")
        for i in range(n):
            t = i / AUDIO_SAMPLE_RATE
            env = (1.0 - i / n) ** 2
            val = math.sin(2.0 * math.pi * (900.0 - 450.0 * (i / n)) * t) * env
            buf.append(int(val * 12000))
        return self._make_sound(buf)

    def _synth_stamp(self) -> Optional[pygame.mixer.Sound]:
        """Heavy mechanical rubber-stamp thump."""
        n = int(AUDIO_SAMPLE_RATE * 0.16)
        buf = array("h")
        rng = random.Random(42)
        for i in range(n):
            t = i / AUDIO_SAMPLE_RATE
            env = (1.0 - i / n) ** 1.8
            freq = 135.0 * (0.45 + 0.55 * (1.0 - i / n))
            thump = math.sin(2.0 * math.pi * freq * t)
            noise = (rng.random() * 2.0 - 1.0) * (0.45 if i < n * 0.25 else 0.15)
            val = max(-1.0, min(1.0, (0.75 * thump + 0.35 * noise) * env))
            buf.append(int(val * 22000))
        return self._make_sound(buf)

    def _synth_arpeggio(self, notes: List[Tuple[float, float]]) -> Optional[pygame.mixer.Sound]:
        """Bright triangle/sine arpeggio for coin or success jingles."""
        buf = array("h")
        for freq, dur in notes:
            n = int(AUDIO_SAMPLE_RATE * dur)
            for i in range(n):
                t = i / AUDIO_SAMPLE_RATE
                env = min(1.0, i / 120.0) * ((1.0 - i / n) ** 0.7)
                s1 = math.sin(2.0 * math.pi * freq * t)
                s2 = 0.35 * math.sin(2.0 * math.pi * (freq * 2.0) * t)
                val = (s1 + s2) * 0.75 * env
                buf.append(int(max(-1.0, min(1.0, val)) * 16000))
        return self._make_sound(buf)

    def _synth_error(self) -> Optional[pygame.mixer.Sound]:
        """Low buzzer sound for errors or denials."""
        n = int(AUDIO_SAMPLE_RATE * 0.24)
        buf = array("h")
        for i in range(n):
            t = i / AUDIO_SAMPLE_RATE
            freq = 165.0 if i < n // 2 else 130.0
            env = (1.0 - (i % (n // 2)) / (n // 2)) ** 0.4
            # Soft square-like wave
            raw = math.sin(2.0 * math.pi * freq * t) + 0.33 * math.sin(2.0 * math.pi * freq * 3.0 * t)
            buf.append(int(max(-1.0, min(1.0, raw * env)) * 14000))
        return self._make_sound(buf)

    def _synth_whoosh(self) -> Optional[pygame.mixer.Sound]:
        """A plane passing by: noise that opens up and closes again."""
        n = int(AUDIO_SAMPLE_RATE * 0.7)
        buf = array("h")
        rng = random.Random(5)
        prev = 0.0
        for i in range(n):
            swell = math.sin(math.pi * i / n) ** 2
            k = 0.04 + 0.22 * swell
            prev += k * (rng.random() * 2.0 - 1.0 - prev)
            buf.append(int(max(-1.0, min(1.0, prev * swell * 2.2)) * 11000))
        return self._make_sound(buf)

    def _synth_heartbeat(self) -> Optional[pygame.mixer.Sound]:
        """Two low thumps."""
        n = int(AUDIO_SAMPLE_RATE * 0.42)
        buf = array("h")
        for i in range(n):
            t = i / AUDIO_SAMPLE_RATE
            val = 0.0
            for start, power in ((0.0, 1.0), (0.2, 0.7)):
                u = t - start
                if u >= 0:
                    val += power * math.sin(2.0 * math.pi * 62.0 * u) * math.exp(-u * 17.0) * min(1.0, u * 220)
            buf.append(int(max(-1.0, min(1.0, val)) * 26000))
        return self._make_sound(buf)

    def _synth_page_turn(self) -> Optional[pygame.mixer.Sound]:
        """Soft filtered noise swish resembling turning paper."""
        n = int(AUDIO_SAMPLE_RATE * 0.11)
        buf = array("h")
        rng = random.Random(99)
        prev = 0.0
        for i in range(n):
            u = i / n
            env = math.sin(math.pi * u) ** 1.3
            white = rng.random() * 2.0 - 1.0
            prev = 0.7 * prev + 0.3 * white
            buf.append(int(max(-1.0, min(1.0, prev * env)) * 10000))
        return self._make_sound(buf)

    def play_music(self, name: str) -> None:
        """Loop data/music/<name>.ogg; asking for the track that already plays changes nothing."""
        if not self.available or name == self.music_name:
            return
        try:
            pygame.mixer.music.load(os.path.join(self.music_dir, f"{name}.ogg"))
            pygame.mixer.music.play(loops=-1, fade_ms=0 if IS_WEB else 800)
            self.music_name = name
            self.apply_volume()
        except pygame.error:
            pass

    def apply_volume(self) -> None:
        """Apply current SFX/music volume and mute state from self.settings."""
        if not self.available:
            return
        sfx_vol = 0.0 if self.settings.muted else self.settings.sfx_volume
        mus_vol = 0.0 if self.settings.muted else self.settings.music_volume
        for snd in self.sounds.values():
            if snd is not None:
                snd.set_volume(sfx_vol)
        pygame.mixer.music.set_volume(mus_vol)

    def toggle_mute(self) -> bool:
        """Toggle mute setting and immediately update mixer volumes."""
        self.settings.muted = not self.settings.muted
        self.apply_volume()
        return self.settings.muted

    def play(self, name: str) -> None:
        """Play a named sound effect ('click', 'stamp', 'success', 'error', 'page', 'coin')."""
        if not self.available or self.settings.muted:
            return
        snd = self.sounds.get(name)
        if snd is not None:
            try:
                snd.play()
            except pygame.error:
                pass
