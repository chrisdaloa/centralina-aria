"""Genera pannello.js: il pannello web v3 di ESPHome più il nostro ritocco per centrarlo.

Da rieseguire dopo ogni aggiornamento di ESPHome, con il suo Python:
    ~/.local/share/pipx/venvs/esphome/bin/python pannello.py
Serve perché con `local: true` ESPHome ignora le personalizzazioni.
"""
import gzip
import re
from pathlib import Path

import esphome

sorgente = Path(esphome.__file__).parent / "components/web_server/server_index_v3.h"
dati = re.search(r"INDEX_GZ\[\][^{]*\{(.*?)\};", sorgente.read_text(), re.S).group(1)
pagina = gzip.decompress(bytes(int(x, 16) for x in re.findall(r"0x[0-9a-fA-F]{2}", dati))).decode()
[codice] = re.findall(r"<script type=module crossorigin>(.*?)</script>", pagina, re.S)

# Su computer: colonna unica al centro. Su telefono: i campi restano dentro lo schermo.
# I selettori hanno anche il nome dell'elemento per prevalere su quelli di ESPHome.
RITOCCO = """
;customElements.whenDefined("esp-app").then(async () => {
  const app = document.querySelector("esp-app");
  await app.updateComplete;
  const aggiungi = (radice, css) => {
    const stile = document.createElement("style");
    stile.textContent = css;
    radice.appendChild(stile);
  };
  aggiungi(app.shadowRoot, "@media (width>1024px){main.flex-grid-half{grid-template-columns:minmax(0,700px);justify-content:center}}");
  // Modulo per caricare il firmware: il pulsante va a capo invece di uscire dallo schermo
  aggiungi(app.shadowRoot, "@media (width<=600px){form.tab-container{display:flex;flex-wrap:wrap;gap:8px;padding:8px}form.tab-container input[type=file]{min-width:0;max-width:100%}}");
  await customElements.whenDefined("esp-entity-table");
  const tabella = app.shadowRoot.querySelector("esp-entity-table");
  await tabella.updateComplete;
  aggiungi(tabella.shadowRoot, `@media (width<=600px){
    div.entity-row>:nth-child(2){min-width:0;flex:1 1 45%;margin-left:4px;white-space:normal}
    div.entity-row>:nth-child(3){min-width:0;flex:1 1 55%;margin-left:4px;flex-wrap:wrap}
    div.entity-row>:nth-child(3)>*{min-width:0;max-width:100%}
    div.entity-row input[type=text],div.entity-row input[type=password]{width:100%;min-width:0;box-sizing:border-box}
    div.entity-row input[type=range]{min-width:0;max-width:100%}
  }`);
});
"""

# In cima al pannello: il nome, che resta uguale anche se il router cambia l'IP, e l'IP
# per i dispositivi che non riconoscono i nomi ".local" (per esempio alcuni telefoni).
# Il codice della scheda si legge dal titolo ("Centralina aria 09c5a8").
PREFERITI = """
;(() => {
  const attesa = setInterval(() => {
    const codice = document.title.match(/ ([0-9a-f]{6})$/)?.[1];
    if (!codice) return;
    clearInterval(attesa);
    const riga = document.createElement("p");
    riga.style.cssText = "font-family:system-ui,sans-serif;max-width:700px;margin:8px auto;padding:10px 14px;border:2px solid #03a9f4;border-radius:10px;text-align:center;overflow-wrap:anywhere";
    const link = (indirizzo) => {
      const a = document.createElement("a");
      a.href = a.textContent = indirizzo;
      a.style.cssText = "color:#03a9f4;font-weight:bold";
      return a;
    };
    riga.append("Per tornare qui, salva nei preferiti: ", link(`http://centralina-aria-${codice}.local`));
    document.body.prepend(riga);
    // L'IP arriva dalla scheda: finché non c'è si riprova
    const numero = setInterval(async () => {
      const risposta = await fetch("/text_sensor/Indirizzo%20IP").catch(() => null);
      const ip = risposta?.ok ? (await risposta.json()).value : "";
      if (!/^[0-9.]+$/.test(ip) || ip === "0.0.0.0") return;
      clearInterval(numero);
      const seconda = document.createElement("span");
      seconda.style.cssText = "display:block;margin-top:6px";
      seconda.append("Se il nome non si apre, usa: ", link(`http://${ip}`));
      riga.append(seconda);
    }, 2000);
  }, 500);
})();
"""

