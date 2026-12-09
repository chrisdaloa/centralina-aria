#pragma once
// Funzioni di supporto del firmware di rete: medie dell'intervallo, corpo JSON dell'invio
// (formato versione 1 di docs/piano-rete.md) e controllo dell'indirizzo di raccolta.
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <string>
#include <esp_http_server.h>
#include "esphome/core/helpers.h"
#include "esphome/core/log.h"

namespace rete {

struct Media {
  double somma = 0;
  uint32_t n = 0;
  void aggiungi(float x) {
    if (std::isnan(x) || std::isinf(x)) return;
    somma += x;
    n++;
  }
  bool valida() const { return n > 0; }
  float media() const { return static_cast<float>(somma / n); }
  void azzera() {
    somma = 0;
    n = 0;
  }
};

// Misure dell'intervallo in corso (le medie si azzerano a ogni invio)
inline Media pm1, pm25, pm25_cf1, pm10, temperatura, umidita, pressione, voc, nox;
// C'è stato un picco nell'intervallo, e il testo dell'ultimo
inline bool picco = false;
inline std::string sorgente = "Nessun picco";
// Corpo dell'invio pronto da spedire (vuoto: niente da inviare)
inline std::string corpo;
// Intestazione Authorization dell'invio
inline std::string autorizzazione;

inline void azzera() {
  for (Media *m : {&pm1, &pm25, &pm25_cf1, &pm10, &temperatura, &umidita, &pressione, &voc, &nox}) m->azzera();
  picco = false;
  sorgente = "Nessun picco";
}

// Con solo_ascii si scartano anche i byte oltre 0x7f; senza, il testo UTF-8 (come "umidità") passa intatto
inline std::string escape(const std::string &testo, bool solo_ascii = true) {
  std::string fuori;
  for (char c : testo) {
    if (c == '"' || c == '\\') {
      fuori += '\\';
      fuori += c;
    } else if (static_cast<unsigned char>(c) >= 0x20 && static_cast<unsigned char>(c) != 0x7f &&
               (!solo_ascii || static_cast<unsigned char>(c) < 0x7f)) {
      fuori += c;
    }  // gli altri caratteri si scartano: il server accetta solo testo stampabile
  }
  return fuori;
}

inline void misura(std::string &fuori, bool &primo, const char *nome, const Media &m) {
  if (!m.valida()) return;
  char buf[48];
  snprintf(buf, sizeof buf, "%s\"%s\":%.2f", primo ? "" : ",", nome, m.media());
  fuori += buf;
  primo = false;
}

// Costruisce il corpo dell'invio e azzera le medie. Stringa vuota se non c'è nessuna misura.
inline std::string costruisci(const std::string &firmware, const std::string &device, uint32_t uptime_s,
                              float segnale_wifi, uint32_t memoria_libera, const std::string &motivo_riavvio) {
  std::string m;
  bool primo = true;
  misura(m, primo, "pm1_0", pm1);
  misura(m, primo, "pm2_5", pm25);
  misura(m, primo, "pm2_5_cf1", pm25_cf1);
  misura(m, primo, "pm10", pm10);
  misura(m, primo, "temperatura", temperatura);
  misura(m, primo, "umidita", umidita);
  misura(m, primo, "pressione", pressione);
  misura(m, primo, "voc_index", voc);
  misura(m, primo, "nox_index", nox);
  if (primo) {
    azzera();
    return "";
  }
  std::string s = "{\"schema\":1,\"device\":\"" + escape(device) + "\",\"firmware\":\"" + escape(firmware) +
                  "\",\"misure\":{" + m + "},\"picco\":" + (picco ? "true" : "false") + ",\"sorgente\":\"" +
                  escape(sorgente, false) + "\",\"diagnostica\":{";
  char buf[64];
  snprintf(buf, sizeof buf, "\"uptime_s\":%u,\"memoria_libera\":%u", (unsigned) uptime_s, (unsigned) memoria_libera);
  s += buf;
  if (!std::isnan(segnale_wifi)) {
    snprintf(buf, sizeof buf, ",\"segnale_wifi\":%d", (int) std::lround(segnale_wifi));
    s += buf;
  }
  std::string motivo = escape(motivo_riavvio);
  if (!motivo.empty()) s += ",\"motivo_riavvio\":\"" + motivo.substr(0, 60) + "\"";
  s += "}}";
  azzera();
  return s;
}

// Un nuovo indirizzo di raccolta vale solo se è HTTPS e sotto il dominio della piattaforma:
// un server compromesso non può portare la centralina (e il suo token) altrove.
inline bool indirizzo_ammesso(const std::string &url) {
  static const std::string https = "https://";
  if (url.size() > 128 || url.compare(0, https.size(), https) != 0) return false;
  for (char c : url)
    if (c <= 0x20 || c >= 0x7f) return false;
  size_t fine = url.find_first_of("/?#", https.size());
  std::string autorita = url.substr(https.size(), fine == std::string::npos ? std::string::npos : fine - https.size());
  if (autorita.find_first_of("@:\\") != std::string::npos) return false;  // niente utente, porta o barre
  for (char &c : autorita) c = std::tolower(static_cast<unsigned char>(c));
  static const std::string dominio = "1612.it";
  if (autorita == dominio) return true;
  return autorita.size() > dominio.size() + 1 &&
         autorita.compare(autorita.size() - dominio.size() - 1, std::string::npos, "." + dominio) == 0;
}

// Cerca "endpoint" in una risposta come {"ok":true,"endpoint":"https://..."}; vuoto se manca
inline std::string trova_endpoint(const std::string &risposta) {
  size_t k = risposta.find("\"endpoint\"");
  if (k == std::string::npos) return "";
  size_t inizio = risposta.find('"', risposta.find(':', k + 10) + 1);
  if (inizio == std::string::npos) return "";
  size_t fine = risposta.find('"', inizio + 1);
  if (fine == std::string::npos) return "";
  std::string valore = risposta.substr(inizio + 1, fine - inizio - 1);
  return valore.find('\\') == std::string::npos ? valore : "";
}

}  // namespace rete

// Verificare la firma di un aggiornamento dentro il server web richiede più dei circa 4 KB di stack
// fissati da ESPHome: senza questo la scheda va in "stack overflow in task httpd" alla fine del caricamento.
// Funziona insieme a -Wl,--wrap=httpd_start in air-control-rete.yaml.
extern "C" esp_err_t __real_httpd_start(httpd_handle_t *handle, const httpd_config_t *config);
extern "C" esp_err_t __wrap_httpd_start(httpd_handle_t *handle, const httpd_config_t *config) {
  httpd_config_t c = *config;
  if (c.stack_size < 8192) c.stack_size = 8192;
  ESP_LOGI("rete", "Stack del server web: %u byte", (unsigned) c.stack_size);
  return __real_httpd_start(handle, &c);
}
