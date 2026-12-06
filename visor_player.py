"""Renderiza e atualiza o visor sem abrir a interface gráfica."""
import argparse
from hashlib import sha256
import json
import math
import os
import signal
import socket
from bisect import bisect_right
from dataclasses import asdict, dataclass
from pathlib import Path
from threading import Event
from time import monotonic

from PIL import Image, ImageOps

from app_paths import ROOT
from sensors import LinuxSensors
from stf_usb import LocalScene, reconnecting_stream
from theme import atomic_save, render
from theme_library import ThemeLibrary


PROFILE = 'programacao.json'
LOCAL_MANIFEST = 'animacao-local.json'
ANIMATION_SUFFIXES = {'.gif', '.webp'}


def library(root, folder, suffixes):
    return sorted(path.name for path in (root / folder).iterdir()
                  if path.is_file() and path.suffix.lower() in suffixes)


def asset(root, folder, name, suffixes):
    if not isinstance(name, str) or name != Path(name).name:
        raise ValueError(f'Arquivo inválido em {folder}/')
    path = root / folder / name
    if path.suffix.lower() not in suffixes or not path.is_file():
        raise ValueError(f'Arquivo não encontrado em {folder}/: {name}')
    return path


@dataclass(frozen=True)
class Profile:
    theme: str = 'tema_exemplo_indicadores.json'
    info_seconds: float = 15
    animation_seconds: float = 8

    def validate(self, root):
        for duration in (self.info_seconds, self.animation_seconds):
            if isinstance(duration, bool) or not isinstance(duration, (int, float)) or not math.isfinite(duration) or not 1 <= duration <= 86400:
                raise ValueError('Informe durações entre 1 e 86.400 segundos')
        ThemeLibrary(root).path_for(self.theme)

    def save(self, root):
        self.validate(root)
        atomic_save(root / PROFILE, json.dumps(asdict(self), ensure_ascii=False, indent=2).encode())

    @classmethod
    def load(cls, root):
        path = root / PROFILE
        data = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
        if not isinstance(data, dict):
            raise ValueError('Programação do visor inválida')
        profile = cls(**{key: data[key] for key in ('theme', 'info_seconds', 'animation_seconds') if key in data})
        profile.validate(root)
        return profile


