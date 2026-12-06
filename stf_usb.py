"""Envia um quadro STF1 ao receptor USB aprovado, com confirmação."""
import argparse
import fcntl
import termios
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from time import monotonic, sleep

from backups import service_state
from hardware_config import registered_alias
from frame_protocol import decode
from frame_sender import FrameSender, ReceiverFrameRejected, ReceiverIdleTimeout
from devices import check_port, expected_device


BLOCK_SIZE = 1024
FAST_BLOCK = 8192
MANAGED_BLOCK = 256
COMPACT_BLOCK = 1024
PROBE_REPLY = b'STF1 OK 240 240 RGB565LE 1024'


def configure_managed(port):
    from animation_upload import exchange

    try:
        reply = exchange(port, b'&', timeout=1)
    except TimeoutError as error:
        raise RuntimeError('O ESP32 não confirmou o modo gerenciado. Verifique o firmware V0.7.8.') from error
    if reply != f'ANIM MANAGED {MANAGED_BLOCK}'.encode('ascii'):
        raise RuntimeError('Firmware incompatível com o ciclo local.')
    return exchange(port, b'%', timeout=1)


def connect_sender(port, *, timeout, initial_sequence=1, save=False, prefer_fast=False, paced=False, managed=False, compact=False):

    def write(data, deadline):
        port.write_timeout = max(0, deadline - monotonic())
        return port.write(data)

    def read(deadline):
        port.timeout = max(0, deadline - monotonic())
        return port.read_until(b'\n', size=128)

    # Wait for our probe after clearing queued startup output.
    port.reset_input_buffer()
    deadline = monotonic() + timeout
    if write(b'?', deadline) != 1:
        raise OSError('Escrita incompleta da consulta STF1')
    while monotonic() < deadline:
        line = read(deadline)
        if line in (PROBE_REPLY + b'\r\n', PROBE_REPLY + b'\n') and monotonic() < deadline:
            break
        if not line:
            raise TimeoutError('O receptor não confirmou o protocolo STF1')
    else:
        raise TimeoutError('O receptor não confirmou o protocolo STF1')

    block_size = BLOCK_SIZE
    use_compact = False
    has_animation = False
    if managed:
        animation_status = configure_managed(port)
        has_animation = animation_status.startswith(b'ANIM STATUS ')
        if not has_animation and animation_status != b'ANIM NONE':
            raise RuntimeError('O ESP32 retornou um estado de animação inesperado.')
        block_size = MANAGED_BLOCK
        if compact:
            deadline = monotonic() + min(0.35, timeout)
            if write(b'=', deadline) != 1:
                raise OSError('Consulta de compressão USB incompleta')
            reply = read(deadline).rstrip(b'\r\n')
            if reply == b'STF1 COMPACT 1024':
                block_size = COMPACT_BLOCK
                use_compact = True
            else:
                # Reassert the legacy block size even after a late reply.
                return connect_sender(port, timeout=timeout, initial_sequence=initial_sequence,
                                      managed=True, paced=True)
    elif prefer_fast:
        deadline = monotonic() + min(0.35, timeout)
        if write(b'~', deadline) != 1:
            raise OSError('Escrita incompleta da consulta USB rápida')
        reply = read(deadline).rstrip(b'\r\n')
        if reply == f'STF1 FAST {FAST_BLOCK}'.encode('ascii'):
            block_size = FAST_BLOCK
        elif reply != f'STF1 FAST {BLOCK_SIZE}'.encode('ascii'):
            # Reset the receiver to the legacy mode, even if a fast reply
            # arrived after the negotiation deadline.
            return connect_sender(port, timeout=timeout, initial_sequence=initial_sequence, save=save, paced=paced)

    if save:
        deadline = monotonic() + timeout
        if write(b'!', deadline) != 1:
            raise OSError('Escrita incompleta da preparação do salvamento')
        reply = read(deadline)
        if reply not in (b'SAVE STF1 READY\n', b'SAVE STF1 READY\r\n') or monotonic() >= deadline:
            raise RuntimeError('O receptor não confirmou o salvamento de quadros')

    def write_blocks(data, deadline):
        for start in range(0, len(data), block_size):
            if monotonic() >= deadline:
                raise TimeoutError('Prazo de envio STF1 esgotado')
            stop = min(start + block_size, len(data))
            chunk_size = (128 if managed else 256) if paced else block_size
            for offset in range(start, stop, chunk_size):
                end = min(offset + chunk_size, stop)
                if monotonic() >= deadline:
                    raise TimeoutError('Prazo de envio STF1 esgotado')
                written = write(data[offset:end], deadline)
                if written != end - offset:
                    return offset + written
                if paced and end < stop:
                    sleep(0.001)
            if stop == len(data):
                return stop
            expected = f'MORE {stop}'.encode('ascii')
            reply = read(deadline).rstrip(b'\r\n')
            if not reply or monotonic() >= deadline:
                raise TimeoutError(f'Receptor não confirmou o bloco que termina em {stop}')
            if reply.startswith(b'ERR TIMEOUT'):
                raise ReceiverIdleTimeout(f'Receptor perdeu os dados do quadro no bloco {stop}')
            if reply != expected:
                raise ReceiverFrameRejected(f'Resposta inesperada do receptor no bloco {stop}: {reply!r}')

    return FrameSender(write_blocks, read, initial_sequence=initial_sequence,
                       compact=use_compact, local_animation=has_animation)


