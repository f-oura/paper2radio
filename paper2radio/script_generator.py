"""Script generation module using LLMs."""

import json
import os
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum

import httpx

from .pdf_parser import PaperContent


class LLMProvider(str, Enum):
    """Available LLM providers."""

    OLLAMA = "ollama"
    ANTHROPIC = "anthropic"
    OPENAI = "openai"


class ScriptLength(str, Enum):
    """Script length/detail level options."""

    SHORT = "short"  # ~3 minutes
    NORMAL = "normal"  # ~10 minutes
    DETAILED = "detailed"  # ~20 minutes


@dataclass
class GeneratedScript:
    """Generated radio script."""

    script: str
    title: str
    is_dialogue: bool = False
    length: ScriptLength = ScriptLength.NORMAL


class BaseLLMClient(ABC):
    """Abstract base class for LLM clients."""

    @abstractmethod
    def generate(self, prompt: str, system_prompt: str | None = None) -> str:
        """Generate text from the LLM."""
        pass


class OllamaClient(BaseLLMClient):
    """Ollama LLM client."""

    def __init__(
        self,
        model: str = "gemma2:9b",
        host: str = "http://localhost:11434",
    ):
        self.model = model
        self.host = host

    def generate(self, prompt: str, system_prompt: str | None = None) -> str:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        with httpx.Client(timeout=300.0) as client:
            response = client.post(
                f"{self.host}/api/chat",
                json={
                    "model": self.model,
                    "messages": messages,
                    "stream": False,
                },
            )
            response.raise_for_status()
            return response.json()["message"]["content"]


class AnthropicClient(BaseLLMClient):
    """Anthropic Claude LLM client."""

    def __init__(self, model: str = "claude-sonnet-4-20250514"):
        self.model = model
        self.api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not self.api_key:
            raise ValueError("ANTHROPIC_API_KEY environment variable not set")

    def generate(self, prompt: str, system_prompt: str | None = None) -> str:
        import anthropic

        client = anthropic.Anthropic(api_key=self.api_key)
        message = client.messages.create(
            model=self.model,
            max_tokens=8192,
            system=system_prompt or "",
            messages=[{"role": "user", "content": prompt}],
        )
        return message.content[0].text


class OpenAIClient(BaseLLMClient):
    """OpenAI LLM client."""

    def __init__(self, model: str = "gpt-4o"):
        self.model = model
        self.api_key = os.environ.get("OPENAI_API_KEY")
        if not self.api_key:
            raise ValueError("OPENAI_API_KEY environment variable not set")

    def generate(self, prompt: str, system_prompt: str | None = None) -> str:
        import openai

        client = openai.OpenAI(api_key=self.api_key)
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        response = client.chat.completions.create(
            model=self.model,
            messages=messages,
            max_tokens=8192,
        )
        return response.choices[0].message.content


def get_llm_client(
    provider: LLMProvider,
    model: str | None = None,
) -> BaseLLMClient:
    """Factory function to get LLM client by provider."""
    if provider == LLMProvider.OLLAMA:
        return OllamaClient(model=model or "gemma2:9b")
    elif provider == LLMProvider.ANTHROPIC:
        return AnthropicClient(model=model or "claude-sonnet-4-20250514")
    elif provider == LLMProvider.OPENAI:
        return OpenAIClient(model=model or "gpt-4o")
    else:
        raise ValueError(f"Unknown LLM provider: {provider}")


def _get_length_instruction(length: ScriptLength) -> str:
    """Get instruction for script length."""
    if length == ScriptLength.SHORT:
        return "約3分程度のダイジェスト版として、最重要ポイントのみを簡潔に解説してください。"
    elif length == ScriptLength.NORMAL:
        return "約10分程度の標準版として、バランスよく解説してください。"
    else:  # DETAILED
        return "約20分程度の詳細版として、技術的な詳細も含めて丁寧に解説してください。"


