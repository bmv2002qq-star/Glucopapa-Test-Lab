import unittest
from xml.etree import ElementTree as ET
from runner.research_numeric_android import button_label
from runner.android_s02 import Blocked
class NativeButtonLabels(unittest.TestCase):
    pkg='org.example.fixture'
    def root(self,*labels):
        root=ET.Element('hierarchy')
        for label,package,enabled,clickable in labels:
            ET.SubElement(root,'node',{'text':label,'package':package,'enabled':enabled,'clickable':clickable})
        return root
    def test_uppercase_native_label(self):
        self.assertEqual(button_label(self.root(('ПРОВЕРИТЬ GAMMA',self.pkg,'true','true')),self.pkg,'Проверить Gamma'),'ПРОВЕРИТЬ GAMMA')
    def test_no_substring(self):
        with self.assertRaises(Blocked):button_label(self.root(('Проверить Gamma сейчас',self.pkg,'true','true')),self.pkg,'Проверить Gamma')
    def test_disabled(self):
        with self.assertRaises(Blocked):button_label(self.root(('Проверить Gamma',self.pkg,'false','true')),self.pkg,'Проверить Gamma')
    def test_foreign_package(self):
        with self.assertRaises(Blocked):button_label(self.root(('Проверить Gamma','other','true','true')),self.pkg,'Проверить Gamma')
    def test_ambiguous(self):
        with self.assertRaises(Blocked):button_label(self.root(*[('Проверить Gamma',self.pkg,'true','true')]*2),self.pkg,'Проверить Gamma')
    def test_not_clickable(self):
        with self.assertRaises(Blocked):button_label(self.root(('Проверить Gamma',self.pkg,'true','false')),self.pkg,'Проверить Gamma')
