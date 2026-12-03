# -*- coding: utf-8 -*-
"""v1.3 测试：可拖动分隔线 + 扫码枪回车武装/800ms 兜底/自动回焦点 + 语音预录音
（xvfb 下跑）。注：v1.4 起语音改为预录音，System.Speech / PowerShell 语音代码
已全部删除，本文件的语音断言已按 v1.4 更新。"""
import os
import sys
import tempfile
import time
import tkinter.messagebox as mb

_tmp_home = tempfile.mkdtemp(prefix="labelscanner_v13_home_")
os.environ["HOME"] = _tmp_home

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

mb.showinfo = lambda *a, **k: None
mb.showerror = lambda *a, **k: None

import labelscanner
from labelscanner import App, load_config, voice_sound_path, play_sound_file
import wave

# 1) 默认配置：新增 preview_height
cfg = load_config()
assert cfg["preview_height"] == 320, cfg
assert cfg["scanner_auto_clear"] is True
assert cfg["voice_enabled"] is False
print("默认配置 OK：preview_height=320")

app = App()
app.update_idletasks()
app.update()

# 2) 分隔线：PanedWindow，两格，最小尺寸，位置可保存/恢复
assert hasattr(app, "paned"), "应有 paned 分隔线"
panes = app.paned.panes()
assert len(panes) == 2, f"应有上下两格：{panes}"
app.paned.sash_place(0, 0, 400)
app.update_idletasks()
app.update()
app._save_sash_position()
assert app.cfg["preview_height"] == 400, app.cfg.get("preview_height")
app.paned.sash_place(0, 0, 250)
app._restore_sash_position()
app.update_idletasks()
app.update()
assert app.paned.sash_coord(0)[1] == 400, f"恢复后应回到 400：{app.paned.sash_coord(0)}"
print("可拖动分隔线 OK：两格 + 位置保存/恢复 400")

# 3) 扫码枪：回车武装（无结论也能连扫）
class FakeEvent:
    def __init__(self, char, keysym, state=0):
        self.char = char
        self.keysym = keysym
        self.state = state

app.et_compare.delete(0, "end")
app.et_compare.insert(0, "1111111")
app._on_compare_changed()
assert app.awaiting_new_scan is False
# 第一枪结束发回车：武装，文本和结论都留着
app._on_compare_keypress(FakeEvent("\r", "Return"))
assert app.awaiting_new_scan is True, "回车后应武装等待下一枪"
assert app.et_compare.get() == "1111111", "回车不应清空"
# 第二枪首字符：先清空再输入
app._on_compare_keypress(FakeEvent("9", "9"))
assert app.et_compare.get() == "", "回车武装后，下一枪首字符前应清空"
assert app.awaiting_new_scan is False
app.et_compare.insert(0, "9")
print("扫码枪回车武装 OK")

# 4) 扫码枪：无回车后缀，800ms 间隔兜底（上一串是快速连发）
app.et_compare.delete(0, "end")
app.et_compare.insert(0, "2222222")
app._on_compare_changed()
app.awaiting_new_scan = False
app._last_compare_key_ms = time.time() * 1000 - 900  # 停了 900ms
app._prev_key_interval_ms = 10  # 上一串是快速连发（扫码枪）
app._on_compare_keypress(FakeEvent("8", "8"))
assert app.et_compare.get() == "", "快速连发后停 800ms 以上，下一枪应清空"
print("扫码枪 800ms 间隔兜底 OK")
# 手动慢打字：间隔大（上一串也是慢的），停再久也不清空
app.et_compare.delete(0, "end")
app.et_compare.insert(0, "3333333")
app._on_compare_changed()
app.awaiting_new_scan = False
app._last_compare_key_ms = time.time() * 1000 - 900
app._prev_key_interval_ms = 500  # 手动打字，间隔大
app._on_compare_keypress(FakeEvent("8", "8"))
assert app.et_compare.get() == "3333333", "手动慢打字不应被间隔兜底清空"
print("手动慢打字不误清空 OK")

# 5) 自动回焦点：开始实时 / 拍照后，光标回到对比文本框
app._open_camera = lambda: True
app._toggle_live()
app.update_idletasks()
app.update()
assert app.focus_get() == app.et_compare, "开始实时识别后焦点应在对比文本框"
print("开始实时识别后自动回焦点 OK")
app._toggle_live()  # 停掉

class FakeCap:
    def isOpened(self):
        return True

    def read(self):
        return False, None

app.cap = FakeCap()
app.last_frame = None
import numpy as np
app.last_frame = np.zeros((10, 10, 3), dtype=np.uint8)
app._run_ocr_async = lambda *a, **k: None
app._take_photo()
app.update_idletasks()
app.update()
assert app.focus_get() == app.et_compare, "拍照后焦点应在对比文本框"
print("拍照后自动回焦点 OK")

# 6) 语音：v1.4 起 System.Speech / PowerShell 语音代码已全部删除，
#    播报改为预录音文件；非 Windows 下 play_sound_file 返回 False
for name in ("speak_text", "speak_text_async", "get_installed_voices",
             "VOICE_NO_ZH_MSG", "_powershell_speak_command",
             "_powershell_list_voices_command", "_get_zh_voice_name"):
    assert not hasattr(labelscanner, name), f"v1.4 起不应再有 {name}"
assert not hasattr(app, "_on_voice_error"), "v1.4 起不应再有 _on_voice_error"
assert not hasattr(app, "_voice_no_zh_warned"), "v1.4 起不应再有 _voice_no_zh_warned"
assert play_sound_file(voice_sound_path(True)) is False, "非 Windows 不应播报"
for matched, word in ((True, "correct"), (False, "incorrect")):
    p = voice_sound_path(matched)
    assert os.path.exists(p), f"预录音缺失：{p}"
    w = wave.open(p)
    assert w.getnframes() > 0 and w.getframerate() == 16000, w.getparams()
print("语音预录音 OK：旧语音代码已删，非 Windows 不播报，两个 WAV 存在")
mb.showinfo = lambda *a, **k: None

# 7) 设置页只有语音开关，没有“检测语音” / “试听”按钮
app._open_settings()
app.update_idletasks()
app.update()
settings = [w for w in app.winfo_children()
            if w.__class__.__name__ == "SettingsWindow"]
assert settings, "设置窗口没打开"
win = settings[0]
assert hasattr(win, "var_voice"), "设置页应有语音开关"
assert not hasattr(win, "et_voice_match"), "设置页不应再有播报文本输入框"
assert not hasattr(win, "_detect_voices"), "设置页不应再有检测语音"
assert not hasattr(win, "_speak_test"), "设置页不应再有试听"
print("设置页语音只有开关 OK")

app.destroy()
print("全部 v1.3 测试通过")
