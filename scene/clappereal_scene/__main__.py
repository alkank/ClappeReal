"""python -m clappereal_scene <video> <out_dir> [--frames N]"""
import argparse
import sys

from .pipeline import run


def main() -> int:
    ap = argparse.ArgumentParser(prog="clappereal_scene", description="Film clip -> scene.json blockout")
    ap.add_argument("video")
    ap.add_argument("out_dir")
    ap.add_argument("--frames", type=int, default=12)
    args = ap.parse_args()
    r = run(args.video, args.out_dir, args.frames)
    if not r["ok"]:
        print(f"ClappeReal scene: {r['error']}", file=sys.stderr)
        return 1
    steps = ", ".join(f"{k} {v} s" for k, v in r["timings_s"].items())
    print(f"ok {r['scene']} in {r['total_s']} s ({steps})")
    for name in r["flagged"]:
        print(f"warning: {name} does not line up with the video", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
