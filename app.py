"""FSM LoRaWAN-demo – Milesight UG63 -gatewayn anturidata puhelimelle.

Gateway lähettää jokaisen anturiviestin HTTP:llä osoitteeseen /api/uplink/<avain>.
Etusivulla jokainen anturi on oma korttinsa, ja korttia painamalla aukeaa historia.
Hallintasivulla (salasana) anturit nimetään ja järjestetään.

Paikallinen ajo:  python app.py   ->  http://127.0.0.1:5000
"""
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import statistics
import time
from functools import wraps
from pathlib import Path

from flask import (Flask, abort, flash, g, jsonify, redirect, render_template, request,
                   session, url_for)

import anturit

KANSIO = Path(__file__).resolve().parent


def lue_env(polku):
    """Lukee .env-tiedoston (AVAIN=arvo) ympäristömuuttujiksi, jos niitä ei ole jo asetettu."""
    if not polku.exists():
        return
    for rivi in polku.read_text(encoding="utf-8").splitlines():
        rivi = rivi.strip()
        if not rivi or rivi.startswith("#") or "=" not in rivi:
            continue
        k, v = rivi.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


lue_env(KANSIO / ".env")

ASETUKSET = {
    "TIETOKANTA": os.environ.get("LORADEMO_DB", str(KANSIO / "data" / "lorademo.db")),
    "UPLINK_AVAIN": os.environ.get("UPLINK_AVAIN", "testiavain"),
    "HALLINTA_SALASANA": os.environ.get("HALLINTA_SALASANA", "demo"),
    "JULKINEN_OSOITE": os.environ.get("JULKINEN_OSOITE", "").rstrip("/"),
    "SAILYTYS_PAIVAT": int(os.environ.get("SAILYTYS_PAIVAT", "90")),
    "OTSIKKO": os.environ.get("OTSIKKO", "LoRaWAN-demo"),
    # Jos miltään anturilta ei ole tullut viestiä näin moneen minuuttiin, laitteisto on tauolla
    "TAUKO_MIN": int(os.environ.get("TAUKO_MIN", "15")),
}

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

ALUEET = {"1h": 3600, "6h": 6 * 3600, "24h": 24 * 3600, "7d": 7 * 86400}
MAX_PISTEET = 360

# ---------------------------------------------------------------------------
# Tietokanta
# ---------------------------------------------------------------------------

SKEEMA = """
CREATE TABLE IF NOT EXISTS laitteet (
    deveui TEXT PRIMARY KEY,
    nimi TEXT NOT NULL,
    sijainti TEXT NOT NULL DEFAULT '',
    jarjestys INTEGER NOT NULL DEFAULT 100,
    piilotettu INTEGER NOT NULL DEFAULT 0,
    ensi_kerta INTEGER NOT NULL,
    viimeksi INTEGER NOT NULL,
    rssi REAL,
    snr REAL,
    arvot TEXT NOT NULL DEFAULT '{}',
    viesteja INTEGER NOT NULL DEFAULT 0,
    viimeisin_raaka TEXT,
    malli TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS mittaukset (
    id INTEGER PRIMARY KEY,
    deveui TEXT NOT NULL,
    ts INTEGER NOT NULL,
    arvot TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_mittaukset ON mittaukset (deveui, ts);
CREATE TABLE IF NOT EXISTS kaynnit (
    paiva TEXT NOT NULL,
    katsoja TEXT NOT NULL,
    PRIMARY KEY (paiva, katsoja)
);
CREATE TABLE IF NOT EXISTS peukut (
    paiva TEXT NOT NULL,
    katsoja TEXT NOT NULL,
    PRIMARY KEY (paiva, katsoja)
);
"""


def db():
    if "db" not in g:
        Path(ASETUKSET["TIETOKANTA"]).parent.mkdir(parents=True, exist_ok=True)
        g.db = sqlite3.connect(ASETUKSET["TIETOKANTA"], timeout=10)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA journal_mode=WAL")
        g.db.execute("PRAGMA synchronous=NORMAL")
    return g.db


@app.teardown_appcontext
def sulje_db(_):
    yhteys = g.pop("db", None)
    if yhteys is not None:
        yhteys.close()


