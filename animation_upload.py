"""Salva no ESP32 um pacote de animação criado no Studio."""
import argparse
from hashlib import sha256
import json
import struct
import zlib
from pathlib import Path
from time import monotonic

from animation_pack import CAPACITY, HEADER, MAGIC, SIZES, pack
from stf_usb import configure_managed, open_approved_device
from theme import atomic_save
from visor_player import ANIMATION_SUFFIXES, LOCAL_MANIFEST, ROOT

BLOCK = 1024


def fingerprint(package):
    if len(package) < HEADER.size or len(package) > CAPACITY:
        raise ValueError('Tamanho do pacote de animação inválido')
    magic, width, height, count, length, crc = HEADER.unpack_from(package)
    if (magic != MAGIC or width != height or width not in SIZES or count == 0 or
        length != len(package) - HEADER.size or crc != zlib.crc32(package[HEADER.size:])):
        raise ValueError('Pacote de animação ou CRC inválido')
    return f'{crc:08x}'


def exchange(port, message, timeout=5):
    port.write_timeout = timeout
    if port.write(message) != len(message):
        raise OSError('Escrita USB incompleta')
    end = monotonic() + timeout
    while monotonic() < end:
        port.timeout = max(0, end - monotonic())
        line = port.read_until(b'\n', size=128)
        if line.endswith(b'\n') and line.startswith(b'ANIM '):
            return line.rstrip(b'\r\n')
        if not line:
            break
    raise TimeoutError('O ESP32 não confirmou a operação de animação')


def put_animation(port, package):
    crc = fingerprint(package)

    def expect(message, wanted, timeout=5):
        reply = exchange(port, message, timeout)
        if reply != wanted:
            raise RuntimeError(f'Esperado {wanted.decode()}, recebido {reply.decode(errors="replace")}')

    port.reset_input_buffer()
    expect(b'@', b'ANIM READY 1024')
    expect(struct.pack('<I', len(package)), b'ANIM MORE 0')
    for start in range(0, len(package), BLOCK):
        end = min(start + BLOCK, len(package))
        wanted = f'ANIM MORE {end}' if end < len(package) else f'ANIM SAVED {crc}'
        expect(package[start:end], wanted.encode(), timeout=12 if end == len(package) else 5)
    return crc


def record_source(root, path, crc, *, size=None, fps=None):
    if path.parent.resolve() == (root / 'animes').resolve():
        manifest = {'source': path.name, 'sha256': sha256(path.read_bytes()).hexdigest(), 'crc': crc}
        if size is not None and fps is not None:
            manifest.update(size=size, fps=fps)
        target = root / LOCAL_MANIFEST
        data = json.dumps(manifest, indent=2).encode()
        if not target.is_file() or target.read_bytes() != data:
            atomic_save(target, data)


def upload_source(root, path, *, size, fps):
    package, _ = pack(path, size=size, fps=fps)
    with open_approved_device() as port:
        crc = put_animation(port, package)
    record_source(root, path, crc, size=size, fps=fps)
    return crc


def install_for_programming(package):
    """Confirma compatibilidade e grava somente se o conteúdo não estiver na flash."""
    crc = fingerprint(package)
    with open_approved_device() as port:
        port.reset_input_buffer()
        current = configure_managed(port).split()
        if current[:3] == [b'ANIM', b'STATUS', crc.encode('ascii')]:
            return crc, False
        return put_animation(port, package), True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arquivo', nargs='?', type=Path, help='GIF, WebP ou pacote .san')
    parser.add_argument('--tamanho', type=int, choices=SIZES, default=120)
    parser.add_argument('--fps', type=int, default=8)
    parser.add_argument('--status', action='store_true', help='Consulta o contador de quadros locais')
    args = parser.parse_args()
    try:
        if args.status:
            with open_approved_device() as port:
                port.reset_input_buffer()
                print(exchange(port, b'%').decode())
        elif args.arquivo is None:
            parser.error('Informe uma animação ou use --status')
        elif args.arquivo.suffix.lower() in ANIMATION_SUFFIXES:
            print(f'ANIM SAVED {upload_source(ROOT, args.arquivo, size=args.tamanho, fps=args.fps)}')
        else:
            with open_approved_device() as port:
                print(f'ANIM SAVED {put_animation(port, args.arquivo.read_bytes())}')
    except (OSError, RuntimeError, ValueError) as error:
        parser.exit(1, f'Animação não salva: {error}\n')


if __name__ == '__main__':
    main()
