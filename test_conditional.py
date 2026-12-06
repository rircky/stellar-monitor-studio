import unittest,copy
from conditional import conditional_color,styled
from sensors import Reading
from theme import default,render
class ConditionalTests(unittest.TestCase):
    def test_points(self):
        o={'conditional_enabled':True,'type':'arc'}
        for v,c in [(20,'#22c55e'),(35,'#22c55e'),(45,'#facc15'),(55,'#ef4444'),(80,'#ef4444')]:
            self.assertEqual(conditional_color(o,{'CPU temperatura':Reading(v,'°C')}),c)
        self.assertEqual(conditional_color(o,{'CPU temperatura':'40 °C'}),'#8ec83a')
        self.assertIsNone(conditional_color(o,{'CPU temperatura':Reading(None)}))
        self.assertIsNone(conditional_color(o|{'conditional_mid':'30'},{'CPU temperatura':40}))
        self.assertEqual(conditional_color(o|{'conditional_mode':'Faixas'},{'CPU temperatura':54.9}),'#facc15')
    def test_render(self):
        t=default(); o=t['objects'][1]; o['conditional_enabled']=True; saved=copy.deepcopy(t)
        a=render(t,{'CPU temperatura':Reading(35,'°C')})[0]; b=render(t,{'CPU temperatura':Reading(55,'°C')})[0]
        self.assertNotEqual(a.tobytes(),b.tobytes()); self.assertEqual(t,saved)
        self.assertEqual(styled(o,{'CPU temperatura':55})['glow_color'],'#ef4444')
if __name__=='__main__':unittest.main()
