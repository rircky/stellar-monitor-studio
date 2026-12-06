"""Read-only recovery preparation. No serial I/O, service changes or flash writes."""
from pathlib import Path
from backups import validate, SIZE, digest
from hardware_config import mac_for_alias, registered_alias


def recovery_report(folder, devices=(), tool=None, service='desconhecido', home=None):
    if not folder:
        return 'NÃO PREPARADO — selecione um backup em Backups e recuperação.'
    folder=Path(folder)
    v=validate(folder)
    if not v.valid:
        return 'NÃO PREPARADO — backup não validado.\n'+v.message+'\nNenhuma operação no ESP32 realizada.'
    home=Path.home() if home is None else Path(home)
    alias = registered_alias()
    if alias and v.mac and mac_for_alias(alias) != v.mac:
        return 'NÃO PREPARADO — o backup pertence a um ESP32 diferente do cadastrado.'
    matches = [d for d in devices if d.alias == alias and d.vid == '303a' and d.pid == '1001']
    usb_ok=len(matches)==1 and matches[0].accessible
    try:
        host_ok=digest(home/'.local/bin/stellar_monitor.py')==digest(folder/'stellar_monitor.py')
        host='Idêntica à cópia preservada' if host_ok else 'Divergente — revisar antes da recuperação'
    except OSError:
        host='Não foi possível comparar'
    lines=['BACKUP ÍNTEGRO — PREPARAÇÃO OFFLINE',str(folder.resolve()),
           f'ESP32-C3 no backup: {v.mac or "não identificado"}',f'Imagem: flash-01.bin | {SIZE} bytes | início 0x000000',
           'SHA-256: '+v.sha256,'Segurança registrada no backup: Secure Boot e Flash Encryption desativados.',
           '', 'Verificações passivas atuais:',
           'USB esperado: '+('detectado, com permissão R/W' if usb_ok else 'não confirmado / sem permissão'),
           'Esptool: '+(tool or 'não encontrado'),'Serviço original: '+service,
           'Aplicação Python original: '+host,
           '', 'Procedimento de recuperação (planejamento, não executado):',
           '1. Preservar uma cópia externa do backup e validar novamente os hashes.',
           '2. Identificar fisicamente o dispositivo; confirmar chip, MAC, capacidade e segurança atuais.',
           '3. Parar temporariamente o serviço original com autorização; verificar exclusividade da porta.',
           '4. Em versão futura autorizada, restaurar a imagem integral no endereço 0x0, sem alterar eFuses.',
           '5. Reler e comparar toda a flash antes de executar o firmware restaurado.',
           '6. Reiniciar o dispositivo, restabelecer o serviço e validar o visor físico.',
           '', 'Atenção: identificação USB não confirma chip nem eFuses atuais. Serviço e porta não foram alterados.',
           'Gravação e restauração bloqueadas. Restauração física não testada.']
    return '\n'.join(lines)
