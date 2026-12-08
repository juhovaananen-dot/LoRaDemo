"""Anturikenttien tulkinta: UG63:n lähettämän JSONin purku ja kenttien nimet, yksiköt ja tilat.

UG63:n sisäinen verkkopalvelin purkaa anturin viestin (payload codec) ja lähettää
purkutuloksen HTTP:llä. Purettujen kenttien nimet tulevat Milesightin dekoodereista
(esim. temperature, humidity, co2, occupancy, leakage_status, magnet_status, battery).
Tuntemattomatkin kentät tallennetaan ja näytetään, vain ilman suomenkielistä nimeä.
"""

# Kentän tyyppi: "luku" piirretään käyränä, "tila" näytetään tapahtumina.
# taso: palauttaa hälytystason arvolle: 0 = normaali, 1 = huomio, 2 = hälytys
KENTAT = {
    # Tilakentät (tärkeimmät ensin: näytetään kortin pääarvona)
    "leakage_status": {"nimi": "Vuoto", "tyyppi": "tila",
                       "tilat": {"normal": ("Kuiva", 0), "leak": ("VUOTO", 2), "0": ("Kuiva", 0), "1": ("VUOTO", 2)}},
    "water_leak": {"nimi": "Vuoto", "tyyppi": "tila",
                   "tilat": {"normal": ("Kuiva", 0), "leak": ("VUOTO", 2), "0": ("Kuiva", 0), "1": ("VUOTO", 2)}},
    "magnet_status": {"nimi": "Ovi", "tyyppi": "tila",
                      "tilat": {"close": ("Kiinni", 0), "closed": ("Kiinni", 0), "open": ("Auki", 1),
                                "0": ("Kiinni", 0), "1": ("Auki", 1)}},
    "door": {"nimi": "Ovi", "tyyppi": "tila",
             "tilat": {"close": ("Kiinni", 0), "open": ("Auki", 1), "0": ("Kiinni", 0), "1": ("Auki", 1)}},
    "occupancy": {"nimi": "Läsnäolo", "tyyppi": "tila",
                  "tilat": {"vacant": ("Ei liikettä", 0), "occupied": ("Liikettä", 1),
                            "0": ("Ei liikettä", 0), "1": ("Liikettä", 1)}},
    "pir": {"nimi": "Liike", "tyyppi": "tila",
            "tilat": {"idle": ("Ei liikettä", 0), "normal": ("Ei liikettä", 0), "trigger": ("Liikettä", 1),
                      "0": ("Ei liikettä", 0), "1": ("Liikettä", 1)}},
    "motion_status": {"nimi": "Liike", "tyyppi": "tila",
                      "tilat": {"0": ("Ei liikettä", 0), "1": ("Liikettä", 1),
                                "no motion": ("Ei liikettä", 0), "motion": ("Liikettä", 1)}},
    "install_status": {"nimi": "Asennus", "tyyppi": "tila",
                       "tilat": {"install": ("Paikallaan", 0), "installed": ("Paikallaan", 0), "normal": ("Paikallaan", 0),
                                 "uninstall": ("Irrotettu", 2), "uninstalled": ("Irrotettu", 2),
                                 "0": ("Paikallaan", 0), "1": ("Irrotettu", 2)}},
    "tamper_status": {"nimi": "Kansi", "tyyppi": "tila",
                      "tilat": {"install": ("Kiinni", 0), "normal": ("Kiinni", 0), "uninstall": ("Avattu", 2),
                                "trigger": ("Avattu", 2), "0": ("Kiinni", 0), "1": ("Avattu", 2)}},

    # Mittaukset
    "temperature": {"nimi": "Lämpötila", "yksikko": "°C", "desimaalit": 1, "tyyppi": "luku"},
    "humidity": {"nimi": "Kosteus", "yksikko": "%", "desimaalit": 0, "tyyppi": "luku"},
    "co2": {"nimi": "CO₂", "yksikko": "ppm", "desimaalit": 0, "tyyppi": "luku", "rajat": (1000, 1500)},
    "tvoc": {"nimi": "TVOC", "yksikko": "", "desimaalit": 0, "tyyppi": "luku"},
    "pressure": {"nimi": "Ilmanpaine", "yksikko": "hPa", "desimaalit": 0, "tyyppi": "luku"},
    "pm2_5": {"nimi": "PM2.5", "yksikko": "µg/m³", "desimaalit": 0, "tyyppi": "luku", "rajat": (25, 50)},
    "pm10": {"nimi": "PM10", "yksikko": "µg/m³", "desimaalit": 0, "tyyppi": "luku", "rajat": (50, 100)},
    "illumination": {"nimi": "Valoisuus", "yksikko": "lx", "desimaalit": 0, "tyyppi": "luku"},
    "light_level": {"nimi": "Valotaso", "yksikko": "", "desimaalit": 0, "tyyppi": "luku"},
    "hcho": {"nimi": "Formaldehydi", "yksikko": "mg/m³", "desimaalit": 2, "tyyppi": "luku"},
    "o3": {"nimi": "Otsoni", "yksikko": "ppm", "desimaalit": 2, "tyyppi": "luku"},
    "battery": {"nimi": "Akku", "yksikko": "%", "desimaalit": 0, "tyyppi": "luku", "akku": True},
}

