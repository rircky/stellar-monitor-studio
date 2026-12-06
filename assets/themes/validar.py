#!/usr/bin/env python3
"""Validação offline usando o motor real de uma instalação do Studio."""
import argparse, hashlib, itertools, json, math, sys
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--studio', required=True, type=Path, help='Pasta que contém theme.py');a=p.parse_args();sys.path.insert(0,str(a.studio.resolve()))
from theme import render, METRICS, FONTS
from sensors import Reading
from PIL import Image, ImageFont
from frame_protocol import encode, decode, SIZE
root=Path(__file__).resolve().parent; manifest=json.loads((root/'manifest.json').read_text()); sample=manifest['preview_values']; assert len(manifest['themes'])==20
for f in FONTS: ImageFont.truetype(f,16)
keys=['CPU temperatura','GPU temperatura','SSD temperatura']; loads=['CPU uso','GPU uso','RAM uso','SSD uso']
scenarios=[sample,dict(sample,**{k:('-20 °C' if i==0 else '0 °C') for i,k in enumerate(keys)},**{k:'0 %' for k in loads}),dict(sample,**{k:'120 °C' for k in keys},**{k:'100 %' for k in loads}),{k:Reading(None) for k in METRICS}]
for e in manifest['themes']:
 path=root/e['theme']; assert hashlib.sha256(path.read_bytes()).hexdigest()==e['sha256'],path
 t=json.loads(path.read_text()); assert t['version']==2
 for name in ['preview','rgb565']:
  with Image.open(root/e[name]) as im: assert im.size==(240,240);im.verify()
 for values in scenarios:
  im,bounds=render(t,values);assert im.size==(240,240);assert len(decode(encode(im))[1])==SIZE
  texts=[]
  for o,b in zip(t['objects'],bounds):
   if o['type'] not in ('text','metric'):continue
   if o['type']=='metric':assert o['metric'] in METRICS
   assert all(math.hypot(x-119.5,y-119.5)<=118 for x,y in itertools.product((b[0],b[2]),(b[1],b[3]))),(e['id'],o,b)
   assert not any(max(b[0],q[0])<min(b[2],q[2]) and max(b[1],q[1])<min(b[3],q[3]) for q in texts),(e['id'],o,b)
   texts.append(b)
 print('OK:',e['name'])
print('20 temas; 80 renderizações e verificações STF1/CRC32; integridade e limites aprovados. Nenhum acesso USB.')
