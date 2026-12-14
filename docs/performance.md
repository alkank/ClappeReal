# Performance

How long ClappeReal takes and what it produces, per machine. Add a row whenever you run on new hardware or change the pipeline.

## How it's measured

Every run writes its step times and the machine it ran on to `Saved/ClappeReal/last_run.json` and appends the same record to `Saved/ClappeReal/runs.jsonl` (`clappereal/stats.py`). Print table rows from the history with:

```powershell
cd unreal/ClappeRealV1/Content/Python && python clappereal/stats.py ../../Saved/ClappeReal/runs.jsonl
```

Steps:

- **Ingest**: copies the video into a Capture Data asset.
- **Body solve**: MetaHuman body tracking, on the GPU.
- **Export + scene**: retargets onto the character, then builds the comparison level and sequence.

The total is from the start of ingest to the saved scene. It doesn't include opening the editor; `scripts/run-v1.ps1` adds about 1 minute of editor start and shutdown.

## V1: video → body animation

Test clip: `seraph_test.mp4`, 6.0 s, 144 frames at 23.976 fps, 1280×720. Output: one animation (143 frames with body data), a comparison level and a level sequence.

| Run | Character | Clip | Body frames | Ingest | Body solve | Export + scene | Total | Machine |
|---|---|---|---|---|---|---|---|---|
| seraph_test_20261214_182425 | SKM_UEFN_Body | 6.0 s | 143/144 | 0:08 | 5:27 | 0:02 | 5:37 | 12th Gen Intel(R) Core(TM) i7-12700H, 16 GB RAM, NVIDIA GeForce RTX 3060 Laptop GPU 6 GB |

Earlier runs on the same machine, from before step times were recorded (totals only):

| When | How | Character | Total |
|---|---|---|---|
| 2026-12-14 09:55 | in the editor | SKM_Body | 5:35 |
| 2026-12-14 13:21 | `run-v1.ps1`, including editor start/stop | SKM_Body | 5:52 |
| 2026-12-14 17:44 | `run-v1.ps1`, including editor start/stop | SKM_Body | 6:54 |

Takeaways:

- The body solve is about 97% of the time: roughly **55 s of processing per second of video** on an RTX 3060 Laptop GPU with 6 GB.
- Ingest, export and scene building together take about 10 s.

**Machine:** Intel Core i7-12700H (14 cores, 20 threads), 16 GB RAM, NVIDIA GeForce RTX 3060 Laptop GPU 6 GB (driver 621.47), SK hynix NVMe SSD, Windows 11 Pro, Unreal Engine 5.9.0.
