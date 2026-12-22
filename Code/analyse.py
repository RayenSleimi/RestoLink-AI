"""Analyse des données de RestoLink.
python analyse.py crée les agrégats de l'assistant à partir des CSV livrés.
python analyse.py --simulation reproduit les 22 mois ajoutés et compare les CSV
dans un répertoire temporaire, sans modifier les données livrées.
"""

import argparse
from pathlib import Path
from datetime import date, timedelta
import math, random, csv, shutil, tempfile


import pandas as pd
import numpy as np
import json

ROOT = Path(__file__).resolve().parents[1] / "Donnees"
SRC = ROOT / "Sources"
OUT = ROOT / "Resultats"
SEED = 22122026
START, STOP = date(2024, 11, 1), date(2026, 9, 1)


def read(folder, name):
    with (folder / (name + ".csv")).open(encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f, delimiter=";")


def simulate(out, base):
    out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)
    # Les quatre référentiels, les commandes d'origine et leurs anomalies restent intacts.
    for f in base.glob("*.csv"):
        shutil.copyfile(f, out / f.name)
    files = {}

    def writer(name):
        f = (out / (name + ".csv")).open("a", encoding="utf-8", newline="")
        files[name] = f
        return csv.writer(f, delimiter=";").writerow

    order, links, delivery, invite, rating, stock, supply = [
        writer(t)
        for t in [
            "commandes_brutes",
            "correspondance_clients",
            "livraisons",
            "invitations",
            "avis",
            "stocks_jour",
            "approvisionnements",
        ]
    ]
    customers = list(read(base, "clients"))
    ids = {
        x["restaurant_id"]: int(round(float(x["stock_ouverture"]) * 100))
        for x in read(base, "stocks_jour")
        if x["date"] == str(STOP)
    }
    balances = {r: 155000 for r in ids}

    def dt(cents):
        return f"{cents/100:.2f}"

    counter = 0
    dates = []
    for i in range((STOP - START).days):
        day = START + timedelta(days=i)
        dates.append((str(day), str(day)[:7]))
        trend = i / (STOP - START).days
        weekend = [0.91, 0.91, 0.95, 0.98, 1.14, 1.23, 1.06][day.weekday()]
        season = 1 + 0.06 * math.sin(2 * math.pi * (day.timetuple().tm_yday - 105) / 365.25)
        for j, r in enumerate(["R01", "R02", "R03"]):
            coast = 1.13 if r == "R03" and day.month in (6, 7, 8) else 1
            demand = (0.83 + 0.17 * trend) * season * weekend * coast
            orders = max(20, round([50, 45, 39][j] * demand * rng.gauss(1, 0.075)))
            congestion = max(-1, min(3, (orders / [50, 45, 39][j] - 1) * 5))
            incident = rng.random() < 0.036
            down = min(
                95, int(rng.expovariate(1 / [3, 4, 8][j])) + int(incident) * rng.randint(9, 39)
            )
            cost = 0
            for _ in range(orders):
                counter += 1
                code = f"H{counter:07d}"
                person = rng.choice(customers)
                client = person["client_id"]
                channel = rng.choices(["Sur place", "A emporter", "Livraison"], [48, 26, 26])[0]
                ship = channel == "Livraison"
                promise = 35 if ship else 20
                cancelled = (
                    rng.random() < [0.034, 0.045, 0.061][j] + 0.023 * incident + 0.004 * congestion
                )
                extra = [0.025, 0.033, 0.117][j] + 0.27 * incident
                sync = round(
                    rng.uniform(16, 75) if rng.random() < extra else rng.uniform(0.3, 13.5), 1
                )
                sale = material = 0
                minutes = ""
                if not cancelled:
                    sale = max(
                        900, round((3070 + ship * 370 - 225 * (1 - trend)) * rng.gauss(1, 0.20))
                    )
                    material = round(sale * rng.uniform(0.28, 0.375))
                    cost += material
                    pressure = 1.55 * congestion + 0.7 * j + 3.1 * incident
                    prep = max(45, round(rng.gauss(15.3 + pressure, 3.1) * 10))
                    if ship:
                        wait = max(4, round(rng.gauss(3.8 + max(pressure, 0) * 0.16, 1.25) * 10))
                        travel = max(28, round(rng.gauss(10.2 + 0.28 * pressure, 2.25) * 10))
                        minutes = (prep + wait + travel) / 10
                        delivery(
                            [
                                "L" + code,
                                code,
                                day,
                                r,
                                client,
                                rng.choice(["T01", "T02"]),
                                prep / 10,
                                wait / 10,
                                travel / 10,
                                minutes,
                                promise,
                                int(minutes <= promise),
                                "Livree",
                            ]
                        )
                    else:
                        minutes = max(
                            3,
                            round(
                                rng.gauss(16 + 0.4 * (channel == "Sur place") + pressure, 3.9), 1
                            ),
                        )
                    if person["accord_enquete"] == "Oui":
                        invite(["I" + code, code, day, r, client])
                        if rng.random() < 0.335:
                            late = minutes > promise
                            note = rng.choices(
                                range(1, 6), [12, 28, 32, 20, 8] if late else [1.5, 3.5, 10, 40, 45]
                            )[0]
                            motif = (
                                "Aucun"
                                if note >= 4
                                else (
                                    "Delai"
                                    if late
                                    else rng.choice(
                                        ["Commande incomplete", "Accueil", "Qualite repas"]
                                    )
                                )
                            )
                            rating(["V" + code, "I" + code, code, day, r, client, note, motif])
                record = [
                    code,
                    day,
                    r,
                    channel,
                    "Annulee" if cancelled else "Terminee",
                    dt(sale),
                    dt(material),
                    minutes,
                    promise,
                    sync,
                ]
                order(record)
                links([code, client])
                # Anomalies séparées des transactions utiles. Les doublons sont strictement identiques.
                u = rng.random()
                if u < 0.012:
                    order(record)
                elif u < 0.020:
                    bad = record.copy()
                    bad[0] = "X" + code
                    idx, value = rng.choice([(2, ""), (5, ""), (5, "-9.00"), (9, -3)])
                    bad[idx] = value
                    order(bad)
            # Stock en centimes. Le dernier jour rejoint l'ouverture réelle du 1er septembre.
            opening = balances[r]
            waste = round(cost * rng.uniform(0.027, 0.063))
            target = [173000, 161000, 150000][j] + 14500 * math.sin(i / 28 + j) + 9000 * trend
            remaining = (STOP - day).days
            if remaining <= 15:
                target = ids[r]
            closing = (
                ids[r]
                if remaining == 1
                else round(
                    opening
                    + (0.32 if remaining <= 15 else 0.18) * (target - opening)
                    + rng.uniform(-4500, 4500)
                )
            )
            received = closing - opening + cost + waste
            assert received > 0 and closing > 0
            stock([day, r, dt(opening), dt(received), dt(cost), dt(waste), dt(closing), 720, down])
            balances[r] = closing
            first = round(received * 0.55)
            second = round(received * 0.30)
            for sid, amount in enumerate([first, second, received - first - second], 1):
                diff = rng.choices(
                    [-1, 0, 1, 2],
                    [12, 80 if sid == 1 else 86, 6 if sid == 1 else 3, 2 if sid == 1 else 1],
                )[0]
                planned = day - timedelta(days=diff)
                supply(
                    [
                        f"AH{i:04d}{j}{sid}",
                        day,
                        r,
                        f"F0{sid}",
                        planned - timedelta(days=3),
                        planned,
                        day,
                        dt(amount),
                        max(diff, 0),
                        int(diff <= 0),
                        "Receptionnee",
                    ]
                )
    assert balances == ids
    for fh in files.values():
        fh.close()
    # Conserver toutes les valeurs d'origine, ordonner le calendrier par date.
    with (out / "calendrier.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["date", "mois"])
        w.writerows(dates)
        w.writerows((r["date"], r["mois"]) for r in read(base, "calendrier"))
    print("Simulation :", counter, "commandes valides ajoutées sur", len(dates), "jours.")


def check_simulation():
    # Dans les CSV livrés, le lot initial se trouve en tête, sauf dans le calendrier.
    original_counts = {
        "commandes_brutes": 8511,
        "correspondance_clients": 8311,
        "approvisionnements": 549,
        "stocks_jour": 183,
        "invitations": 6375,
        "avis": 2108,
        "livraisons": 2051,
    }
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp) / "initial"
        base.mkdir()
        simulated = Path(tmp) / "simulation"
        for file in SRC.glob("*.csv"):
            with file.open(encoding="utf-8-sig", newline="") as f:
                rows = csv.reader(f, delimiter=";")
                headers = next(rows)
                if file.stem == "calendrier":
                    body = [row for row in rows if row[0] >= "2026-09-01"]
                elif file.stem in original_counts:
                    from itertools import islice

                    body = list(islice(rows, original_counts[file.stem]))
                else:
                    body = list(rows)
            with (base / file.name).open("w", encoding="utf-8-sig", newline="") as f:
                writer = csv.writer(f, delimiter=";")
                writer.writerow(headers)
                writer.writerows(body)
        simulate(simulated, base)
        for file in SRC.glob("*.csv"):
            expected = pd.read_csv(file, sep=";")
            actual = pd.read_csv(simulated / file.name, sep=";")
            pd.testing.assert_frame_equal(expected, actual, check_dtype=False, check_exact=True)
        print("Les douze fichiers correspondent au scénario livré.")