with app.app_context():
    db().executescript(SKEEMA)
    if "malli" not in [r[1] for r in db().execute("PRAGMA table_info(laitteet)")]:
        db().execute("ALTER TABLE laitteet ADD COLUMN malli TEXT NOT NULL DEFAULT ''")
    db().commit()

# ---------------------------------------------------------------------------
# Apufunktiot
# ---------------------------------------------------------------------------


def odotettu_vali(deveui, kentat):
    """Arvioi anturin lähetysvälin viimeisistä viesteistä; palauttaa raja-ajan sekunteina."""
    if anturit.on_tapahtuma_anturi(kentat):
        return anturit.TAPAHTUMA_ANTURI_RAJA_S
    rivit = db().execute("SELECT ts FROM mittaukset WHERE deveui=? ORDER BY ts DESC LIMIT 12",
                         (deveui,)).fetchall()
    ajat = [r["ts"] for r in rivit]
    valit = [a - b for a, b in zip(ajat, ajat[1:]) if a - b > 20]
    if len(valit) < 2:
        return 3 * 3600
    return int(min(max(3 * statistics.median(valit), 1800), anturit.TAPAHTUMA_ANTURI_RAJA_S))


def laite_json(rivi, nyt=None):
    nyt = nyt or int(time.time())
    arvot = json.loads(rivi["arvot"] or "{}")
    kentat = anturit.jarjesta(arvot.keys())
    tyyppi, tyyppinimi = anturit.anturin_tyyppi(kentat)
    lista = []
    for k in kentat:
        arvo, ts = arvot[k]
        teksti, taso, luku = anturit.tulkitse(k, arvo)
        tiedot = anturit.kentan_tiedot(k)
        tiedot.update({"arvo": teksti, "luku": luku, "taso": taso, "ts": ts})
        lista.append(tiedot)
    raja = odotettu_vali(rivi["deveui"], kentat)
    ika = nyt - rivi["viimeksi"]
    return {
        "deveui": rivi["deveui"],
        "nimi": rivi["nimi"],
        "sijainti": rivi["sijainti"],
        "tyyppi": tyyppi,
        "tyyppinimi": tyyppinimi,
        "viimeksi": rivi["viimeksi"],
        "ika_s": ika,
        "yhteys": ika <= raja,
        "rssi": rivi["rssi"],
        "snr": rivi["snr"],
        "viesteja": rivi["viesteja"],
        "kentat": lista,
        "taso": max([f["taso"] for f in lista], default=0),
    }


def laitteisto_tila(nyt=None):
    """Kertoo, onko demolaitteisto tauolla (ei viestejä miltään anturilta) ja milloin viimeksi kuultiin."""
    nyt = nyt or int(time.time())
    viimeisin = db().execute("SELECT MAX(viimeksi) FROM laitteet").fetchone()[0]
    if viimeisin is None:
        return {"tauolla": False, "viimeisin": None}
    return {"tauolla": nyt - viimeisin > ASETUKSET["TAUKO_MIN"] * 60, "viimeisin": viimeisin}


def kirjautunut(f):
    @wraps(f)
    def kaari(*a, **kw):
        if not session.get("hallinta"):
            return redirect(url_for("kirjaudu", seuraava=request.path))
        return f(*a, **kw)
    return kaari


def csrf_tarkistus():
    if request.form.get("csrf") != session.get("csrf"):
        abort(400)


@app.context_processor
def yleiset():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return {"otsikko": ASETUKSET["OTSIKKO"], "csrf": session["csrf"]}


# ---------------------------------------------------------------------------
# Gatewayn vastaanotto
# ---------------------------------------------------------------------------


@app.route("/api/uplink/<avain>", methods=["GET", "HEAD", "POST", "PUT"])
def uplink(avain):
    if not hmac.compare_digest(avain, ASETUKSET["UPLINK_AVAIN"]):
        abort(403)
    # Gateway voi testata yhteyden tyhjällä tai muulla kuin JSON-pyynnöllä: vastataan OK
    viesti = request.get_json(force=True, silent=True) if request.method in ("POST", "PUT") else None
    if viesti is None:
        return jsonify(ok=True, tallennettu=0)
    viestit = viesti if isinstance(viesti, list) else [viesti]
    tallennettu = 0
    nyt = int(time.time())
    for v in viestit:
        purettu = anturit.pura_viesti(v)
        if not purettu:
            continue
        tallenna(purettu, v, nyt)
        tallennettu += 1
    db().commit()
    if tallennettu and nyt % 50 == 0:
        siivoa()
    return jsonify(ok=True, tallennettu=tallennettu)


