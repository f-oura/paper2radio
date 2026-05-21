# paper2radio 仕様書

## 概要
学術論文PDFを入力すると、ラジオ番組形式の音声で論文の概要と重要なポイントを解説してくれる自動化ツール。

## ユースケース
- 通勤中に論文の概要を把握したい研究者
- 大量の論文をスクリーニングしたい人
- 論文を読む前に全体像を掴みたい学生
- 目の疲れを軽減しつつ論文をインプットしたい人

## 前提条件・環境
- OS: macOS (Apple Silicon環境)
- Python 3.10+
- 依存ツール: ffmpeg

## 機能要件

### 1. PDF入力
- 論文PDFファイルのパスを引数で受け取る
- PDFからテキストを抽出（図表のキャプション含む）
- 複数カラムレイアウトに対応

### 2. 論文解析・スクリプト生成
LLMを使用して以下の構成のラジオスクリプトを生成：

```
【オープニング】（30秒程度）
- 論文タイトル、著者、掲載誌/年の紹介
- 「今日ご紹介するのは〜」的な導入

【背景・動機】（1-2分）
- この研究が解決しようとしている問題
- 既存研究との違い

【手法の概要】（2-3分）
- 提案手法のポイントをわかりやすく解説
- 専門用語は噛み砕いて説明

【主要な結果】（2-3分）
- 重要な実験結果・発見
- 数値は印象に残る形で伝える

【考察・意義】（1-2分）
- この研究の意義
- 今後の展望・限界

【クロージング】（30秒程度）
- まとめ
- 「詳しくは原論文をご覧ください」
```

### 3. 音声合成（TTS）
- 生成したスクリプトを音声に変換
- 選択肢：
  - パターンA: macOS標準の`say`コマンド（オフライン、日本語対応）
  - パターンB: OpenAI TTS API（高品質、有料）
  - パターンC: Edge TTS（無料、高品質、要ネットワーク）
- 話速の調整オプション（1.0x〜1.5x）

### 4. 出力
- 音声ファイル（mp3）
- スクリプトテキスト（Markdown形式 .md）
- メタデータ（JSON形式: 論文タイトル、処理日時等）

## オプション機能

### 対話形式モード
- 2人のパーソナリティが掛け合いで解説する形式
- 「へー、それってどういうこと？」「つまりですね〜」のような対話
- **進行役（MC）**: 質問役。視聴者目線で疑問を投げかける
  - Edge TTS: ja-JP-NanamiNeural（女性）
- **解説者**: 専門家として論文内容を解説
  - Edge TTS: ja-JP-KeitaNeural（男性）

### 言語オプション
- 英語論文 → 日本語で解説（デフォルト）
- 英語論文 → 英語で解説
- 日本語論文 → 日本語で解説

### 詳細度オプション
- `--short`: 3分程度のダイジェスト版
- `--normal`: 10分程度の標準版（デフォルト）
- `--detailed`: 20分程度の詳細版

## 技術スタック

### PDF解析
```
pypdf または pdfplumber
```

### LLM（スクリプト生成）
- Ollama（ローカル）: gemma2:9b（デフォルト）
- Anthropic API: Claude 3.5 Sonnet（ANTHROPIC_API_KEY環境変数）
- OpenAI API: GPT-4o（OPENAI_API_KEY環境変数）

### 出力ファイル名
- LLMで論文タイトルを抽出し、ファイル名に使用可能な形式に変換
- 形式: `{抽出タイトル}_{日付}_radio.mp3`

### TTS（音声合成）
```
# macOS say
say -v Kyoko -o output.aiff "テキスト"
ffmpeg -i output.aiff output.mp3

# Edge TTS（推奨）
pip install edge-tts
edge-tts --voice ja-JP-NanamiNeural --text "テキスト" --write-media output.mp3

# OpenAI TTS
openai.audio.speech.create(model="tts-1", voice="nova", input="テキスト")
```

## CLI設計

```bash
# 基本的な使い方
python paper2radio.py paper.pdf

# 出力先指定
python paper2radio.py paper.pdf -o ./output/

# LLM選択
python paper2radio.py paper.pdf --llm ollama
python paper2radio.py paper.pdf --llm anthropic

# TTS選択
python paper2radio.py paper.pdf --tts edge    # Edge TTS（推奨）
python paper2radio.py paper.pdf --tts say     # macOS say
python paper2radio.py paper.pdf --tts openai  # OpenAI TTS

# 詳細度
python paper2radio.py paper.pdf --length short
python paper2radio.py paper.pdf --length detailed

# 対話形式
python paper2radio.py paper.pdf --dialogue

# 話速
python paper2radio.py paper.pdf --speed 1.2

# スクリプトのみ生成（音声なし）
python paper2radio.py paper.pdf --script-only

# 言語設定
python paper2radio.py paper.pdf --output-lang ja  # 日本語で解説（デフォルト）
python paper2radio.py paper.pdf --output-lang en  # 英語で解説
```

## 出力例

```
output/
├── paper_title_20240521_radio.mp3      # 音声ファイル
├── paper_title_20240521_script.md      # スクリプト
└── paper_title_20240521_meta.json      # メタデータ
```

## 依存ライブラリ

```
# requirements.txt
pypdf>=4.0.0        # または pdfplumber
edge-tts>=6.1.0     # Edge TTS使用時
openai>=1.0.0       # OpenAI TTS使用時（オプション）
```

## コード設計方針

### モジュール構成
```
paper2radio/
├── __init__.py
├── main.py              # CLI エントリポイント
├── pdf_parser.py        # PDF解析
├── script_generator.py  # LLMでスクリプト生成
├── tts_engine.py        # 音声合成
└── utils.py             # ユーティリティ
```

### 設計注意点
- 各モジュールは独立してテスト可能に
- PDF解析失敗時の適切なエラーメッセージ
- LLM API呼び出しのリトライ処理
- 長い論文は適切にチャンク分割
- 進捗表示（PDF解析中、スクリプト生成中、音声合成中）

## 制限事項・注意点
- 図表の内容は解析が困難（キャプションのみ抽出）
- 数式はテキスト表現に変換されるため精度低下の可能性
- 音声合成の品質はTTSエンジンに依存
- 論文の著作権に注意（個人利用の範囲で）

## 将来の拡張案
- arXiv URLから直接取得
- バッチ処理（複数論文を一括処理）
- Podcast RSSフィード生成
- BGM・ジングルの追加
- Whisperで生成音声の品質チェック