def save(frame, name):
    frame.to_csv(
        OUT / (name + ".csv"), index=False, sep=";", encoding="utf-8-sig", float_format="%.8f"
    )


def load(folder=SRC):
    return {p.stem: pd.read_csv(p, sep=";", encoding="utf-8-sig") for p in folder.glob("*.csv")}


def clean(data):
    raw = data["commandes_brutes"].copy()
    ok = raw.restaurant_id.notna() & raw.ca_ht.ge(0) & raw.sync_min.ge(0)
    retained = raw.loc[ok].drop_duplicates("commande_id", keep="first")
    rejected = raw.drop(retained.index).copy()
    rejected["motif"] = np.select(
        [
            rejected.restaurant_id.isna(),
            rejected.ca_ht.isna(),
            rejected.ca_ht < 0,
            rejected.sync_min < 0,
        ],
        ["Restaurant manquant", "CA manquant", "CA negatif", "Synchronisation negative"],
        "Doublon exact",
    )
    link = data["correspondance_clients"]
    assert set(retained.commande_id) == set(link.commande_id)
    orders = retained.merge(link, on="commande_id", how="left", validate="1:1")
    assert len(orders) + len(rejected) == len(raw)
    return orders, rejected


def build():
    data = load()
    # Le fichier de 24 mois contient déjà le lot initial. Le premier import compte
    # 8 511 lignes, avec 200 anomalies. Les identifiants d'origine sont uniques
    # parmi les commandes valides.
    c, rejets = clean(data)
    old = c[c.date >= "2026-09-01"]
    assert len(old) == 8311 and old.commande_id.is_unique
    assert len(rejets[rejets.date >= "2026-09-01"]) == 200
    cal = data["calendrier"]
    assert cal.date.tolist() == list(pd.date_range("2024-11-01", "2026-10-31").strftime("%Y-%m-%d"))
    assert cal.mois.nunique() == 24 and cal.mois.eq(cal.date.str[:7]).all()
    s = data["stocks_jour"].sort_values(["restaurant_id", "date"])
    l = data["livraisons"]
    a = data["approvisionnements"]
    v = data["avis"]
    i = data["invitations"]
    facts = [c, s, l, a, i, v]
    for name, key in [
        ("calendrier", "date"),
        ("restaurants", "restaurant_id"),
        ("clients", "client_id"),
        ("transporteurs", "transporteur_id"),
        ("fournisseurs", "fournisseur_id"),
    ]:
        master = data[name][key]
        assert master.is_unique and master.notna().all()
        for table in facts:
            if key in table:
                assert table[key].isin(master).all()
    keys = ["date", "restaurant_id"]
    for table in [c, l, a, v, i]:
        assert table.iloc[:, 0].is_unique and table.iloc[:, 0].notna().all()
    assert len(s) == 730 * 3 and not s.duplicated(keys).any()
    assert (
        (s.stock_cloture - s.stock_ouverture - s.achats + s.consommation + s.pertes).abs() < 0.001
    ).all()
    assert (
        s.stock_ouverture - s.groupby("restaurant_id").stock_cloture.shift()
    ).dropna().abs().max() < 0.001
    assert (s.stock_cloture > 0).all() and s.minutes_indispo.between(0, s.minutes_ouverture).all()
    end = c.query("statut=='Terminee'")
    assert end.delai_min.notna().all() and c.query("statut=='Annulee'").ca_ht.eq(0).all()
    for df in [i, v, l]:
        assert df.commande_id.is_unique
        assert len(end.merge(df, on=keys + ["commande_id", "client_id"], validate="1:1")) == len(df)
    assert len(
        v.merge(i, on=keys + ["client_id", "invitation_id", "commande_id"], validate="1:1")
    ) == len(v)
    assert set(i.client_id) <= set(data["clients"].query("accord_enquete=='Oui'").client_id)
    assert set(l.commande_id) == set(end.query("canal=='Livraison'").commande_id)
    assert np.allclose(l.preparation_min + l.attente_min + l.transport_min, l.delai_total_min)
    assert np.allclose(l.merge(end, on="commande_id").delai_min, l.delai_total_min)
    assert l.a_heure.eq((l.delai_total_min <= l.promesse_min).astype(int)).all()
    assert (
        a.date.eq(a.date_reception).all()
        and a.a_heure.eq((a.date_reception <= a.date_prevue).astype(int)).all()
    )
    assert a.retard_jours.eq(
        (pd.to_datetime(a.date_reception) - pd.to_datetime(a.date_prevue)).dt.days.clip(lower=0)
    ).all()
    assert v.note.between(1, 5).all()
    c = c.assign(
        fin=c.statut.eq("Terminee"), ponctuelle=c.delai_min <= c.promesse_min, sync=c.sync_min <= 15
    )
    by = c.groupby(keys).agg(
        ca=("ca_ht", "sum"),
        cout=("cout_matiere", "sum"),
        nombre=("commande_id", "size"),
        terminees=("fin", "sum"),
        ponctuelles=("ponctuelle", "sum"),
        synchronisees=("sync", "sum"),
        delai_total=("delai_min", "sum"),
    )
    by = by.join(s.set_index(keys)).join(
        a.groupby(keys).agg(
            montant=("montant_ht", "sum"),
            receptions=("a_heure", "size"),
            respect=("a_heure", "sum"),
        )
    )
    assert np.allclose(by.montant, by.achats) and np.allclose(by.cout, by.consommation)
    by = (
        by.join(i.groupby(keys).size().rename("invitations"))
        .join(
            v.assign(satisfait=v.note.ge(4))
            .groupby(keys)
            .agg(reponses=("note", "size"), satisfaits=("satisfait", "sum"))
        )
        .fillna(0)
        .reset_index()
    )
    by = by.merge(
        data["restaurants"][["restaurant_id", "restaurant"]], on="restaurant_id", validate="m:1"
    ).sort_values(keys)
    p = by.query("date >= '2026-10-01'")
    assert (
        round(p.ca.sum(), 2) == 133797.16
        and p.terminees.sum() == 4211
        and p.satisfaits.sum() == 720
        and p.reponses.sum() == 1100
    )
    assert round(by[by.date.str.startswith("2026-09")].ca.sum(), 2) == 115796.03
    save(by, "activite")
    save(
        a.merge(data["fournisseurs"], on="fournisseur_id")
        .groupby(["date", "restaurant_id", "fournisseur"], as_index=False)
        .agg(
            receptions=("a_heure", "size"),
            a_heure=("a_heure", "sum"),
            montant=("montant_ht", "sum"),
        ),
        "achats_detail",
    )
    summary = {
        "debut": by.date.min(),
        "fin": by.date.max(),
        "jours": len(cal),
        "mois": cal.mois.nunique(),
        "lignes_brutes": len(data["commandes_brutes"]),
        "valides": len(c),
        "rejets": len(rejets),
        "motifs": rejets.motif.value_counts().to_dict(),
        "terminees": int(c.fin.sum()),
        "ca_ht": round(float(c.ca_ht.sum()), 2),
        "origine_valide": len(old),
        "ajouts": len(c) - len(old),
        "sites": len(data["restaurants"]),
        "stocks_jour": len(s),
        "avis": len(v),
        "invitations": len(i),
        "livraisons": len(l),
        "receptions": len(a),
    }
    (OUT / "controle.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return by


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--simulation",
        action="store_true",
        help="Rejouer et comparer la simulation sans modifier les sources",
    )
    args = parser.parse_args()
    if args.simulation:
        check_simulation()
    else:
        build()
