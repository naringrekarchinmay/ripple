"""Distil Claude's alert labels into a fast text classifier; apply to all events."""
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
pd.set_option("future.infer_string", False)
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, classification_report
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import make_pipeline, make_union

ROOT = Path(__file__).resolve().parent.parent
LAB, PROC, WEB = ROOT / "data/labels", ROOT / "data/processed", ROOT / "data/web"

# ---------- keyword baseline (what a careful analyst would write by hand) ----------
RULES = [
    ("person_on_track", r"struck by a train|person on the tracks|unauthorized person|someone on the tracks|walking on the tracks|people on the tracks"),
    ("medical", r"\bems\b|medical|sick|injured|in need of (help|assistance)|someone in need"),
    ("police", r"nypd|police|disruptive|investigat|suspicious|unattended"),
    ("fire_smoke_debris", r"fdny|fire|smoke|debris|tree|object on the tracks|vandal"),
    ("signals", r"signal|switch|track circuit|interlocking|communication"),
    ("power", r"power|third rail|electrical|wires"),
    ("brakes_activated", r"brakes? activated|emergency brake"),
    ("train_mechanical", r"mechanical|door problem|disabled train|in need of cleaning|train that needs|repairs to a train|defective"),
    ("track", r"broken rail|rail condition|track condition|track defect|urgent track|repair the track|rail repair"),
    ("crew", r"crews? we have available|crew availability|operators? available|train crews"),
    ("weather", r"flood|snow|ice|heat|storm|wind|weather|water"),
    ("planned_work", r"planned work|scheduled|weekend|track maintenance|replace rails|replacing rails|maintenance|schedule"),
    ("congestion", r"heavy ridership|train traffic|earlier incident|residual|crowding|parade|marathon|event"),
]


def rule_label(text):
    t = (text or "").lower()
    for c, p in RULES:
        if re.search(p, t):
            return c
    return "other"


def load():
    rows = []
    for f in sorted(LAB.glob("labels_*.jsonl")):
        rows += [json.loads(l) for l in open(f) if l.strip()]
    lab = pd.DataFrame(rows).drop_duplicates("id")
    s = pd.read_parquet(LAB / "sample.parquet")
    df = s.merge(lab, left_on="event_id", right_on="id", how="inner")
    df["x"] = (df["routes"] + " | " + df["fs"] + " | " + df["text"]).str.lower()
    df["cause"] = df["cause"].replace({"congestion": "other"})
    for c in ["x", "cause", "severity", "text"]:
        df[c] = df[c].astype(object)
    return df


def model(word_only=False):
    word = TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True, max_features=20000)
    feats = word if word_only else make_union(word, TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=3, sublinear_tf=True, max_features=40000))
    return make_pipeline(feats, LogisticRegression(C=8, max_iter=3000, class_weight="balanced"))


if __name__ == "__main__":
    df = load()
    print("labeled", len(df))
    print(df.cause.value_counts())
    y = df.cause.values
    skf = StratifiedKFold(5, shuffle=True, random_state=0)
    res = {}
    base = df.text.map(rule_label)
    res["keyword_rules"] = (accuracy_score(y, base), f1_score(y, base, average="macro"))
    for name, wo in [("tfidf_word_char_lr", False), ("tfidf_word_lr", True)]:
        p = cross_val_predict(model(wo), df.x, y, cv=skf)
        res[name] = (accuracy_score(y, p), f1_score(y, p, average="macro"))
        if not wo:
            print(classification_report(y, p, digits=3))
            pred_cv = p
    for k, (a, f) in res.items():
        print(f"{k:22s} acc={a:.3f} macroF1={f:.3f}")
    # severity + planned classifiers (word+char)
    sev_p = cross_val_predict(model(), df.x, df.severity.astype(object).values, cv=skf)
    pl_p = cross_val_predict(model(), df.x, df.planned.astype(str).astype(object).values, cv=skf)
    sev_acc, pl_acc = accuracy_score(df.severity, sev_p), accuracy_score(df.planned.astype(str), pl_p)
    print(f"severity acc={sev_acc:.3f}  planned acc={pl_acc:.3f}")

    # confusion highlights for the method note
    cm = pd.crosstab(pd.Series(y, name="claude"), pd.Series(pred_cv, name="model"))
    cm.to_csv(PROC / "cause_confusion.csv")

    # fit on all, apply to every event
    ev = pd.read_parquet(PROC / "events.parquet")
    ev["x"] = (ev["first_routes"].map(lambda r: " ".join(r)) + " | " + ev["first_status"].fillna("") + " | " + ev["text"].fillna("")).str.lower().astype(object)
    out = pd.DataFrame({"event_id": ev.event_id})
    for col in ["cause", "severity"]:
        m = model().fit(df.x, df[col].astype(object).values)
        out[col] = m.predict(ev.x)
        out[col + "_p"] = m.predict_proba(ev.x).max(1).round(3)
    mp = model().fit(df.x, df.planned.astype(str).astype(object).values)
    out["planned"] = mp.predict(ev.x) == "True"
    # Claude's own label wins where we have it
    lab = df.set_index("event_id")
    for col in ["cause", "severity"]:
        out.loc[out.event_id.isin(lab.index), col] = out.event_id.map(lab[col])
    out.loc[out.event_id.isin(lab.index), "planned"] = out.event_id.map(lab["planned"]).astype(bool)
    out["labeled_by_claude"] = out.event_id.isin(lab.index)
    out.to_parquet(PROC / "event_classes.parquet")
    print(out.cause.value_counts(normalize=True).round(3))

    # browser models: word-only. idf is kept for the FULL vocabulary (needed for the L2 norm); coefficients only for top terms
    def export_model(yv, top=4000):
        wm = model(word_only=True).fit(df.x, yv)
        vec, lr = wm.steps[0][1], wm.steps[1][1]
        vocab = vec.get_feature_names_out()
        keep = set(np.argsort(-np.abs(lr.coef_).max(0))[:top].tolist())
        coef = lr.coef_ if lr.coef_.shape[0] > 1 else np.vstack([-lr.coef_[0], lr.coef_[0]])
        icpt = lr.intercept_ if len(lr.intercept_) > 1 else np.array([-lr.intercept_[0], lr.intercept_[0]])
        fix = df.x.iloc[:40].tolist()
        return wm, {"classes": lr.classes_.tolist(), "intercept": icpt.round(5).tolist(),
                    "idf": {vocab[i]: round(float(vec.idf_[i]), 4) for i in range(len(vocab))},
                    "coef": {vocab[i]: [round(float(c), 4) for c in coef[:, i]] for i in sorted(keep)},
                    "fixtures": [{"x": x, "p": wm.predict_proba([x])[0].round(4).tolist()} for x in fix]}
    _, cm = export_model(y)
    _, sm = export_model(df.severity.astype(object).values, top=3000)
    export = {
        **cm, "severity_model": sm,
        "cv": {k: {"accuracy": round(a, 3), "macro_f1": round(f, 3)} for k, (a, f) in res.items()},
        "severity_accuracy": round(sev_acc, 3), "planned_accuracy": round(pl_acc, 3), "n_labeled": len(df),
    }
    (WEB / "cause_model.json").write_text(json.dumps(export, separators=(",", ":")))
    print("browser model KB", (WEB / "cause_model.json").stat().st_size // 1024)
