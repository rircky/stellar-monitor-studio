"""Offline backup validation. Never accesses serial or writes firmware."""
from pathlib import Path
import hashlib
import re
import subprocess
from dataclasses import dataclass

from hardware_config import MAC_PATTERN

SIZE=4*1024*1024
FILES=('flash-01.bin','flash-02.bin','stellar_monitor.py','stellar-monitor.service.txt','flash-id.txt','security-info.txt')
BASE=Path.home()/'stellar-backup-original'

@dataclass(frozen=True)
class Verification:
    valid: bool
    message: str
    sha256: str=''
    mac: str=''

def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(262144),b''): h.update(chunk)
    return h.hexdigest()

def validate(folder):
    folder=Path(folder)
    try:
        for name in (*FILES,'SHA256SUMS'):
            p=folder/name
            if p.is_symlink() or not p.is_file(): raise ValueError('Arquivo ausente ou não regular: '+name)
        if (folder/'SHA256SUMS').stat().st_size>16384: raise ValueError('Manifesto excessivo')
        expected={}
        for line in (folder/'SHA256SUMS').read_text().splitlines():
            m=re.fullmatch(r'([a-fA-F0-9]{64}) [ *]([^/\\]+)',line)
            if not m or m[2] not in FILES or m[2] in expected: raise ValueError('Manifesto inválido')
            expected[m[2]]=m[1].lower()
        if set(expected)!=set(FILES): raise ValueError('Manifesto incompleto')
        for name in FILES:
            p=folder/name
            if name.startswith('flash-') and name.endswith('.bin'):
                if p.stat().st_size!=SIZE: raise ValueError('Tamanho inválido: '+name)
            elif not 0<p.stat().st_size<=16*1024*1024: raise ValueError('Tamanho inválido: '+name)
            if digest(p)!=expected[name]: raise ValueError('SHA-256 divergente: '+name)
        if expected[FILES[0]]!=expected[FILES[1]]: raise ValueError('Leituras divergentes')
        with (folder/FILES[0]).open('rb') as a,(folder/FILES[1]).open('rb') as b:
            while True:
                x,y=a.read(262144),b.read(262144)
                if x!=y: raise ValueError('Conteúdo binário divergente')
                if not x: break
        ident=(folder/'flash-id.txt').read_text(errors='replace')
        sec=(folder/'security-info.txt').read_text(errors='replace')
        identities = [re.search(r'MAC:\s*(' + MAC_PATTERN + r')\b', text, re.I)
                      for text in (ident, sec)]
        if (not all(identities) or any('ESP32-C3' not in text for text in (ident, sec))
                or identities[0].group(1).lower() != identities[1].group(1).lower()):
            raise ValueError('Identificações divergentes nos registros do ESP32-C3')
        mac = identities[0].group(1).lower()
        if not re.search(r'Detected flash size:\s*4\s*MB\b',ident,re.I): raise ValueError('Capacidade não confirmada')
        for label in ('Secure Boot','Flash Encryption'):
            if not re.search(label+r':\s*Disabled\b',sec,re.I): raise ValueError('Segurança não confirmada: '+label)
        return Verification(True,'Duas leituras idênticas de 4 MiB; seis arquivos conferidos. Restauração física não testada.',expected[FILES[0]], mac)
    except (OSError,ValueError) as e:
        return Verification(False,str(e))

def history(base=BASE):
    return sorted((p for p in Path(base).glob('esp32-c3-*') if p.is_dir() and not p.is_symlink()),reverse=True)

def service_state():
    try:
        p=subprocess.run(['systemctl','--user','is-active','stellar-monitor.service'],capture_output=True,text=True,timeout=3)
        return p.stdout.strip() or 'não identificado'
    except (OSError,subprocess.TimeoutExpired): return 'não consultado'
