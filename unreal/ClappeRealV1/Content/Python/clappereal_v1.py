"""ClappeReal V1 giriş noktası: videodan gövde animasyonu ve karşılaştırma sahnesi.

Editör içinden:  py clappereal_v1.py --video "C:/klip.mp4"
Komut satırından: scripts/run-v1.ps1 -Video C:/klip.mp4 (init_unreal.py üzerinden; editörü açar, bitince kapatır)
Sonuç: Saved/ClappeReal/last_run.json
"""
import argparse
import sys

from clappereal import pipeline

parser = argparse.ArgumentParser(prog="clappereal_v1")
parser.add_argument("--video", required=True, help="İşlenecek video (.mp4, .mov, .mkv, .avi)")
parser.add_argument("--target", default=pipeline.DEFAULT_TARGET, help="Animasyonun aktarılacağı Skeletal Mesh")
parser.add_argument("--close-when-done", action="store_true", help="Bitince editörü kapat")
args = parser.parse_args(sys.argv[1:])

pipeline.run(args.video, args.target, args.close_when_done)