def tallenna(p, raaka, nyt):
    yhteys = db()
    rivi = yhteys.execute("SELECT * FROM laitteet WHERE deveui=?", (p["deveui"],)).fetchone()
    if p["raakadata"]:
        # Purkamaton Milesight-viesti: puretaan tässä
        aiemmat = json.loads(rivi["arvot"] or "{}").keys() if rivi else ()
        malli = (rivi["malli"] if rivi else "") or anturit.arvaa_malli(p["nimi"], aiemmat)
        p["arvot"] = anturit.pura_milesight(p["raakadata"], malli)
    raaka_txt = json.dumps(raaka, ensure_ascii=False)[:4000]
    if rivi is None:
        nimi = p["nimi"] or f"Anturi {p['deveui'][-4:].upper()}"
        yhteys.execute(
            "INSERT INTO laitteet (deveui, nimi, ensi_kerta, viimeksi, rssi, snr, arvot, viesteja, viimeisin_raaka)"
            " VALUES (?,?,?,?,?,?,?,1,?)",
            (p["deveui"], str(nimi)[:60], nyt, nyt, p["rssi"], p["snr"],
             json.dumps({k: [v, nyt] for k, v in p["arvot"].items()}), raaka_txt))
    else:
        arvot = json.loads(rivi["arvot"] or "{}")
        for k, v in p["arvot"].items():
            arvot[k] = [v, nyt]
        yhteys.execute(
            "UPDATE laitteet SET viimeksi=?, rssi=COALESCE(?, rssi), snr=COALESCE(?, snr), arvot=?,"
            " viesteja=viesteja+1, viimeisin_raaka=? WHERE deveui=?",
            (nyt, p["rssi"], p["snr"], json.dumps(arvot), raaka_txt, p["deveui"]))
    if p["arvot"]:
        yhteys.execute("INSERT INTO mittaukset (deveui, ts, arvot) VALUES (?,?,?)",
                       (p["deveui"], nyt, json.dumps(p["arvot"])))


def siivoa():
    raja = int(time.time()) - ASETUKSET["SAILYTYS_PAIVAT"] * 86400
    db().execute("DELETE FROM mittaukset WHERE ts < ?", (raja,))
    db().commit()


# ---------------------------------------------------------------------------
# Julkiset sivut ja rajapinta
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Kävijälaskuri ja peukut
# Katsoja tunnistetaan vain saman päivän ajan: tunniste lasketaan IP-osoitteesta ja selaimesta
# päivittäin vaihtuvalla suolalla. Evästeitä ei käytetä, eikä IP-osoitetta tallenneta.
# ---------------------------------------------------------------------------


def tanaan():
    return time.strftime("%Y-%m-%d", time.localtime())


def katsoja_tunniste():
    ip = (request.headers.get("X-Forwarded-For", "").split(",")[-1].strip()
          or request.remote_addr or "")
    selain = request.headers.get("User-Agent", "")[:200]
    suola = f"{app.config['SECRET_KEY']}|{tanaan()}"
    return hashlib.sha256(f"{suola}|{ip}|{selain}".encode()).hexdigest()[:20]


def kirjaa_kaynti():
    selain = request.headers.get("User-Agent", "").lower()
    if any(b in selain for b in ("bot", "spider", "crawl", "curl", "python", "preview")):
        return
    db().execute("INSERT OR IGNORE INTO kaynnit (paiva, katsoja) VALUES (?, ?)",
                 (tanaan(), katsoja_tunniste()))
    db().commit()


def tilasto():
    paiva = tanaan()
    yhteys = db()
    return {
        "tanaan": yhteys.execute("SELECT COUNT(*) FROM kaynnit WHERE paiva=?", (paiva,)).fetchone()[0],
        "kaynnit": yhteys.execute("SELECT COUNT(*) FROM kaynnit").fetchone()[0],
        "peukut": yhteys.execute("SELECT COUNT(*) FROM peukut").fetchone()[0],
        "oma_peukku": yhteys.execute("SELECT 1 FROM peukut WHERE paiva=? AND katsoja=?",
                                     (paiva, katsoja_tunniste())).fetchone() is not None,
    }


