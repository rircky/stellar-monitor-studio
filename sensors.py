"""Read-only Linux telemetry, independent of Tk and distribution packages."""
from pathlib import Path
from dataclasses import dataclass
from datetime import datetime
import shutil, time, math, os

@dataclass(frozen=True)
class Reading:
    value: float | str | None
    unit: str = ''
    source: str = ''
    @property
    def quality(self): return 'Disponível' if self.value is not None else 'Indisponível'
    def display(self):
        if self.value is None: return '—'
        v = self.value if isinstance(self.value,str) else f'{self.value:.1f}' if isinstance(self.value,float) else str(self.value)
        return f'{v} {self.unit}'.strip()

EXAMPLES={'CPU frequência':'3.5 GHz','GPU frequência':'1.6 GHz','RAM uso':'51 %','RAM total':'16.0 GiB','RAM disponível':'7.8 GiB','SSD uso':'42 %','SSD livre':'250.0 GiB','Tempo ligado':'02:30:00','Data':'02/12/2026','Rede RX':'1.2 MiB/s','Rede TX':'0.2 MiB/s','Ventoinha':'1200 RPM'}

class LinuxSensors:
    def __init__(self,sys='/sys',proc='/proc'):
        self.sys=Path(sys); self.proc=Path(proc); self.cpu_previous=None; self.net_previous=None
    @staticmethod
    def read(p):
        try:return p.read_text().strip()
        except OSError:return ''
    def number(self,p):
        try:
            n=float(self.read(p)); return n if math.isfinite(n) else None
        except ValueError:return None
    def sample(self):
        from theme import METRICS
        out={k:Reading(None) for k in METRICS}
        def put(k,v,u='',s=''):out[k]=Reading(v,u,s)
        def num(k,p,u,scale=1):
            n=self.number(p); put(k,None if n is None else n/scale,u,str(p))
        hw=list(sorted((self.sys/'class/hwmon').glob('hwmon*')))
        groups={}
        for p in hw:groups.setdefault(self.read(p/'name'),[]).append(p)
        def temp(key,drivers,labels):
            for driver in drivers:
                for p in groups.get(driver,[]):
                    files=sorted(p.glob('temp*_input'))
                    for label in labels:
                        for f in files:
                            if self.read(f.with_name(f.name.replace('_input','_label'))).lower()==label.lower() and self.number(f) is not None:
                                num(key,f,'°C',1000); return
                    if len(files)==1 and self.number(files[0]) is not None:num(key,files[0],'°C',1000); return
        temp('CPU temperatura',['k10temp','zenpower','coretemp'],['Tdie','Tctl','Package id 0'])
        temp('GPU temperatura',['amdgpu'],['edge','junction'])
        temp('SSD temperatura',['nvme'],['Composite'])
        gpus=sorted((self.sys/'class/drm').glob('card[0-9]*'))
        for gpu in gpus:
            dev=gpu/'device'
            if self.read(dev/'vendor')!='0x1002':continue
            num('GPU uso',dev/'gpu_busy_percent','%')
            for p in sorted((dev/'hwmon').glob('hwmon*')):
                if self.number(p/'freq1_input') is not None:num('GPU frequência',p/'freq1_input','GHz',1e9);break
            break
        for p in groups.get('amdgpu',[]):
            for name in ('power1_average','power1_input'):
                if self.number(p/name) is not None:num('Consumo',p/name,'W',1e6);break
            if out['Consumo'].value is not None:break
        for p in hw:
            if self.number(p/'fan1_input') is not None:num('Ventoinha',p/'fan1_input','RPM');break
        cpu=self.read(self.proc/'stat').splitlines()
        try:
            a=list(map(int,cpu[0].split()[1:9])); total=sum(a); idle=a[3]+a[4]; prev=self.cpu_previous; self.cpu_previous=(total,idle)
            if prev and total>prev[0] and idle>=prev[1]:put('CPU uso',max(0,min(100,100*(1-(idle-prev[1])/(total-prev[0])))),'%','/proc/stat')
            put('Núcleos ativos',sum(1 for l in cpu if l.split() and l.split()[0][3:].isdigit() and l.startswith('cpu')),'','/proc/stat (CPUs lógicas)')
        except (ValueError,IndexError):pass
        freqs=[self.number(p) for p in (self.sys/'devices/system/cpu').glob('cpu[0-9]*/cpufreq/scaling_cur_freq')]; freqs=[x for x in freqs if x is not None]
        if freqs:put('CPU frequência',sum(freqs)/len(freqs)/1e6,'GHz','cpufreq (média)')
        mem={}
        for l in self.read(self.proc/'meminfo').splitlines():
            try:k,v=l.split(':',1);mem[k]=int(v.split()[0])
            except (ValueError,IndexError):pass
        total=mem.get('MemTotal',0); avail=mem.get('MemAvailable')
        if total and avail is not None:
            put('RAM',(total-avail)/1048576,'GiB','/proc/meminfo');put('RAM total',total/1048576,'GiB','/proc/meminfo');put('RAM disponível',avail/1048576,'GiB','/proc/meminfo');put('RAM uso',100*(total-avail)/total,'%','/proc/meminfo')
        try:
            d=shutil.disk_usage('/');put('SSD uso',100*d.used/d.total,'%','Sistema de arquivos /');put('SSD livre',d.free/2**30,'GiB','Sistema de arquivos /')
        except OSError:pass
        try:
            seconds=int(float(self.read(self.proc/'uptime').split()[0]));put('Tempo ligado',f'{seconds//3600:02}:{seconds%3600//60:02}:{seconds%60:02}','','/proc/uptime')
        except (ValueError,IndexError):pass
        now=datetime.now();put('Relógio',now.strftime('%H:%M'),'','Relógio local');put('Data',now.strftime('%d/%m/%Y'),'','Relógio local')
        counters={}
        for l in self.read(self.proc/'net/dev').splitlines():
            if ':' not in l:continue
            name,vals=l.split(':',1);name=name.strip()
            if name=='lo':continue
            try:a=list(map(int,vals.split()));counters[name]=(a[0],a[8])
            except (ValueError,IndexError):pass
        stamp=time.monotonic(); prev=self.net_previous;self.net_previous=(stamp,counters)
        if prev and counters and counters.keys()==prev[1].keys() and stamp>prev[0]:
            for i,k in enumerate(('Rede RX','Rede TX')):
                delta=[v[i]-prev[1][n][i] for n,v in counters.items()]
                if min(delta)>=0:put(k,sum(delta)/(stamp-prev[0])/2**20,'MiB/s','/proc/net/dev (interfaces exceto lo)')
        return out

if __name__=='__main__':
    collector=LinuxSensors();collector.sample();time.sleep(1)
    for k,v in collector.sample().items():print(f'{k}: {v.display()} | {v.quality} | {v.source}')
