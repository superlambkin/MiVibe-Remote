# 来歴の記録

このプログラムは、**GPL-3.0** の作品の上に成り立っています。
残している派生コードの出典をここに記します。

## Windows（Xiaomi Bluetooth Remote 2 Pro 独立アプリ）

| 項目 | 中身 |
|:--|:--|
| 出典 | `xxb26553663-star/remote-bridge-hub` |
| 取り込みの版 | `v1.0.0` |
| 参照コミット | `8a93f321ac71a602300c6cd77f7256fa4b63068e` |
| ライセンス | GPL-3.0 |

### 残している派生コード

| ファイル | 行数 | 中身 |
|:--|--:|:--|
| `platforms/windows/source/bridges/xiaomi/atvv_record.py` | 417 | ATVV の報告を読む |
| `platforms/windows/source/bridges/xiaomi/hid_tap_injector.py` | 272 | Gadget を注入して HID レポートを受け取る |
| `platforms/windows/source/remote_bridge_hub.py` | 1127 | 各役割のワーカーを起こす土台 |
| `platforms/windows/source/runtime_launcher.py` | 47 | 起動の土台 |
| `platforms/windows/source/standalone/about_window.py` | 540 | About の窓の殻 |
| `platforms/windows/source/standalone/windows_update.py` | 309 | 更新の確認 |
| `platforms/windows/source/bridges/audio_client.py` | 112 | 音声の出力 |
| `platforms/windows/source/bridges/native_audio.py` | 146 | 音声の経路 |
| `platforms/windows/source/bridges/physical_hotkey_monitor.py` | 225 | 物理キーの監視 |
| `platforms/windows/source/bridges/shortcut_capture.py` | 231 | ショートカットの記録 |

> 📌 **これらを書き直すと（自作化）、この記録と `LICENSE` は要らなくなります。**
> 目標は約 1900 行の書き直しです。

### 書き直してないもの（このプロジェクトの仕事）

- React 19 の画面（`platforms/windows/ui/`）
- Rust の HID タップ（`platforms/windows/rust/hid_tap/`）
- AI グラスの連携（`platforms/windows/source/bridges/xiaomi/xiaomi_config.py`・`xiaomi_settings.py`・`hid_report_tap.py`・`raw_input_bridge.py`）
- 診断・環境チェック・更新の用意（`platforms/windows/source/standalone/`）

## 削除したもの

| 対象 | 中身 |
|:--|:--|
| macOS プラットフォーム | 旧プロジェクトからの取込。2026-12-31 に削除 |
| T1・漢王・V60 のリモコン | 他のリモコンの橋。2026-12-31 に削除 |

---

*📘 来歴の記録 · MiuMiu 🐾 · 2026-12-31*
