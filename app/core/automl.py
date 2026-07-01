"""
AutoML — feed in data, automatically try several machine-learning models, and
report the best one (with its score) for that particular dataset.

Uses scikit-learn (reliable for tabular data). Handles both:
  * Classification  (predict a category)  -> scored by accuracy
  * Regression      (predict a number)    -> scored by R²

Each candidate is wrapped in a preprocessing pipeline (impute + scale numerics,
impute + one-hot encode categories) and evaluated with cross-validation, so the
comparison is fair and the "best" choice generalises rather than overfits.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def detect_task(y: pd.Series) -> str:
    """Classification for categorical/few-valued targets, else regression."""
    if not pd.api.types.is_numeric_dtype(y):
        return "classification"
    nun = y.nunique(dropna=True)
    s = y.dropna()
    looks_integer = bool((s % 1 == 0).all()) if len(s) else False
    if nun <= 10 and looks_integer:
        return "classification"
    return "regression"


def _candidate_models(task: str) -> dict:
    from sklearn.linear_model import LogisticRegression, LinearRegression, Ridge
    from sklearn.ensemble import (
        RandomForestClassifier, RandomForestRegressor,
        GradientBoostingClassifier, GradientBoostingRegressor)
    from sklearn.neighbors import KNeighborsClassifier, KNeighborsRegressor
    from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor

    if task == "classification":
        return {
            "Logistic Regression": LogisticRegression(max_iter=1000),
            "Random Forest": RandomForestClassifier(n_estimators=200, random_state=0),
            "Gradient Boosting": GradientBoostingClassifier(random_state=0),
            "K-Nearest Neighbors": KNeighborsClassifier(),
            "Decision Tree": DecisionTreeClassifier(random_state=0),
        }
    return {
        "Linear Regression": LinearRegression(),
        "Ridge Regression": Ridge(),
        "Random Forest": RandomForestRegressor(n_estimators=200, random_state=0),
        "Gradient Boosting": GradientBoostingRegressor(random_state=0),
        "K-Nearest Neighbors": KNeighborsRegressor(),
        "Decision Tree": DecisionTreeRegressor(random_state=0),
    }


def _preprocessor(X: pd.DataFrame):
    from sklearn.compose import ColumnTransformer
    from sklearn.preprocessing import OneHotEncoder, StandardScaler
    from sklearn.impute import SimpleImputer
    from sklearn.pipeline import Pipeline

    num = X.select_dtypes("number").columns.tolist()
    cat = [c for c in X.columns if c not in num]
    num_pipe = Pipeline([("imp", SimpleImputer(strategy="median")),
                         ("sc", StandardScaler())])
    cat_pipe = Pipeline([("imp", SimpleImputer(strategy="most_frequent")),
                         ("oh", OneHotEncoder(handle_unknown="ignore"))])
    parts = []
    if num:
        parts.append(("num", num_pipe, num))
    if cat:
        parts.append(("cat", cat_pipe, cat))
    return ColumnTransformer(parts)


def _cv_folds(task: str, y: pd.Series, cap: int = 5) -> int:
    n = len(y)
    if task == "classification":
        min_class = int(y.value_counts().min()) if y.nunique() else 2
        return max(2, min(cap, min_class, n // 2))
    return max(2, min(cap, n // 2))


def _importance(fitted, X: pd.DataFrame):
    """Aggregate model importances back to the original column names."""
    try:
        pre = fitted.named_steps["pre"]
        model = fitted.named_steps["model"]
        names = list(pre.get_feature_names_out())
        if hasattr(model, "feature_importances_"):
            imp = np.asarray(model.feature_importances_, dtype=float)
        elif hasattr(model, "coef_"):
            coef = np.asarray(model.coef_, dtype=float)
            imp = np.abs(coef).sum(axis=0) if coef.ndim > 1 else np.abs(coef)
        else:
            return None
        agg: dict[str, float] = {}
        for n, v in zip(names, imp):
            base = n.split("__", 1)[-1]
            orig = base
            for col in X.columns:
                if base == col or base.startswith(str(col) + "_"):
                    orig = col
                    break
            agg[orig] = agg.get(orig, 0.0) + float(v)
        total = sum(agg.values()) or 1.0
        rows = sorted(((k, v / total) for k, v in agg.items()),
                      key=lambda t: t[1], reverse=True)
        return pd.DataFrame(rows, columns=["feature", "importance"])
    except Exception:
        return None


def run(df: pd.DataFrame, target: str, features=None,
        test_size: float = 0.2, cv_folds: int = 5) -> dict:
    from sklearn.pipeline import Pipeline
    from sklearn.model_selection import cross_val_score, train_test_split
    from sklearn.metrics import accuracy_score, r2_score
    from sklearn.base import clone

    if target not in df.columns:
        return {"error": "Target column not found."}
    data = df.dropna(subset=[target]).copy()
    if features is None:
        features = [c for c in data.columns if c != target]
    features = [c for c in features if c != target and c in data.columns]
    if not features:
        return {"error": "Pick at least one input column."}

    y = data[target]
    task = detect_task(y)

    if task == "classification" and y.nunique() > 50:
        return {"error": "That target has too many distinct values to classify "
                         "(looks like an ID or free text). Pick a category or a "
                         "numeric target instead."}

    # drop ID-like, ultra-high-cardinality text features
    keep = [c for c in features
            if pd.api.types.is_numeric_dtype(data[c]) or data[c].nunique() <= 50]
    if not keep:
        return {"error": "No usable input columns (the ones chosen look like IDs)."}

    # classification needs >=2 samples per class
    if task == "classification":
        vc = y.value_counts()
        good = vc[vc >= 2].index
        data = data[data[target].isin(good)]
        if data[target].nunique() < 2:
            return {"error": "Not enough labelled examples per category to learn from."}
        y = data[target]

    X = data[keep]
    if len(X) < 20:
        return {"error": "Not enough rows to train reliably (need ~20+)."}

    pre = _preprocessor(X)
    metric = "accuracy" if task == "classification" else "r2"

    # ---- split into a training set (for model selection) and a held-out test set ----
    test_size = float(min(max(test_size, 0.05), 0.5))
    strat = y if (task == "classification" and y.value_counts().min() >= 2) else None
    try:
        X_tr, X_te, y_tr, y_te = train_test_split(
            X, y, test_size=test_size, random_state=0, stratify=strat)
    except Exception:
        X_tr, X_te, y_tr, y_te = train_test_split(
            X, y, test_size=test_size, random_state=0)

    folds = _cv_folds(task, y_tr, cap=int(cv_folds))

    # ---- cross-validate every model on the TRAINING data ----
    leaderboard = []
    models = _candidate_models(task)
    for name, model in models.items():
        try:
            pipe = Pipeline([("pre", clone(pre)), ("model", clone(model))])
            scores = cross_val_score(pipe, X_tr, y_tr, cv=folds, scoring=metric)
            leaderboard.append({"model": name,
                                "score": float(np.mean(scores)),
                                "std": float(np.std(scores))})
        except Exception:
            continue

    leaderboard = [r for r in leaderboard if not np.isnan(r["score"])]
    if not leaderboard:
        return {"error": "Could not train any model on this data."}
    leaderboard.sort(key=lambda r: r["score"], reverse=True)
    best = leaderboard[0]

    # ---- final score on the held-out TEST set (data the model never saw) ----
    test_score = None
    y_pred_te = None
    y_proba_te = None
    y_pred_tr = None
    ev = None
    try:
        ev = Pipeline([("pre", clone(pre)),
                       ("model", clone(models[best["model"]]))]).fit(X_tr, y_tr)
        y_pred_te = ev.predict(X_te)
        pred = y_pred_te
        test_score = float(accuracy_score(y_te, pred) if metric == "accuracy"
                           else r2_score(y_te, pred))
        # Extra data for visualisations
        try:
            y_pred_tr = ev.predict(X_tr)
        except Exception:
            pass
        if task == "classification":
            try:
                y_proba_te = ev.predict_proba(X_te)
            except Exception:
                pass
    except Exception:
        test_score = None

    # refit the winner on ALL the data, for predictions + importance
    fitted = Pipeline([("pre", clone(pre)),
                       ("model", clone(models[best["model"]]))]).fit(X, y)

    classes = None
    if task == "classification":
        try:
            classes = sorted(y.dropna().unique().tolist(), key=str)
        except Exception:
            classes = list(y.dropna().unique())

    return {
        "task": task,
        "metric": metric,
        "metric_label": "Accuracy" if metric == "accuracy" else "R² (fit quality)",
        "leaderboard": leaderboard,
        "best": best,
        "test_score": test_score,
        "fitted": fitted,
        "features": keep,
        "target": target,
        "importance": _importance(fitted, X),
        "n_rows": int(len(X)),
        "n_train": int(len(X_tr)),
        "n_test": int(len(X_te)),
        "test_size": test_size,
        "folds": folds,
        # -- visualisation data --
        "X_te": X_te,
        "y_te": y_te,
        "X_tr": X_tr,
        "y_tr": y_tr,
        "y_pred_te": y_pred_te,
        "y_proba_te": y_proba_te,
        "y_pred_tr": y_pred_tr,
        "classes": classes,
        "ev": ev,
    }


def predict_one(fitted, features: list[str], values: dict):
    """Predict the target for a single set of input values."""
    row = pd.DataFrame([{c: values.get(c) for c in features}])
    pred = fitted.predict(row)[0]
    return pred


MODEL_DESCRIPTIONS = {
    "Logistic Regression": "fits a straight-line relationship between the inputs "
        "and the odds of each category — simple, fast, and effective when the "
        "pattern is fairly direct.",
    "Linear Regression": "fits a straight line where each input adds or subtracts a "
        "fixed amount from the result — ideal when relationships are steady and "
        "proportional.",
    "Ridge Regression": "a careful version of linear regression that avoids "
        "over-trusting any single input, which helps when columns overlap or the "
        "data is noisy.",
    "Decision Tree": "splits the data with a series of yes/no questions to reach an "
        "answer — easy to follow, though on its own it can be a little rigid.",
    "Random Forest": "builds hundreds of decision trees on slightly different slices "
        "of the data and lets them vote, which is usually far steadier and more "
        "accurate than any single tree.",
    "Gradient Boosting": "builds trees one after another, each one fixing the "
        "mistakes of the last — often the most accurate approach for "
        "spreadsheet-style data.",
    "K-Nearest Neighbors": "predicts a new case by finding the most similar past "
        "records and copying their outcome.",
}


def explain(res: dict) -> str:
    """Plain-English write-up: how the model was chosen, why it's best, how it
    works, and what to do with it."""
    best = res["best"]
    is_clf = res["metric"] == "accuracy"
    score = f"{best['score'] * 100:.1f}%" if is_clf else f"{best['score']:.3f}"
    n = len(res["leaderboard"])
    runner = res["leaderboard"][1]["model"] if n > 1 else None
    imp = res.get("importance")
    top_feats = (", ".join(imp["feature"].head(3).astype(str).tolist())
                 if imp is not None and not imp.empty else None)
    desc = MODEL_DESCRIPTIONS.get(best["model"], "")

    ts = res.get("test_score")
    test_txt = (f"{ts * 100:.1f}%" if is_clf else f"{ts:.3f}") if ts is not None else None
    split_pct = int(round((1 - res.get("test_size", 0.2)) * 100))

    parts = [
        f"<b>How the model was chosen.</b> The app treated this as a "
        f"<b>{res['task']}</b> problem (predicting <b>{res['target']}</b>). The data "
        f"was split into a <b>{split_pct}% training</b> set and a "
        f"<b>{100 - split_pct}% test</b> set ({res.get('n_train', '?')} train / "
        f"{res.get('n_test', '?')} test rows). Each of {n} models was compared with "
        f"{res['folds']}-fold cross-validation on the training data — repeatedly "
        f"hiding a slice, training on the rest, and checking the hidden slice — which "
        f"measures real-world performance rather than memorisation.",

        f"<b>Why {best['model']} won.</b> It achieved the highest cross-validation "
        f"{res['metric_label']} of <b>{score}</b>"
        + (f", ahead of {runner}." if runner else ".")
        + (f" On the held-out test set (rows it never saw during training) it scored "
           f"<b>{test_txt}</b>, confirming it generalises rather than just memorising."
           if test_txt is not None else ""),
    ]
    if desc:
        parts.append(f"<b>How {best['model']} works.</b> It {desc}")
    if top_feats:
        parts.append(f"<b>What drives the prediction.</b> The most influential "
                     f"columns were <b>{top_feats}</b> — these carry the most signal "
                     f"for predicting {res['target']}.")
    parts.append(
        f"<b>What's next.</b> You can use this model in the app's prediction box to "
        f"estimate {res['target']} for new cases. One caveat: a model only learns "
        f"from the data it was given, so if the data changes or is biased, retrain "
        f"it — and always sanity-check high-stakes decisions.")
    return " ".join(parts)
