# -*- coding: utf-8 -*-
"""v1.2 测试：扫码枪自动清空 + 语音播报（xvfb 下跑，不打开摄像头）。
注：v1.4 起语音改为预录音（[包含] 读“正确”、[不包含] 读“不正确”，
内容固定不可改），本文件的语音断言已按 v1.4 更新。"""
import os
import sys
import tempfile
import time
import tkinter.messagebox as mb

# 隔离配置，避免动到真实的 ~/.config/LabelScanner/config.json
_tmp_home = tempfile.mkdtemp(prefix="labelscanner_v12_home_")
os.environ["HOME"] = _tmp_home

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

mb.showinfo = lambda *a, **k: None
mb.showerror = lambda *a, **k: None

import labelscanner
from labelscanner import App, load_config, voice_sound_path, play_sound_file
import wave

# 1) 默认配置
cfg = load_config()
assert cfg["scanner_auto_clear"] is True, cfg
assert cfg["voice_enabled"] is False, cfg
assert "voice_match_text" not in cfg, "v1.4 起不应再有自定义播报文本"
assert "voice_mismatch_text" not in cfg, cfg
print("默认配置 OK：扫码枪自动清空默认开，语音默认关，无自定义播报文本")

# 2) 预录音文件存在且是合法 WAV：[包含]->正确，[不包含]->不正确
for matched, word in ((True, "correct"), (False, "incorrect")):
    p = voice_sound_path(matched)
    assert p.endswith(word + ".wav"), p
    assert os.path.exists(p), f"预录音缺失：{p}"
    w = wave.open(p)
    assert w.getnchannels() == 1 and w.getframerate() == 16000, w.getparams()
    assert w.getnframes() > 0, "预录音不应为空"
print("预录音文件 OK：correct.wav / incorrect.wav，16kHz 单声道")

# 3) play_sound_file 在非 Windows 下返回 False，不报错
assert play_sound_file(voice_sound_path(True)) is False
print("play_sound_file 非 Windows 返回 False OK")

app = App()
app.update_idletasks()
app.update()

# 4) 主界面 6 个勾选齐全，默认值正确
assert app.var_scanner.get() is True, "扫码枪自动清空应默认勾选"
assert app.var_voice.get() is False, "语音播报应默认不勾选"
assert app.var_rotate.get() is False
print("主界面勾选 OK：扫码枪自动清空开 / 语音播报关")

# 5) 语音关闭时出结论不播报；开启后播一次，重复结论不重复播
#    （v1.4：播的是预录音文件，[包含]->correct.wav，[不包含]->incorrect.wav）
spoken = []
labelscanner.play_sound_file = lambda path: spoken.append(path) or True

app.et_compare.delete(0, "end")
app.et_compare.insert(0, "3122868157")
app._on_compare_changed()
app._show_result("Lot 3122868157", "", "x", {}, [], b"", "拍照识别")
assert "[包含]" in app.verdict.cget("text"), app.verdict.cget("text")
assert app.awaiting_new_scan is True
assert spoken == [], f"语音关闭时不应播报：{spoken}"
print("语音关闭时不播报 OK")

app.cfg["voice_enabled"] = True
app.var_voice.set(True)
app._on_compare_changed()
app.last_spoken_verdict = None
app._show_result("Lot 3122868157", "", "x", {}, [], b"", "拍照识别")
time.sleep(0.3)
assert len(spoken) == 1 and spoken[0].endswith("correct.wav"), f"应播一次 correct.wav：{spoken}"
app._show_result("Lot 3122868157", "", "x", {}, [], b"", "实时识别")
time.sleep(0.3)
assert len(spoken) == 1, f"重复结论不应重复播报：{spoken}"
app._show_result("Lot 9999999", "", "x", {}, [], b"", "拍照识别")
time.sleep(0.3)
assert len(spoken) == 2 and spoken[1].endswith("incorrect.wav"), f"结论变了应播 incorrect.wav：{spoken}"
print("语音播报 + 防刷屏 OK")

# 6) 扫码枪自动清空：出结论后，下一枪首字符先清空旧文本
class FakeEvent:
    def __init__(self, char, keysym, state=0):
        self.char = char
        self.keysym = keysym
        self.state = state

