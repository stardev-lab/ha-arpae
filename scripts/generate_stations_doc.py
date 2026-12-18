"""Generate docs/STAZIONI.md listing all active ARPAe stations:
- Weather stations (meteo_osservati) with physical sensors
- Apennine snow gauges (nivometri)
- Air quality monitoring stations (qa_stazioni) with measured pollutants
- Allergenic pollen & spore stations (pollini_stazioni + bollettini_pollini)

Output is deterministic (no timestamp header) so the weekly GitHub Action only commits
when stations or sensors actually change.

Run with: python scripts/generate_stations_doc.py
"""

from __future__ import annotations

import collections
import json
from pathlib import Path
import urllib.parse
import urllib.request

HEADERS = {"User-Agent": "ha-arpae-stations-doc/1.0", "Accept": "application/json"}


def fetch_json(url: str) -> dict:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def slugify(text: str) -> str:
    return (
        text.lower()
        .replace("à", "a")
        .replace("è", "e")
        .replace("é", "e")
        .replace("ì", "i")
        .replace("ò", "o")
        .replace("ù", "u")
        .replace("'", "")
        .replace(" ", "-")
    )


def main() -> None:
    # 1. Weather stations (meteo_osservati)
    proj = urllib.parse.quote(json.dumps({"anagrafica": 1}))
    data = fetch_json(
        f"https://apps.arpae.it/REST/meteo_osservati?projection={proj}&max_results=1000"
    )
    by_prov: dict[str, list[dict]] = collections.defaultdict(list)
    total_weather = 0
    for it in data.get("_items") or []:
        anag = it.get("anagrafica") or {}
        vs = set(anag.get("variabili") or [])
        if "temperatura_istantanea_2m" not in vs:
            continue
        total_weather += 1
        prov = str(anag.get("provincia") or "Altro").strip()
        by_prov[prov].append(
            {
                "id": str(it.get("_id")),
                "nome": str(anag.get("nome") or it.get("_id")).strip(),
                "comune": str(anag.get("comune") or "").strip(),
                "alt": anag.get("altitudine"),
                "vars": vs,
            }
        )

    # 2. Mountain snow gauges (nivometri)
    snow_data = fetch_json(
        "https://apps.arpae.it/REST/meteo_opendata_stazioni_spessore_totale_neve_istantaneo?max_results=200&sort=-reftime"
    )
    snow_ids = sorted(
        {
            str(it.get("station_id"))
            for it in (snow_data.get("_items") or [])
            if isinstance(it, dict) and it.get("station_id") is not None
        }
    )
    meta_proj = urllib.parse.quote(
        json.dumps(
            {
                "anagrafica.nome": 1,
                "anagrafica.comune": 1,
                "anagrafica.provincia": 1,
                "anagrafica.altitudine": 1,
            }
        )
    )
    anag_all = fetch_json(
        f"https://apps.arpae.it/REST/meteo_anagrafica_stazioni?projection={meta_proj}&max_results=1000"
    )
    anag_by_id = {
        str(it.get("_id")): (it.get("anagrafica") or {})
        for it in (anag_all.get("_items") or [])
    }
    snow_stations = []
    for sid in snow_ids:
        a = anag_by_id.get(sid) or {}
        snow_stations.append(
            {
                "id": sid,
                "nome": str(a.get("nome") or sid).strip(),
                "comune": str(a.get("comune") or "").strip(),
                "prov": str(a.get("provincia") or "N/D").strip(),
                "alt": a.get("altitudine"),
            }
        )
    snow_stations.sort(key=lambda s: (-(s["alt"] or 0), s["nome"]))

    # 3. Air quality stations (qa_stazioni)
    aq_proj = urllib.parse.quote(
        json.dumps(
            {
                "nome": 1,
                "comune": 1,
                "provincia": 1,
                "sigla_provincia": 1,
                "tipo_stazione": 1,
                "parametri_misurati": 1,
                "nome_rete": 1,
            }
        )
    )
    aq_data = fetch_json(
        f"https://apps.arpae.it/REST/qa_stazioni?projection={aq_proj}&max_results=200"
    )
    aq_by_prov: dict[str, list[dict]] = collections.defaultdict(list)
    total_aq = 0
    for it in aq_data.get("_items") or []:
        raw_p = str(it.get("parametri_misurati") or "").upper()
        prov = str(it.get("provincia") or it.get("sigla_provincia") or "Altro").strip().title()
        total_aq += 1
        aq_by_prov[prov].append(
            {
                "id": str(it.get("_id")),
                "nome": str(it.get("nome") or it.get("_id")).strip(),
                "comune": str(it.get("comune") or "").strip().title(),
                "tipo": str(it.get("tipo_stazione") or it.get("nome_rete") or "—").strip(),
                "raw_p": raw_p,
            }
        )

    # 4. Pollen stations (pollini_stazioni + latest bollettini_pollini)
    pol_proj = urllib.parse.quote(
        json.dumps({"nome": 1, "comune": 1, "provincia": 1, "sigla_provincia": 1, "area": 1})
    )
    pol_data = fetch_json(
        f"https://apps.arpae.it/REST/pollini_stazioni?projection={pol_proj}&max_results=50"
    )
    bol_proj = urllib.parse.quote(json.dumps({"letture": 1}))
    bol_data = fetch_json(
        f"https://apps.arpae.it/REST/bollettini_pollini?projection={bol_proj}&max_results=1&sort=-_id"
    )
    letture = ((bol_data.get("_items") or [{}])[0]).get("letture") or {}
    pollen_stations = []
    for it in pol_data.get("_items") or []:
        sid = str(it.get("_id"))
        taxa = list((letture.get(sid) or {}).keys())
        pollen_stations.append(
            {
                "id": sid,
                "nome": str(it.get("nome") or sid).strip(),
                "prov": str(it.get("sigla_provincia") or it.get("provincia") or "—").strip(),
                "area": str(it.get("area") or "—").strip(),
                "taxa_count": len(taxa),
                "taxa_upper": " ".join(k.upper() for k in taxa),
            }
        )
    pollen_stations.sort(key=lambda s: s["nome"].lower())

    # 5. Build Markdown document
    provinces = sorted(by_prov.keys())
    lines: list[str] = [
        "# Stazioni ARPAe Emilia-Romagna — Sensori e Parametri Disponibili",
        "",
        "> Elenco generato e aggiornato automaticamente ogni settimana dal database live ARPAe (`scripts/generate_stations_doc.py`).",
        "",
        "Non tutte le stazioni fisiche di ARPAe montano tutti gli strumenti. Se in Home Assistant vedi un sensore come **`Sconosciuto`**, significa che la stazione selezionata non possiede fisicamente quel sensore o non misura quel parametro.",
        "",
        "💡 **Suggerimento:** Dalla versione `v0.3.1`, i sensori e i parametri realmente misurati compaiono direttamente accanto a ogni stazione **meteo**, **qualità dell'aria** e **pollini** nei menu di configurazione e Opzioni (`⚙️`), mentre i **nivometri montani** sono attivabili nel modulo dedicato **Neve / Nivometri Appennino**.",
        "",
        f"**Riepilogo rete monitorata:** {total_weather} stazioni meteo · {len(snow_stations)} nivometri Appennino · {total_aq} centraline qualità aria · {len(pollen_stations)} stazioni pollini",
        "",
        "## Indice rapido",
        "",
        "- **Stazioni Meteo per provincia:** "
        + " · ".join(f"[{p} ({len(by_prov[p])})](#{slugify(p)})" for p in provinces),
        f"- [❄️ Nivometri Appennino ({len(snow_stations)})](#-nivometri-appennino)",
        f"- [🍃 Centraline Qualità dell'Aria ({total_aq})](#-centraline-qualità-dellaria)",
        f"- [🌼 Stazioni Pollini e Spore ({len(pollen_stations)})](#-stazioni-pollini-e-spore)",
        "",
    ]

    def chk(cond: bool) -> str:
        return "✅" if cond else "—"

    for prov in provinces:
        sts = sorted(by_prov[prov], key=lambda s: s["nome"].lower())
        lines.append(f"## {prov}")
        lines.append("")
        lines.append(
            "| Stazione | Comune | Alt. | Temp | Umidità | Pioggia | Vento | Pressione | Rad. Solare |"
        )
        lines.append("| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |")
        for s in sts:
            alt_s = f"{int(round(s['alt']))} m" if s["alt"] is not None else "—"
            vs = s["vars"]
            lines.append(
                f"| {s['nome']} | {s['comune'] or '—'} | {alt_s} | "
                f"{chk('temperatura_istantanea_2m' in vs)} | "
                f"{chk('umidita_istantanea_2m' in vs)} | "
                f"{chk('precipitazione_cumulata_1h' in vs)} | "
                f"{chk('velocita_vento_istantanea_10m' in vs)} | "
                f"{chk('pressione_atmosferica' in vs)} | "
                f"{chk('radiazione_media_oraria_alto' in vs)} |"
            )
        lines.append("")

    # Snow section
    lines.extend(
        [
            "## ❄️ Nivometri Appennino",
            "",
            "Selezionabili nel modulo opzionale **Neve / Nivometri Appennino** indipendentemente dalla stazione meteo di casa:",
            "",
            "| Stazione | Provincia | Comune | Altitudine | ID |",
            "| :--- | :--- | :--- | :---: | :---: |",
        ]
    )
    for s in snow_stations:
        alt_s = f"{int(round(s['alt']))} m" if s["alt"] is not None else "—"
        lines.append(
            f"| {s['nome']} | {s['prov']} | {s['comune'] or '—'} | {alt_s} | `{s['id']}` |"
        )
    lines.append("")

    # Air quality section
    lines.extend(
        [
            "## 🍃 Centraline Qualità dell'Aria",
            "",
            "Parametri misurati da ciascuna centralina della rete regionale ARPAe (`qa_stazioni`):",
            "",
        ]
    )
    for prov in sorted(aq_by_prov.keys()):
        sts = sorted(aq_by_prov[prov], key=lambda s: s["nome"].lower())
        lines.append(f"### {prov}")
        lines.append("")
        lines.append(
            "| Centralina | Comune | Tipo | PM10 | PM2.5 | NO₂ | O₃ | SO₂ | CO | Benzene |"
        )
        lines.append("| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |")
        for s in sts:
            rp = s["raw_p"]
            lines.append(
                f"| {s['nome']} | {s['comune'] or '—'} | {s['tipo']} | "
                f"{chk('PM10' in rp)} | "
                f"{chk('PM2.5' in rp or 'PM25' in rp)} | "
                f"{chk('NO2' in rp)} | "
                f"{chk('O3' in rp)} | "
                f"{chk('SO2' in rp)} | "
                f"{chk('CO (' in rp)} | "
                f"{chk('BENZENE' in rp)} |"
            )
        lines.append("")

    # Pollen section
    lines.extend(
        [
            "## 🌼 Stazioni Pollini e Spore",
            "",
            "Stazioni della rete aerobiologica regionale con numero di famiglie monitorate e principali allergeni:",
            "",
            "| Stazione | Prov. | Area | Taxa | Graminacee | Alternaria | Ambrosia | Betulacee | Cupressacee | Urticacee | Oleacee |",
            "| :--- | :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
        ]
    )
    for s in pollen_stations:
        tu = s["taxa_upper"]
        area_short = s["area"][:45] + ("…" if len(s["area"]) > 45 else "")
        lines.append(
            f"| {s['nome']} | {s['prov']} | {area_short} | {s['taxa_count']} | "
            f"{chk('GRAMINACEE' in tu)} | "
            f"{chk('ALTERNARIA' in tu)} | "
            f"{chk('AMBROSIA' in tu)} | "
            f"{chk('BETULACEE' in tu)} | "
            f"{chk('CUPRESSACEE' in tu)} | "
            f"{chk('URTICACEE' in tu)} | "
            f"{chk('OLEACEE' in tu)} |"
        )
    lines.append("")

    out_path = Path(__file__).resolve().parent.parent / "docs" / "STAZIONI.md"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(
        f"Generated {out_path} ({total_weather} weather, {len(snow_stations)} snow, {total_aq} AQ, {len(pollen_stations)} pollen)"
    )


if __name__ == "__main__":
    main()
