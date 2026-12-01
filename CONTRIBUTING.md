# Contribuire a ARPAe Emilia-Romagna Meteo

Grazie per l'interesse nel migliorare questa integrazione per Home Assistant!

## Segnalare un bug
Prima di aprire una nuova issue, verifica che il problema non sia già stato segnalato.
Usa il template **Bug Report** includendo:
- Versione di Home Assistant e versione dell'integrazione.
- Provincia / sottozona allerta e stazioni selezionate.
- Eventuali log da *Impostazioni → Sistema → Registri* (filtrando per `arpae_meteo`).
- Se possibile, il file di **Diagnostica** scaricabile dalla pagina dell'integrazione (non contiene credenziali).

## Proporre una funzionalità
Usa il template **Feature Request** descrivendo il caso d'uso e, se riguarda un nuovo dato ARPAe, il link alla pagina o all'endpoint Open Data di riferimento.

## Sviluppo e Pull Request
1. Fai un **fork** del repository e crea un branch dedicato (`git checkout -b fix/descrizione` o `feat/descrizione`).
2. Esegui i test unitari prima di aprire la PR:
   ```bash
   python -m unittest discover -s tests -p "test_*.py" -v
   ```
3. Se modifichi la card Lovelace (`custom_components/arpae_meteo/frontend/arpae-meteo-card.js`), verifica la sintassi con:
   ```bash
   node --check custom_components/arpae_meteo/frontend/arpae-meteo-card.js
   ```
4. Apri una Pull Request chiara e concisa verso `main`.

## Rispetto delle API pubbliche
Questa integrazione usa esclusivamente endpoint pubblici e gratuiti di ARPAe Emilia-Romagna e Allerta Meteo ER. Ti chiediamo di mantenere intervalli di polling rispettosi (non inferiori a 5–15 minuti) e di non introdurre scraping invasivo.