@app.post("/api/peukku")
def peukku():
    db().execute("INSERT OR IGNORE INTO peukut (paiva, katsoja) VALUES (?, ?)",
                 (tanaan(), katsoja_tunniste()))
    db().commit()
    return jsonify(tilasto())


@app.get("/")
def etusivu():
    kirjaa_kaynti()
    return render_template("index.html")


@app.get("/anturi/<deveui>")
def anturi_sivu(deveui):
    rivi = db().execute("SELECT * FROM laitteet WHERE deveui=?", (deveui.lower(),)).fetchone()
    if rivi is None:
        abort(404)
    kirjaa_kaynti()
    laite = laite_json(rivi)
    return render_template("anturi.html", laite=laite, kuvaus=anturit.kuvaus(laite["tyyppi"], laite["nimi"]))


@app.get("/api/anturit")
def api_anturit():
    nyt = int(time.time())
    rivit = db().execute(
        "SELECT * FROM laitteet WHERE piilotettu=0 ORDER BY jarjestys, nimi").fetchall()
    return jsonify(nyt=nyt, anturit=[laite_json(r, nyt) for r in rivit], tilasto=tilasto(),
                   laitteisto=laitteisto_tila(nyt))


@app.get("/api/anturi/<deveui>")
def api_anturi(deveui):
    rivi = db().execute("SELECT * FROM laitteet WHERE deveui=?", (deveui.lower(),)).fetchone()
    if rivi is None:
        abort(404)
    alue = request.args.get("alue", "1h")
    kesto = ALUEET.get(alue, ALUEET["1h"])
    nyt = int(time.time())
    alku = nyt - kesto

    # Edellinen arvo ennen aikaväliä, jotta tilamuutokset voidaan päätellä oikein
    rivit = db().execute(
        "SELECT ts, arvot FROM mittaukset WHERE deveui=? AND ts>=? ORDER BY ts",
        (rivi["deveui"], alku)).fetchall()

    sarjat, tapahtumat, edellinen = {}, [], {}
    for r in rivit:
        for k, v in json.loads(r["arvot"]).items():
            tiedot = anturit.kentan_tiedot(k)
            if tiedot["tyyppi"] == "tila":
                teksti, taso, _ = anturit.tulkitse(k, v)
                if edellinen.get(k) != teksti:
                    tapahtumat.append({"ts": r["ts"], "kentta": tiedot["nimi"], "avain": k,
                                       "arvo": teksti, "taso": taso})
                    edellinen[k] = teksti
            elif isinstance(v, (int, float)) and not isinstance(v, bool):
                sarjat.setdefault(k, []).append((r["ts"], float(v)))

    kayrat = []
    for k in anturit.jarjesta(sarjat):
        pisteet = harvenna(sarjat[k], alku, nyt)
        arvot = [p[1] for p in sarjat[k]]
        tiedot = anturit.kentan_tiedot(k)
        tiedot.update({
            "pisteet": pisteet,
            "min": min(arvot), "max": max(arvot), "ka": sum(arvot) / len(arvot),
            "desimaalit": anturit.KENTAT.get(k, {}).get("desimaalit", 1),
        })
        kayrat.append(tiedot)

    # Liiketunnistimen aktiivisuus tunneittain/päivittäin
    aktiivisuus = None
    liike = [t for t in tapahtumat if t["avain"] in ("occupancy", "pir", "motion_status") and t["taso"] > 0]
    if any(t["avain"] in ("occupancy", "pir", "motion_status") for t in tapahtumat):
        lokero = 300 if kesto <= 3600 else 1800 if kesto <= 6 * 3600 else 3600 if kesto <= 86400 else 86400
        aktiivisuus = {"lokero": lokero, "ajat": [t["ts"] for t in liike]}

    return jsonify(
        laite=laite_json(rivi, nyt), laitteisto=laitteisto_tila(nyt),
        alue=alue, alku=alku, nyt=nyt, kayrat=kayrat,
        tapahtumat=list(reversed(tapahtumat))[:150], aktiivisuus=aktiivisuus,
        mittauksia=len(rivit))


