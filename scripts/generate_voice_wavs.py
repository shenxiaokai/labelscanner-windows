# -*- coding: utf-8 -*-
"""构建时生成语音预录音（v1.4）。

为什么不在仓库里直接放 WAV：WAV 是二进制文件，GitHub 快照推送
（push_files）只接受 UTF-8 文本，所以两段预录音不在仓库里，
而是由 GitHub Actions 在每次构建时用本脚本重新生成，再由
PyInstaller（LabelScanner.spec 的 sounds 数据文件）打进 exe。

生成方式（离线模型，构建机需要联网下载一次模型文件）：
  Sherpa-ONNX 2.0.3 + Matcha 中文 Baker 模型 + Vocos 声码器，
  与本地生成 sounds/*.wav 时用的模型完全一致（见 sounds/SOURCES.md）。
输出：sounds/correct.wav（“正确”）、sounds/incorrect.wav（“不正确”），
均为 16kHz 单声道 16-bit PCM WAV。

本地用法（已装 sherpa-onnx 时）：
    python scripts/generate_voice_wavs.py
"""
import os
import shutil
import struct
import sys
import tarfile
import tempfile
import time
import urllib.request
import wave

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(HERE, "sounds")

MODEL_TAR_URL = ("https://github.com/k2-fsa/sherpa-onnx/releases/download/"
                 "tts-models/matcha-icefall-zh-baker.tar.bz2")
VOCODER_URL = ("https://github.com/k2-fsa/sherpa-onnx/releases/download/"
               "vocoder-models/vocos-22khz-univ.onnx")
TARGET_SR = 16000


def _download(url, dest):
    print(f"下载：{url}")
    t0 = time.time()
    urllib.request.urlretrieve(url, dest)
    print(f"  -> {dest}（{os.path.getsize(dest)} 字节，{time.time() - t0:.0f} 秒）")


def _resample_16k(src_path, dst_path):
    """线性插值重采样为 16kHz 单声道 16-bit PCM（只用标准库）。"""
    with wave.open(src_path, "rb") as w:
        nch, sw, sr, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), \
            w.getnframes()
        raw = w.readframes(n)
    assert sw == 2, f"只支持 16-bit PCM：{src_path}"
    samples = struct.unpack(f"<{n * nch}h", raw)
    if nch > 1:  # 取左声道
        samples = samples[::nch]
    n_out = int(round(len(samples) * TARGET_SR / sr))
    out = []
    for i in range(n_out):
        pos = i * sr / TARGET_SR
        j = int(pos)
        frac = pos - j
        a = samples[min(j, len(samples) - 1)]
        b = samples[min(j + 1, len(samples) - 1)]
        out.append(int(a + (b - a) * frac))
    with wave.open(dst_path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(TARGET_SR)
        w.writeframes(struct.pack(f"<{len(out)}h", *out))
    return len(out) / TARGET_SR


def main():
    import sherpa_onnx

    os.makedirs(OUT_DIR, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="sherpa-tts-")
    try:
        tar_path = os.path.join(tmp, "matcha-icefall-zh-baker.tar.bz2")
        _download(MODEL_TAR_URL, tar_path)
        with tarfile.open(tar_path, "r:bz2") as tf:
            tf.extractall(tmp)
        model_dir = os.path.join(tmp, "matcha-icefall-zh-baker")
        vocoder = os.path.join(tmp, "vocos-22khz-univ.onnx")
        _download(VOCODER_URL, vocoder)

        config = sherpa_onnx.OfflineTtsConfig(
            model=sherpa_onnx.OfflineTtsModelConfig(
                matcha=sherpa_onnx.OfflineTtsMatchaModelConfig(
                    acoustic_model=os.path.join(
                        model_dir, "model-steps-3.onnx"),
                    vocoder=vocoder,
                    lexicon=os.path.join(model_dir, "lexicon.txt"),
                    tokens=os.path.join(model_dir, "tokens.txt"),
                    data_dir=model_dir,
                    dict_dir=os.path.join(model_dir, "dict"),
                ),
                num_threads=4,
                debug=False,
            ),
            rule_fsts=",".join(os.path.join(model_dir, f) for f in
                               ("date.fst", "number.fst", "phone.fst")),
        )
        t0 = time.time()
        tts = sherpa_onnx.OfflineTts(config)
        print(f"模型加载：{time.time() - t0:.1f} 秒")

        for text, name in (("正确", "correct"), ("不正确", "incorrect")):
            t0 = time.time()
            audio = tts.generate(text, sid=0, speed=1.0)
            tmp_wav = os.path.join(tmp, f"{name}-22050.wav")
            sherpa_onnx.write_wave(tmp_wav, audio.samples, audio.sample_rate)
            out_path = os.path.join(OUT_DIR, f"{name}.wav")
            dur = _resample_16k(tmp_wav, out_path)
            print(f"{text}: 合成 {time.time() - t0:.2f} 秒 -> {out_path} "
                  f"（{dur:.2f} 秒，16kHz 单声道，"
                  f"{os.path.getsize(out_path)} 字节）")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("预录音生成完成。")


if __name__ == "__main__":
    sys.exit(main())
