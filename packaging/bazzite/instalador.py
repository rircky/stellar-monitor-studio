#!/usr/bin/env python3
"""Instalador local offline 1.0.2. Reusa as rotinas oficiais do Studio.
Não programa a flash por padrão. Não substitui a instalação antiga.
"""
import argparse
import datetime
import fcntl
import grp
import hashlib
import json
import os
from pathlib import Path
import platform
import pwd
import re
import shutil
import stat
import subprocess
import sys
import tempfile

BUNDLE = Path(__file__).resolve().parent
PAYLOAD = BUNDLE / 'payload'
sys.path.insert(0, str(PAYLOAD/'app'))
from app_paths import user_data
from hardware_config import config_path
from devices import eligible_devices, registered_alias, register_device
from visor_service import MARKER, UNIT
from visor_migration import configured_project

VERSION = '1.0.2'
DATA = user_data().parent
ROOT = user_data()/'runtime'
TARGET = user_data()/'bazzite'/VERSION
CONFIG = config_path().parent.parent
STATE = Path(os.environ.get('XDG_STATE_HOME') or Path.home()/'.local/state')
if not STATE.is_absolute(): STATE = Path.home()/'.local/state'
BACKUPS = STATE/'stellar-monitor-studio'/'installation-backups'
DESKTOP = DATA/'applications'/'stellar-monitor-studio-bazzite.desktop'
UNIT_FILE = CONFIG/'systemd/user'/UNIT
ICONS = {f'icon-{s}': DATA/f'icons/hicolor/{s}x{s}/apps/stellar-monitor-studio-bazzite.png' for s in (32,64,128,256)}
INTEGRATIONS = {'desktop':DESKTOP,'unit':UNIT_FILE,**ICONS}


def out(message): print(message, flush=True)
def fail(message): raise RuntimeError(message)


def call(argv, *, env=None, cwd=None, check=True, capture=False, timeout=120):
    return subprocess.run([str(a) for a in argv], env=env, cwd=cwd, check=check, text=True,
                          stdout=subprocess.PIPE if capture else None,
                          stderr=subprocess.STDOUT if capture else None, timeout=timeout)


def system(*args, check=True):
    try: return call(['systemctl','--user',*args],check=check,capture=True,timeout=55)
    except (OSError,subprocess.TimeoutExpired) as err:
        if check: raise RuntimeError(f'Serviço do usuário indisponível: {err}') from err
        return subprocess.CompletedProcess(args,1,'','')


def service_state():
    return {'active': system('is-active','--quiet',UNIT,check=False).returncode==0,
            'enabled': system('is-enabled',UNIT,check=False).stdout.strip(),
            'exec': system('show',UNIT,'-p','ExecStart','--value',check=False).stdout.strip()}


def ask(question):
    if not sys.stdin.isatty():
        out(question+' (sessão não interativa: adiado)'); return False
    try: return input(question+' [s/N] ').strip().casefold() in ('s','sim')
    except EOFError: return False


def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
    return h.hexdigest()


