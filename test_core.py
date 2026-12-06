import copy
import tempfile
import unittest
from pathlib import Path
from theme import default, render, atomic_save

class CoreTests(unittest.TestCase):
    def test_render(self):
        t=default(); old=copy.deepcopy(t)
        a,b=render(t)
        self.assertEqual(a.size,(240,240)); self.assertEqual(t,old)
        self.assertEqual(a.getpixel((0,0))[3],0)
        self.assertEqual(len(b),len(t['objects']))
        self.assertNotEqual(a.tobytes(),render(t,{'CPU temperatura':'99 °C'})[0].tobytes())
    def test_glow(self):
        import json
        t=default(); t['objects']=[dict(type='arc',x=120,y=120,size=112,width=3,color='#ffffff')]
        base,bounds=render(t)
        o=t['objects'][0]; o.update(glow_enabled=True,glow_color='#00ff00',glow_intensity=80,glow_spread=12)
        original=copy.deepcopy(t)
        outer,b=render(t)
        self.assertEqual(t,original); self.assertEqual(bounds,b)
        self.assertNotEqual(base.tobytes(),outer.tobytes())
        self.assertEqual(outer.size,(240,240)); self.assertEqual(outer.getpixel((0,0))[3],0)
        self.assertGreater(outer.getpixel((120,4))[1],base.getpixel((120,4))[1])
        self.assertEqual(outer.getpixel((120,18)),base.getpixel((120,18)))
        self.assertEqual(render(json.loads(json.dumps(t)))[0].tobytes(),outer.tobytes())
        o['glow_mode']='Interno'; inner,_=render(t)
        self.assertNotEqual(inner.tobytes(),outer.tobytes())
        self.assertGreater(inner.getpixel((120,18))[1],base.getpixel((120,18))[1])
        self.assertEqual(inner.getpixel((120,4)),base.getpixel((120,4)))
        o['glow_mode']='Ambos'; both,_=render(t)
        self.assertNotEqual(both.tobytes(),outer.tobytes())
        self.assertEqual(both.getpixel((120,4)),outer.getpixel((120,4)))
        self.assertEqual(both.getpixel((120,18)),inner.getpixel((120,18)))
        o['glow_color']=o['color']; o['glow_mode']='Interno'
        self.assertGreater(render(t)[0].getpixel((120,18))[1],base.getpixel((120,18))[1])
        o['glow_intensity']=0
        self.assertEqual(render(t)[0].tobytes(),base.tobytes())
        o['glow_intensity']=80; o['glow_enabled']=False
        self.assertEqual(render(t)[0].tobytes(),base.tobytes())

    def test_backup(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'theme.json'
            atomic_save(p,b'old'); atomic_save(p,b'new')
            self.assertEqual(p.read_bytes(),b'new')
            self.assertEqual(next(Path(d).glob('*.bak')).read_bytes(),b'old')

if __name__=='__main__': unittest.main()
