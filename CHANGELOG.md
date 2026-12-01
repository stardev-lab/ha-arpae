# Changelog

Tutte le modifiche rilevanti a **ARPAe Emilia-Romagna Meteo** sono documentate in questo file.
Il formato segue [Keep a Changelog](https://keepachangelog.com/it/1.1.0/) e il progetto adotta il [Semantic Versioning](https://semver.org/).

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