def atomic_write(path, content, mode=0o644):
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.is_symlink(): fail(f'Link inesperado: {path}')
    fd,tmp=tempfile.mkstemp(prefix='.stellar-',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(content); f.flush(); os.fsync(f.fileno())
        os.chmod(tmp,mode); os.replace(tmp,path)
    finally: Path(tmp).unlink(missing_ok=True)


def record(backup,data):
    atomic_write(backup/'registro.json',json.dumps(data,ensure_ascii=False,indent=2).encode(),0o600)


def copy_data(src,dst):
    if not src.exists(): return
    if not src.is_dir(): fail(f'Diretório de dados inválido: {src}')
    shutil.copytree(src,dst,symlinks=True)
    names={p.relative_to(src) for p in src.rglob('*')}
    if names!={p.relative_to(dst) for p in dst.rglob('*')}: fail('Arquivos divergentes no backup de dados.')
    for rel in names:
        x,y=src/rel,dst/rel
        if x.is_symlink():
            if not y.is_symlink() or os.readlink(x)!=os.readlink(y): fail(f'Link divergente: {rel}')
        elif x.is_file():
            if not y.is_file() or y.is_symlink() or digest(x)!=digest(y): fail(f'Backup divergente: {rel}')
        elif not x.is_dir() or not y.is_dir(): fail(f'Tipo divergente: {rel}')


def snapshot():
    BACKUPS.mkdir(parents=True,exist_ok=True,mode=0o700)
    backup=Path(tempfile.mkdtemp(prefix='1.0.2-',dir=BACKUPS))
    data={'kind':'stellar-bazzite-installation-backup','version':VERSION,
          'created':datetime.datetime.now().isoformat(), 'target':str(TARGET), 'root':str(ROOT),
          'state':'preparado','service':service_state(),'files':{}}
    for key,path in {**INTEGRATIONS,'device':config_path()}.items():
        if path.is_symlink() or (path.exists() and not path.is_file()): fail(f'Arquivo de integração não regular: {path}')
        state={'path':str(path),'exists':path.is_file()}
        if state['exists']:
            shutil.copy2(path,backup/key); state['sha256']=digest(path)
            if digest(backup/key)!=state['sha256']: fail(f'Falha no backup: {path}')
        data['files'][key]=state
    copy_data(ROOT,backup/'dados-runtime')
    record(backup,data)
    out(f'Backup da instalação/dados anteriores: {backup}')
    return backup,data


def restore_integrations(backup,data, *, explicit=False):
    # Verifica toda a cópia antes de tocar nos arquivos de integração.
    if data.get('kind')!='stellar-bazzite-installation-backup' or data.get('target')!=str(TARGET): fail('Backup incompatível.')
    for key,path in INTEGRATIONS.items():
        meta=data['files'][key]
        if meta['path']!=str(path) or path.is_symlink(): fail('Caminho de restauração divergente.')
        if meta['exists'] and (not (backup/key).is_file() or digest(backup/key)!=meta['sha256']): fail(f'Backup inválido: {key}')
    current_service=service_state()
    old_unit=data['files']['unit']
    # Nunca substitui um serviço criado por outro programa.
    if UNIT_FILE.is_file() and not UNIT_FILE.read_text(encoding='utf-8').startswith(MARKER):
        if not old_unit['exists'] or digest(UNIT_FILE)!=old_unit['sha256']:
            fail('Serviço não gerenciado pelo Studio. Restaurar automaticamente seria inseguro.')
    unit_changed=(UNIT_FILE.is_file()!=old_unit['exists'] or (old_unit['exists'] and UNIT_FILE.is_file() and digest(UNIT_FILE)!=old_unit['sha256']))
    if unit_changed and current_service['active']: system('stop',UNIT)
    if unit_changed and not old_unit['exists'] and UNIT_FILE.is_file():
        system('disable',UNIT,check=False)
    for key,path in INTEGRATIONS.items():
        meta=data['files'][key]
        if meta['exists']:
            if not path.is_file() or digest(path)!=meta['sha256']:
                atomic_write(path,(backup/key).read_bytes(),stat.S_IMODE((backup/key).stat().st_mode))
        elif path.is_file(): path.unlink()
    if unit_changed or (data['service']['active']!=current_service['active']):
        system('daemon-reload')
        if data['service']['enabled'] in ('enabled','enabled-runtime') and old_unit['exists']:
            system('enable',*(['--runtime'] if data['service']['enabled']=='enabled-runtime' else []),UNIT)
        elif old_unit['exists']:
            system('disable',UNIT,check=False)
        else:
            system('disable',UNIT,check=False)
        if data['service']['active'] and old_unit['exists']: system('start',UNIT)
        elif not data['service']['active'] and current_service['active'] and old_unit['exists']: system('stop',UNIT)
    data['state']='restaurado'; record(backup,data)
    out('Atalho e serviço anteriores restaurados; os temas e dados atuais foram mantidos.')
    out(f'Backup dos dados e cadastro anteriores: {backup}')


def recover(args):
    if args.backup:
        backup=args.backup.resolve()
    else:
        candidates=[]
        for path in BACKUPS.glob('1.0.2-*'):
            try:
                data=json.loads((path/'registro.json').read_text())
                if data.get('state') in ('concluido','em-instalacao','falha-restauracao'): candidates.append(path)
            except (OSError,ValueError): pass
        if not candidates: fail('Nenhum backup desta versão encontrado.')
        baseline=[]
        for path in candidates:
            previous=path/'desktop'
            if not previous.is_file() or str(TARGET/'stellar-monitor-studio') not in previous.read_text(encoding='utf-8'):
                baseline.append(path)
        backup=max(baseline or candidates,key=lambda path:path.stat().st_mtime_ns).resolve()
    if not backup.is_relative_to(BACKUPS.resolve()) or backup==BACKUPS.resolve(): fail('Backup fora da pasta esperada.')
    data=json.loads((backup/'registro.json').read_text())
    # Não sobrescreve a configuração de uma versão posterior.
    if DESKTOP.exists() and str(TARGET/'stellar-monitor-studio') not in DESKTOP.read_text() and data.get('state')=='concluido':
        old=data['files']['desktop']
        if not old['exists'] or digest(DESKTOP)!=old['sha256']: fail('Atalho não aponta para esta versão; restauração recusada.')
    if not ask(f'Restaurar atalho/serviço anteriores usando {backup}?'): return
    restore_integrations(backup,data,explicit=True)


def check_editors():
    for proc in Path('/proc').iterdir():
        if not proc.name.isdecimal(): continue
        try:
            if proc.stat().st_uid!=os.getuid(): continue
            args=(proc/'cmdline').read_bytes().split(b'\0')
            if any(a.endswith(b'/studio.py') and (b'stellar-monitor-studio/' in a or b'/stellar-test/app/' in a) for a in args):
                fail('Feche todas as janelas do Stellar Monitor Studio antes de instalar/restaurar.')
        except OSError: pass


def manifest_entries():
    for line in (BUNDLE/'SHA256SUMS').read_text(encoding='utf-8').splitlines():
        match=re.fullmatch(r'([0-9a-f]{64})  (.+)',line)
        if not match: fail('Manifesto em formato inválido.')
        h,name=match.groups()
        if name.startswith('payload/'):
            rel=Path(name).relative_to('payload')
            if rel.is_absolute() or '..' in rel.parts: fail('Caminho inválido no manifesto.')
            yield h,rel


def verify_target(target):
    for h,rel in manifest_entries():
        path=target/rel
        if not path.is_file() or not path.resolve().is_relative_to(target.resolve()) or digest(path)!=h:
            fail(f'Instalação divergente: {rel}')


def stage_install():
    TARGET.parent.mkdir(parents=True,exist_ok=True)
    if TARGET.is_symlink(): fail('Caminho de instalação é um link simbólico inesperado.')
    if TARGET.exists():
        if not (TARGET/'.sha256').is_file() or (TARGET/'.sha256').read_bytes()!=(BUNDLE/'SHA256SUMS').read_bytes():
            fail(f'Existe uma instalação diferente em {TARGET}. Não foi sobrescrita.')
        verify_target(TARGET); out('Versão 1.0.2 já instalada; integridade conferida.'); return
    temporary=Path(tempfile.mkdtemp(prefix='.instalacao-',dir=TARGET.parent))
    try:
        shutil.copytree(PAYLOAD,temporary,symlinks=True,dirs_exist_ok=True)
        shutil.copy2(BUNDLE/'SHA256SUMS',temporary/'.sha256')
        verify_target(temporary)
        if TARGET.exists(): fail('Outra instalação foi concluída ao mesmo tempo.')
        temporary.rename(TARGET)
    finally:
        if temporary.exists(): shutil.rmtree(temporary)
    out(f'Instalação 1.0.2 validada: {TARGET}')


def app_env(base,root):
    env=os.environ.copy()
    for key in ('PYTHONHOME','PYTHONPATH','TCL_LIBRARY','TK_LIBRARY'): env.pop(key,None)
    env.update(STELLAR_STUDIO_DATA=str(root),FONTCONFIG_FILE=str(base/'fontconfig-stellar.conf'),
               PYTHONDONTWRITEBYTECODE='1',PYTHONNOUSERSITE='1',PATH=str(base/'python/bin')+':'+env.get('PATH','/usr/bin:/bin')+':/usr/sbin')
    return env


PROBE = '''import sys,tkinter as tk,tkinter.font as font,os
from PIL import Image,ImageTk,features
import serial,esptool
from font_library import get_font
assert sys.version_info[:3]==(3,13,18),sys.version
assert features.check('freetype2')
assert tk.TkVersion>=9.0
for name in ('DejaVuSans.ttf','DejaVuSans-Bold.ttf','FiraSans-Regular.ttf'):
    f=get_font(name,32,{})
    assert type(f).__name__=='FreeTypeFont' and f.size==32, name
if os.environ.get('DISPLAY'):
    root=tk.Tk(); root.withdraw()
    try:
        for family in ('Fira Sans','DejaVu Sans'):
            f=font.Font(root=root,family=family,size=12)
            assert f.actual()['family'].casefold()==family.casefold(),f.actual()
        image=ImageTk.PhotoImage(Image.new('RGB',(8,8)),master=root)
        print('Tk:',root.tk.call('info','patchlevel'),'– fontes escaláveis OK')
    finally: root.destroy()
else: print('Sem DISPLAY: teste gráfico ao abrir o Studio.')
print('Python, Pillow, FreeType, PySerial e esptool OK (sem comunicação USB).')
'''


def preflight():
    with tempfile.TemporaryDirectory(prefix='stellar-preflight-') as root:
        call([PAYLOAD/'python/bin/python3','-B','-c',PROBE],env=app_env(PAYLOAD,Path(root)),cwd=PAYLOAD/'app',timeout=60)


def desktop():
    launcher=str(TARGET/'stellar-monitor-studio')
    if any(c in launcher for c in '\r\n'): fail('Caminho incompatível com atalho.')
    command='"'+re.sub(r'([\\`"$])',r'\\\1',launcher).replace('%','%%').replace('\\','\\\\')+'"'
    for key,path in ICONS.items():
        size=key.split('-')[1]
        atomic_write(path,(TARGET/f'app/assets/stellar-{size}.png').read_bytes())
    content=('[Desktop Entry]\nType=Application\nName=Stellar Monitor Studio\n'
             'Comment=Crie temas e programe o visor circular do ESP32\n'
             f'Exec={command}\nIcon=stellar-monitor-studio-bazzite\nTerminal=false\n'
             'Categories=Utility;\nActions=Manual;\n\n'
             f'[Desktop Action Manual]\nName=Manual do usuário\nExec={command} --manual\n')
    atomic_write(DESKTOP,content.encode())


def grant_usb(device,args, authorized=False):
    if device.accessible: return
    if args.sem_permissoes: out('Permissão serial adiada (--sem-permissoes).'); return
    try:
        st=Path(device.port).stat(); group=grp.getgrgid(st.st_gid).gr_name
        if not stat.S_ISCHR(st.st_mode) or group not in ('dialout','uucp'):
            out('Grupo serial não previsto; confira Dispositivo → Conexão.'); return
        user=pwd.getpwuid(os.getuid())
        if st.st_gid in os.getgrouplist(user.pw_name,user.pw_gid):
            if st.st_gid not in {*os.getgroups(),os.getgid()}:
                out('Usuário já está no grupo serial. Reinicie ou encerre a sessão e entre novamente.'); return
            out('Usuário já tem o grupo serial, mas o acesso está bloqueado. Consulte o diagnóstico; não vou modificar permissões adicionais.'); return
        if not (args.permissoes or authorized or ask(f'Permitir acesso serial ao grupo {group} (com backup dos grupos e sudo)?')): return
        if not shutil.which('sudo'):
            out('sudo indisponível; instalação poderá continuar sem comunicação USB.'); return
        result=call(['sudo','--','/bin/bash',TARGET/'app/bazzite_usb_permissions.sh',user.pw_name,device.port,group,str(st.st_gid)],check=False,timeout=180)
        if result.returncode: out('Ajuste de acesso não concluído. Studio instalado; revise a mensagem acima.')
    except (OSError,KeyError,subprocess.SubprocessError) as error:
        out(f'Permissão serial não alterada: {error}')


def usb_setup(args):
    devices=eligible_devices()
    try: alias=registered_alias()
    except (ValueError,OSError) as e:
        out(f'Cadastro existente precisa de revisão: {e}. Use Dispositivo → Conexão.'); return
    if alias:
        matches=[d for d in devices if d.alias==alias]
        if len(matches)==1: grant_usb(matches[0],args)
        else: out('Visor cadastrado não está disponível. O cadastro existente foi preservado.')
        return
    if len(devices)!=1:
        out('Cadastre o ESP32 em Dispositivo → Conexão quando estiver conectado.' if not devices else 'Mais de um ESP32 encontrado; escolha o visor em Dispositivo → Conexão.')
        return
    if args.sem_cadastro: return
    device=devices[0]
    both=not args.sem_permissoes and not device.accessible
    msg=f'Cadastrar este único ESP32 como visor Stellar? {device.alias}'
    if both: msg+=' (se necessário, solicitar sudo para o grupo serial com backup)'
    # A opção explícita --cadastrar-unico autoriza cadastro, não sudo por si só.
    confirmed=args.cadastrar_unico or ask(msg)
    if not confirmed: return
    register_device(device.alias)
    out('ESP32 cadastrado.')
    grant_usb(device,args,authorized=both and not args.cadastrar_unico)


def upgrade_service(data,args):
    status=data['service']
    if args.sem_migrar_servico or not status['active']: return
    if not UNIT_FILE.is_file() or not UNIT_FILE.read_text(encoding='utf-8').startswith(MARKER):
        out('Serviço existente não gerenciado por este Studio; mantido intacto.'); return
    if any(str(p/'python/bin/python3') in status['exec'] for p in (TARGET,TARGET.resolve())):
        out('Serviço já utiliza a V1.0.2; não será reiniciado.'); return
    if configured_project() is None or configured_project().resolve()!=ROOT.resolve():
        out('Serviço anterior utiliza outra biblioteca; mantido. Utilize a aba Visor para migrar quando desejar.'); return
    try:
        from devices import expected_device
        expected_device()
        if not (ROOT/'programacao.json').is_file():
            out('Programação anterior ausente; serviço mantido.'); return
    except (OSError,ValueError,RuntimeError) as exc:
        out(f'Serviço anterior mantido até o ESP32 estar disponível: {exc}'); return
    # Método oficial valida o perfil, migra ExecStart, aguarda ACK/READY e restaura ao falhar.
    out('Atualizando o serviço existente sem gravar firmware nem animação...')
    result=call([TARGET/'python/bin/python3','-B','-c','from app_paths import ROOT; from visor_service import activate; activate(ROOT)'],
                env=app_env(TARGET,ROOT),cwd=TARGET/'app',check=False,capture=True,timeout=120)
    if result.returncode:
        fail('Não foi possível migrar o serviço; integração anterior será restaurada. '+result.stdout.strip())
    if status['enabled'] not in ('enabled','enabled-runtime'):
        system('disable',UNIT)
    out('Serviço V1.0.2 ativo; confirmação do visor recebida pelo serviço.')


def install(args):
    preflight()
    backup,data=snapshot()
    try:
        data['state']='em-instalacao'; record(backup,data)
        stage_install()
        migration=['--migrar-de',str(args.migrar_de.resolve(strict=True))] if args.migrar_de else []
        call([TARGET/'stellar-monitor-studio','--preparar',*migration],timeout=180)
        desktop()
        usb_setup(args)
        upgrade_service(data,args)
        data['state']='concluido'; record(backup,data)
    except BaseException as err:
        try: restore_integrations(backup,data)
        except BaseException as rollback:
            data['state']='falha-restauracao'; record(backup,data)
            out(f'RESTAURAÇÃO INCONCLUSIVA: {rollback}. Backup: {backup}')
        raise RuntimeError(f'Instalação interrompida: {err}. Pacote anterior preservado; dados atuais e backup mantidos.') from err
    if not shutil.which('fuser') and not Path('/usr/sbin/fuser').is_file():
        out('Aviso: fuser (psmisc) não encontrado; operações que verificam exclusividade da porta ficarão indisponíveis.')
    if args.com_firmware:
        try:
            from devices import expected_device
            expected_device()
            if not ask('Você solicitou --com-firmware. Confirmar backup e atualização física agora?'):
                out('Firmware preservado.')
            else: call([TARGET/'stellar-monitor-studio','--atualizar-firmware'],timeout=900)
        except (RuntimeError,OSError,ValueError,subprocess.SubprocessError) as e:
            out(f'Aplicativo instalado. Atualização física não concluída: {e}. Consulte a aba Dispositivo.')
    else: out('Firmware preservado. Nenhum procedimento de flash executado pelo instalador.')
    out('Abra Stellar Monitor Studio no menu de aplicativos.')
    out(f'Backup: {backup}')
    out(f'Executável: {TARGET / "stellar-monitor-studio"}')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    group=p.add_mutually_exclusive_group(); group.add_argument('--sem-firmware',action='store_true'); group.add_argument('--com-firmware',action='store_true')
    group=p.add_mutually_exclusive_group(); group.add_argument('--permissoes',action='store_true'); group.add_argument('--sem-permissoes',action='store_true')
    group=p.add_mutually_exclusive_group(); group.add_argument('--cadastrar-unico',action='store_true'); group.add_argument('--sem-cadastro',action='store_true')
    p.add_argument('--migrar-de',type=Path); p.add_argument('--sem-migrar-servico',action='store_true')
    p.add_argument('--restaurar',action='store_true'); p.add_argument('--backup',type=Path)
    args=p.parse_args()
    if sys.platform!='linux' or platform.machine()!='x86_64' or os.geteuid()==0: fail('Execute em Linux x86_64 com seu usuário normal, sem sudo.')
    if args.backup and not args.restaurar: fail('--backup requer --restaurar.')
    check_editors()
    BACKUPS.mkdir(parents=True,exist_ok=True,mode=0o700)
    with (BACKUPS/'instalacao.lock').open('a') as lock:
        try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError: fail('Outra instalação/restauração está em andamento.')
        if args.restaurar: recover(args)
        else: install(args)


if __name__=='__main__':
    try: main()
    except (Exception,KeyboardInterrupt) as error:
        print(f'ERRO: {error}',file=sys.stderr,flush=True); sys.exit(1)
