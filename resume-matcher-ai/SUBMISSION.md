# Week 1 Task 1 — GitHub submission

## 1. Create your repository

Sign in to GitHub and create a new repository named `resume-matcher-ai`.
Leave the README, .gitignore and license options unchecked (empty repository). Select visibility that gives your internship reviewer access.

## 2. Upload through Git

Open PowerShell or a VS Code terminal in the extracted `resume-matcher-ai` folder. Replace YOUR_GITHUB_USERNAME with your real GitHub username, then run these commands:

```powershell
git init -b main
git commit --allow-empty -m "chore: initialize repository"
git remote add origin https://github.com/YOUR_GITHUB_USERNAME/resume-matcher-ai.git
git push -u origin main
git switch -c feat/w1-repo-bootstrap
git add .
git commit -m "feat: bootstrap reproducible synthetic resume matching data"
git push -u origin feat/w1-repo-bootstrap
```

If Git prompts you to authenticate, follow its GitHub sign-in instructions. If Git asks for your author identity, configure your real Git name and GitHub-associated email with `git config user.name` and `git config user.email`.

## 3. Open and merge the pull request

- Open the repository on GitHub and select **Compare & pull request**.
- Set base to `main` and compare to `feat/w1-repo-bootstrap`.
- Title: `feat: Week 1 reproducible repository bootstrap`
- Paste the summary below into the PR description.
- Click **Create pull request**, then **Merge pull request** and confirm.
- Copy the actual repository and merged pull request URLs into your Candidate Portal's Work Area together with the summary.

## Work Area summary (adapt after reviewing and verifying)

- Bootstrapped a structured Python resume-matching repository with dedicated packages for taxonomy, ranking, safety and API development.
- Implemented a seeded synthetic generator producing 300 candidates, 60 jobs and 1,200 application outcomes over six months.
- Included mixed-case and aliased skills, whitespace variations and sparse fresh-graduate profiles.
- Added seven automated tests covering byte-identical generation, record counts, schemas, referential integrity and date validity.
- Documented CPU-only setup and one-command reproduction, pinned dependencies and example environment configuration without API keys.

Do not claim the PR is merged until you have actually merged it on GitHub.
