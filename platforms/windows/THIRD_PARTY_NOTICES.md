# 第三者コンポーネントの説明

このファイルは、ビルドが取得または同梱する **第三者コンポーネント**の記録です。
それぞれのライセンスがそのまま適用されます。

## Frida Gadget 17.15.3

- 用途：RC003 の戻るキーが返す HID レポートを読むため。Windows の通常のキーボード経路と Raw Input 経路では、そのレポートは落ちる。
- 公式ファイル：[frida-gadget-17.15.3-windows-x86_64.dll.xz](https://github.com/frida/frida/releases/download/17.15.3/frida-gadget-17.15.3-windows-x86_64.dll.xz)
- SHA-256：`B566D70189B6D551AD8F4E0BEA24DE08A3D4C0F559BB35B2BDB67D45182240C2`
- ライセンス：Frida core の [wxWindows Library Licence 3.1 / LGPL exception](https://github.com/frida/frida-core/blob/main/COPYING)。ビルドスクリプトが同じライセンスの本文を取得し、インストール先に入れます。

Frida Gadget はここでは **ハードウェア入力の互換層**であり、ソフトウェアのライセンス、暗号化、難読化には関わらない。

## VB-CABLE Driver Pack 4.5

- 用途：小米のリモコンの ATVV Bluetooth 音声を Windows で使える仮想マイクにするため。
- 公式ページ：[VB-CABLE Virtual Audio Device](https://vb-audio.com/Cable/)
- 公式ファイル：[VBCABLE_Driver_Pack45.zip](https://download.vb-audio.com/Download_CABLE/VBCABLE_Driver_Pack45.zip)
- SHA-256：`B950E39F01AF1D04EA623C8F6D8EB9B6EA5C477C637295FABF20631C85116BFB`
- 方式：Donationware。インストール手順に VB-Audio の出典を明記しています。

**このインストールパッケージは VB-CABLE を同梱も再配布もしません。** 最初のインストールで、
利用者の機械が上記の VB-Audio の公式アドレスから **固定のファイルをダウンロード**し、
SHA-256 と発行者の署名を照合します。商業利用・大量配布・組み込み・再配布の用途では、
[VB-Audio の現在のライセンス](https://vb-audio.com/Services/licensing.htm) にしたがって
別の許諾を取得してください。

## WinSparkle 0.9.4

- 用途：Windows 版に、ネイティブの更新確認、ダウンロード、Ed25519 署名の照合、インストール通知を与えるため。
- 公式ファイル：[WinSparkle-0.9.4.zip](https://github.com/vslavik/winsparkle/releases/download/v0.9.4/WinSparkle-0.9.4.zip)
- 配布パッケージの SHA-256：`6037DF37FC263BD1650A1C4949681A9D40FFE991D01F35892A406CB5D103C976`
- x64 DLL の SHA-256：`9B43B1C16EE39FB9A91B5BD75138767898779510E0836BE2919250607CDBE8AB`
- ライセンス：MIT。ビルドスクリプトが公式の配布パッケージを取得して照合し、インストール先に WinSparkle と Expat のライセンス本文を残します。

プログラムは更新の照合に使う **公開の Ed25519 公開鍵**だけを同梱します。更新署名の秘密鍵と
会員資格の情報は実行時コンポーネントではないので、**リポジトリにもインストールパッケージにも
書きません**。

## Python の依存

実行とビルドには hidapi、NumPy、python-sounddevice、Pillow、psutil、pystray、
WinRT Python projections、PyInstaller を使います。正確な版数は `requirements.txt` と
`requirements-dev.txt` にあります。再配布するときは、**それぞれのソフトウェアが要求する
ライセンスと通知を残してください**。

## アプリのアイコン

`MiVibeRemote.ico` は MiVibe Remote プロジェクトの管理者が提供し、本プロジェクトへの
使用を許可したものです。図に現れる第三者の製品の外観・名称・標章は **それぞれの権利者に
帰属**します。その出現が、**関係する権利者の本プロジェクトへの认可や協力**を示すものではありません。
