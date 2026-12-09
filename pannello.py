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

Path(__file__).with_name("pannello.js").write_text(codice + RITOCCO + PREFERITI)
print("pannello.js scritto")
