/* FSM LoRaWAN-demo – etusivun kortit ja anturin historianäkymä */
'use strict';

const PUNAINEN = '#c42022';

const Kuvakkeet = {
  polut: {
    vuoto: '<path d="M12 3.5c3.4 4.3 5.8 7.6 5.8 10.6a5.8 5.8 0 0 1-11.6 0c0-3 2.4-6.3 5.8-10.6z"/><path d="M9.3 14.6a2.8 2.8 0 0 0 2.7 2.6"/>',
    ovi: '<path d="M6 21V4.5a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1V21"/><path d="M3.5 21h17"/><circle cx="14.5" cy="12.5" r=".6" fill="currentColor"/>',
    ilma: '<path d="M3 8.5h10.5a3 3 0 1 0-3-3"/><path d="M3 12.5h15a3 3 0 1 1-3 3"/><path d="M3 16.5h7"/>',
    liike: '<circle cx="12" cy="12" r="2"/><path d="M8.6 8.6a4.8 4.8 0 0 0 0 6.8M15.4 8.6a4.8 4.8 0 0 1 0 6.8M5.7 5.7a8.9 8.9 0 0 0 0 12.6M18.3 5.7a8.9 8.9 0 0 1 0 12.6"/>',
    lampo: '<path d="M14 14.8V4.5a2 2 0 0 0-4 0v10.3a4 4 0 1 0 4 0z"/><path d="M12 9v7"/>',
    muu: '<circle cx="12" cy="12" r="7"/><path d="M12 9v3l2 2"/>',
  },
  svg(tyyppi) {
    return `<svg viewBox="0 0 24 24" aria-hidden="true">${this.polut[tyyppi] || this.polut.muu}</svg>`;
  },
  tayta(juuri) {
    juuri.querySelectorAll('[data-tyyppi]').forEach(el => { el.innerHTML = this.svg(el.dataset.tyyppi); });
  },
};

const Apu = {
  esc(s) {
    return String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  },
  aikaaSitten(s) {
    s = Math.max(0, Math.floor(s));
    if (s < 5) return 'juuri nyt';
    if (s < 60) return `${s} s sitten`;
    if (s < 3600) return `${Math.floor(s / 60)} min sitten`;
    if (s < 86400) return `${Math.floor(s / 3600)} h sitten`;
    return `${Math.floor(s / 86400)} vrk sitten`;
  },
  kello(ts, pvm = true) {
    const d = new Date(ts * 1000);
    const hm = d.toLocaleTimeString('fi-FI', { hour: '2-digit', minute: '2-digit' });
    if (!pvm) return hm;
    const tanaan = new Date();
    if (d.toDateString() === tanaan.toDateString()) return `tänään ${hm}`;
    const eilen = new Date(tanaan); eilen.setDate(tanaan.getDate() - 1);
    if (d.toDateString() === eilen.toDateString()) return `eilen ${hm}`;
    return `${d.getDate()}.${d.getMonth() + 1}. ${hm}`;
  },
  luku(v, des) {
    return Number(v).toLocaleString('fi-FI', { minimumFractionDigits: des, maximumFractionDigits: des });
  },
  signaali(rssi) {
    if (rssi == null) return 0;
    if (rssi > -90) return 4;
    if (rssi > -100) return 3;
    if (rssi > -110) return 2;
    return 1;
  },
  signaaliSvg(rssi) {
    const n = this.signaali(rssi);
    let p = '';
    for (let i = 0; i < 4; i++) {
      const h = 4 + i * 3;
      p += `<rect x="${2 + i * 5}" y="${18 - h}" width="3" height="${h}" rx="1" class="${i < n ? 'paalla' : ''}"/>`;
    }
    return `<svg class="signaali" viewBox="0 0 22 20" aria-label="Signaali ${n}/4">${p}</svg>`;
  },
  akkuSvg(pros) {
    const w = Math.max(1, Math.round(14 * Math.min(100, Math.max(0, pros)) / 100));
    const heikko = pros <= 15 ? ' heikko' : '';
    return `<svg class="akku${heikko}" viewBox="0 0 22 12" aria-hidden="true"><rect x="1" y="1" width="18" height="10" rx="2" class="runko"/><rect x="20" y="4" width="1.5" height="4" rx=".5" class="napa"/><rect x="3" y="3" width="${w}" height="6" rx="1" class="taytto"/></svg>`;
  },
  tauko(laitteisto) {
    const el = document.getElementById('tauko');
    const tauolla = !!(laitteisto && laitteisto.tauolla);
    document.body.classList.toggle('laitteisto-tauolla', tauolla);
    if (!el) return tauolla;
    el.hidden = !tauolla;
    if (tauolla && laitteisto.viimeisin) {
      document.getElementById('tauko-aika').textContent = `Viimeisin mittaus ${Apu.kello(laitteisto.viimeisin)}.`;
    }
    return tauolla;
  },
  pulssi() {
    const el = document.getElementById('live');
    if (!el) return;
    el.classList.remove('pulssi'); void el.offsetWidth; el.classList.add('pulssi');
  },
};

