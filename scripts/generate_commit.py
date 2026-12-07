import json
import subprocess
import sys
from pathlib import Path
from urllib import request

COMMIT_SYSTEM = """Составь сообщение коммита по диффу в формате Conventional Commits
СТРОГО НА АНГЛИЙСКОМ ЯЗЫКЕ

Первая строка: тип(область): краткое описание в императиве, до 72 символов.
Затем пустая строка и одно или два предложения о причине изменения.
Типы: feat, fix, refactor, docs, test, chore, perf.
Ставь восклицательный знак после типа, если изменение ломает совместимость.
Верни ТОЛЬКО текст коммита без пояснений и маркдаун-блоков.

Пример идеального ответа:
feat(rules): add project architecture and TDD guidelines

Define layer boundaries and mandatory verification checks for the AI coding agent."""


def ask_llm(system: str, user: str) -> str:
    payload = {
        "model": "qwen2.5-coder:7b",
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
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
        generated_msg = ask_llm(system=COMMIT_SYSTEM, user=diff[:6000])
        if generated_msg:
            original_content = commit_msg_file.read_text(encoding="utf-8")
            commit_msg_file.write_text(
                f"{generated_msg.strip()}\n\n{original_content}", encoding="utf-8"
            )
    except Exception as e:
        print(f"WARNING: Автогенерация коммита пропущена: {e}", file=sys.stderr)