class Animation:
    """Indexa os tempos do GIF/WebP e mantém em memória apenas o quadro atual."""

    def __init__(self, path):
        self.image = Image.open(path)
        try:
            if not getattr(self.image, 'is_animated', False):
                raise ValueError(f'O arquivo não contém animação: {path.name}')
            self.ends = []
            elapsed = 0.0
            for index in range(self.image.n_frames):
                self.image.seek(index)
                # Pillow's WebP decoder resolves frame duration at load time.
                self.image.load()
                elapsed += max(0.02, self.image.info.get('duration', 100) / 1000)
                self.ends.append(elapsed)
        except Exception:
            self.close()
            raise

    def frame(self, elapsed):
        index = bisect_right(self.ends, elapsed % self.ends[-1])
        self.image.seek(min(index, len(self.ends) - 1))
        frame = ImageOps.contain(self.image.convert('RGBA'), (240, 240), Image.Resampling.LANCZOS)
        result = Image.new('RGBA', (240, 240), (0, 0, 0, 255))
        result.alpha_composite(frame, ((240 - frame.width) // 2, (240 - frame.height) // 2))
        return result

    def close(self):
        self.image.close()


def load_theme(root, profile):
    profile.validate(root)
    theme = ThemeLibrary(root).document(profile.theme)
    render(theme, {})
    return theme


class Playback:
    def __init__(self, root, profile, *, clock=monotonic, collector=None):
        self.profile = profile
        self.theme = load_theme(root, profile)
        self.clock = clock
        self.collector = collector or LinuxSensors()
        self.readings = None
        self.sampled_at = 0.0
        self.started = clock()
        self.since = None
        self.phase = 0
        self.frame_started = None
        self.frame_latency = 0.5
        self.local_animation = True

    @property
    def showing_info(self):
        return self.phase % 2 == 0

    @property
    def duration(self):
        return self.profile.info_seconds if self.showing_info else self.profile.animation_seconds

    def set_local_animation(self, available):
        if available == self.local_animation:
            return
        self.local_animation = available
        if not available and not self.showing_info:
            self.phase += 1
        self.since = None

    def acknowledge_display(self):
        now = self.clock()
        if self.showing_info and self.frame_started is not None:
            self.frame_latency = max(0.1, now - self.frame_started)
            self.frame_started = None
        if self.since is not None:
            return False
        self.since = now
        return True

    def wait_budget(self, maximum):
        if not self.local_animation:
            return maximum
        if self.since is None:
            return 0
        remaining = max(0, self.since + self.duration - self.clock())
        # Reserve time for the last information frame to reach the display.
        if self.showing_info and remaining > maximum + self.frame_latency + 0.1:
            return maximum
        return remaining

    def next_frame(self):
        now = self.clock()
        if self.local_animation and self.since is not None and now - self.since >= self.duration:
            self.phase += 1
            self.since = None
        if not self.showing_info:
            return LocalScene(self.phase)
        self.frame_started = now
        if self.readings is None or now - self.sampled_at >= 1.0:
            self.readings = self.collector.sample()
            self.sampled_at = now
        return render(self.theme, self.readings, elapsed=now - self.started)[0]


def validate_programming(root, profile):
    load_theme(root, profile)


def notify_ready():
    address = os.environ.get('NOTIFY_SOCKET')
    if address:
        if address.startswith('@'):
            address = '\0' + address[1:]
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as service:
            service.sendto(b'READY=1', address)


def identify_local_animation(root):
    manifest = root / LOCAL_MANIFEST
    if not manifest.is_file():
        return None
    try:
        data = json.loads(manifest.read_text(encoding='utf-8'))
        path = asset(root, 'animes', data['source'], ANIMATION_SUFFIXES)
        crc = data['crc']
        if (not isinstance(crc, str) or len(crc) != 8 or
            any(char not in '0123456789abcdef' for char in crc) or
            sha256(path.read_bytes()).hexdigest() != data['sha256']):
            return None
        return path.name, crc
    except (OSError, KeyError, TypeError, ValueError):
        return None


def local_animation_settings(root):
    try:
        data = json.loads((root / LOCAL_MANIFEST).read_bytes())
        size, fps = data['size'], data['fps']
        if type(size) is int and type(fps) is int and 1 <= fps <= 30:
            return size, fps
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--biblioteca', type=Path, default=ROOT)
    parser.add_argument('--validar', action='store_true', help='Valida a programação sem usar USB')
    args = parser.parse_args()
    stop = Event()
    for signum in (signal.SIGINT, signal.SIGTERM):
        signal.signal(signum, lambda *_: stop.set())
    try:
        profile = Profile.load(args.biblioteca)
        if args.validar:
            validate_programming(args.biblioteca, profile)
            print('Programação válida.')
            return
        playback = Playback(args.biblioteca, profile)

        def on_ack(_sequence):
            if playback.acknowledge_display():
                print(f'Informações · {profile.info_seconds:g} s', flush=True)
                if playback.phase == 0:
                    notify_ready()

        def on_local(crc):
            if playback.acknowledge_display():
                print(f'Animação local no ESP32 · {crc} · {profile.animation_seconds:g} s', flush=True)

        def on_connect(compact, has_animation):
            playback.set_local_animation(has_animation)
            print('Transporte USB: STZ1 compacto' if compact else 'Transporte USB: STF1 compatível', flush=True)
            if not has_animation:
                print('Sem animação local no ESP32. Exibindo informações continuamente.', flush=True)

        reconnecting_stream(
            playback.next_frame,
            on_ack,
            lambda: None,
            stop,
            on_local=on_local,
            managed=True,
            wait_budget=playback.wait_budget,
            on_connect=on_connect,
            on_retry=lambda error: print(f'Reconectando o ESP32: {error}', flush=True),
        )
    except (OSError, RuntimeError, ValueError, TypeError, KeyError) as error:
        parser.exit(1, f'Visor interrompido: {error}\n')


if __name__ == '__main__':
    main()
