"""Prévisions et risque de retard. Entraînement local, sans téléchargement de modèle.
Les caractéristiques d'un jour J ne dépendent d'aucune observation postérieure à J-7.
"""

import os

os.environ.setdefault("OMP_NUM_THREADS", "2")
from analyse import OUT, load, clean, save, build
import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesRegressor, HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score
import json


def forecast():
    sales = pd.read_csv(OUT / "activite.csv", sep=";", parse_dates=["date"])
    src = load()
    orders = clean(src)[0].query("statut=='Terminee'").copy()
    orders["date"] = pd.to_datetime(orders.date)
    orders["retard"] = (orders.delai_min > orders.promesse_min).astype(int)
    last = sales.date.max()
    horizon = 7
    sites = src["restaurants"].set_index("restaurant_id").restaurant.to_dict()
    # Prévision de CA. Les variables de retard sont distinctes des résultats à prévoir.
    F = []
    for rid, group in sales.groupby("restaurant_id"):
        ca = group.set_index("date").ca.sort_index()
        dates = pd.date_range(ca.index.min(), last + pd.Timedelta(7, "D"))
        y = ca.reindex(dates)
        s = pd.DataFrame(
            {
                "date": dates,
                "restaurant_id": rid,
                "site": int(rid[-1]),
                "jour": dates.dayofweek,
                "sin": np.sin(2 * np.pi * dates.dayofyear / 365.25),
                "cos": np.cos(2 * np.pi * dates.dayofyear / 365.25),
                "reel": y.values,
            }
        )
        for lag in [7, 14, 21, 28]:
            s["j" + str(lag)] = y.shift(lag).values
        s["semaine"] = y.shift(7).rolling(7).mean().values
        s["mois"] = y.shift(7).rolling(28).mean().values
        s["meme_jour"] = s[["j7", "j14", "j21", "j28"]].mean(axis=1)
        F.append(s.iloc[34:])
    f = pd.concat(F, ignore_index=True)
    cols = [x for x in f if x not in ("date", "restaurant_id", "reel")]
    assert f[cols].notna().all().all()

    def predict_week(origin, part):
        train = f[f.date <= origin]
        block = f[(f.date > origin) & (f.date <= origin + pd.Timedelta(7, "D"))].copy()
        assert len(block) == 21 and train.date.max() < block.date.min()
        reg = ExtraTreesRegressor(n_estimators=90, min_samples_leaf=6, random_state=42, n_jobs=2)
        reg.fit(train[cols], train.reel)
        block["arbres"] = reg.predict(block[cols])
        block["groupe"] = part
        block["origine"] = origin
        return block

    # Sélection préalable sur 8 semaines puis 8 semaines de test en origine glissante.
    val = pd.concat(
        [predict_week(last - pd.Timedelta(7 * j, "D"), "Validation") for j in range(16, 8, -1)]
    )
    maes = {k: float((val[k] - val.reel).abs().mean()) for k in ["j7", "meme_jour", "arbres"]}
    winner = min(maes, key=maes.get)
    test = pd.concat(
        [predict_week(last - pd.Timedelta(7 * j, "D"), "Test") for j in range(8, 0, -1)]
    )
    futur = predict_week(last, "Futur")
    pred = pd.concat([test, futur]).sort_values(["date", "restaurant_id"])
    pred["prevision"] = pred[winner].round(2)
    pred["reference"] = pred.j7.round(2)
    pred["restaurant"] = pred.restaurant_id.map(sites)
    pred["ecart_abs"] = (pred.prevision - pred.reel).abs().round(2)
    pred["erreur_ref"] = (pred.reference - pred.reel).abs().round(2)
    pred["modele"] = winner
    save(
        pred[
            [
                "date",
                "restaurant_id",
                "restaurant",
                "origine",
                "groupe",
                "reel",
                "prevision",
                "reference",
                "ecart_abs",
                "erreur_ref",
                "arbres",
                "meme_jour",
                "modele",
            ]
        ],
        "previsions",
    )
    met = {
        "choix": winner,
        "mae_validation": maes,
        "debut_test": str(test.date.min().date()),
        "fin_test": str(last.date()),
        "mae_test": {k: float((test[k] - test.reel).abs().mean()) for k in maes},
        "wape": float(pred.ecart_abs.sum() / test.reel.sum()),
        "prevision_7_jours": round(float(pred[pred.groupe == "Futur"].prevision.sum()), 2),
    }
    # Classification binaire conditionnelle aux commandes terminées. Les variables
    # statut final, délai réalisé, notes et ventes futures sont exclues de X.
    risk_rows = []
    channels = ["Sur place", "A emporter", "Livraison"]
    for (rid, ch), df in orders.groupby(["restaurant_id", "canal"]):
        grid = pd.date_range(sales.date.min(), last + pd.Timedelta(7, "D"))
        h = df.groupby("date").retard.agg(["size", "sum"]).reindex(grid, fill_value=0)
        v = pd.DataFrame(
            {
                "date": grid,
                "restaurant_id": rid,
                "canal": ch,
                "site": int(rid[-1]),
                "canal_no": channels.index(ch),
                "jour": grid.dayofweek,
            }
        )
        for w in [7, 28]:
            count = h["size"].shift(7).rolling(w).sum()
            v["tx" + str(w)] = (h["sum"].shift(7).rolling(w).sum() / count).values
            v["vol" + str(w)] = (count / w).values
        risk_rows.append(v.iloc[34:])
    daily = pd.concat(risk_rows, ignore_index=True)
    obs = orders[["date", "restaurant_id", "canal", "retard"]].merge(
        daily, on=["date", "restaurant_id", "canal"], validate="m:1"
    )
    features = ["site", "canal_no", "jour", "tx7", "tx28", "vol7", "vol28"]
    train = obs[obs.date < test.date.min()]
    tst = obs[obs.date >= test.date.min()]

    def fit(df):
        return HistGradientBoostingClassifier(
            max_iter=65,
            learning_rate=0.075,
            max_leaf_nodes=9,
            min_samples_leaf=65,
            random_state=42,
            early_stopping=False,
        ).fit(df[features], df.retard)

    clf = fit(train)
    probs = clf.predict_proba(tst[features])[:, 1]
    met.update(
        {
            "auc_retard": float(roc_auc_score(tst.retard, probs)),
            "brier": float(np.mean((probs - tst.retard) ** 2)),
            "brier_reference": float(np.mean((train.retard.mean() - tst.retard) ** 2)),
            "n_test": len(tst),
        }
    )
    future = daily[daily.date > last].copy()
    future["risque"] = fit(obs).predict_proba(future[features])[:, 1]
    future["restaurant"] = future.restaurant_id.map(sites)
    save(future[["date", "restaurant_id", "restaurant", "canal", "risque"]], "risques")
    # L'historique permet de lire les erreurs par date et par canal.
    res = (
        tst.assign(proba=probs)
        .groupby(["date", "restaurant_id", "canal"], as_index=False)
        .agg(
            observations=("retard", "size"),
            retards=("retard", "sum"),
            probabilite=("proba", "mean"),
        )
    )
    save(res, "test_retards")
    (OUT / "metriques.json").write_text(json.dumps(met, indent=2), encoding="utf-8")
    print(json.dumps(met, indent=2))


if __name__ == "__main__":
    build()
    forecast()