def harvenna(pisteet, alku, loppu):
    """Laskee keskiarvot tasaisin välein, jotta pitkänkin ajan käyrä pysyy kevyenä."""
    if len(pisteet) <= MAX_PISTEET:
        return [[t, round(v, 3)] for t, v in pisteet]
    vali = (loppu - alku) / MAX_PISTEET
    lokerot = {}
    for t, v in pisteet:
        i = int((t - alku) / vali)
        lokerot.setdefault(i, []).append((t, v))
    tulos = []
    for i in sorted(lokerot):
        ryhma = lokerot[i]
        tulos.append([int(sum(t for t, _ in ryhma) / len(ryhma)),
                      round(sum(v for _, v in ryhma) / len(ryhma), 3)])
    return tulos


@app.get("/qr")
def qr():
    osoite = ASETUKSET["JULKINEN_OSOITE"] or request.host_url.rstrip("/")
    return render_template("qr.html", osoite=osoite)


# ---------------------------------------------------------------------------
# Hallinta
# ---------------------------------------------------------------------------


@app.route("/hallinta/kirjaudu", methods=["GET", "POST"])
def kirjaudu():
    if request.method == "POST":
        csrf_tarkistus()
        if hmac.compare_digest(request.form.get("salasana", ""), ASETUKSET["HALLINTA_SALASANA"]):
            session["hallinta"] = True
            seuraava = request.args.get("seuraava", "")
            return redirect(seuraava if seuraava.startswith("/hallinta") else url_for("hallinta"))
        time.sleep(1)
        flash("Väärä salasana.")
    return render_template("kirjaudu.html")


@app.get("/hallinta/ulos")
def ulos():
    session.pop("hallinta", None)
    return redirect(url_for("etusivu"))


@app.get("/hallinta")
@kirjautunut
def hallinta():
    rivit = db().execute("SELECT * FROM laitteet ORDER BY jarjestys, nimi").fetchall()
    laitteet = []
    for r in rivit:
        l = laite_json(r)
        l.update({"jarjestys": r["jarjestys"], "piilotettu": r["piilotettu"],
                  "raaka": r["viimeisin_raaka"] or "", "malli": r["malli"]})
        laitteet.append(l)
    osoite = ASETUKSET["JULKINEN_OSOITE"] or request.host_url.rstrip("/")
    paivat = db().execute(
        "SELECT k.paiva, COUNT(*) AS kaynnit, "
        "(SELECT COUNT(*) FROM peukut p WHERE p.paiva = k.paiva) AS peukut "
        "FROM kaynnit k GROUP BY k.paiva ORDER BY k.paiva DESC LIMIT 14").fetchall()
    return render_template("hallinta.html", laitteet=laitteet, mallit=anturit.MALLIT,
                           tilasto=tilasto(), paivat=paivat,
                           uplink_osoite=f"{osoite.replace('https://', 'http://', 1)}/api/uplink/{ASETUKSET['UPLINK_AVAIN']}")


@app.post("/hallinta/anturi/<deveui>")
@kirjautunut
def tallenna_anturi(deveui):
    csrf_tarkistus()
    nimi = request.form.get("nimi", "").strip()[:60] or f"Anturi {deveui[-4:].upper()}"
    sijainti = request.form.get("sijainti", "").strip()[:60]
    try:
        jarjestys = int(request.form.get("jarjestys", "100"))
    except ValueError:
        jarjestys = 100
    piilotettu = 1 if request.form.get("piilotettu") else 0
    malli = request.form.get("malli", "")
    malli = malli if malli in anturit.MALLIT else ""
    db().execute("UPDATE laitteet SET nimi=?, sijainti=?, jarjestys=?, piilotettu=?, malli=? WHERE deveui=?",
                 (nimi, sijainti, jarjestys, piilotettu, malli, deveui))
    db().commit()
    flash(f"Tallennettu: {nimi}")
    return redirect(url_for("hallinta"))


@app.post("/hallinta/anturi/<deveui>/poista")
@kirjautunut
def poista_anturi(deveui):
    csrf_tarkistus()
    db().execute("DELETE FROM mittaukset WHERE deveui=?", (deveui,))
    db().execute("DELETE FROM laitteet WHERE deveui=?", (deveui,))
    db().commit()
    flash("Anturi ja sen historia poistettu.")
    return redirect(url_for("hallinta"))


@app.get("/terveys")
def terveys():
    db().execute("SELECT 1")
    return "ok"


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5000")), debug=True)