# Se la centralina non è collegata al sito, il pannello lo dice e porta alla registrazione.
COLLEGAMENTO = """
;(() => {
  const riquadro = document.createElement("div");
  riquadro.style.cssText = "display:none;font-family:system-ui,sans-serif;max-width:700px;margin:8px auto;padding:12px 14px;border:2px solid #03a9f4;border-radius:10px;text-align:center";
  const testo = document.createElement("p");
  testo.style.cssText = "margin:0 0 8px";
  const link = document.createElement("a");
  link.style.cssText = "display:inline-block;padding:8px 24px;border-radius:8px;background:#03a9f4;color:#000;font-weight:bold;text-decoration:none";
  riquadro.append(testo, link);
  document.body.prepend(riquadro);
  const leggi = async (percorso) => {
    const risposta = await fetch(percorso).catch(() => null);
    return risposta?.ok ? (await risposta.json()).value : null;
  };
  const controlla = async () => {
    const esito = await leggi("/text_sensor/Ultimo%20invio");
    if (esito === "Token non impostato") {
      testo.textContent = "Questa centralina non è ancora collegata al sito. Per comparire sulla mappa, registrala sul sito: quando ricevi il codice, premi Sblocca modifiche in basso e incollalo in Token di raccolta.";
      link.textContent = "Registra la centralina";
    } else if (esito === "Token non valido o stazione sospesa") {
      testo.textContent = "Il sito non accetta il codice di questa centralina. Controlla di averlo incollato per intero; se non basta, scrivici.";
      link.textContent = "Apri il sito";
    } else {
      riquadro.style.display = "none";
      return;
    }
    // Il sito è quello dell'indirizzo di raccolta, così vale anche per un servizio diverso dal nostro
    let sito = "https://arialibera.1612.it";
    try { sito = new URL(await leggi("/text/Indirizzo%20di%20raccolta")).origin; } catch (e) {}
    // L'iscrizione si apre solo da qui: il sito riceve il MAC, così sa da quale scheda arriva la richiesta
    const mac = (await leggi("/text_sensor/Indirizzo%20MAC")) || "";
    link.href = sito + (esito === "Token non impostato" ? "/iscrizione?scheda=" + encodeURIComponent(mac) : "/");
    link.target = "_blank";
    link.rel = "noopener";
    riquadro.style.display = "block";
  };
  setTimeout(controlla, 3000);
  setInterval(controlla, 30000);
})();
"""