/* ------------------------------------------------------------------ */
/* Etusivu: anturikortit                                               */
/* ------------------------------------------------------------------ */
const Etusivu = {
  edelliset: {},
  ensimmainen: true,
  kelloero: 0,

  nyt() { return Date.now() / 1000 + this.kelloero; },

  kaynnista() {
    this.hae();
    // Aikaleimat päivittyvät sekunnin välein ("40 s sitten")
    setInterval(() => {
      document.querySelectorAll('[data-ts]').forEach(el => {
        el.textContent = (el.dataset.etuliite || '') + Apu.aikaaSitten(this.nyt() - Number(el.dataset.ts));
      });
    }, 1000);
    setInterval(() => this.hae(), 20000);
    document.addEventListener('visibilitychange', () => { if (!document.hidden) this.hae(); });
  },

  async hae() {
    try {
      const r = await fetch('/api/anturit', { cache: 'no-store' });
      if (!r.ok) throw new Error(r.status);
      const data = await r.json();
      this.kelloero = data.nyt - Date.now() / 1000;
      this.tauolla = Apu.tauko(data.laitteisto);
      this.piirra(data.anturit);
      this.piirraTilasto(data.tilasto);
      document.getElementById('live').classList.remove('katkos');
    } catch (e) {
      document.getElementById('live').classList.add('katkos');
    }
  },

  piirra(anturit) {
    const kortit = document.getElementById('kortit');
    if (!anturit.length) {
      kortit.innerHTML = `<div class="tyhja"><strong>Ei vielä antureita.</strong><br>Anturit ilmestyvät tähän, kun gateway lähettää ensimmäiset viestit.</div>`;
      document.getElementById('yhteenveto').innerHTML = '';
      return;
    }
    let uutta = false;
    kortit.innerHTML = anturit.map(a => {
      const uusi = !this.ensimmainen && this.edelliset[a.deveui] && this.edelliset[a.deveui] !== a.viimeksi;
      if (uusi) uutta = true;
      this.edelliset[a.deveui] = a.viimeksi;
      return this.kortti(a, uusi);
    }).join('');
    this.ensimmainen = false;
    if (uutta) Apu.pulssi();
    this.yhteenveto(anturit);
  },

  piirraTilasto(t) {
    if (!t) return;
    const osio = document.getElementById('palaute');
    osio.hidden = false;
    document.getElementById('kavijat').textContent =
      `Tänään ${t.tanaan} ${t.tanaan === 1 ? 'katsoja' : 'katsojaa'} · yhteensä ${t.kaynnit} ${t.kaynnit === 1 ? 'käynti' : 'käyntiä'}`;
    document.getElementById('peukut').textContent = t.peukut;
    const nappi = document.getElementById('peukku');
    nappi.classList.toggle('painettu', t.oma_peukku);
    nappi.setAttribute('aria-pressed', t.oma_peukku ? 'true' : 'false');
    nappi.setAttribute('aria-label', t.oma_peukku ? `Kiitos peukusta! Peukkuja ${t.peukut}` : `Anna peukku. Peukkuja ${t.peukut}`);
    if (!nappi.dataset.kytketty) {
      nappi.dataset.kytketty = '1';
      nappi.addEventListener('click', async () => {
        if (nappi.classList.contains('painettu')) return;
        nappi.classList.add('painettu', 'pomppu');
        try {
          const r = await fetch('/api/peukku', { method: 'POST' });
          if (r.ok) this.piirraTilasto(await r.json());
        } catch (e) { /* yritetään uudelleen seuraavalla päivityksellä */ }
        setTimeout(() => nappi.classList.remove('pomppu'), 600);
      });
    }
  },

  yhteenveto(anturit) {
    const halyt = anturit.filter(a => a.taso >= 2).length;
    const offline = anturit.filter(a => !a.yhteys).length;
    const viimeisin = Math.min(...anturit.map(a => a.ika_s));
    const osat = [`<span><b>${anturit.length}</b> anturia</span>`];
    if (halyt) osat.push(`<span class="halytys-teksti"><b>${halyt}</b> ${halyt === 1 ? 'hälytys' : 'hälytystä'}</span>`);
    if (offline && !this.tauolla) osat.push(`<span><b>${offline}</b> ei yhteyttä</span>`);
    const tuorein = Math.max(...anturit.map(a => a.viimeksi));
    osat.push(`<span class="hento" data-ts="${tuorein}" data-etuliite="viimeisin viesti ">viimeisin viesti ${Apu.aikaaSitten(viimeisin)}</span>`);
    document.getElementById('yhteenveto').innerHTML = osat.join('<span class="erotin"></span>');
  },

  kortti(a, uusi) {
    const kentat = a.kentat.filter(k => !k.akku);
    const akku = a.kentat.find(k => k.akku);
    const paa = kentat[0];
    const muut = kentat.slice(1, 4);
    const luokat = ['kortti', `taso-${a.taso}`, this.tauolla ? 'tauko' : (a.yhteys ? '' : 'offline'), uusi ? 'uusi' : ''].join(' ');

    let paaHtml = '<div class="paa-arvo hento">Ei mittauksia</div>';
    if (paa) {
      paaHtml = paa.tyyppi === 'tila'
        ? `<div class="paa-arvo tila taso-${paa.taso}"><span class="tilapiste"></span>${Apu.esc(paa.arvo)}</div>`
        : `<div class="paa-arvo taso-${paa.taso}">${Apu.esc(paa.arvo)}<span class="yksikko">${Apu.esc(paa.yksikko)}</span></div>`;
    }
    const lisa = paa && paa.tyyppi === 'tila'
      ? `${Apu.esc(paa.nimi)} · muuttui <span data-ts="${paa.ts}">${Apu.aikaaSitten(a.ika_s + (a.viimeksi - paa.ts))}</span>`
      : (paa ? Apu.esc(paa.nimi) : '');
    const muutHtml = muut.map(k =>
      `<span class="lisa-arvo taso-${k.taso}"><b>${Apu.esc(k.arvo)}</b>${k.yksikko ? ' ' + Apu.esc(k.yksikko) : ''}</span>`
    ).join('<span class="piste">·</span>');

    // Kun koko laitteisto on tauolla, kortit näyttävät viimeisimmän tiedon ilman "Ei yhteyttä" -varoitusta
    const aika = this.tauolla
      ? `<span class="aika tauolla">${Apu.kello(a.viimeksi)}</span>`
      : a.yhteys
        ? `<span class="aika" data-ts="${a.viimeksi}">${Apu.aikaaSitten(a.ika_s)}</span>`
        : `<span class="aika ei-yhteytta">Ei yhteyttä</span>`;

    return `
    <a class="${luokat}" href="/anturi/${a.deveui}">
      <div class="kortti-yla">
        <span class="kuvake">${Kuvakkeet.svg(a.tyyppi)}</span>
        <div class="kortti-nimi">
          <h2>${Apu.esc(a.nimi)}</h2>
          <p>${Apu.esc(a.sijainti || (a.tyyppinimi !== a.nimi ? a.tyyppinimi : 'Sijaintia ei asetettu'))}</p>
        </div>
        ${aika}
      </div>
      <div class="kortti-keski">
        ${paaHtml}
        <div class="kortti-tiedot">
          <span class="tilat">
            ${akku ? `<span class="akku-tila">${Apu.akkuSvg(akku.luku)}${Apu.esc(akku.arvo)} %</span>` : ''}
            ${a.rssi != null ? Apu.signaaliSvg(a.rssi) : ''}
          </span>
          <span class="avaa-teksti">Avaa<svg class="nuoli" viewBox="0 0 24 24" aria-hidden="true"><path d="M9 5l7 7-7 7"/></svg></span>
        </div>
      </div>
      <div class="kortti-rivi">
        <span class="paa-nimi">${lisa}</span>
        ${muut.length ? `<span class="lisa-arvot">${muutHtml}</span>` : ''}
      </div>
    </a>`;
  },
};