def send_packet(port, packet, timeout=15.0, *, save=False):
    sequence, _ = decode(packet)
    sender = connect_sender(port, timeout=timeout, initial_sequence=sequence, save=save)
    return sender.send_encoded(packet, timeout=timeout)


def require_legacy_inactive():
    if service_state() != 'inactive':
        raise RuntimeError('O serviço original deve estar inativo durante o envio USB.')


@contextmanager
def open_approved_device():
    import serial

    require_legacy_inactive()
    device = expected_device()
    check_port(device.port)
    with serial.Serial(port=None, baudrate=115200, exclusive=True) as port:
        port.dtr = False
        port.rts = False
        port.port = device.alias
        port.open()
        fcntl.ioctl(port.fileno(), termios.TIOCEXCL)
        yield port


def send_to_approved_device(packet, *, save=False):
    decode(packet)
    with open_approved_device() as port:
        return send_packet(port, packet, save=save)


def stream_to_approved_device(images, on_ack):
    """Mantém uma única sessão USB para a sequência de imagens."""
    timeout = 5.0
    with open_approved_device() as port:
        sender = connect_sender(port, timeout=timeout)
        for image in images:
            require_legacy_inactive()
            on_ack(sender.send(image, timeout=timeout))


@dataclass(frozen=True)
class LocalScene:
    phase: int


def request_local_scene(port):
    from animation_upload import exchange

    reply = exchange(port, b'^', timeout=2).split()
    if len(reply) != 3 or reply[:2] != [b'ANIM', b'PLAY']:
        raise RuntimeError('O ESP32 não confirmou a animação local.')
    return reply[2].decode('ascii')


def reconnecting_stream(next_image, on_ack, on_wait, stop, *, frame_interval=1.0, on_local=None, prefer_fast=True, on_retry=None,
                        managed=False, wait_budget=None, on_connect=None):
    """Retoma apenas o receptor aprovado e solicita uma captura nova a cada envio."""
    from serial import SerialException, SerialTimeoutException

    timeout = 5.0
    retry_interval = 2.0
    waiting = False
    frame_retries = 0
    slow_link = not prefer_fast
    connection_retries = 0
    while not stop.is_set():
        require_legacy_inactive()
        opened = False
        sending = False
        connecting = True
        try:
            with open_approved_device() as port:
                opened = True
                sender = connect_sender(
                    port, timeout=2 if managed else timeout, prefer_fast=not slow_link,
                    paced=slow_link, managed=managed, compact=managed,
                )
                connecting = False
                connection_retries = 0
                waiting = False
                checked_local = None
                if on_connect is not None:
                    on_connect(sender.compact, sender.local_animation)
                while not stop.is_set():
                    image = next_image()
                    if image is None or stop.is_set():
                        return
                    require_legacy_inactive()
                    sending = True
                    if isinstance(image, LocalScene):
                        if checked_local != image.phase:
                            fingerprint = request_local_scene(port)
                            checked_local = image.phase
                            if on_local is not None:
                                on_local(fingerprint)
                    else:
                        checked_local = None
                        on_ack(sender.send(image, timeout=timeout))
                    sending = False
                    frame_retries = 0
                    delay = frame_interval if wait_budget is None else wait_budget(frame_interval)
                    if stop.wait(delay):
                        return
        except (OSError, RuntimeError) as error:
            if stop.is_set():
                return
            require_legacy_inactive()
            alias = registered_alias()
            disconnected = bool(alias and not Path(alias).exists()) or (
                opened and isinstance(error, SerialException)
                and not isinstance(error, SerialTimeoutException)
            )
            frame_failed = sending and (
                isinstance(error, (TimeoutError, SerialTimeoutException))
                or (managed and isinstance(error, ReceiverFrameRejected))
            )
            if frame_failed:
                frame_retries += 1
                slow_link = True
            if managed and opened and connecting and isinstance(error, TimeoutError):
                connection_retries += 1
            retry_probe = 0 < connection_retries <= 2 and connecting and isinstance(error, TimeoutError)
            if not disconnected and not retry_probe and (not frame_failed or frame_retries > 3):
                raise
            if not waiting:
                if on_retry is not None:
                    on_retry(error)
                on_wait()
                waiting = True
            if retry_probe or (managed and frame_failed) or isinstance(error, ReceiverIdleTimeout):
                stop.wait(0.25)
            else:
                stop.wait(retry_interval)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('quadro', type=Path)
    parser.add_argument('--salvar', action='store_true', help='Salva no ESP32 como quadro offline')
    args = parser.parse_args()
    try:
        sequence = send_to_approved_device(args.quadro.read_bytes(), save=args.salvar)
    except (ImportError, OSError, RuntimeError, ValueError) as error:
        parser.exit(1, f'Envio STF1 interrompido: {error}\n')
    print(f'ACK {sequence} recebido do ESP32.')


if __name__ == '__main__':
    main()
