<p align="center">
  <img src="docs/images/icon.png" alt="ARPAe Emilia-Romagna Meteo" width="110">
</p>

<h1 align="center">ARPAe Emilia-Romagna Meteo</h1>

<p align="center">
  <strong>Meteo, previsioni, allerte Protezione Civile ER, radar, qualità dell'aria,<br>
  blocco traffico, idrometria fiumi, pollini, UV e mare per Home Assistant.</strong>
</p>

<p align="center">
  <a href="https://github.com/stardev-lab/ha-arpae/releases/latest"><img alt="Release" src="https://img.shields.io/github/v/release/stardev-lab/ha-arpae?label=Release&color=007A87"></a>
  <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=stardev-lab&repository=ha-arpae&category=integration"><img alt="HACS Default" src="https://img.shields.io/badge/HACS-Default-41BDF5?logo=homeassistantcommunitystore&logoColor=fff"></a>
  <a href="https://www.home-assistant.io/"><img alt="Home Assistant 2025.1+" src="https://img.shields.io/badge/Home_Assistant-2025.1%2B-18BCF2?logo=homeassistant&logoColor=fff"></a>
  <a href="LICENSE"><img alt="MIT License" src="https://img.shields.io/badge/License-MIT-5CB85C"></a>
</p>

---

Integrazione personalizzata per **[Home Assistant](https://www.home-assistant.io/)** che collega direttamente le API pubbliche Open Data di **ARPAe Emilia-Romagna** e di **Allerta Meteo ER**, senza chiavi API né account richiesti.

> **Disclaimer:** Questo è un progetto comunitario **non ufficiale** e non affiliato ad ARPAe Emilia-Romagna o alla Regione Emilia-Romagna. Tutti i dati provengono esclusivamente dagli endpoint pubblici Open Data di `apps.arpae.it` e `allertameteo.regione.emilia-romagna.it`.

## Funzionalità principali

- **Stazioni meteo real-time (257 stazioni meteo attive)**: temperatura, temperatura percepita (`humidex`/`windchill`), punto di rugiada, umidità, pressione atmosferica, velocità e direzione vento, precipitazioni 1h e radiazione solare. I sensori fisici disponibili su ciascuna stazione sono indicati direttamente nel selettore (vedi anche la **[tabella completa delle stazioni per provincia](docs/STAZIONI.md)**).
- **Neve / Nivometri Appennino (opzionale)**: modulo indipendente per monitorare l'altezza neve in tempo reale dai nivometri montani dell'Appennino emiliano-romagnolo, separato dalla stazione meteo di casa.
- **Entità `weather` standard (7 giorni)**: condizioni attuali dalla stazione più vicina (con override pioggia live) + previsioni giornaliere 7 giorni (4 giorni dettagliati + 3 giorni di tendenza ARPAe), compatibile con tutte le card meteo di Home Assistant.
- **Previsioni orarie opzionali ICON-2I**: attivabili dalle opzioni per avere anche le previsioni orarie puntuali sul singolo comune basate sul modello numerico ufficiale **ARPAe / ItaliaMeteo ICON-2I** (via Open-Meteo).
- **Allerte Meteo Protezione Civile ER**: stato per singola sottozona (`A1..H2`), livello per ogni rischio (idraulica, idrogeologica, temporali, vento, neve, ghiaccio, temperature estreme, stato mare, mareggiate) + `binary_sensor` per automazioni.
- **Radar precipitazioni live (`image`)**: overlay radar live compositato automaticamente su mappa Emilia-Romagna (Web Mercator `549×427`) con confini provinciali, capoluoghi e pin rosso sulla tua posizione.
- **Qualità dell'aria & "Liberiamo l'Aria"**: PM10, PM2.5, NO₂, O₃, SO₂, CO, Benzene, giorni di superamento, `binary_sensor` soglie UE e **semaforo limitazioni traffico** provinciale (`verde`/`giallo`/`rosso`).
- **Idrometria / Livello Fiumi (267 stazioni)**: livello acqua live, trend (`rising`/`falling`/`steady`), soglie 1/2/3 e `binary_sensor` di superamento soglia.
- **Pollini e spore allergeniche (14 stazioni)**: livello dominante, specie principali (`Graminacee`, `Alternaria`, `Ambrosia`) e commento settimanale.
- **UV & Onde di calore**: mappa previsione UV (`image`) e indice estivo di disagio bioclimatico Thom.
- **Moduli costieri / Mare (opzionali)**: boa marina (onde e temperatura mare), mareogrammi (livello marea) e qualità acque di balneazione con `binary_sensor` divieto di balneazione.
- **Dispositivi separati per tipologia**: nella pagina dell'integrazione ogni modulo attivo ha il proprio dispositivo (`Meteo`, `Allerte ER`, `Qualità dell'Aria`, `Idrometria`, `Pollini`, `UV e Calore`, `Mare e Balneazione`).
- **Card Lovelace integrata**: registrata automaticamente all'avvio di Home Assistant con editor visuale e selettore entità nativo.

---

## Installazione tramite HACS (consigliata)

**ARPAe Emilia-Romagna Meteo** è disponibile nel catalogo ufficiale di **HACS**:

[![Apri in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=stardev-lab&repository=ha-arpae&category=integration)

1. Apri **HACS** in Home Assistant e cerca **ARPAe Emilia-Romagna Meteo** (oppure clicca il pulsante sopra).
2. Clicca **Scarica** e **riavvia Home Assistant**.
3. Vai in **Impostazioni → Dispositivi e servizi → Aggiungi integrazione** e cerca **ARPAe Emilia-Romagna Meteo**.

## Installazione manuale

1. Copia la cartella `custom_components/arpae_meteo` dentro `config/custom_components/` del tuo Home Assistant.
2. Riavvia Home Assistant e aggiungi l'integrazione da **Impostazioni → Dispositivi e servizi**.

---

## Card Lovelace integrata

La card `custom:arpae-meteo-card` è registrata automaticamente (dopo l'installazione fai un ricaricamento forzato `Ctrl + F5` del browser):

```yaml
type: custom:arpae-meteo-card
entity: weather.arpae_bologna_meteo
show_alerts: true
show_details: true
show_forecast: true
show_air_quality: true
show_hydro: true
show_pollen: true
show_coastal: false
show_radar: true
show_bulletin: false
```

---

## Sviluppo e Test

```bash
# Test unitari offline
python -m unittest discover -s tests -p "test_*.py" -v

# Verifica sintassi card Lovelace
node --check custom_components/arpae_meteo/frontend/arpae-meteo-card.js

# Test live contro le API reali di ARPAe e Allerta Meteo ER
python tests/test_live_api.py
```

## Crediti e Licenza

- Dati ambientali e meteorologici: **ARPAe Emilia-Romagna** (`apps.arpae.it`) e **Regione Emilia-Romagna — Allerta Meteo** (`allertameteo.regione.emilia-romagna.it`).
- Ispirato all'architettura di [ha-arpav-meteo](https://github.com/fabioscarparo/ha-arpav-meteo).
- Rilasciato sotto licenza [MIT](LICENSE).
