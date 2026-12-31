# MyVibeRemote

Windows で **Xiaomi Bluetooth Remote 2 Pro** と **AI グラス**（POC_028）を
操作するためのプログラムです。リモコンから Windows の操作を直接届くようにします。

---

## できること

| 機能 | 中身 |
|:--|:--|
| **キー割り当て** | リモコンの各ボタンに、ショートカット・文字入力・画面クリック・アプリ起動・プリセット切替などを割り当て |
| **画面クリック** | 画面上の位置にクリックを割り当て。**その場所の窓を覚えて**、前に出してから押す |
| **音声入力** | マイクキー長押しで音声入力。Windows 内蔵の音声入力と ASR（MyWhisperServer）の両方 |
| **プリセット切替** | 今開いているアプリに合わせて、プリセットを自動で切り替え |
| **AI グラス連携** | AI グラスの設定・撮影・保存・削除・検索・音声エージェント・Wi-Fi 接続 |
| **AI グラスのスリープ時間** | グラスを起こさずに置ける時間を設定。長いほどグラスの電池が長持ちする |
| **診断** | Bluetooth・ペアリング・ATVV・ASR・権限・設定の妥当性を検査 |
| **アイコン** | 5 候補から選べる。トレイ・ウィンドウ・デスクトップにされる |

---

## インストール

`MiVibeRemoteSetup-0.5.3.exe` を実行します。

- インストール先：`C:\Program Files\MiVibe Remote`
- 設定：`%APPDATA%\MiVibeRemote\`
  - `xiaomi.json` … 設定
  - `xiaomi_keys.json` … キー割り当て
  - `logs\` … ログ

---

## ライセンス

本プログラムは **GPL-3.0** です。残している派生コードの出典は
[[UPSTREAM.md]] に記します。**約 1900 行を書き直せば**、この記録と `LICENSE` は
不要になります。

---

## 開発

| 手順 | 内容 |
|:--|:--|
| ソース | `D:\AI-Agent\MiVibeRemote\platforms\windows\` |
| AI グラス（別 POC） | `D:\AI-Agent\AIGlasses\` |
| テスト（Python） | `platforms\windows\.venv\Scripts\python.exe -m unittest discover -s tests -t tests` |
| テスト（React） | `platforms\windows\ui` で `npx vitest run` |
| テスト（Rust） | `cargo test --manifest-path platforms\windows\rust\hid_tap\Cargo.toml` |
| 実行 | `platforms\windows\source` で `..\.venv\Scripts\python.exe -m standalone.web_main` |
| パッケージ | `platforms\windows\delivery\build-standalone-packages.ps1` |

---

## 設計

- [[80_POC_Projects/POC_027A_MiVibeRemote/02_設計文書/01_MiVibeRemote再起動設計書|設計書]]
- [[80_POC_Projects/POC_027A_MiVibeRemote/02_設計文書/F006_AIグラス連携/00_F006_AIグラス連携設計|F006 AI グラス連携設計]]
- [[80_POC_Projects/POC_027A_MiVibeRemote/CHANGELOG|更新履歴]]

---

*📘 MyVibeRemote · MiuMiu 🐾 · 2026-12-31*