# Järjestys, jossa kentät näytetään kortilla (ensimmäinen löytyvä = pääarvo)
JARJESTYS = ["leakage_status", "water_leak", "magnet_status", "door", "occupancy", "pir", "motion_status",
             "temperature", "humidity", "co2", "pm2_5", "pm10", "tvoc", "pressure", "illumination",
             "light_level", "hcho", "o3", "install_status", "tamper_status", "battery"]

# Kentät, joita ei tallenneta anturiarvoina (verkon ja gatewayn tiedot)
METAKENTAT = {
    "applicationid", "applicationname", "devicename", "deveui", "dev_eui", "devaddr", "rxinfo", "txinfo",
    "adr", "fcnt", "fport", "data", "time", "timestamp", "deviceprofileid", "deviceprofilename", "dr",
    "confirmed", "object", "tags", "deduplicationid", "deviceinfo", "end_device_ids", "uplink_message",
    "received_at", "correlation_ids", "type", "gatewayid", "gweui", "ipv4", "rssi", "snr", "lorasnr",
    "frequency", "channel", "port", "counter", "payload", "raw", "decoded_payload", "report_type",
    "ipso_version", "hardware_version", "firmware_version", "sn", "lorawan_class", "device_status",
    "power", "tsl_version", "product_sn", "battery_level_text",
}

# Pelkillä tilakentillä toimivat anturit lähettävät usein vain muutoksesta ja harvalla
# sydämenlyönnillä, joten niille sallitaan pitkä hiljaisuus ennen "ei yhteyttä" -tilaa.
TAPAHTUMA_ANTURI_RAJA_S = 26 * 3600


def anturin_tyyppi(kentat):
    """Päättelee anturin tyypin (näytettävä nimi ja kuvake) sen lähettämistä kentistä."""
    k = set(kentat)
    if k & {"leakage_status", "water_leak"}:
        return "vuoto", "Vuotoanturi"
    if k & {"magnet_status", "door"}:
        return "ovi", "Ovikytkin"
    if "co2" in k:
        return "ilma", "Sisäilma-anturi"
    if k & {"occupancy", "pir", "motion_status"}:
        return "liike", "Liiketunnistin"
    if "temperature" in k or "humidity" in k:
        return "lampo", "Lämpö ja kosteus"
    return "muu", "Anturi"


def on_tapahtuma_anturi(kentat):
    k = set(kentat)
    return bool(k & {"leakage_status", "water_leak", "magnet_status", "door"}) and not (
        k & {"temperature", "co2", "occupancy", "pir"})


def tulkitse(avain, arvo):
    """Palauttaa (näyttöteksti, taso, numeroarvo tai None)."""
    maar = KENTAT.get(avain)
    if maar and maar["tyyppi"] == "tila":
        teksti, taso = maar["tilat"].get(str(arvo).lower(), (str(arvo), 0))
        return teksti, taso, None
    if isinstance(arvo, bool):
        return ("Kyllä" if arvo else "Ei"), 0, None
    if isinstance(arvo, (int, float)):
        des = maar["desimaalit"] if maar else (0 if float(arvo).is_integer() else 1)
        taso = 0
        if maar and maar.get("rajat"):
            huomio, halytys = maar["rajat"]
            taso = 2 if arvo >= halytys else 1 if arvo >= huomio else 0
        if maar and maar.get("akku") and arvo <= 15:
            taso = 1
        teksti = f"{arvo:.{des}f}".replace(".", ",")
        return teksti, taso, float(arvo)
    return str(arvo), 0, None


