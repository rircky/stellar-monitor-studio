import unittest
import struct
from PIL import Image
from frame_protocol import *
from theme import default, render

class FrameTests(unittest.TestCase):
    def test_primary_colors(self):
        im=Image.new('RGBA',(240,240),(255,0,0,255))
        im.putpixel((1,0),(0,255,0,255)); im.putpixel((2,0),(0,0,255,255)); im.putpixel((3,0),(255,255,255,0))
        data=rgb565(im)
        self.assertEqual(data[:8],struct.pack('<4H',0xf800,0x07e0,0x001f,0))
        self.assertEqual(preview(data).getpixel((1,0)),(0,255,0))
    def test_theme(self):
        im,_=render(default()); p=encode(im,17); seq,data=decode(p)
        self.assertEqual(seq,17);self.assertEqual(len(data),115200);self.assertEqual(len(p),115220)
        self.assertEqual(preview(data).size,(240,240))
    def test_corruption(self):
        p=encode(Image.new('RGB',(240,240)))
        for bad in (p[:-1],p+b'x',b'BAD!'+p[4:],p[:-1]+b'\xff'):
            with self.assertRaises(ValueError):decode(bad)
    def test_bounds(self):
        with self.assertRaises(ValueError):encode(Image.new('RGB',(241,240)))
        with self.assertRaises(ValueError):encode(Image.new('RGB',(240,240)),-1)
