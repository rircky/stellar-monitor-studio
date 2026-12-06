#!/usr/bin/env python3
"""Laboratório offline: não importa serial, não usa esptool nem systemctl."""
import argparse
import json
import tempfile
from pathlib import Path
from theme import default, render, METRICS
from frame_protocol import encode, decode, preview, SIZE, HEADER
from frame_sender import simulate_send


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tema', type=Path, help='Tema JSON existente; padrão: tema inicial')
    parser.add_argument('--cpu', type=float, default=35.0)
    parser.add_argument('--gpu', type=float, default=45.0)
    parser.add_argument('--fase', type=float, default=0.0, help='Tempo de animação simulado em segundos')
    parser.add_argument('--simular-envio', action='store_true',
                        help='Simula em memória a recepção e o ACK do quadro STF1')
    args = parser.parse_args()
    import math
    if not all(math.isfinite(v) for v in (args.cpu,args.gpu,args.fase)) or args.fase < 0:
        parser.error('Valores devem ser finitos; fase >= 0')
    theme = json.loads(args.tema.read_text(encoding='utf-8')) if args.tema else default()
    values = dict(METRICS, **{'CPU temperatura':f'{args.cpu:.1f} °C', 'GPU temperatura':f'{args.gpu:.1f} °C'})
    image, _ = render(theme, values, elapsed=args.fase)
    if args.simular_envio:
        sequence, packet = simulate_send(image)
        print(f'ACK {sequence} confirmado pelo receptor simulado.')
    else:
        packet = encode(image)
    seq, payload = decode(packet)
    target = Path(tempfile.mkdtemp(prefix='stellar-lab-', dir=Path.cwd()))
    (target/'quadro.stf').write_bytes(packet)
    preview(payload).save(target/'visor-rgb565.png')
    image.save(target/'original.png')
    print(f'SIMULADO / OFFLINE — quadro {seq}; RGB565 {SIZE} bytes; cabeçalho {HEADER.size} bytes; CRC32 OK')
    print(f'Arquivos: {target}')
    print('Nenhum acesso USB, nenhuma gravação de firmware.')

if __name__ == '__main__': main()
