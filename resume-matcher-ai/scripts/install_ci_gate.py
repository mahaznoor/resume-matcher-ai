"""Install the workflow at the real Git repository root, not a nested package."""
from pathlib import Path
import json
import subprocess

PROJECT = Path(__file__).resolve().parents[1]

def main():
    repo = Path(subprocess.check_output(
        ["git", "rev-parse", "--show-toplevel"], cwd=PROJECT, text=True
    ).strip()).resolve()
    relative = PROJECT.relative_to(repo)
    template = (PROJECT / "ci" / "evaluation-gates.yml").read_text(encoding="utf-8")
    workflow = template.replace("__PROJECT_DIR__", json.dumps(relative.as_posix()))
    workflow = workflow.replace("__REQUIREMENTS_PATH__", json.dumps((relative / "requirements.txt").as_posix()))
    target = repo / ".github" / "workflows" / "evaluation-gates.yml"
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists() and target.read_text(encoding="utf-8") != workflow:
        raise FileExistsError("Existing workflow differs; review it before replacing.")
    target.write_text(workflow, encoding="utf-8")
    print(f"Installed evaluation workflow: {target}")

if __name__ == "__main__":
    main()
