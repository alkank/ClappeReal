"""Editör her açılışta çalıştırır: scripts/run-v1.ps1'in bıraktığı istek dosyası varsa V1 akışını başlatır.

-ExecutePythonScript kullanılamıyor: UE 5.9 betik döner dönmez editörü kapatıyor, oysa akış tick'lerle dakikalarca sürer.
"""
import json
import os

import unreal

REQUEST = os.path.join(
    unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir()), "ClappeReal", "request.json"
)

if os.path.isfile(REQUEST):
    with open(REQUEST, encoding="utf-8-sig") as fh:
        _request = json.load(fh)
    os.remove(REQUEST)  # bir sonraki açılışta tekrar çalışmasın

    def _start(_delta):
        unreal.unregister_slate_post_tick_callback(_handle)
        from clappereal import pipeline

        pipeline.run(_request["video"], _request.get("target") or pipeline.DEFAULT_TARGET, True)

    _handle = unreal.register_slate_post_tick_callback(_start)
