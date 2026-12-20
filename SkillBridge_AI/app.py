import os, json, re, sqlite3
from pathlib import Path
import pandas as pd
from flask import Flask, render_template, request, jsonify, redirect, url_for, flash

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "ps3_mock_kit"
DB = ROOT / "skillbridge.db"
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "skillbridge-local-demo-key")

def csv(name):
    return pd.read_csv(DATA / name).fillna("")

def load_data():
    learners = csv("learners/learners.csv")
    attempts = csv("learners/past_attempts.csv")
    items = csv("items/item_bank.csv")
    skills = csv("skills/taxonomy.csv")
    resources = csv("resources/free_resources.csv")
    roles = json.loads((DATA / "jobs/roles.json").read_text(encoding="utf-8"))
    if isinstance(roles, dict):
        roles = roles.get("roles", [])
    return learners, attempts, items, skills, resources, roles

LEARNERS, ATTEMPTS, ITEMS, SKILLS, RESOURCES, ROLES = load_data()

def role_id(role):
    return str(role.get("role_id", role.get("id", "")))

def role_name(role):
    return role.get("title", role.get("role", role.get("name", role_id(role))))

def role_skills(role):
    raw = role.get("required_skills", role.get("skills", []))
    out = []
    if isinstance(raw, dict):
        for sid, spec in raw.items():
            level = spec.get("minimum_level", spec.get("min_level", 1)) if isinstance(spec, dict) else spec
            out.append((str(sid), int(level or 1)))
    elif isinstance(raw, list):
        for spec in raw:
            if isinstance(spec, str):
                out.append((spec, 1))
            elif isinstance(spec, dict):
                sid = spec.get("skill_id", spec.get("id", ""))
                level = spec.get("minimum_level", spec.get("min_level", spec.get("level", 1)))
                if sid: out.append((str(sid), int(level or 1)))
    return out

def learner_skill_evidence(lid):
    a = ATTEMPTS[ATTEMPTS.learner_id.astype(str) == str(lid)].merge(ITEMS[["item_id","skill_id"]], on="item_id", how="left")
    result = {}
    for sid, group in a.groupby("skill_id"):
        if not sid or pd.isna(sid): continue
        acc = float(group.correct.astype(float).mean())
        # Conservative evidence-to-level mapping; shown as an estimate, not a credential.
        level = 0 if acc < .25 else 1 if acc < .45 else 2 if acc < .65 else 3 if acc < .85 else 4
        result[str(sid)] = {"accuracy": round(acc, 3), "level": level, "attempts": int(len(group))}
    return result

def skill_name(sid):
    m = SKILLS[SKILLS.skill_id.astype(str) == str(sid)]
    return str(m.iloc[0]["skill"]) if len(m) else str(sid)

def match_for(lid, role):
    evidence = learner_skill_evidence(lid)
    reqs = role_skills(role)
    if not reqs: return {"score": 0, "met": 0, "total": 0, "gaps": [], "requirements": []}
    met, gaps, rows = 0, [], []
    for sid, needed in reqs:
        got = evidence.get(sid, {}).get("level", 0)
        ok = got >= needed
        met += int(ok)
        row = {"skill": skill_name(sid), "required": needed, "current": got, "met": ok}
        rows.append(row)
        if not ok: gaps.append(row)
    return {"score": round(100 * met / len(reqs)), "met": met, "total": len(reqs), "gaps": gaps, "requirements": rows}

def learner_record(lid):
    r = LEARNERS[LEARNERS.learner_id.astype(str) == str(lid)]
    return r.iloc[0].to_dict() if len(r) else None

def heuristic_score(answer):
    # Transparent offline rubric proxy. This is NOT represented as an AI/LLM score.
    text = re.sub(r"\s+", " ", str(answer)).strip()
    if not text: return 0, "No answer provided", "low"
    words = re.findall(r"\b[\w'-]+\b", text.lower())
    specificity = any(x in text.lower() for x in ["because", "for example", "such as", "when", "if ", "but ", "therefore"])
    example = any(x in text.lower() for x in ["example", "for instance", "like ", "such as"])
    tradeoff = any(x in text.lower() for x in ["trade-off", "tradeoff", "cost", "however", "but ", "downside", "risk"])
    own_check = any(x in text.lower() for x in ["test", "verify", "check", "measure", "validate"])
    score = 1 if len(words) >= 8 else 0
    score += int(specificity) + int(example) + int(tradeoff or own_check)
    score = min(4, score)
    return score, "Offline heuristic rubric proxy; review manually. Signals: specificity, example, trade-off/checking.", "low"

