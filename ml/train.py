"""Train Logistic Regression (baseline) and Random Forest (main) models.
Run:  python -m ml.train [path/to/data.csv]
Needs columns: FEATURES + 'severe' (see ml/features.py); 'latitude'/'longitude' optional (hotspots).
"""
import sys, json
from pathlib import Path
import joblib, pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, confusion_matrix
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from ml.features import CATEGORICAL, NUMERIC, FEATURES, TARGET
from ml.hotspots import build_hotspots

HERE = Path(__file__).parent
ART = HERE / "artifacts"

def make_pipeline(model):
    pre = ColumnTransformer([
        ("cat", OneHotEncoder(handle_unknown="ignore"), list(CATEGORICAL)),
        ("num", StandardScaler(), NUMERIC),
    ])
    return Pipeline([("pre", pre), ("model", model)])

def evaluate(pipe, X, y):
    pred = pipe.predict(X)
    return {
        "accuracy": round(accuracy_score(y, pred), 4),
        "precision": round(precision_score(y, pred, zero_division=0), 4),
        "recall": round(recall_score(y, pred, zero_division=0), 4),
        "f1": round(f1_score(y, pred, zero_division=0), 4),
        "confusion_matrix [[TN, FP], [FN, TP]]": confusion_matrix(y, pred).tolist(),
    }

def main(csv_path):
    df = pd.read_csv(csv_path)
    missing = [c for c in FEATURES + [TARGET] if c not in df.columns]
    if missing:
        sys.exit(f"Dataset is missing columns {missing}. Map/rename your columns first.")
    df = df.dropna(subset=FEATURES + [TARGET])
    X, y = df[FEATURES], df[TARGET].astype(int)
    if y.nunique() < 2:
        sys.exit("Target has only one class - this dataset cannot train a classifier.")
    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.2, stratify=y, random_state=42)

    models = {
        "logistic_regression": make_pipeline(LogisticRegression(max_iter=1000, class_weight="balanced")),
        "random_forest": make_pipeline(RandomForestClassifier(
            n_estimators=200, min_samples_leaf=5, class_weight="balanced", random_state=42, n_jobs=-1)),
    }
    metrics = {"rows_used": int(len(df)), "severe_share": round(float(y.mean()), 4),
               "test_rows": int(len(yte)), "data_file": str(csv_path)}
    for name, pipe in models.items():
        pipe.fit(Xtr, ytr)
        metrics[name] = evaluate(pipe, Xte, yte)

    rf = models["random_forest"]
    names = rf.named_steps["pre"].get_feature_names_out()
    imp = rf.named_steps["model"].feature_importances_
    importance = {}
    for f in FEATURES:
        key = f"num__{f}" if f in NUMERIC else f"cat__{f}_"
        importance[f] = round(float(sum(i for n, i in zip(names, imp)
                              if (n == key if f in NUMERIC else n.startswith(key)))), 4)
    metrics["rf_feature_importance"] = dict(sorted(importance.items(), key=lambda kv: -kv[1]))

    baseline = {f: (X[f].median() if f in NUMERIC else X[f].mode().iat[0]) for f in FEATURES}
    baseline = {k: (v.item() if hasattr(v, "item") else v) for k, v in baseline.items()}
    ART.mkdir(exist_ok=True)
    joblib.dump({"model": rf, "features": FEATURES, "baseline": baseline}, ART / "model.joblib")
    (ART / "metrics.json").write_text(json.dumps(metrics, indent=2))

    if {"latitude", "longitude"} <= set(df.columns):
        build_hotspots(df)
    print(json.dumps(metrics, indent=2))

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else HERE / "data" / "demo_accidents.csv")
