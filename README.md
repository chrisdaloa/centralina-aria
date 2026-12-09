# airdata.centralina

Software della centralina per la qualità dell'aria della rete **Aria Libera**
(<https://airdata.1612.it>): ESP32-WROOM-32 con sensori PMS5003, SGP41 e BME280.

Per usarla non serve compilare niente: si installa dal browser su
<https://airdata.1612.it/installa>.

È uno strumento di monitoraggio, **non** un rilevatore di fumo o di incendio.

## Compilare da sé

Serve [ESPHome](https://esphome.io) 2026.9.1 e una chiave per firmare il firmware, che
**non** è in questo repository:

    openssl genrsa -out firma.pem 3072
    esphome compile air-control-rete.yaml

Una scheda accetta aggiornamenti via rete solo se firmati con la chiave del firmware che ha
già: dopo aver installato la tua versione, quella ufficiale va rimessa con il cavo USB.

`pannello.js` si rigenera con `pannello.py` (istruzioni nel file).

## Licenza

GPL versione 3: vedi `LICENSE`.