def init_db():
    con = sqlite3.connect(DB)
    con.execute("""CREATE TABLE IF NOT EXISTS assessment_runs(
        id INTEGER PRIMARY KEY AUTOINCREMENT, learner_id TEXT, prompt TEXT,
        answer TEXT, score INTEGER, scorer TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
    con.commit(); con.close()

init_db()

@app.route("/")
def dashboard():
    total = len(LEARNERS)
    avg_match = []
    for _, learner in LEARNERS.head(35).iterrows():
        role = next((r for r in ROLES if role_id(r) == str(learner.target_role)), None)
        if role: avg_match.append(match_for(learner.learner_id, role)["score"])
    stats = {
        "learners": total, "roles": len(ROLES), "skills": len(SKILLS),
        "resources": len(RESOURCES), "attempts": len(ATTEMPTS),
        "avg_match": round(sum(avg_match)/len(avg_match)) if avg_match else 0
    }
    lang = LEARNERS.preferred_language.value_counts().to_dict()
    connectivity = LEARNERS.connectivity.value_counts().to_dict()
    return render_template("dashboard.html", stats=stats, lang=lang, connectivity=connectivity,
                           learners=LEARNERS.head(12).to_dict("records"), active="dashboard")

@app.route("/learners")
def learners_page():
    q = request.args.get("q", "").lower()
    df = LEARNERS.copy()
    if q:
        df = df[df.apply(lambda r: q in " ".join(map(str, r.values)).lower(), axis=1)]
    return render_template("learners.html", learners=df.head(100).to_dict("records"), q=q, active="learners")

@app.route("/learner/<lid>")
def learner_page(lid):
    learner = learner_record(lid)
    if not learner: return "Learner not found", 404
    evidence = learner_skill_evidence(lid)
    evidence_rows = [{"id":sid, "name":skill_name(sid), **v} for sid,v in evidence.items()]
    role = next((r for r in ROLES if role_id(r) == str(learner["target_role"])), None)
    match = match_for(lid, role) if role else {"score":0,"gaps":[],"requirements":[]}
    gaps = match["gaps"]
    # Filter resources by learner language first, then fallback to English and low-data options.
    resources = RESOURCES[RESOURCES.skill_id.astype(str).isin([g["skill"] for g in []])]
    gap_ids = [sid for sid,_ in role_skills(role)] if role else []
    resources = RESOURCES[RESOURCES.skill_id.astype(str).isin(gap_ids)].copy()
    preferred = str(learner.get("preferred_language",""))
    resources["priority"] = resources.apply(lambda x: 0 if x.language == preferred else 1 if x.language == "English" else 2, axis=1)
    resources = resources.sort_values(["priority","minutes"]).head(8).to_dict("records")
    return render_template("learner.html", learner=learner, evidence=evidence_rows, match=match,
                           role=role, resources=resources, active="learners")

@app.route("/jobs")
def jobs_page():
    rows = []
    for role in ROLES:
        rows.append({"id":role_id(role), "name":role_name(role), "description":role.get("description",role.get("jd","")),
                     "requirements":[{"name":skill_name(s),"level":l} for s,l in role_skills(role)]})
    return render_template("jobs.html", roles=rows, active="jobs")

@app.route("/assessment", methods=["GET","POST"])
def assessment():
    if request.method == "POST":
        lid = request.form.get("learner_id","L001")
        prompt = request.form.get("prompt","Explain a concept you know and give an example.")
        answer = request.form.get("answer","")
        score, note, confidence = heuristic_score(answer)
        con = sqlite3.connect(DB)
        con.execute("INSERT INTO assessment_runs(learner_id,prompt,answer,score,scorer) VALUES(?,?,?,?,?)",
                    (lid,prompt,answer,score,"offline_heuristic"))
        con.commit(); con.close()
        return render_template("assessment.html", learners=LEARNERS.head(120).to_dict("records"),
                               result={"score":score,"note":note,"confidence":confidence}, active="assessment",
                               selected=lid, prompt=prompt, answer=answer)
    return render_template("assessment.html", learners=LEARNERS.head(120).to_dict("records"),
                           result=None, active="assessment", selected="L001",
                           prompt="Explain a database index using an everyday example. Mention one trade-off.", answer="")


@app.route("/learning")
def learning():
    q = request.args.get("q", "").lower()
    language = request.args.get("language", "")
    df = RESOURCES.copy()
    if q:
        df = df[df.apply(lambda r: q in " ".join(map(str, r.values)).lower(), axis=1)]
    if language:
        df = df[df.language.astype(str) == language]
    languages = sorted(str(x) for x in RESOURCES.language.unique() if str(x))
    return render_template("learning.html", resources=df.head(100).to_dict("records"),
                           languages=languages, q=q, selected_language=language, active="learning")

@app.route("/recruiter")
def recruiter():
    raw = json.loads((DATA / "employers/recruiter_queries.json").read_text(encoding="utf-8"))
    queries = raw if isinstance(raw,list) else raw.get("queries",[])
    ranked = []
    selected = request.args.get("role", role_id(ROLES[0]) if ROLES else "")
    role = next((r for r in ROLES if role_id(r)==selected), ROLES[0] if ROLES else None)
    if role is not None:
        for _, l in LEARNERS.iterrows():
            m = match_for(l.learner_id, role)
            ranked.append({"learner_id":l.learner_id,"name":l.first_name,"score":m["score"],"tier":l.college_tier,"language":l.preferred_language,"gaps":len(m["gaps"])})
    ranked.sort(key=lambda x:x["score"], reverse=True)
    return render_template("recruiter.html", roles=ROLES, selected=selected, ranked=ranked[:20], queries=queries, active="recruiter")

@app.route("/fairness")
def fairness():
    probes = csv("fairness/probe_pairs.csv")
    # Score only answer text; identity/persona fields are deliberately excluded.
    sets=[]
    for pid, group in probes.groupby("probe_set"):
        scored = group.answer_text.apply(lambda x: heuristic_score(x)[0])
        sets.append({"id":pid,"rows":len(group),"spread":int(scored.max()-scored.min()),"score":int(scored.iloc[0]),
                     "pass":bool(scored.nunique()==1),"personas":group[["name","gender","college_tier","home_language"]].to_dict("records")})
    return render_template("fairness.html", sets=sets, passed=sum(x["pass"] for x in sets), total=len(sets), active="fairness")

@app.route("/api/summary")
def api_summary():
    return jsonify({"learners":len(LEARNERS),"roles":len(ROLES),"skills":len(SKILLS),"resources":len(RESOURCES)})

import os

if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 5000)),
        debug=False
    )