# 先恢复一个 [包含] 结论
app.et_compare.delete(0, "end")
app.et_compare.insert(0, "3122868157")
app._on_compare_changed()
app._show_result("Lot 3122868157", "", "x", {}, [], b"", "拍照识别")
assert app.awaiting_new_scan is True
# 回车（扫码枪结束符）不应清空
app._on_compare_keypress(FakeEvent("\r", "Return"))
assert app.et_compare.get() == "3122868157", "回车不应清空对比文本"
assert "[包含]" in app.verdict.cget("text"), "回车后结论应保留"
# 下一枪首字符 '9'：先清空，再由 Tk 正常输入（测试里手动模拟输入）
app._on_compare_keypress(FakeEvent("9", "9"))
assert app.et_compare.get() == "", "首字符前应已清空旧文本"
assert app.verdict.cget("text") == "", "清空时结论条应一起清空"
assert app.awaiting_new_scan is False
app.et_compare.insert(0, "9")
app._on_compare_changed()
assert app.et_compare.get() == "9", "清空后首字符应正常落入空框"
print("扫码枪自动清空 OK（回车不触发，首字符先清空再输入）")

# 7) 关掉自动清空后，下一枪不再清空
app.var_scanner.set(False)
app._on_compare_changed()
app.et_compare.delete(0, "end")
app.et_compare.insert(0, "3122868157")
app._on_compare_changed()
app._show_result("Lot 3122868157", "", "x", {}, [], b"", "拍照识别")
app._on_compare_keypress(FakeEvent("9", "9"))
assert app.et_compare.get() == "3122868157", "关闭自动清空后不应清空"
print("关闭自动清空后不清空 OK")

# 8) 设置页：语音只有开关（v1.4 起无自定义文本、无试听/检测按钮），
#    保存后主界面语音勾选同步
app._open_settings()
app.update_idletasks()
app.update()
settings = [w for w in app.winfo_children()
            if w.__class__.__name__ == "SettingsWindow"]
assert settings, "设置窗口没打开"
win = settings[0]
assert not hasattr(win, "et_voice_match"), "v1.4 起设置页不应再有播报文本输入框"
assert not hasattr(win, "et_voice_mismatch"), "v1.4 起设置页不应再有播报文本输入框"
assert not hasattr(win, "_detect_voices"), "v1.4 起不应再有检测语音"
assert not hasattr(win, "_speak_test"), "v1.4 起不应再有试听"
win.var_voice.set(True)
win._save()
app.update_idletasks()
app.update()
assert app.cfg["voice_enabled"] is True, app.cfg
assert app.var_voice.get() is True, "设置页保存后主界面语音勾选应同步"
assert "voice_match_text" not in app.cfg, "保存后不应再写回自定义播报文本"
print("设置页语音开关保存 + 同步 OK")

# 9) 手动“清除”按钮仍可用，且重置等待扫描状态
app.et_compare.delete(0, "end")
app.et_compare.insert(0, "3122868157")
app._on_compare_changed()
app._show_result("Lot 3122868157", "", "x", {}, [], b"", "拍照识别")
app._clear_compare()
assert app.et_compare.get() == ""
assert app.verdict.cget("text") == ""
assert app.awaiting_new_scan is False
print("手动清除 OK")

# 10) 历史记录新增“对比文本”列（在“结论”前面），关键词也能搜到它
parsed = {"EXP Date": "14D20261028", "Lot No.": "1T2567770", "Qty": "8400",
          "Serial No.": "27T2868157-04", "Cust PN": "A0004-C707",
          "Bau No.": "PP000119553", "DESC": "SOT223 SPOT AG SFLA"}
app.log_store.append(parsed, "EXP Date:14D20261028", ["1T2567770"],
                     "拍照识别", "3122868157", "[包含] 3122868157", b"")
app._open_history()
app.update_idletasks()
app.update()
hist = [w for w in app.winfo_children()
        if w.__class__.__name__ == "HistoryWindow"]
assert hist, "历史记录窗口没打开"
win = hist[0]
cols = win.tree["columns"]
assert list(cols) == ["序号", "时间", "来源", "批号", "序列号", "对比文本", "结论", "图片"], cols
assert win.tree.column("对比文本", "width") >= 130  # Tk 会按比例拉伸，设定 130 后实际 ≥130
items = win.tree.get_children()
assert items, "历史记录应有一条"
vals = win.tree.item(items[0], "values")
assert vals[5] == "3122868157", f"对比文本列应是原始文本：{vals}"
assert vals[6] == "[包含] 3122868157", f"结论列不变：{vals}"
# 关键词搜对比文本里的数字，应能命中；搜不存在的，应为空
win.et_key.delete(0, "end")
win.et_key.insert(0, "3122868157")
win._query()
assert win.tree.get_children(), "关键词应能搜到对比文本"
win.et_key.delete(0, "end")
win.et_key.insert(0, "不存在的关键词999")
win._query()
assert not win.tree.get_children(), "搜不到的关键词应返回空"
print("历史记录对比文本列 + 关键词搜索 OK")

app.destroy()
print("全部 v1.2 测试通过")
