import tempfile, unittest
from pathlib import Path
from sensors import LinuxSensors
from theme import METRICS, render, default

class SensorsTest(unittest.TestCase):
    def test_fixture(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t); s=LinuxSensors(root/'sys',root/'proc')
            def write(p,v):
                p=root/p;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(v)
            write('sys/class/hwmon/hwmon7/name','k10temp');write('sys/class/hwmon/hwmon7/temp1_label','Tctl');write('sys/class/hwmon/hwmon7/temp1_input','45600')
            write('sys/class/hwmon/hwmon2/name','amdgpu');write('sys/class/hwmon/hwmon2/temp1_label','edge');write('sys/class/hwmon/hwmon2/temp1_input','44000')
            write('proc/stat','cpu 10 0 10 80 0 0 0 0\ncpu0 10 0 10 80 0 0 0 0\n')
            write('proc/meminfo','MemTotal: 16777216 kB\nMemAvailable: 8388608 kB')
            a=s.sample();self.assertEqual(a['CPU temperatura'].value,45.6);self.assertEqual(a['GPU temperatura'].value,44);self.assertIsNone(a['CPU uso'].value);self.assertIsNone(a['FPS'].value);self.assertEqual(a['RAM uso'].value,50)
            write('proc/stat','cpu 20 0 20 100 0 0 0 0\ncpu0 20 0 20 100 0 0 0 0\n')
            b=s.sample();self.assertEqual(b['CPU uso'].value,50);self.assertEqual(set(b),set(METRICS));self.assertEqual(render(default(),{k:v.display() for k,v in b.items()})[0].size,(240,240))
if __name__=='__main__':unittest.main()
