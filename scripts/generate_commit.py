import json
import subprocess
import sys
from pathlib import Path
from urllib import request

COMMIT_SYSTEM = """Составь сообщение коммита по диффу в формате Conventional Commits
СТРОГО НА АНГЛИЙСКОМ ЯЗЫКЕ.

Правила оформления:
1. Первая строка: type(scope): краткое описание в императиве, до 72 символов.
2. В scope указывай только одно короткое слово — имя модуля или слоя
(например: domain, config, rabota_by, tests, scripts).
3. После первой строки сделай пустую строку и напиши 1–2 предложения
с объяснением причины изменения.
4. Допустимые типы: feat, fix, refactor, docs, test, chore, perf.
5. Добавляй восклицательный знак после типа, если изменение ломает обратную совместимость.
6. Выводи исключительно голый текст коммита в обычном текстовом формате.
"""


def build_commit_messages(diff: str) -> list[dict[str, str]]:
    """Формирует список сообщений для Ollama с few-shot примером в диалоговой разметке."""
    example_diff = (
        "diff --git a/src/app/auth.py b/src/app/auth.py\n"
        "--- a/src/app/auth.py\n"
        "+++ b/src/app/auth.py\n"
        "@@ -10,4 +10,6 @@ def refresh_token(token: str) -> str:\n"
        "+    if is_expired(token):\n"
        "+        raise TokenExpiredError('Token expired')\n"
        "     return decode(token)"
    )
    example_commit = (
        "fix(auth): raise TokenExpiredError for expired tokens\n\n"
        "Prevent silent decoding failures when an outdated JWT token is passed."
    )

    return [
        {"role": "system", "content": COMMIT_SYSTEM},
        {"role": "user", "content": example_diff},
        {"role": "assistant", "content": example_commit},
        {"role": "user", "content": diff},
    ]


def ask_llm(messages: list[dict[str, str]]) -> str:
    payload = {
        "model": "qwen2.5-coder:7b",
        "messages": messages,
        "stream": False,
    }
    req = request.Request(
        "http://localhost:11434/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        return data["message"]["content"].strip()


if __name__ == "__main__":
    commit_msg_file = Path(sys.argv[1])
    commit_source = sys.argv[2] if len(sys.argv) > 2 else None

    if commit_source in ("message", "merge", "commit"):
        sys.exit(0)

    diff = subprocess.run(
        ["git", "diff", "--staged", "--", ".", ":(exclude)uv.lock"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout

    if not diff.strip():
        sys.exit(0)

    try:
        messages = build_commit_messages(diff[:6000])
        generated_msg = ask_llm(messages=messages)
        if generated_msg:
            original_content = commit_msg_file.read_text(encoding="utf-8")
            commit_msg_file.write_text(
                f"{generated_msg.strip()}\n\n{original_content}", encoding="utf-8"
            )
    except Exception as e:
        print(f"WARNING: Автогенерация коммита пропущена: {e}", file=sys.stderr)
