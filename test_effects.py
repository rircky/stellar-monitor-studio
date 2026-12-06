import unittest,copy
from effects import intensity,blink_off
from theme import render,METRICS
from simulation import override,numeric_examples
from sensors import Reading

class Effects(unittest.TestCase):
    def test_intensity(self):
        o={'glow_dynamic':True,'glow_intensity':70}
        for v,expected in [(10,20),(35,20),(45,60),(55,100),(70,100),(None,70)]:
            self.assertEqual(intensity(o,{'CPU temperatura':Reading(v,'°C')}),expected)
        self.assertEqual(intensity(o|{'glow_at_min':100,'glow_at_max':0},{'CPU temperatura':45}),50)
        self.assertEqual(intensity(o|{'glow_max':'35'},{'CPU temperatura':45}),70)
    def test_blink(self):
        o={'blink_enabled':True}
        for t,off in [(0,False),(.49,False),(.5,True),(1,False)]:
            self.assertEqual(blink_off(o,{'CPU temperatura':55},t),off)
        self.assertFalse(blink_off(o,{'CPU temperatura':54.99},.75))
        self.assertFalse(blink_off(o,{'CPU temperatura':None},.75))
        self.assertTrue(blink_off(o|{'blink_condition':'Menor que'}, {'CPU temperatura':54},.75))
        self.assertFalse(blink_off(o|{'blink_hz':'99'}, {'CPU temperatura':70},.75))
    def test_render(self):
        o={'type':'arc','x':120,'y':120,'size':70,'width':3,'color':'#25d6af','start':0,'end':359,'glow_enabled':True,'glow_dynamic':True,'glow_mode':'Ambos','glow_at_min':0,'glow_at_max':100,'blink_enabled':True,'gauge_enabled':True,'gauge_metric':'CPU temperatura'}
        t={'background':'#101820','objects':[o]};original=copy.deepcopy(t)
        m={'CPU temperatura':55}
        on,b1=render(t,m,0);off,b2=render(t,m,.75);blank,_=render({'background':'#101820','objects':[]})
        self.assertEqual(off.tobytes(),blank.tobytes());self.assertNotEqual(on.tobytes(),off.tobytes());self.assertEqual(b1,b2)
        self.assertEqual(render(t,m)[0].tobytes(),on.tobytes());self.assertEqual(t,original)
        self.assertNotEqual(render(t,{'CPU temperatura':35})[0].tobytes(),render(t,{'CPU temperatura':55})[0].tobytes())
    def test_simulation(self):
        self.assertNotIn('Relógio',numeric_examples(METRICS))
        self.assertEqual(override(METRICS,'CPU temperatura','42,648'),Reading(42.648,'°C','Simulação manual'))
        self.assertEqual(override(METRICS,'GPU frequência','.5').value,.5)
        self.assertIsNone(override(METRICS,'CPU uso','',True).value)
        for bad in ['nan','inf','12 W','']:
            with self.assertRaises(ValueError):override(METRICS,'CPU uso',bad)

if __name__=='__main__':unittest.main()
