import unittest
from theme import format_metric, default, render
from sensors import Reading
class FormatTest(unittest.TestCase):
    def test_formats(self):
        r=Reading(42.649,'°C')
        self.assertEqual(format_metric(r,{}),'42.6 °C')
        self.assertEqual(format_metric(r,{'decimals':'0','unit_mode':'Resumida'}),'43°')
        self.assertEqual(format_metric(r,{'decimals':'2','unit_mode':'Oculta'}),'42.65')
        self.assertEqual(format_metric('46.6 °C',{'decimals':'1','unit_mode':'Resumida'}),'46.6°')
        self.assertEqual(format_metric(Reading(None,'°C'),{'decimals':'0'}),'—')
        self.assertEqual(format_metric(Reading('21:35'),{'decimals':'2'}),'21:35')
        self.assertEqual(format_metric('21:35',{'decimals':'2'}),'21:35')
        self.assertEqual(format_metric('02/12/2026',{'decimals':'2'}),'02/12/2026')
        self.assertEqual(format_metric('32 %',{'unit_mode':'Oculta'}),'32')
        self.assertEqual(render(default(),{'CPU temperatura':r})[0].size,(240,240))
if __name__=='__main__':unittest.main()
