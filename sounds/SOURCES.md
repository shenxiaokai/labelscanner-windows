# 预录音来源（v1.4）

- `correct.wav`：结论 [包含] 时播放，内容“正确”，0.58 秒。
- `incorrect.wav`：结论 [不包含] 时播放，内容“不正确”，0.73 秒。

## 生成方式（构建时，2026-12-03）

- 工具：Sherpa-ONNX 2.0.3（Python 包），离线运行。
- 声学模型：Matcha 中文 Baker 模型 `matcha-icefall-zh-baker`
  （https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/matcha-icefall-zh-baker.tar.bz2）
  + 声码器 `vocos-22khz-univ.onnx`
  （https://github.com/k2-fsa/sherpa-onnx/releases/download/vocoder-models/vocos-22khz-univ.onnx）
- 生成后用 ffmpeg 重采样为 16kHz 单声道 16-bit PCM WAV（winsound 可直接播放），
  文件共约 42KB。

## 注意事项

- Baker 数据集注明**仅限非商业使用**：本程序为公司内部自用，不对外销售/分发，
  风险较低；若将来要对外发布，请换用可商用的语音来源重新录制这两句。
- 运行时**不调用任何 TTS 引擎、不联网、不需要系统中文语音**：程序只播放这两个
  WAV 文件。改播报文本 = 重新生成这两个文件并替换，不能在设置里改。
- 不要把 Sherpa-ONNX 模型（约 75MB + 声码器 52MB）打进 exe：v1.4 只打包这两个
  WAV，exe 体积几乎不变。
- 这两个 WAV 是二进制文件，不进 Git 仓库：GitHub Actions 在每次构建时用
  `scripts/generate_voice_wavs.py` 重新生成（模型与上面一致），再由
  PyInstaller 打进 exe。本地开发用的就是这里的两个文件。
