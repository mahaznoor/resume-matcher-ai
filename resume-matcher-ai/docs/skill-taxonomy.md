# Week 2: Skill taxonomy and normalization

The version-controlled taxonomy in `data/taxonomy.json` contains 100 canonical
skills and 252 aliases spanning ML, data, frontend, backend, and DevOps.
It includes every raw skill variant used in the Week 1 synthetic generator.

## Usage

From the project root in PowerShell:

```powershell
$env:PYTHONPATH = "src"
python -c "from matcher.taxonomy.normalizer import extract_skills; print(extract_skills('NodeJS, Vue 3, C++, sklearn'))"
python -m pytest -v
```

The example returns:

```json
{
  "canonical_skills": ["cpp", "nodejs", "scikit-learn", "vue"],
  "matched_aliases": {
    "cpp": ["C++"],
    "nodejs": ["NodeJS"],
    "scikit-learn": ["sklearn"],
    "vue": ["Vue 3"]
  }
}
```

## Engineering decisions

- The canonical IDs are unique and sorted. Raw aliases are grouped by canonical
  ID, keeping their exact spelling and first-seen order without identical
  duplicates.
- A cached compiled regex prioritizes longer aliases and escapes punctuation.
  Token lookarounds prevent substring matches (e.g. Go in Google, R in React),
  handle C++, C#, .NET, and Node.js, and allow trailing sentence punctuation.
- The JSON loader rejects cross-skill alias collisions and malformed entries.
  Restart the process after changing the taxonomy to refresh the cached index.
- No external models, services, credentials or personal data are required.
- This is lexical skill detection, not proof of competence. A standalone common
  word such as "go" may still be ambiguous; downstream confirmation or context
  analysis is needed for such cases. Unknown skills are not guessed.
- The Week 2 supplied canonical convention is authoritative: Node.js aliases
  map to `nodejs` (rather than `node.js` in the earlier draft RFC).

## Verification

The test suite covers aliases, exact boundaries, punctuation, raw attribution,
duplicates, sorted output, unknown and empty text, invalid types, and taxonomy
coverage. Use `python -m pytest -v` to run the new and existing tests together.
The tests are also compatible with `python -m unittest discover -s tests -v`.
