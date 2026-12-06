"""Empacota uma animação de espera para a flash do visor, sem usar USB."""
import argparse
import itertools
import struct
import zlib
from pathlib import Path

from PIL import Image

from frame_protocol import SIZE, pixels_rgb565
from theme import atomic_save
from visor_player import ANIMATION_SUFFIXES, Animation

SECTOR = 4096
PARTITION = 0x160000
SNAPSHOTS = SECTOR + 2 * ((16 + SIZE + SECTOR - 1) // SECTOR) * SECTOR
SLOT = ((PARTITION - SNAPSHOTS) // (2 * SECTOR)) * SECTOR
CAPACITY = SLOT - 16
SIZES = (60, 80, 120, 240)
HEADER = struct.Struct('<4sHHIII')  # magic, width, height, frames, bytes, CRC
FRAME = struct.Struct('<IB3xI')    # milliseconds, encoding, bytes
RUN = struct.Struct('<HH')        # repetitions, pixel
MAGIC = b'SAN1'


def compressed_frame(data):
    runs = bytearray()
    for (pixel,), group in itertools.groupby(struct.iter_unpack('<H', data)):
        repetitions = sum(1 for _ in group)
        runs.extend(RUN.pack(repetitions, pixel))
        if len(runs) >= len(data):
            return 0, data
    return 1, runs


def pack(path, *, size, fps):
    if size not in SIZES or not isinstance(fps, int) or not 1 <= fps <= 30:
        raise ValueError('Escolha um tamanho suportado e uma taxa de 1 a 30 FPS')
    if path.suffix.lower() not in ANIMATION_SUFFIXES:
        raise ValueError('Selecione um GIF ou WebP animado')
    animation = Animation(path)
    payload = bytearray()
    last_pixels = None
    frames = 0
    duration = round(animation.ends[-1] * 1000)
    remaining = 0

    def append_frame():
        nonlocal frames
        if last_pixels is None:
            return
        encoding, data = compressed_frame(last_pixels)
        if len(payload) + FRAME.size + len(data) + HEADER.size > CAPACITY:
            raise ValueError(f'Animação excede {CAPACITY} bytes. Reduza a duração, resolução ou FPS.')
        payload.extend(FRAME.pack(remaining, encoding, len(data)))
        payload.extend(data)
        frames += 1

    try:
        for index in range((duration * fps + 999) // 1000):
            start = round(index * 1000 / fps)
            end = min(duration, round((index + 1) * 1000 / fps))
            if end <= start:
                break
            pixels = pixels_rgb565(animation.frame(start / 1000).resize((size, size), Image.Resampling.LANCZOS))
            if pixels == last_pixels:
                remaining += end - start
            else:
                append_frame()
                last_pixels = pixels
                remaining = end - start
        append_frame()
    finally:
        animation.close()

    return HEADER.pack(MAGIC, size, size, frames, len(payload), zlib.crc32(payload)) + payload, duration


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('animacao', type=Path, help='Arquivo GIF ou WebP animado')
    parser.add_argument('--tamanho', type=int, choices=SIZES, default=120)
    parser.add_argument('--fps', type=int, default=8)
    parser.add_argument('--saida', type=Path, help='Caminho do pacote .san')
    args = parser.parse_args()
    try:
        package, duration = pack(args.animacao, size=args.tamanho, fps=args.fps)
        if args.saida:
            atomic_save(args.saida, package)
        _, _, _, frames, _, _ = HEADER.unpack_from(package)
        print(f'{args.tamanho} × {args.tamanho}; {args.fps} FPS de amostragem; '
              f'{duration / 1000:.3f} s; {frames} quadros armazenados.')
        print(f'{len(package):,} de {CAPACITY:,} bytes ({len(package) / CAPACITY:.1%}).')
    except (OSError, ValueError, struct.error) as error:
        parser.exit(1, f'Animação recusada: {error}\n')


if __name__ == '__main__':
    main()
