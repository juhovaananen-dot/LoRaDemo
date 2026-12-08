# FSM LoRaWAN-demo

Milesight UG63 -gatewayn anturidata selkeästi puhelimelle. Jokainen anturi näkyy omana korttinaan,
ja korttia painamalla aukeaa historia: käyrät (24 h / 7 vrk / 30 vrk), liiketunnistukset ja tapahtumat
(vuoto, ovi auki/kiinni, liike). Sivu päivittyy itsestään.

- **Etusivu** `/`: kortit, avoin kaikille (QR-koodi)
- **Anturi** `/anturi/<DevEUI>`: historia
- **QR-koodi** `/qr`: tulostettava QR-koodi demolaitteiston viereen
- **Hallinta** `/hallinta`: anturien nimet, sijainnit ja järjestys (salasana)
- **Gatewayn vastaanotto** `POST /api/uplink/<UPLINK_AVAIN>`

Anturit tunnistetaan automaattisesti ensimmäisestä viestistä. Tuetut kentät: mm. WS303 (vuoto),
WS203 (liike, lämpötila, kosteus), AM-sarja (lämpötila, kosteus, CO₂, TVOC, paine, PM, valoisuus),
WS301 (ovi, asennustila) ja akku. Tuntemattomatkin numerokentät tallennetaan ja piirretään.

## Paikallinen ajo (Windows)

```
kaynnista.bat testidata
```
Luo virtuaaliympäristön, täyttää 7 vrk testihistorian ja avaa http://127.0.0.1:5000.
Hallinnan salasana ilman .env-tiedostoa on `demo`. Elävää testidataa: `.venv\Scripts\python testidata.py`
toisessa ikkunassa.

## UG63:n asetukset

1. **Network Server → Applications**: luo sovellus ja valitse jokaiselle anturille oikea
   **Payload Codec** (Milesightin valmis dekooderi, esim. WS303, WS203, AM103L, WS301). Ilman sitä
   gateway lähettää vain purkamattoman datan, eikä demo näe arvoja.
2. Saman sovelluksen **Data Transmission**: tyyppi **HTTP(S)**, ja kohtaan **Uplink data** osoite
   `http://fsmdemo.duckdns.org/api/uplink/<UPLINK_AVAIN>` (osoite näkyy myös hallintasivulla).
   Käytä **http**-osoitetta: UG63 ei hyväksy Let's Encryptin varmennetta, eikä tarkistusta voi poistaa.
   Jos gatewayssa on Milesight IoT Cloud päällä, data menee pilveen: ota pilvi pois käytöstä.
3. Lisää anturit (**Network Server → Devices**) tähän sovellukseen.

Hallintasivulla näkyy jokaisen anturin viimeisin vastaanotettu viesti, josta näkee, tuleeko purettu data perille.

## Päivitys palvelimelle

Normaali työnkulku: muutokset tähän kansioon → commit ja push GitHub Desktopilla → palvelimella

```
bash /opt/lorademo/palvelin/paivita.sh
```

## Ensiasennus palvelimelle (kerran)

Tarvitaan DuckDNS-nimi (esim. `fsmdemo`), joka osoittaa palvelimeen 87.58.147.247.
Korvaa alla `<REPO>` GitHub-repon osoitteella.

```bash
git clone <REPO> /opt/lorademo
python3 -m venv /opt/lorademo/.venv
/opt/lorademo/.venv/bin/pip install -r /opt/lorademo/requirements.txt

mkdir -p /etc/lorademo /var/lib/lorademo && chown www-data:www-data /var/lib/lorademo
cp /opt/lorademo/.env.example /etc/lorademo/asetukset.env
sed -i "s/^UPLINK_AVAIN=.*/UPLINK_AVAIN=$(openssl rand -hex 16)/; s/^SECRET_KEY=.*/SECRET_KEY=$(openssl rand -hex 32)/" /etc/lorademo/asetukset.env
nano /etc/lorademo/asetukset.env        # aseta HALLINTA_SALASANA ja JULKINEN_OSOITE
chmod 640 /etc/lorademo/asetukset.env && chown root:www-data /etc/lorademo/asetukset.env

cp /opt/lorademo/palvelin/lorademo.service /etc/systemd/system/
systemctl daemon-reload && systemctl enable --now lorademo

cp /opt/lorademo/palvelin/nginx-lorademo.conf /etc/nginx/sites-available/lorademo
ln -s /etc/nginx/sites-available/lorademo /etc/nginx/sites-enabled/lorademo
nginx -t && systemctl reload nginx
certbot certonly --nginx -d fsmdemo.duckdns.org   # HTTPS-varmenne; aja ennen nginx-asetuksen kopiointia
```

Jos DuckDNS-nimi on eri, vaihda se `nginx-lorademo.conf`-tiedostoon ja asetuksiin. Sovellus kuuntelee
vain palvelimen sisällä portissa 8150, ja se on rajattu enintään 200 Mt:n muistiin.

Tietokanta: `/var/lib/lorademo/lorademo.db`. Historiaa säilytetään oletuksena 90 päivää.
