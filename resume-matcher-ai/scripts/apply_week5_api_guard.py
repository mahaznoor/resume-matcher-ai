"""Apply the small Week 5 API safety integration without overwriting local edits."""
import ast
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]

def main():
    p = PROJECT / "src" / "matcher" / "api" / "main.py"
    source = p.read_text(encoding="utf-8")
    import_old = "from matcher.taxonomy.normalizer import extract_skills"
    import_new = import_old + "\nfrom matcher.safety.guardrails import sanitize_resume"
    old = '        skills = extract_skills(payload.candidate_resume)["canonical_skills"]'
    new = '''        # Remove detected directives and PII before lexical skill extraction;
        # otherwise injected skill names could inflate deterministic coverage.
        safe_resume = sanitize_resume(payload.candidate_resume)
        skills = extract_skills(safe_resume.text)["canonical_skills"]'''
    if import_new in source and new in source:
        print("Week 5 API safety integration already applied.")
        return
    if source.count(import_old) != 1 or source.count(old) != 1:
        raise RuntimeError("API differs from the expected version; no changes written. Review main.py.")
    if "from matcher.safety.guardrails import sanitize_resume" not in source:
        source = source.replace(import_old, import_new, 1)
    source = source.replace(old, new, 1)
    ast.parse(source)
    p.write_text(source, encoding="utf-8")
    print("Week 5 API safety integration applied.")

if __name__ == "__main__":
    main()
