"""Runs the add-on's tests inside Blender:
blender --background --factory-startup --python-exit-code 1 --python blender/tests/run.py"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))  # blender/: the add-on imports as `clappereal`
sys.path.insert(0, HERE)

suite = unittest.defaultTestLoader.discover(HERE, pattern="test_*.py")
ok = unittest.TextTestRunner(verbosity=1).run(suite).wasSuccessful()
sys.exit(0 if ok else 1)