# ESPHome scrive solo "UPDATE AVAILABLE": qui diciamo quale versione c'è e diamo il pulsante.
AGGIORNAMENTO = """
;(() => {
  const riquadro = document.createElement("div");
  riquadro.style.cssText = "display:none;position:sticky;top:8px;z-index:50;background:#1b1b1b;box-shadow:0 2px 12px #000a;font-family:system-ui,sans-serif;max-width:700px;margin:8px auto;padding:12px 14px;border:2px solid #ff9800;border-radius:10px;text-align:center";
  const testo = document.createElement("p");
  testo.style.cssText = "margin:0 0 8px";
  const pulsante = document.createElement("button");
  pulsante.textContent = "Aggiorna";
  pulsante.style.cssText = "font:inherit;font-weight:bold;padding:8px 24px;border:0;border-radius:8px;background:#ff9800;color:#000;cursor:pointer";
  // Barra che scorre: la scheda, mentre si aggiorna, non può dire a che punto è
  const barra = document.createElement("div");
  barra.style.cssText = "display:none;height:10px;margin:4px 0 8px;border-radius:5px;overflow:hidden;background:#8884";
  const tratto = document.createElement("div");
  tratto.style.cssText = "width:35%;height:100%;border-radius:5px;background:#ff9800";
  barra.append(tratto);
  tratto.animate([{transform: "translateX(-100%)"}, {transform: "translateX(290%)"}], {duration: 1400, iterations: Infinity});
  const tempo = document.createElement("p");
  tempo.style.cssText = "margin:0;font-size:.9em";
  let orologio = 0;
  const ferma = () => {
    clearInterval(orologio);
    barra.style.display = "none";
    tempo.textContent = "";
  };
  riquadro.append(testo, barra, tempo, pulsante);
  document.body.prepend(riquadro);
  let attesa = "";  // versione che si sta installando
  let avvisoFino = 0;  // finché non scade, il riquadro mostra la risposta a "Cerca aggiornamenti"
  let inizio = 0;
  pulsante.onclick = async () => {
    const stato = await leggi();
    if (!stato) return;
    attesa = stato.value;
    inizio = Date.now();
    pulsante.style.display = "none";
    barra.style.display = "block";
    const conta = () => tempo.textContent = `In corso da ${Math.round((Date.now() - inizio) / 1000)} secondi`;
    conta();
    orologio = setInterval(conta, 1000);
    testo.textContent = `Aggiornamento alla versione ${attesa} in corso. Non togliere la corrente: servono 1 o 2 minuti.`;
    fetch("/update/Firmware/install", {method: "POST"}).catch(() => {});
  };
  const leggi = async () => {
    const risposta = await fetch("/update/Firmware?detail=all").catch(() => null);
    return risposta?.ok ? risposta.json() : null;
  };
  const controlla = async () => {
    const stato = await leggi().catch(() => null);
    if (attesa) {
      if (stato?.current_version === attesa) {
        ferma();
        testo.textContent = `Fatto: ora è installata la versione ${attesa}. Ricarico la pagina.`;
        setTimeout(() => location.reload(), 3000);
        return;
      }
      if (Date.now() - inizio > 240000) {
        ferma();
        testo.textContent = "L'aggiornamento non è riuscito. Ricarica la pagina e riprova.";
        return;
      }
    } else if (stato && Date.now() > avvisoFino) {
      const nuovo = stato.state === "UPDATE AVAILABLE";
      riquadro.style.display = nuovo ? "block" : "none";
      if (nuovo) testo.textContent = `È disponibile la versione ${stato.value} (installata: ${stato.current_version}).`;
    }
    setTimeout(controlla, 5000);
  };
  controlla();

  // Risposta visibile al pulsante "Cerca aggiornamenti", che da solo non mostra niente
  customElements.whenDefined("esp-app").then(async () => {
    const app = document.querySelector("esp-app");
    await app.updateComplete;
    await customElements.whenDefined("esp-entity-table");
    const tabella = app.shadowRoot.querySelector("esp-entity-table");
    await tabella.updateComplete;
    tabella.shadowRoot.addEventListener("click", async (evento) => {
      const riga = evento.composedPath().find((e) => e.classList?.contains("entity-row"));
      if (riga?.children[1]?.textContent.trim() !== "Cerca aggiornamenti" || attesa) return;
      avvisoFino = Date.now() + 60000;
      pulsante.style.display = "none";
      riquadro.style.display = "block";
      testo.textContent = "Cerco aggiornamenti…";
      await new Promise((ok) => setTimeout(ok, 8000));
      const stato = await leggi().catch(() => null);
      if (stato?.state === "UPDATE AVAILABLE") {
        avvisoFino = 0;
        pulsante.style.display = "";
        testo.textContent = `È disponibile la versione ${stato.value} (installata: ${stato.current_version}).`;
      } else if (stato?.state === "NO UPDATE") {
        testo.textContent = `Nessun aggiornamento: la versione ${stato.current_version} è l'ultima.`;
        avvisoFino = Date.now() + 8000;
      } else {
        testo.textContent = "Non riesco a controllare gli aggiornamenti: riprova tra poco.";
        avvisoFino = Date.now() + 8000;
      }
    }, true);
  });
})();
"""