def kentan_tiedot(avain):
    maar = KENTAT.get(avain, {})
    return {
        "avain": avain,
        "nimi": maar.get("nimi", avain.replace("_", " ").capitalize()),
        "yksikko": maar.get("yksikko", ""),
        "tyyppi": maar.get("tyyppi", "luku"),
        "akku": bool(maar.get("akku")),
    }


def jarjesta(avaimet):
    jarj = {k: i for i, k in enumerate(JARJESTYS)}
    return sorted(avaimet, key=lambda k: (jarj.get(k, 500), k))


# ---------------------------------------------------------------------------
# Saapuvan JSONin purku
# ---------------------------------------------------------------------------

def _hae(d, *polut):
    for polku in polut:
        x = d
        for osa in polku.split("."):
            if isinstance(x, dict):
                # avaimet ilman isoja/pieniä kirjaimia
                osuma = next((v for k, v in x.items() if k.lower() == osa.lower()), None)
                x = osuma
            else:
                x = None
                break
        if x not in (None, ""):
            return x
    return None


def _puhdista_eui(eui):
    if not eui:
        return None
    eui = str(eui).replace(":", "").replace("-", "").strip().lower()
    if len(eui) == 16 and all(c in "0123456789abcdef" for c in eui):
        return eui
    return None


def _arvot(lahde):
    """Poimii anturiarvot sanakirjasta: luvut, tekstit ja totuusarvot, ei verkon tietoja."""
    tulos = {}
    if not isinstance(lahde, dict):
        return tulos
    for k, v in lahde.items():
        if k.lower() in METAKENTAT:
            continue
        if isinstance(v, bool) or isinstance(v, (int, float)):
            tulos[k] = v
        elif isinstance(v, str) and 0 < len(v) <= 32:
            # numerona lähetetty teksti -> luvuksi
            try:
                tulos[k] = float(v) if "." in v else int(v)
            except ValueError:
                tulos[k] = v
    return tulos


def pura_viesti(viesti):
    """Purkaa UG63:n (tai ChirpStack/TTN-muotoisen) uplink-JSONin.

    Palauttaa sanakirjan: deveui, nimi, arvot, rssi, snr. Jos viestissä ei ole laitteen
    tunnistetta, palauttaa None.
    """
    if not isinstance(viesti, dict):
        return None
    eui = _puhdista_eui(_hae(viesti, "devEUI", "devEui", "deveui", "dev_eui",
                             "deviceInfo.devEui", "end_device_ids.dev_eui"))
    if not eui:
        return None

    if isinstance(_hae(viesti, "object"), dict):
        arvot = _arvot(_hae(viesti, "object"))
    elif isinstance(_hae(viesti, "uplink_message.decoded_payload"), dict):
        arvot = _arvot(_hae(viesti, "uplink_message.decoded_payload"))
    elif isinstance(_hae(viesti, "decoded_payload"), dict):
        arvot = _arvot(_hae(viesti, "decoded_payload"))
    else:
        arvot = _arvot(viesti)  # Milesight-gateway: puretut kentät viestin juuressa

    rx = _hae(viesti, "rxInfo") or _hae(viesti, "uplink_message.rx_metadata")
    rx0 = rx[0] if isinstance(rx, list) and rx and isinstance(rx[0], dict) else {}
    rssi = _hae(rx0, "rssi") if rx0 else _hae(viesti, "rssi")
    snr = _hae(rx0, "loRaSNR", "snr") if rx0 else _hae(viesti, "loRaSNR", "snr")

    return {
        "deveui": eui,
        "nimi": _hae(viesti, "deviceName", "deviceInfo.deviceName", "end_device_ids.device_id"),
        "arvot": arvot,
        "rssi": rssi if isinstance(rssi, (int, float)) else None,
        "snr": snr if isinstance(snr, (int, float)) else None,
    }
