# MyVibeRemote for Windows

Windows で Xiaomi Bluetooth Remote 2 Pro と AI グラスを操作するための
プログラムです。このフォルダに実装があります。

## 中身

| 場所 | 中身 |
|:--|:--|
| `source/standalone/` | 画面（React）と窓（pywebview）とトレイ |
| `source/bridges/xiaomi/` | リモコンとの通信（ATVV・BLE）とキー割り当て |
| `source/bridges/raw_input_bridge.py` | Windows への入力（キー・文字・マウス） |
| `rust/hid_tap/` | HID Reciever を受け取る Rust の補助（別プロセス） |
| `ui/` | 画面（React 19・TypeScript・Vite） |
| `delivery/` | パッケージ（PyInstaller と Inno Setup） |
| `tests/` | Python のテスト |
| `ui/src/__tests__/` | React のテスト |

## 動かす

```powershell
cd platforms\windows\source
..\.venv\Scripts\python.exe -m standalone.web_main
```

## テスト

```powershell
# Python
platforms\windows\.venv\Scripts\python.exe -m unittest discover -s tests -t tests
# React
cd platforms\windows\ui ; npx vitest run
# Rust
cargo test --manifest-path platforms\windows\rust\hid_tap\Cargo.toml
```

## パッケージ

```powershell
cd platforms\windows
powershell -File delivery\build-standalone-packages.ps1 -Version 0.5.3 -Product xiaomi -AllowUnsignedCandidate
```

成果物は `delivery/out/standalone/MiVibeRemoteSetup-<版>.exe` に出ます。

---

*📘 MyVibeRemote for Windows · MiuMiu 🐾 · 2026-12-31*
