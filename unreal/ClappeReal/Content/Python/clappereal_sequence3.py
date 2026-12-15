"""ClappeReal Sequence 3 entry point: body animation from video, plus a comparison scene.

Inside the editor:  py clappereal_sequence3.py --video "C:/clip.mp4"
From the command line: scripts/run-sequence3.ps1 -Video C:/clip.mp4 (via init_unreal.py; opens the editor and closes it when done)
Result: Saved/ClappeReal/last_run.json
"""
import argparse
import sys

from clappereal import pipeline

parser = argparse.ArgumentParser(prog="clappereal_sequence3")
parser.add_argument("--video", required=True, help="Video to process (.mp4, .mov, .mkv, .avi)")
parser.add_argument("--target", default=pipeline.DEFAULT_TARGET, help="Skeletal Mesh to retarget the animation onto")
parser.add_argument("--close-when-done", action="store_true", help="Close the editor when done")
args = parser.parse_args(sys.argv[1:])

pipeline.run(args.video, args.target, args.close_when_done)
