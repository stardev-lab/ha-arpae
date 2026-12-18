"""Generate docs/STAZIONI.md listing all active ARPAe weather stations and Apennine snow gauges.

Run with: python scripts/generate_stations_doc.py
"""

from __future__ import annotations

import collections
from datetime import date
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
    # 1. Fetch all active weather stations from meteo_osservati
    proj = urllib.parse.quote(json.dumps({"anagrafica": 1}))
    data = fetch_json(
        f"https://apps.arpae.it/REST/meteo_osservati?projection={proj}&max_results=1000"
    )
    items = data.get("_items") or []

    by_prov: dict[str, list[dict]] = collections.defaultdict(list)
    total_weather = 0
    for it in items:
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

    # 2. Fetch active mountain snow gauges (nivometri)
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

    # 3. Build Markdown document
    provinces = sorted(by_prov.keys())
    lines: list[str] = [
        "# Stazioni Meteo e Nivometri ARPAe Emilia-Romagna",
        "",
        f"> Elenco generato automaticamente dal database live ARPAe (`meteo_osservati`) il **{date.today().isoformat()}**.",
        "",
        "Non tutte le stazioni fisiche di ARPAe montano tutti gli strumenti: alcune rilevano solo temperatura e pioggia, altre includono anche umidità, vento, pressione atmosferica e radiazione solare.",
        "Se in Home Assistant vedi un sensore come **`Sconosciuto`**, significa che la stazione selezionata non possiede fisicamente quello strumento.",
        "",
        "💡 **Suggerimento:** Dalla versione `v0.3.0`, i sensori disponibili compaiono direttamente accanto al nome della stazione nel menu di configurazione (e nelle Opzioni `⚙️`), mentre i **nivometri montani** hanno un modulo dedicato **Neve / Nivometri Appennino** attivabile separatamente dalla stazione meteo di casa.",
        "",
        f"**Totale stazioni meteo attive:** {total_weather} · **Nivometri Appennino:** {len(snow_stations)}",
        "",
        "## Indice rapido per provincia",
        "",
    ]

    nav_links = [f"[{p} ({len(by_prov[p])})](#{slugify(p)})" for p in provinces]
    nav_links.append(f"[❄️ Nivometri Appennino ({len(snow_stations)})](#-nivometri-appennino)")
    lines.append(" · ".join(nav_links))
    lines.append("")

    def chk(vs: set[str], key: str) -> str:
        return "✅" if key in vs else "—"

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
                f"{chk(vs, 'temperatura_istantanea_2m')} | "
                f"{chk(vs, 'umidita_istantanea_2m')} | "
                f"{chk(vs, 'precipitazione_cumulata_1h')} | "
                f"{chk(vs, 'velocita_vento_istantanea_10m')} | "
                f"{chk(vs, 'pressione_atmosferica')} | "
                f"{chk(vs, 'radiazione_media_oraria_alto')} |"
            )
        lines.append("")

    lines.extend(
        [
            "## ❄️ Nivometri Appennino",
            "",
            "Questi nivometri sono selezionabili nel modulo opzionale **Neve / Nivometri Appennino** indipendentemente dalla tua stazione meteo locale:",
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

    out_path = Path(__file__).resolve().parent.parent / "docs" / "STAZIONI.md"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"Generated {out_path} ({total_weather} weather stations, {len(snow_stations)} snow gauges)")


if __name__ == "__main__":
    main()
