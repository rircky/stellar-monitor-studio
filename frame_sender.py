"""Emissor STF1 para um transporte fornecido pelo chamador."""
import math
from threading import Lock
from time import monotonic

from frame_protocol import decode, encode


class ReceiverIdleTimeout(TimeoutError):
    """The firmware reports that it discarded a partial frame."""


class ReceiverFrameRejected(RuntimeError):
    """The receiver rejected this frame without displaying it."""


class FrameSender:
    """Envia um quadro por vez e só confirma o ACK da sequência esperada.

    write_packet recebe o pacote e o prazo absoluto (monotonic), e retorna
    quantos bytes escreveu. read_line recebe o mesmo prazo e retorna uma
    linha completa em bytes, ou b'' quando o prazo se esgota.
    """

    def __init__(self, write_packet, read_line, *, initial_sequence=1, compact=False, local_animation=False):
        self._write_packet = write_packet
        self._read_line = read_line
        self._next_sequence = initial_sequence
        self._failed = False
        self.compact = compact
        self.local_animation = local_animation
        self._lock = Lock()

    def send(self, image, *, timeout):
        return self._send(lambda sequence: (sequence, encode(image, sequence, compact=self.compact)), timeout)

    def send_encoded(self, packet, *, timeout):
        sequence, _ = decode(packet)
        def prepare(expected):
            if sequence != expected:
                raise ValueError(f'Sequência STF1 esperada: {expected}')
            return sequence, packet

        return self._send(prepare, timeout)

    def _send(self, prepare_packet, timeout):
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError('O prazo do quadro deve ser positivo e finito')
        if not self._lock.acquire(blocking=False):
            raise RuntimeError('Já existe um quadro STF1 em trânsito')
        try:
            if self._failed:
                raise RuntimeError('Sessão STF1 interrompida')
            sequence, packet = prepare_packet(self._next_sequence)
            deadline = monotonic() + timeout

            # Após uma falha, parte do quadro pode ainda estar no receptor.
            self._failed = True
            if self._write_packet(packet, deadline) != len(packet):
                raise OSError('Escrita incompleta do quadro STF1')

            ack = f'ACK {sequence}'.encode('ascii')
            errors = (f'ERR CRC {sequence}'.encode('ascii'),
                      f'ERR HEADER {sequence}'.encode('ascii'),
                      f'ERR SAVE {sequence}'.encode('ascii'),
                      b'ERR DISPLAY_INIT')
            while monotonic() < deadline:
                line = self._read_line(deadline)
                if not line or monotonic() >= deadline:
                    break
                if not line.endswith(b'\n'):
                    continue
                line = line.rstrip(b'\r\n')
                if line == ack:
                    self._next_sequence = (sequence + 1) & 0xffffffff
                    self._failed = False
                    return sequence
                if line == b'ERR TIMEOUT' or line.startswith(b'ERR TIMEOUT '):
                    raise ReceiverIdleTimeout(line.decode('ascii', errors='replace'))
                if line in errors or line.startswith(b'READY STF1 '):
                    raise ReceiverFrameRejected(line.decode('ascii', errors='replace'))
            raise TimeoutError(f'ACK STF1 ausente para o quadro {sequence}')
        finally:
            self._lock.release()


def simulate_send(image):
    """Devolve a sequência confirmada e o pacote validado em memória."""
    packet = b''
    response = b''

    def write_packet(data, _deadline):
        nonlocal packet, response
        sequence, _ = decode(data)
        packet = data
        response = f'ACK {sequence}\r\n'.encode('ascii')
        return len(data)

    sender = FrameSender(write_packet, lambda _deadline: response)
    return sender.send(image, timeout=2.0), packet
