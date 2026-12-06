"""Protocolo experimental de quadros v1. Somente memória/arquivos; sem USB."""
import itertools
import struct
import zlib
from PIL import Image

WIDTH = HEIGHT = 240
SIZE = WIDTH * HEIGHT * 2
MAGIC = b'STF1'
COMPACT_MAGIC = b'STZ1'
RUN = struct.Struct('<HH')
HEADER = struct.Struct('<4sIHHII')  # magic, sequence, width, height, bytes, CRC32


def rgb565(image):
    if image.size != (WIDTH, HEIGHT):
        raise ValueError('Resolução deve ser 240x240')
    return pixels_rgb565(image)


def pixels_rgb565(image):
    rgba = image.convert('RGBA')
    base = Image.new('RGBA', rgba.size, (0, 0, 0, 255))
    base.alpha_composite(rgba)
    raw = base.convert('RGB').tobytes()
    out = bytearray(len(raw) // 3 * 2)
    for i, (r, g, b) in enumerate(struct.iter_unpack('BBB', raw)):
        struct.pack_into('<H', out, i * 2, ((r & 248) << 8) | ((g & 252) << 3) | (b >> 3))
    return bytes(out)


def compact_pixels(data):
    """Run-length encode RGB565, keeping the original when compression costs more."""
    runs = bytearray()
    for (pixel,), group in itertools.groupby(struct.iter_unpack('<H', data)):
        repetitions = sum(1 for _ in group)
        runs.extend(RUN.pack(repetitions, pixel))
        if len(runs) >= len(data):
            return 0, data
    return 1, runs


def encode(image, sequence=1, *, compact=False):
    if not isinstance(sequence, int) or not 0 <= sequence <= 0xffffffff:
        raise ValueError('Sequência inválida')
    data = rgb565(image)
    encoding, payload = compact_pixels(data) if compact else (0, data)
    magic = COMPACT_MAGIC if encoding else MAGIC
    return HEADER.pack(magic, sequence, WIDTH, HEIGHT, len(payload), zlib.crc32(payload)) + payload


def decode(packet):
    if len(packet) != HEADER.size + SIZE:
        raise ValueError('Tamanho do quadro inválido')
    magic, sequence, w, h, size, crc = HEADER.unpack_from(packet)
    if (magic, w, h, size) != (MAGIC, WIDTH, HEIGHT, SIZE):
        raise ValueError('Cabeçalho inválido')
    data = packet[HEADER.size:]
    if zlib.crc32(data) != crc:
        raise ValueError('CRC32 divergente')
    return sequence, data


def preview(data):
    if len(data) != SIZE:
        raise ValueError('Tamanho RGB565 inválido')
    pixels = bytearray(WIDTH * HEIGHT * 3)
    for i, (v,) in enumerate(struct.iter_unpack('<H', data)):
        r, g, b = v >> 11, (v >> 5) & 63, v & 31
        pixels[i*3:i*3+3] = bytes(((r<<3)|(r>>2), (g<<2)|(g>>4), (b<<3)|(b>>2)))
    return Image.frombytes('RGB', (WIDTH, HEIGHT), bytes(pixels))
