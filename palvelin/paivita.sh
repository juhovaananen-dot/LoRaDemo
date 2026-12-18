#!/usr/bin/env bash
# Päivittää demon GitHubin uusimpaan versioon.
# Käyttö palvelimella:  bash /opt/lorademo/palvelin/paivita.sh
# Jos uusi versio ei käynnisty, edellinen palautetaan automaattisesti.
# Tietokanta (/var/lib/lorademo) ja asetukset (/etc/lorademo) eivät ole repositoriossa.
set -euo pipefail

APPDIR=/opt/lorademo
SERVICE=lorademo.service
[ "$(id -u)" -eq 0 ] || { echo "Aja rootina."; exit 1; }
cd "$APPDIR"

vastaa() {
  for _ in $(seq 1 20); do
    [ "$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8150/terveys || true)" = "200" ] && return 0
    sleep 0.5
  done
  return 1
}

# Varoittaa, jos nginx ohjaa gatewayn http-lähetyksen https:ään (301). UG63 ei silloin saa dataa perille.
# Testiosoitteen avain on tahallaan väärä, joten sovelluksen kuuluu vastata 403.
tarkista_gateway() {
  local nimi koodi
  nimi=$(awk '$1 == "server_name" {gsub(";", "", $2); print $2; exit}' "$APPDIR/palvelin/nginx-lorademo.conf")
  koodi=$(curl -s -m 10 -o /dev/null -w '%{http_code}' -X POST -H "Host: $nimi" http://127.0.0.1/api/uplink/testi || true)
  case "$koodi" in
    403) echo "Gatewayn vastaanotto kunnossa." ;;
    *)
      echo "VAROITUS: gatewayn vastaanotto ei toimi http:llä (vastaus $koodi). Anturidata ei tule perille."
      echo "Korjaus:"
      echo "  cp $APPDIR/palvelin/nginx-lorademo.conf /etc/nginx/sites-available/lorademo && nginx -t && systemctl reload nginx"
      ;;
  esac
}

VANHA=$(git rev-parse HEAD)
git fetch --quiet origin main
UUSI=$(git rev-parse origin/main)
if [ "$VANHA" = "$UUSI" ]; then
  echo "Demo on jo uusin versio ($(git log -1 --format='%h %s'))."
  tarkista_gateway
  exit 0
fi

echo "Päivitetään:"
git log --format='  %h %s' "$VANHA..$UUSI"
git reset --quiet --hard "$UUSI"
if ! git diff --quiet "$VANHA" "$UUSI" -- requirements.txt; then
  echo "Asennetaan Python-paketit..."
  .venv/bin/pip install --quiet -r requirements.txt
fi

systemctl restart "$SERVICE"
if vastaa; then
  echo "Valmis. Käytössä: $(git log -1 --format='%h %s')"
  tarkista_gateway
else
  echo "Uusi versio ei käynnistynyt. Palautetaan edellinen."
  journalctl -u "$SERVICE" -n 25 --no-pager || true
  git reset --quiet --hard "$VANHA"
  systemctl restart "$SERVICE"
  vastaa && echo "Edellinen versio palautettu." || echo "VAROITUS: myöskään edellinen versio ei vastaa."
  exit 1
fi
