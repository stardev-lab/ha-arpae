# Changelog

Tutte le modifiche rilevanti a **ARPAe Emilia-Romagna Meteo** sono documentate in questo file.
Il formato segue [Keep a Changelog](https://keepachangelog.com/it/1.1.0/) e il progetto adotta il [Semantic Versioning](https://semver.org/).

## [0.3.1] - 2026-12-18

### Aggiunto e Migliorato
- **Badge parametri nei selettori Qualità dell'Aria e Pollini**: i menu a tendina in configurazione e nelle Opzioni (`⚙️`) mostrano ora i parametri misurati da ciascuna centralina QA (`PM10, PM2.5, NO2, O3, SO2, CO, Benzene`) e i principali allergeni monitorati da ciascuna stazione pollini (`Gram, Alt, Amb, Bet, Cup, Urt, Ole`).
- **Tabella [docs/STAZIONI.md](docs/STAZIONI.md) estesa**: aggiunte le tabelle complete per tutte le **centraline Qualità dell'Aria** (raggruppate per provincia) e le **14 stazioni Pollini e Spore**.
- **Aggiornamento automatico settimanale su GitHub**: aggiunta la GitHub Action `.github/workflows/update-stations-doc.yml` che rigenera `docs/STAZIONI.md` ogni lunedì e committa automaticamente solo se ci sono variazioni reali nella rete ARPAe.

## [0.3.0] - 2026-12-18

### Aggiunto
- **Nuovo modulo opzionale `Neve / Nivometri Appennino` (`enable_snow`)**: dispositivo dedicato (`ARPAe <Località> — Neve`) indipendente dalla stazione meteo di casa, collegato in tempo reale ai 17 nivometri montani ARPAe (`Altezza neve {station}` in `cm`, aggiornato ogni 30 minuti).
- **Selettore stazioni meteo parlante**: il menu a tendina filtra ora solo le 257 vere stazioni meteo (escludendo i 359 idrometri/pluviometri puri) e mostra accanto a ogni stazione i sensori fisici realmente presenti (`Temp, Umid, Piog, Vento, Press, Sol`) prima della conferma.
- **Tabella pubblica delle stazioni ([docs/STAZIONI.md](docs/STAZIONI.md))**: elenco completo delle 257 stazioni meteo divise per provincia con i relativi sensori fisici + tabella dei 17 nivometri dell'Appennino, rigenerabile con `scripts/generate_stations_doc.py`.

### Corretto
- **Pressione atmosferica e Radiazione solare**: corrette le chiavi di lettura in `api.py` (`pressione_atmosferica` su 29 stazioni e `radiazione_media_oraria_alto` su 14 stazioni), risolvendo i valori `Sconosciuto` su tutte le stazioni che misurano questi parametri.

## [0.2.2] - 2026-12-14

### Corretto
- **Privacy nei log e nella diagnostica**: rimosse le query string (es. coordinate `latitude`/`longitude` di Open-Meteo ICON-2I) dagli URL e dai messaggi di eccezione in `api.py` (`_get_json` e `_get_bytes`), così che non compaiano mai né nei log di Home Assistant né in `last_errors` della diagnostica.

## [0.2.1] - 2026-12-14

### Corretto (HACS Default Review)
- **Sicurezza HTML nella Lovelace card**: escaping completo di tutti i valori interpolati (titoli, stazioni, allerte, pollini, bollettino, URL radar e colori) in `arpae-meteo-card.js`.
- **Ricerca entità indipendente dalla lingua nella card**: sostituito il matching su suffissi inglesi con lookup tramite `hass.entities` e `hass.devices` su `platform`, `translation_key` e dispositivo — ora tutte le sezioni funzionano in italiano, inglese e anche su entità rinominate.
- **Sensori di sicurezza (`alerts` e `hydro`) affidabili**: `parse_alerts` e `parse_hydro_reading` restituiscono `None` (`unknown`) quando mancano zona, letture o soglie; `async_get_hydro` non sopprime più gli errori HTTP; dopo fallimenti consecutivi il coordinator svuota il dato stantio e rende le entità del modulo `unavailable`.
- **Privacy nella diagnostica**: redazione di `latitude`, `longitude`, `location_name` e `title` tramite `async_redact_data` in `diagnostics.py`.
- **Licenza**: aggiunta la riga di copyright di `ha-arpav-meteo` (MIT) in `LICENSE`.

## [0.2.0] - 2026-12-04

### Aggiunto e Migliorato
- **Link `Visita` contestuali su ogni dispositivo**: il pulsante *Visita* di ciascun servizio apre ora la pagina dedicata su ARPAe / Allerta Meteo ER (Allerte e bollettini, Livello idrometrico, Dati stazioni meteo, Qualità dell'aria, Pollini, UV/Meteo, Balneazione).
- **Nomi dinamici per i sensori di Idrometria**: i 3 sensori del dispositivo Idrometria includono ora il nome della stazione selezionata (es. *Livello fiume Modena Naviglio*, *Soglia fiume Modena Naviglio superata*, *Stato allerta Modena Naviglio*) mantenendo invariati gli `unique_id`.
- **Mappa previsione UV migliorata**: sovrapposizione automatica dei confini delle 9 province dell'Emilia-Romagna, sigle dei capoluoghi (`PC..RN`) ad alto contrasto e pin rosso/bianco sulle coordinate GPS dell'istanza Home Assistant.

## [0.1.2] - 2026-12-01

### Corretto e Migliorato
- **Slider intervallo di aggiornamento**: sostituito con `NumberSelector` nativo di Home Assistant, ora mostra il valore numerico attuale e l'unità `min`.
- **Centraline Qualità Aria fuori provincia**: la ricerca nei bollettini QA ora scansiona tutte le 9 province, permettendo di scegliere centraline vicine anche oltre il confine provinciale.
- **Solo stazioni meteo attive**: il selettore stazioni meteo filtra ora le 615 stazioni realmente attive in `meteo_osservati`.
- **Chiarezza Options Flow**: aggiunta l'indicazione esplicita passo `1/2` → `2/2` nelle traduzioni IT/EN.

## [0.1.1] - 2026-12-01

### Migliorato
- **Stazione di riferimento visibile su ogni servizio**: nella pagina dell'integrazione in Home Assistant il sottotitolo di ciascun dispositivo mostra ora la stazione o sottozona selezionata (es. `Stazione: Modena Urbana`, `Centralina: Giardini`, `Sottozona F1 - Pianura modenese (MO)`), mantenendo invariati tutti gli `entity_id`.
- **Riconfigurazione stazioni nelle Opzioni (⚙️)**: l'Options Flow ora include un secondo passaggio che consente di visualizzare e modificare in qualsiasi momento le stazioni ARPAe selezionate senza dover rimuovere l'integrazione.

## [0.1.0] - 2026-12-01

### Aggiunto
- Prima release completa dell'integrazione **ARPAe Emilia-Romagna Meteo** (`arpae_meteo`) per Home Assistant (2025.1+).
- **Config Flow in 2 passaggi** con rilevamento automatico della provincia, sottozona allerta (`A1..H2`) e stazioni ARPAe più vicine alle coordinate di Home Assistant, più **Options Flow** per attivare/disattivare i moduli.
- **Dispositivi separati per tipologia** nella pagina dell'integrazione (`Meteo`, `Allerte ER`, `Qualità dell'Aria`, `Idrometria`, `Pollini`, `UV e Calore`, `Mare e Balneazione`).
- **Entità `weather`** compatibile con tutte le card meteo di HA: condizioni real-time dalla stazione più vicina, previsioni giornaliere 7 giorni (4 giorni dettagliati + 3 giorni di tendenza con proiezione termica) e previsioni orarie opzionali **ICON-2I** via Open-Meteo.
- **Allerte Meteo Protezione Civile ER** per singola sottozona (`A1..H2`) con `binary_sensor` per automazioni.
- **Radar precipitazioni live (`image`)** compositato automaticamente su mappa Emilia-Romagna Web Mercator (`549×427`) con confini provinciali, sigle capoluoghi e pin della posizione configurata.
- **Qualità dell'aria & "Liberiamo l'Aria"**: PM10, PM2.5, NO₂, O₃, SO₂, CO, Benzene, superamenti UE e semaforo limitazioni traffico provinciale.
- **Idrometria / Livello Fiumi**: livello acqua live, trend, soglie di allerta 1/2/3 e `binary_sensor`.
- **Pollini e spore allergeniche**: livello dominante, specie principali (`Graminacee`, `Alternaria`, `Ambrosia`) e commento settimanale.
- **UV & Onde di calore**: mappa previsione UV (`image`) e indice di disagio bioclimatico Thom.
- **Moduli costieri (opzionali)**: boa marina (onde e T. mare), livello marea (mareogrammi) e qualità acque di balneazione.
- **Card Lovelace integrata** (`custom:arpae-meteo-card`) registrata automaticamente con editor visuale `<ha-form>` e autocompletamento entità.
- Traduzioni complete in **italiano** e **inglese**, diagnostics e suite di test automatici.