# Lucchetto contro le modifiche per sbaglio: i campi si leggono ma non si toccano finché non si
# conferma lo sblocco. Non è una protezione da altri: per quella c'è la password del pannello.
LUCCHETTO = """
;customElements.whenDefined("esp-app").then(async () => {
  const app = document.querySelector("esp-app");
  await app.updateComplete;
  await customElements.whenDefined("esp-entity-table");
  const tabella = app.shadowRoot.querySelector("esp-entity-table");
  await tabella.updateComplete;
  const sempre = ["Cerca aggiornamenti"];  // comandi che non cambiano impostazioni
  let bloccato = true;
  let scadenza = 0;
  const applica = () => {
    const registro = app.shadowRoot.querySelector("esp-log");  // il registro tecnico si vede solo a modifiche sbloccate
    if (registro) registro.style.display = bloccato ? "none" : "";
    for (const riga of tabella.shadowRoot.querySelectorAll("div.entity-row")) {
      const [, nome, comando] = riga.children;
      if (!comando?.querySelector("input,button,select,textarea")) continue;
      const fermo = bloccato && !sempre.includes(nome.textContent.trim());
      comando.inert = fermo;
      comando.style.opacity = fermo ? ".45" : "";
    }
  };
  new MutationObserver(applica).observe(tabella.shadowRoot, {childList: true, subtree: true});

  const barra = document.createElement("div");
  barra.style.cssText = "position:fixed;z-index:10;left:8px;right:8px;bottom:8px;max-width:700px;margin:0 auto;padding:10px 14px;border:2px solid #03a9f4;border-radius:10px;background:#fff;color:#111;font-family:system-ui,sans-serif;text-align:center;box-shadow:0 4px 20px #0006";
  document.body.append(barra);
  document.body.style.paddingBottom = "110px";
  const mostra = (testo, ...pulsanti) => {
    const riga = document.createElement("div");
    riga.style.cssText = "margin-bottom:8px";
    riga.textContent = testo;
    barra.replaceChildren(riga, ...pulsanti.map(([nome, azione]) => {
      const p = document.createElement("button");
      p.textContent = nome;
      p.style.cssText = "font:inherit;font-weight:bold;margin:0 4px;padding:6px 18px;border:2px solid #0277bd;border-radius:8px;background:#fff;color:#0277bd;cursor:pointer";
      p.onclick = azione;
      return p;
    }));
  };
  const blocca = () => {
    bloccato = true;
    applica();
    mostra("\\u{1F512} Impostazioni bloccate", ["Sblocca modifiche", chiedi]);
  };
  const chiedi = () => mostra(
    "Attenzione: cambiare le impostazioni può falsare gli avvisi o fermare l'invio dei dati. Sbloccare?",
    ["Annulla", blocca], ["Sì, sblocca", sblocca]);
  const sblocca = () => {
    bloccato = false;
    scadenza = Date.now() + 300000;
    applica();
    mostra("\\u{1F513} Modifiche sbloccate: si richiudono dopo 5 minuti di inattività", ["Blocca", blocca]);
  };
  for (const evento of ["pointerdown", "keydown"]) {
    addEventListener(evento, () => { scadenza = Date.now() + 300000; }, true);
  }
  setInterval(() => { if (!bloccato && Date.now() > scadenza) blocca(); }, 5000);
  blocca();
});
"""

Path(__file__).with_name("pannello.js").write_text(codice + RITOCCO + PREFERITI + COLLEGAMENTO + AGGIORNAMENTO + LUCCHETTO)
print("pannello.js scritto")
