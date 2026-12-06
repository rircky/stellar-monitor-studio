import copy, json, unittest
from gauge import fraction
from theme import render
from sensors import Reading

class GaugeTests(unittest.TestCase):
    def setUp(self):
        self.bar=dict(type='bar',x=120,y=120,width=100,height=10,color='#00ff00',track='#444444',gauge_enabled=True,gauge_metric='CPU temperatura',gauge_min='20',gauge_max='80')
        self.bg='#101820'
    def image(self,o,value):
        t={'background':self.bg,'objects':[o]}
        saved=copy.deepcopy(t)
        im,b=render(t,{'CPU temperatura':Reading(value,'°C')})
        self.assertEqual(t,saved); self.assertEqual(im.size,(240,240))
        return im
    def test_scale(self):
        for v,f in [(0,0),(20,0),(35,.25),(50,.5),(80,1),(100,1),(None,None),(float('nan'),None)]:
            self.assertEqual(fraction(self.bar,{'CPU temperatura':Reading(v,'°C')}),f)
        self.assertEqual(fraction(self.bar,{'CPU temperatura':'50 °C'}),.5)
        self.assertIsNone(fraction(self.bar|{'gauge_max':'20'},{'CPU temperatura':50}))
    def test_bar(self):
        green=(0,255,0,255); track=(68,68,68,255); bg=(16,24,32,255)
        im=self.image(self.bar,50)
        self.assertEqual(im.getpixel((119,120)),green); self.assertEqual(im.getpixel((120,120)),track)
        for v in (None,20,-5): self.assertEqual(self.image(self.bar,v).getpixel((70,120)),track)
        self.assertEqual(self.image(self.bar,80).getpixel((169,120)),green)
        self.assertEqual(self.image(self.bar|{'gauge_track':False},None).getpixel((70,120)),bg)
        for d,p,q in [('Invertido',(150,120),(90,120)),('De baixo para cima',(120,123),(120,116)),('De cima para baixo',(120,116),(120,123))]:
            im=self.image(self.bar|{'gauge_direction':d},50)
            self.assertEqual(im.getpixel(p),green); self.assertEqual(im.getpixel(q),track)
    def test_arc(self):
        a=self.bar|dict(type='arc',size=70,width=3,start=0,end=270)
        green=(0,255,0,255); track=(68,68,68,255)
        im=self.image(a,50)
        self.assertEqual(im.getpixel((120,189)),green); self.assertEqual(im.getpixel((51,120)),track)
        im=self.image(a|{'gauge_direction':'Invertido'},50)
        self.assertEqual(im.getpixel((120,189)),track); self.assertEqual(im.getpixel((51,120)),green)
        self.assertEqual(self.image(a,None).getpixel((189,120)),track)
        self.assertEqual(self.image(a,80).getpixel((51,120)),green)
        a.update(start=270,end=90)
        self.assertEqual(self.image(a,50).getpixel((120,51)),green)
        self.assertEqual(self.image(a,50).getpixel((120,189)),track)
    def test_glow_and_conditional(self):
        a=self.bar|dict(type='arc',size=70,width=3,start=0,end=359,glow_enabled=True,glow_mode='Interno',conditional_enabled=True)
        a['conditional_target']='Cor e brilho'
        im=self.image(a,50)
        self.assertNotEqual(im.tobytes(),self.image(a|{'glow_enabled':False},50).tobytes())
        self.assertEqual(self.image(a,None).tobytes(),self.image(a|{'glow_enabled':False},None).tobytes())
        self.assertEqual(self.image(a,50).tobytes(),self.image(json.loads(json.dumps(a)),50).tobytes())
if __name__=='__main__':unittest.main()
