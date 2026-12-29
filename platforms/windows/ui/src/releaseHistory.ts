/**
 * The history of the versions of the application.
 *
 * Every version says what was added, what was improved and what was
 * fixed, so the help of the program tells what is new.
 */

export interface ReleaseNote {
  /** The version of the program. */
  version: string;
  /** The day the version came out. */
  date: string;
  /** The things that were added. */
  added: string[];
  /** The things that were made better. */
  improved: string[];
  /** The things that were broken and are fixed. */
  fixed: string[];
}

export const RELEASE_HISTORY: ReleaseNote[] = [
  {
    version: "0.3.0",
    date: "2026-12-29",
    added: [
      "AI グラスの設定と撮影した画像の管理（撮影・保存・削除・フィルタ・日付検索）",
      "AI グラスの撮影画像を PC の好きな場所へ保存",
      "AI グラスのホットキーを記録（キー記録と同じ操作）",
      "AI グラスの接続状態と電池残量を表示",
      "キーの送信先（対象位置）を指定",
      "Agent のテスト（CLI の発見と 1 ターンの実会話）",
      "保存済みクリック位置の数値微調整",
      "既定プロファイルを設定で保存",
    ],
    improved: [
      "キーは対象位置の窓へ届くように（先にその窓を前面へ）",
      "プロファイルは前面のアプリが変わった時だけ切り替わる",
      "設定を読み直すので、設定の変更がすぐ効く",
      "Bluetooth の接続状態を環境チェックに表示",
      "電池を画面とトレイに表示",
    ],
    fixed: [
      "X で閉じると固まって終わらない",
      "プロファイルを変えても前のプロファイルの設定で動作する",
      "起動時にコンソール（黒い窓）が開く",
      "AI グラスの API キーを保存すると AIGlasses が起動できなくなる",
      "ホットキーに修飾キーが無くても Windows 全体のキーになる",
      "設定の読み込みで秘密（パスワード）が消える",
    ],
  },
  {
    version: "0.2.1",
    date: "2026-12-28",
    added: [
      "React の設定画面（ダークとライト・3 言語・ヘルプ）",
      "プリセットの切替と、選択中のキーの解除",
      "現在前面のアプリに合わせてプリセットを切り替える",
      "AI グラスの統合（設定 19 項目と撮影画像 42 枚）",
      "キー割り当て画面の保存済みリスト",
      "画面クリックで座標を保存",
    ],
    improved: [
      "アプリ別プロファイル（現在起動アプリに追従）",
      "状態画面の各ログにコピーと消去",
      "設定の破損対策（バックアップ復旧）",
      "座標取得のフック除去",
    ],
    fixed: [
      "パッケージ版の起動エラーループ",
      "設定ファイルの上書きで設定が消える",
      "プリセット設定の切替先が反映されない",
    ],
  },
  {
    version: "0.2.0",
    date: "2026-12-27",
    added: [
      "Windows 用のインストーラと起動スクリプト",
      "環境チェック（doctor）",
      "音声入力（ASR と Windows 内蔵）",
    ],
    improved: ["起動と終了の安定", "設定の原子的書き込み"],
    fixed: ["ブリッジの起動の失敗", "音声ルートの起動"],
  },
];
