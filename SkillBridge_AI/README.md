# SkillBridge AI — CodeBharat PS3 Mock Kit Project

A local-first demonstration platform for evidence-based skill assessment, role matching, learning recommendations and fairness probes.

## Important scope note
The supplied ZIP is a mock kit, not the official problem statement. This application implements a proposed solution inferred from that kit. Learner data and learning resources are fictional. Skill levels and readiness percentages are conservative demo estimates, not validated credentials or hiring decisions.

## Features
- Dashboard summarising the supplied mock data.
- Learner directory and individual Skill Passport.
- Evidence estimates derived from historical item attempts.
- Role requirement comparison and explainable skill gaps.
- Dedicated Learning Hub with resource search and language filters.
- Learning resource catalogue, prioritised by learner language and duration.
- Recruiter candidate ranking based on structured skill evidence only.
- Offline open-answer heuristic demonstration with explicit low-confidence label.
- Fairness probe runner: score depends on answer text, not persona fields.
- Original `ps3_mock_kit` dataset preserved under `data/`.

## Run on Windows
1. Install Python 3.10 or newer.
2. Extract this project ZIP.
3. Open Command Prompt in the `SkillBridge_AI` folder.
4. Create and activate a virtual environment:
   ```bat
   py -m venv .venv
   .venv\Scripts\activate
   ```
5. Install packages:
   ```bat
   pip install -r requirements.txt
   ```
6. Start:
   ```bat
   python app.py
   ```
7. Open http://127.0.0.1:5000

Or double-click `run_windows.bat`.

## Run on macOS/Linux
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

## Demo walkthrough
1. Open Overview.
2. Open Learners and select a profile.
3. Explain the difference between self-claimed skills and observed assessment evidence.
4. Show the target role readiness estimate and skill gaps.
5. Open Assessment Lab and submit a sample answer. Explain that the offline scorer is a heuristic, not a generative AI model.
6. Open Recruiter Studio and rank candidates for a role.
7. Open Fairness Audit and show identical-text probe parity.

## Technical notes and limitations
- No external API key is required; the app runs locally.
- The current open-answer evaluator is a heuristic rubric proxy. It must not be described as a trained AI evaluator.
- Item-bank coverage is sparse: only a subset of the 32 taxonomy skills has assessment items.
- Role readiness is a transparent percentage of requirements currently meeting the inferred level threshold; it is not a probability of job success.
- Fairness probe pass results show parity only for the supplied probe set. They do not establish overall fairness.
- Recruiter requirements that are not represented in the data (for example location or verified language fluency) are not inferred.
- The app does not use gender, college tier or marks in candidate ranking.

## Folder structure
```text
SkillBridge_AI/
  app.py
  requirements.txt
  README.md
  run_windows.bat
  data/ps3_mock_kit/...
  templates/
  static/style.css
```
