# paper2radio

学術論文PDFをラジオ番組形式の音声に変換するツール。

## 特徴

- 論文PDFを入力すると、ラジオ番組風の解説音声を自動生成
- LLMが論文を解析し、分かりやすいスクリプトを作成
- 対話形式モード: 2人のパーソナリティによる掛け合い解説
- 複数のLLM/TTSエンジンに対応

## 必要環境

- macOS (Apple Silicon対応)
- Python 3.10+
- ffmpeg

## インストール

```bash
# ffmpegのインストール
brew install ffmpeg

# パッケージのインストール
pip install -e .

# または依存ライブラリのみ
pip install -r requirements.txt
```

### LLMの準備

**Ollama (デフォルト・ローカル実行)**
```bash
# Ollamaをインストール後
ollama pull gemma2:9b
```

**Anthropic API**
```bash
export ANTHROPIC_API_KEY=your_api_key
```

**OpenAI API**
```bash
export OPENAI_API_KEY=your_api_key
```

## 使い方

### 基本

```bash
# Ollama + Edge TTS (デフォルト)
python paper2radio.py paper.pdf

# 出力先を指定
python paper2radio.py paper.pdf -o ./my_output/
```

### LLM選択

```bash
python paper2radio.py paper.pdf --llm ollama      # Ollama (デフォルト)
python paper2radio.py paper.pdf --llm anthropic   # Claude
python paper2radio.py paper.pdf --llm openai      # GPT-4o
```

### TTS選択

```bash
python paper2radio.py paper.pdf --tts edge    # Edge TTS (デフォルト・推奨)
python paper2radio.py paper.pdf --tts say     # macOS say
python paper2radio.py paper.pdf --tts openai  # OpenAI TTS
```

### 詳細度

```bash
python paper2radio.py paper.pdf --length short      # 約3分
python paper2radio.py paper.pdf --length normal     # 約10分 (デフォルト)
python paper2radio.py paper.pdf --length detailed   # 約20分
```

### 対話形式

```bash
# 2人のパーソナリティによる掛け合い形式
python paper2radio.py paper.pdf --dialogue
```

### その他のオプション

```bash
# 話速調整 (1.0〜1.5)
python paper2radio.py paper.pdf --speed 1.2

# スクリプトのみ生成 (音声なし)
python paper2radio.py paper.pdf --script-only

# 英語で解説
python paper2radio.py paper.pdf --output-lang en
```

## 出力

```
output/
├── Paper_Title_20240521_radio.mp3    # 音声ファイル
├── Paper_Title_20240521_script.md    # スクリプト
└── Paper_Title_20240521_meta.json    # メタデータ
```

## ユースケース

- 通勤中に論文の概要を把握したい研究者
- 大量の論文をスクリーニングしたい人
- 論文を読む前に全体像を掴みたい学生
- 目の疲れを軽減しつつ論文をインプットしたい人

## 制限事項

- 図表の内容は解析が困難（キャプションのみ抽出）
- 数式はテキスト表現に変換されるため精度低下の可能性
- 音声合成の品質はTTSエンジンに依存
- 論文の著作権に注意（個人利用の範囲で）

## ライセンス

MIT License
