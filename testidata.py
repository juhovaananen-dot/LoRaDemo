"""Testidata ilman oikeaa gatewayta.

  python testidata.py --historia   täyttää tietokantaan 7 vuorokauden historian
  python testidata.py              lähettää UG63-muotoisia viestejä paikalliselle sovellukselle 10 s välein

Osoite ja avain luetaan samasta .env-tiedostosta kuin sovelluksessa.
"""
import json
import math
import random
import sqlite3
import sys
import time
import urllib.request
from pathlib import Path

KANSIO = Path(__file__).resolve().parent
sys.path.insert(0, str(KANSIO))
import app as sovellus  # noqa: E402  (lukee .env:n ja luo tietokannan)

ANTURIT = [
    ("24e124538d123401", "WS303 Vuotoanturi"),
    ("24e124538d123402", "WS203 Liiketunnistin"),
    ("24e124538d123403", "AM103L Sisäilma"),
    ("24e124538d123404", "WS301 Ovikytkin"),
]


def arvot(eui, t):
    tunti = (t / 3600) % 24
    paiva = 7 <= tunti <= 17
    if eui.endswith("01"):
        return {"leakage_status": "leak" if random.random() < .02 else "normal", "battery": 98}
    if eui.endswith("02"):
        return {"temperature": round(21 + 1.2 * math.sin(t / 20000) + random.uniform(-.2, .2), 1),
                "humidity": round(34 + 4 * math.sin(t / 30000) + random.uniform(-1, 1)),
                "occupancy": "occupied" if random.random() < (.5 if paiva else .05) else "vacant",
                "battery": 91}
    if eui.endswith("03"):
        co2 = 450 + (600 * max(0, math.sin((tunti - 7) / 10 * math.pi)) if paiva else 0) + random.uniform(-25, 25)
        return {"temperature": round(22.3 + .8 * math.sin(t / 15000) + random.uniform(-.1, .1), 1),
                "humidity": round(31 + 3 * math.sin(t / 25000) + random.uniform(-1, 1)),
                "co2": int(co2), "battery": 87}
    if eui.endswith("04"):
        return {"magnet_status": "open" if random.random() < (.3 if paiva else .02) else "close", "battery": 12}
    return {}


def ug63_viesti(eui, nimi, t):
    v = {
        "applicationID": "1", "applicationName": "fsm-demo", "deviceName": nimi, "devEUI": eui,
        "rxInfo": [{"mac": "24e124fffef00001", "rssi": random.randint(-105, -60),
                    "loRaSNR": round(random.uniform(-2, 12), 1), "name": "UG63"}],
        "txInfo": {"frequency": 868100000}, "fCnt": random.randint(1, 9999), "fPort": 85,
        "data": "AXVkA2cQAQRoSA==", "time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t)),
    }
    v.update(arvot(eui, t))
    return v


def historia(paivia=7):
    yhteys = sqlite3.connect(sovellus.ASETUKSET["TIETOKANTA"])
    nyt = int(time.time())
    for eui, nimi in ANTURIT:
        yhteys.execute("DELETE FROM mittaukset WHERE deveui=?", (eui,))
        yhteys.execute("DELETE FROM laitteet WHERE deveui=?", (eui,))
        vali = 600 if not eui.endswith(("01", "04")) else 900
        t = nyt - paivia * 86400
        viimeisimmat, n = {}, 0
        while t <= nyt - 60:
            a = arvot(eui, t)
            yhteys.execute("INSERT INTO mittaukset (deveui, ts, arvot) VALUES (?,?,?)", (eui, t, json.dumps(a)))
            for k, v in a.items():
                viimeisimmat[k] = [v, t]
            n += 1
            t += vali + random.randint(-20, 20)
        yhteys.execute(
            "INSERT INTO laitteet (deveui, nimi, ensi_kerta, viimeksi, rssi, snr, arvot, viesteja)"
            " VALUES (?,?,?,?,?,?,?,?)",
            (eui, nimi.split(" ", 1)[1], nyt - paivia * 86400, t - vali, -78, 8.5, json.dumps(viimeisimmat), n))
    yhteys.commit()
    print(f"Historia luotu {len(ANTURIT)} anturille ({paivia} vrk).")


def laheta():
    osoite = f"http://127.0.0.1:{5000}/api/uplink/{sovellus.ASETUKSET['UPLINK_AVAIN']}"
    print("Lähetetään viestejä osoitteeseen", osoite, "(Ctrl+C lopettaa)")
    while True:
        eui, nimi = random.choice(ANTURIT)
        data = json.dumps(ug63_viesti(eui, nimi, time.time())).encode()
        req = urllib.request.Request(osoite, data=data, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=5) as r:
            print(nimi, r.status, r.read().decode().strip())
        time.sleep(10)


if __name__ == "__main__":
    historia() if "--historia" in sys.argv else laheta()
