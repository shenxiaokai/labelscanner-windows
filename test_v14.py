# -*- coding: utf-8 -*-
"""v1.4 测试：预录音语音（[包含] 读“正确”、[不包含] 读“不正确”），
内容固定不可改，离线播放，无需系统中文语音（xvfb 下跑）。"""
import json
import math
import os
import struct
import sys
import tempfile
import time
import tkinter.messagebox as mb
import wave

_tmp_home = tempfile.mkdtemp(prefix="labelscanner_v14_home_")
os.environ["HOME"] = _tmp_home

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

mb.showinfo = lambda *a, **k: None
mb.showerror = lambda *a, **k: None

import labelscanner
from labelscanner import App, load_config, voice_sound_path, play_sound_file, \
    play_verdict_sound, resource_path

HERE = os.path.dirname(os.path.abspath(__file__))

# 1) 两个预录音存在、合法、16kHz 单声道、非静音、足够小
for matched, word in ((True, "correct"), (False, "incorrect")):
    p = voice_sound_path(matched)
    assert p.endswith(os.path.join("sounds", word + ".wav")), p
    assert os.path.exists(p), f"预录音缺失：{p}"
    assert os.path.getsize(p) < 100 * 1024, f"预录音应很小：{p} {os.path.getsize(p)}"
    w = wave.open(p)
    assert w.getnchannels() == 1, "应为单声道"
    assert w.getframerate() == 16000, "应为 16kHz"
    assert w.getsampwidth() == 2, "应为 16-bit PCM"
    n = w.getnframes()
    assert 0.3 < n / w.getframerate() < 2.0, "每句应在 0.3~2 秒"
    samples = struct.unpack(f"<{n}h", w.readframes(n))
    rms = math.sqrt(sum(s * s for s in samples) / n)
    assert rms > 500, f"预录音不应是静音：{p} rms={rms:.0f}"
print("预录音文件 OK：correct/incorrect.wav，16kHz 单声道，非静音，各 <100KB")

# 2) 默认配置：语音默认关，且不再有自定义播报文本
cfg = load_config()
assert cfg["voice_enabled"] is False, cfg
assert "voice_match_text" not in cfg and "voice_mismatch_text" not in cfg, cfg
print("默认配置 OK：语音默认关，无自定义播报文本")

# 3) 旧 config（含自定义播报文本）能正常加载、不报错，旧键被丢弃
old_cfg = {"voice_enabled": True, "voice_match_text": "对上了",
           "voice_mismatch_text": "对不上", "compare_text": "x"}
with open(labelscanner.CONFIG_PATH, "w", encoding="utf-8") as f:
    json.dump(old_cfg, f, ensure_ascii=False)
cfg2 = load_config()
assert cfg2["voice_enabled"] is True, cfg2
assert "voice_match_text" not in cfg2 and "voice_mismatch_text" not in cfg2, cfg2
print("旧配置兼容 OK：含自定义文本的 config 能加载，旧键被丢弃")

# 4) 源码里不应再有 System.Speech / PowerShell 语音代码
src = open(os.path.join(HERE, "labelscanner.py"), encoding="utf-8").read()
for bad in ("System.Speech", "speak_text", "get_installed_voices",
            "SelectVoice", "_powershell_speak_command",
            "_powershell_list_voices_command", "VOICE_NO_ZH_MSG",
            "检测语音", "试听包含", "试听不包含"):
    assert bad not in src, f"源码里不应再有：{bad}"
for name in ("speak_text", "speak_text_async", "get_installed_voices",
             "VOICE_NO_ZH_MSG"):
    assert not hasattr(labelscanner, name), f"模块不应再导出 {name}"
print("旧语音代码已删干净 OK")

# 5) 打包配置应把 sounds 打进 exe
spec = open(os.path.join(HERE, "LabelScanner.spec"), encoding="utf-8").read()
assert '("sounds", "sounds")' in spec, "spec 应包含 sounds 数据文件"
print("打包配置 OK：sounds 已加入 PyInstaller datas")

app = App()
app.update_idletasks()
app.update()

# 6) [包含] 播 correct.wav，[不包含] 播 incorrect.wav；结论不变只播一次
played = []
labelscanner.play_sound_file = lambda path: played.append(path) or True
app.cfg["voice_enabled"] = True
app.var_voice.set(True)
app.et_compare.delete(0, "end")
app.et_compare.insert(0, "3122868157")
app._on_compare_changed()
app.last_spoken_verdict = None
app._show_result("Lot 3122868157", "", "x", {}, [], b"", "拍照识别")
time.sleep(0.3)
assert len(played) == 1 and played[0].endswith("correct.wav"), played
app._show_result("Lot 3122868157", "", "x", {}, [], b"", "实时识别")
time.sleep(0.3)
assert len(played) == 1, f"重复结论不应重复播报：{played}"
app._show_result("Lot 9999999", "", "x", {}, [], b"", "拍照识别")
time.sleep(0.3)
assert len(played) == 2 and played[1].endswith("incorrect.wav"), played
print("结论播报 OK：[包含]->correct.wav，[不包含]->incorrect.wav，防刷屏有效")

# 7) 语音文件缺失时只报状态栏错误，不弹窗、不影响识别
errors = []
orig_path = labelscanner.voice_sound_path
labelscanner.voice_sound_path = lambda matched: os.path.join(
    _tmp_home, "不存在的语音.wav")
app.last_spoken_verdict = None
app.et_compare.delete(0, "end")
app.et_compare.insert(0, "3122868157")
app._on_compare_changed()
# 直接调播报入口，on_error 应被调用
play_verdict_sound(True, on_error=errors.append)
time.sleep(0.3)
assert errors and "缺失" in errors[0], f"缺失文件应回调错误：{errors}"
# 识别本身不受影响
app._show_result("Lot 3122868157", "", "x", {}, [], b"", "拍照识别")
assert "[包含]" in app.verdict.cget("text"), "缺失语音文件不应影响识别结论"
labelscanner.voice_sound_path = orig_path
print("语音文件缺失时不崩溃 OK")

# 8) 设置页只有语音开关，无自定义文本/试听/检测
app._open_settings()
app.update_idletasks()
app.update()
settings = [w for w in app.winfo_children()
            if w.__class__.__name__ == "SettingsWindow"]
assert settings, "设置窗口没打开"
win = settings[0]
assert hasattr(win, "var_voice")
assert not hasattr(win, "et_voice_match")
assert not hasattr(win, "et_voice_mismatch")
assert not hasattr(win, "_detect_voices")
assert not hasattr(win, "_speak_test")
win._save()  # 保存不应写回自定义文本
cfg3 = load_config()
assert "voice_match_text" not in cfg3, "保存后不应出现自定义播报文本"
print("设置页简化 OK：只有语音开关")

app.destroy()
print("全部 v1.4 测试通过")
