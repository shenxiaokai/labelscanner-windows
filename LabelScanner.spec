# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 打包配置：单文件 .exe，无控制台窗口。"""

import base64
import os

# v1.4 预录音：sounds/*.wav 以 base64 文本形式提交到仓库（GitHub 连接器
# 无法直接推送二进制文件），打包前在这里还原为真正的 WAV 再交给
# PyInstaller；本地已有真实 WAV 时跳过。重新生成真实 WAV：
# python scripts/generate_voice_wavs.py（见 sounds/SOURCES.md）。
for _wav_name in ("correct.wav", "incorrect.wav"):
    _wav_path = os.path.join("sounds", _wav_name)
    with open(_wav_path, "rb") as _f:
        _wav_data = _f.read()
    if not _wav_data.startswith(b"RIFF"):
        with open(_wav_path, "wb") as _f:
            _f.write(base64.b64decode(_wav_data))

from PyInstaller.utils.hooks import collect_all

onnx_datas, onnx_binaries, onnx_hidden = collect_all("onnxruntime")
rapid_datas, rapid_binaries, rapid_hidden = collect_all("rapidocr_onnxruntime")

a = Analysis(
    ["labelscanner.py"],
    pathex=[],
    binaries=onnx_binaries + rapid_binaries,
    datas=[("models", "models"), ("sounds", "sounds")] + onnx_datas + rapid_datas,
    hiddenimports=["rapidocr_onnxruntime", "onnxruntime", "zxingcpp",
                   "cv2", "PIL", "numpy"] + onnx_hidden + rapid_hidden,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=None,
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=None)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="LabelScanner",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
)