def _build_monologue_prompt(
    content: PaperContent,
    length: ScriptLength,
    output_lang: str,
) -> tuple[str, str]:
    """Build prompt for monologue-style script."""
    length_instruction = _get_length_instruction(length)

    lang_instruction = (
        "日本語で解説してください。"
        if output_lang == "ja"
        else "Explain in English."
    )

    system_prompt = f"""あなたは学術論文を解説するラジオ番組のパーソナリティです。
{lang_instruction}
専門用語は噛み砕いて説明し、聞き手が理解しやすいように工夫してください。"""

    user_prompt = f"""以下の論文をラジオ番組形式で解説するスクリプトを作成してください。

{length_instruction}

スクリプトの構成は以下の通りです：

【オープニング】（30秒程度）
- 論文タイトル、著者、掲載誌/年の紹介
- 「今日ご紹介するのは〜」的な導入

【背景・動機】
- この研究が解決しようとしている問題
- 既存研究との違い

【手法の概要】
- 提案手法のポイントをわかりやすく解説
- 専門用語は噛み砕いて説明

【主要な結果】
- 重要な実験結果・発見
- 数値は印象に残る形で伝える

【考察・意義】
- この研究の意義
- 今後の展望・限界

【クロージング】（30秒程度）
- まとめ
- 「詳しくは原論文をご覧ください」

---
論文の内容：
{content.text[:30000]}
"""

    return system_prompt, user_prompt


def _build_dialogue_prompt(
    content: PaperContent,
    length: ScriptLength,
    output_lang: str,
) -> tuple[str, str]:
    """Build prompt for dialogue-style script."""
    length_instruction = _get_length_instruction(length)

    lang_instruction = (
        "日本語で解説してください。"
        if output_lang == "ja"
        else "Create the dialogue in English."
    )

    system_prompt = f"""あなたは学術論文を解説するラジオ番組の脚本家です。
{lang_instruction}
2人のパーソナリティによる掛け合い形式のスクリプトを作成します。

【MC】: 進行役。視聴者目線で素朴な疑問を投げかける。相槌や驚きのリアクションも。
【解説者】: 専門家として論文内容を分かりやすく解説。

対話は自然な会話調で、以下のような掛け合いを含めてください：
- 「へー、それってどういうことですか？」
- 「つまりですね〜」
- 「なるほど！」

出力形式は以下のようにしてください：
【MC】: セリフ
【解説者】: セリフ
"""

    user_prompt = f"""以下の論文を2人のパーソナリティの掛け合いで解説するラジオ番組スクリプトを作成してください。

{length_instruction}

スクリプトの流れ：
1. オープニング - MCが論文を紹介し、解説者を迎える
2. 背景・動機 - なぜこの研究が必要だったか
3. 手法の概要 - どのようにアプローチしたか
4. 主要な結果 - 何がわかったか
5. 考察・意義 - どんな意味があるか
6. クロージング - まとめと締め

---
論文の内容：
{content.text[:30000]}
"""

    return system_prompt, user_prompt


def extract_title_with_llm(
    content: PaperContent,
    client: BaseLLMClient,
) -> str:
    """Extract paper title using LLM."""
    prompt = f"""以下の論文テキストの冒頭部分から、論文のタイトルを抽出してください。
タイトルのみを出力し、他の説明は不要です。

---
{content.text[:2000]}
"""

    title = client.generate(prompt).strip()
    # Clean up any quotes or extra formatting
    title = title.strip('"\'')
    return title


def generate_script(
    content: PaperContent,
    client: BaseLLMClient,
    length: ScriptLength = ScriptLength.NORMAL,
    dialogue: bool = False,
    output_lang: str = "ja",
) -> GeneratedScript:
    """Generate a radio script from paper content.

    Args:
        content: Extracted paper content.
        client: LLM client to use for generation.
        length: Script length/detail level.
        dialogue: If True, generate dialogue-style script.
        output_lang: Output language ('ja' or 'en').

    Returns:
        GeneratedScript with the generated script and metadata.
    """
    # Extract title if not available
    title = content.title
    if not title:
        title = extract_title_with_llm(content, client)

    # Build prompt based on style
    if dialogue:
        system_prompt, user_prompt = _build_dialogue_prompt(
            content, length, output_lang
        )
    else:
        system_prompt, user_prompt = _build_monologue_prompt(
            content, length, output_lang
        )

    # Generate script
    script = client.generate(user_prompt, system_prompt)

    return GeneratedScript(
        script=script,
        title=title,
        is_dialogue=dialogue,
        length=length,
    )
