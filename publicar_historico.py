"""Publish a collection without losing concurrent commits or historical rows."""
import json
import os
from pathlib import Path
import subprocess
import time

import importar_muse

HISTORIES = (Path("painel-historico.jsonl"), Path("muse-historico.jsonl"))


def git(*args, check=True):
    return subprocess.run(["git", *args], check=check, text=True, capture_output=True)


def read_rows(text):
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def pending_rows():
    pending = {}
    for path in HISTORIES:
        if not path.exists():
            continue
        original = git("show", f"HEAD:{path}", check=False)
        baseline = read_rows(original.stdout) if original.returncode == 0 else []
        pending[path] = [
            row for row in read_rows(path.read_text(encoding="utf-8"))
            if not importar_muse.is_exact_duplicate(row, baseline)
        ]
    return pending


def merge_pending(pending):
    for path, additions in pending.items():
        if not additions:
            continue
        rows = read_rows(path.read_text(encoding="utf-8")) if path.exists() else []
        for row in additions:
            rows, _ = importar_muse.append_record(row, rows)
        temp = path.with_suffix(".tmp")
        temp.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
                        encoding="utf-8")
        temp.replace(path)


def main():
    branch = os.environ["GITHUB_REF_NAME"]
    pending = pending_rows()
    for attempt in range(1, 5):
        # This checkout is the disposable Actions workspace. Keep the local
        # observations in memory and replay them against the latest remote head.
        git("fetch", "origin", f"refs/heads/{branch}")
        git("reset", "--hard", "FETCH_HEAD")
        merge_pending(pending)
        subprocess.run(["python3", "atualizar_painel.py", "--render-only"], check=True)
        git("add", "index.html")
        for path in HISTORIES:
            if path.exists():
                git("add", str(path))
        if git("diff", "--cached", "--quiet", check=False).returncode == 0:
            return
        git("-c", "user.name=github-actions[bot]",
            "-c", "user.email=41898282+github-actions[bot]@users.noreply.github.com",
            "commit", "-m", "Atualiza dashboard de cotações")
        result = git("push", "origin", f"HEAD:refs/heads/{branch}", check=False)
        if result.returncode == 0:
            print(f"Histórico publicado na tentativa {attempt}.")
            return
        print(f"Push não aceito (tentativa {attempt}/4); atualizando base remota.")
        if attempt < 4:
            time.sleep(attempt * 2)
    raise SystemExit("Não foi possível publicar após quatro tentativas.")


if __name__ == "__main__":
    main()