/* ------------------------------------------------------------------ */
/* Anturisivu: nykyarvot, käyrät ja tapahtumat                         */
/* ------------------------------------------------------------------ */
const AnturiSivu = {
  eui: null,
  alue: '1h',
  kaaviot: [],
  viimeksi: null,

  kaynnista(eui) {
    this.eui = eui;
    Kuvakkeet.tayta(document);
    document.querySelectorAll('#valitsin button').forEach(b => b.addEventListener('click', () => {
      document.querySelectorAll('#valitsin button').forEach(x => x.classList.toggle('valittu', x === b));
      this.alue = b.dataset.alue;
      this.hae(true);
    }));
    if (window.Chart) {
      Chart.defaults.font.family = 'Arial, Helvetica, sans-serif';
      Chart.defaults.color = '#a7a9ac';
    }
    this.hae(true);
    setInterval(() => this.hae(false), 60000);
    document.addEventListener('visibilitychange', () => { if (!document.hidden) this.hae(false); });
  },

  async hae(animoi) {
    try {
      const r = await fetch(`/api/anturi/${this.eui}?alue=${this.alue}`, { cache: 'no-store' });
      if (!r.ok) throw new Error(r.status);
      const d = await r.json();
      if (this.viimeksi && d.laite.viimeksi !== this.viimeksi) Apu.pulssi();
      this.viimeksi = d.laite.viimeksi;
      this.tauolla = Apu.tauko(d.laitteisto);
      this.piirraNykyiset(d);
      this.piirraKayrat(d, animoi);
      this.piirraAktiivisuus(d, animoi);
      this.piirraTapahtumat(d);
      this.piirraTekninen(d);
      document.getElementById('live').classList.remove('katkos');
    } catch (e) {
      document.getElementById('live').classList.add('katkos');
    }
  },

  piirraNykyiset(d) {
    const l = d.laite;
    const paa = document.getElementById('anturi-paa');
    paa.className = `anturi-paa taso-${l.taso}${l.yhteys || this.tauolla ? '' : ' offline'}`;
    document.getElementById('anturi-tila').innerHTML = this.tauolla
      ? `<span class="aika tauolla">Laitteisto tauolla</span><span class="hento">Viimeisin mittaus ${Apu.kello(l.viimeksi)}</span>`
      : l.yhteys
      ? `<span class="aika">Päivitetty ${Apu.aikaaSitten(l.ika_s)}</span><span class="hento">${Apu.kello(l.viimeksi)}</span>`
      : `<span class="aika ei-yhteytta">Ei yhteyttä</span><span class="hento">Viimeksi ${Apu.kello(l.viimeksi)}</span>`;
    document.getElementById('arvot').innerHTML = l.kentat.map(k => `
      <div class="arvo-ruutu taso-${k.taso}${k.tyyppi === 'tila' ? ' tila' : ''}">
        <span class="arvo-nimi">${Apu.esc(k.nimi)}</span>
        <span class="arvo-luku">${k.tyyppi === 'tila' ? '<span class="tilapiste"></span>' : ''}${Apu.esc(k.arvo)}<small>${Apu.esc(k.yksikko)}</small></span>
      </div>`).join('');
  },

  aikaAkseli(d) {
    const lyhyt = d.alue !== '7d';
    const askelMin = { '1h': 15, '6h': 60, '24h': 240, '7d': 1440 }[d.alue] || 60;
    return {
      type: 'linear', min: d.alku * 1000, max: d.nyt * 1000,
      grid: { color: 'rgba(255,255,255,.06)' }, border: { display: false },
      // Akselin merkit tasa-aikoihin paikallisen kellon mukaan (1 h: 15 min, 6 h: 1 h, 24 h: 4 h, 7 vrk: keskiyö)
      afterBuildTicks: akseli => {
        const t = new Date(d.alku * 1000);
        const minuutit = t.getHours() * 60 + t.getMinutes() + (t.getSeconds() ? 1 : 0);
        t.setHours(0, Math.ceil(minuutit / askelMin) * askelMin, 0, 0);
        const merkit = [];
        for (let x = t.getTime(); x <= d.nyt * 1000; x += askelMin * 60000) merkit.push({ value: x });
        akseli.ticks = merkit;
      },
      ticks: {
        maxRotation: 0, autoSkip: true,
        callback: v => {
          const t = new Date(v);
          return lyhyt ? t.toLocaleTimeString('fi-FI', { hour: '2-digit', minute: '2-digit' })
                       : `${t.getDate()}.${t.getMonth() + 1}.`;
        },
      },
    };
  },

  piirraKayrat(d, animoi) {
    this.kaaviot.forEach(c => c.destroy());
    this.kaaviot = [];
    const alue = document.getElementById('kayrat');
    if (!d.kayrat.length) {
      alue.innerHTML = '';
      return;
    }
    alue.innerHTML = d.kayrat.map((k, i) => `
      <div class="paneeli kayra">
        <div class="kayra-otsikko">
          <h2>${Apu.esc(k.nimi)}</h2>
          <span class="kayra-nyt">${Apu.luku(k.pisteet[k.pisteet.length - 1][1], k.desimaalit)}<small>${Apu.esc(k.yksikko)}</small></span>
        </div>
        <div class="kayra-luvut">
          <span>min <b>${Apu.luku(k.min, k.desimaalit)}</b></span>
          <span>ka <b>${Apu.luku(k.ka, k.desimaalit)}</b></span>
          <span>max <b>${Apu.luku(k.max, k.desimaalit)}</b></span>
        </div>
        <div class="kaavio-alue${k.akku ? ' matala' : ''}"><canvas id="kayra-${i}"></canvas></div>
      </div>`).join('');
    if (!window.Chart) return;
    d.kayrat.forEach((k, i) => {
      const ctx = document.getElementById(`kayra-${i}`).getContext('2d');
      const liuku = ctx.createLinearGradient(0, 0, 0, 220);
      liuku.addColorStop(0, 'rgba(196,32,34,.35)');
      liuku.addColorStop(1, 'rgba(196,32,34,0)');
      this.kaaviot.push(new Chart(ctx, {
        type: 'line',
        data: { datasets: [{
          data: k.pisteet.map(p => ({ x: p[0] * 1000, y: p[1] })),
          borderColor: PUNAINEN, backgroundColor: liuku, fill: true, borderWidth: 2,
          pointRadius: k.pisteet.length < 30 ? 2.5 : 0, pointHoverRadius: 5, tension: .3,
          pointBackgroundColor: PUNAINEN, cubicInterpolationMode: 'monotone',
        }] },
        options: {
          responsive: true, maintainAspectRatio: false, animation: animoi ? { duration: 500 } : false,
          interaction: { mode: 'index', intersect: false },
          plugins: {
            legend: { display: false },
            tooltip: {
              backgroundColor: '#000', borderColor: PUNAINEN, borderWidth: 1, displayColors: false,
              callbacks: {
                title: it => Apu.kello(it[0].parsed.x / 1000),
                label: it => `${Apu.luku(it.parsed.y, k.desimaalit)} ${k.yksikko}`,
              },
            },
          },
          scales: {
            x: this.aikaAkseli(d),
            y: { grid: { color: 'rgba(255,255,255,.06)' }, border: { display: false },
                 suggestedMin: k.min - Math.max((k.max - k.min) * .15, k.desimaalit ? .5 : 2),
                 suggestedMax: k.max + Math.max((k.max - k.min) * .15, k.desimaalit ? .5 : 2),
                 ticks: { maxTicksLimit: 5, precision: Math.min(k.desimaalit, 1),
                          callback: v => Apu.luku(v, Math.min(k.desimaalit, 1)) } },
          },
        },
      }));
    });
  },

  piirraAktiivisuus(d, animoi) {
    const osio = document.getElementById('aktiivisuus-osio');
    if (!d.aktiivisuus) { osio.hidden = true; return; }
    osio.hidden = false;
    const { lokero, ajat } = d.aktiivisuus;
    const alku = Math.floor(d.alku / lokero) * lokero;
    const n = Math.ceil((d.nyt - alku) / lokero);
    const maarat = new Array(n).fill(0);
    ajat.forEach(t => { const i = Math.floor((t - alku) / lokero); if (i >= 0 && i < n) maarat[i]++; });
    const jakso = { '1h': 'tunnin', '6h': '6 tunnin', '24h': 'vuorokauden', '7d': 'viikon' }[d.alue];
    document.getElementById('aktiivisuus-teksti').textContent =
      `Liike havaittu ${ajat.length} kertaa viimeisen ${jakso} aikana.`;
    if (!window.Chart) return;
    const ctx = document.getElementById('aktiivisuus').getContext('2d');
    this.kaaviot.push(new Chart(ctx, {
      type: 'bar',
      data: { datasets: [{
        data: maarat.map((m, i) => ({ x: (alku + i * lokero + lokero / 2) * 1000, y: m })),
        backgroundColor: PUNAINEN, borderRadius: 2, barPercentage: .8, categoryPercentage: 1,
      }] },
      options: {
        responsive: true, maintainAspectRatio: false, animation: animoi ? { duration: 400 } : false,
        plugins: { legend: { display: false }, tooltip: {
          backgroundColor: '#000', borderColor: PUNAINEN, borderWidth: 1, displayColors: false,
          callbacks: { title: it => Apu.kello(it[0].parsed.x / 1000), label: it => `${it.parsed.y} kertaa` } } },
        scales: {
          x: this.aikaAkseli(d),
          y: { beginAtZero: true, grid: { color: 'rgba(255,255,255,.06)' }, border: { display: false },
               ticks: { precision: 0, maxTicksLimit: 4 } },
        },
      },
    }));
  },

  piirraTapahtumat(d) {
    const osio = document.getElementById('tapahtumat-osio');
    if (!d.tapahtumat.length) { osio.hidden = true; return; }
    osio.hidden = false;
    document.getElementById('tapahtumat').innerHTML = d.tapahtumat.slice(0, 60).map(t => `
      <li class="taso-${t.taso}">
        <span class="t-aika">${Apu.kello(t.ts)}</span>
        <span class="t-piste"></span>
        <span class="t-teksti">${Apu.esc(t.kentta)}: <b>${Apu.esc(t.arvo)}</b></span>
      </li>`).join('');
  },

  piirraTekninen(d) {
    const l = d.laite;
    const rivit = [
      ['DevEUI', l.deveui.toUpperCase().match(/.{2}/g).join(':')],
      ['Viimeisin viesti', Apu.kello(l.viimeksi)],
      ['Signaali (RSSI)', l.rssi != null ? `${l.rssi} dBm` : '–'],
      ['SNR', l.snr != null ? `${Apu.luku(l.snr, 1)} dB` : '–'],
      ['Viestejä yhteensä', l.viesteja],
      ['Mittauksia valitulla välillä', d.mittauksia],
    ];
    document.getElementById('tekninen').innerHTML = rivit.map(([a, b]) => `<dt>${a}</dt><dd>${Apu.esc(b)}</dd>`).join('');
  },
};
