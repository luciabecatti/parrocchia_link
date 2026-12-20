"""Legge dal sito della parrocchia le preghiere dei fedeli dell'ultimo articolo
del gruppo preghiere e le salva in preghiere.json (lo esegue GitHub ogni ora)."""
import html as H
import json
import re
import urllib.request

BASE = "https://www.oratoriogasparebertoni.org/2021"
PAGINA = "/author/gruppopreghiere/"   # elenco articoli del gruppo preghiere (il primo è il più recente)
USCITA = "preghiere.json"


def scarica(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; ParrocchiaBot/1.0)"})
    return urllib.request.urlopen(req, timeout=30).read().decode("utf-8")


def pulisci(s):
    """Tiene solo a capo, corsivo e grassetto; decodifica le lettere accentate."""
    s = re.sub(r"<(?!/?(em|i|strong|b|br)\b)[^>]*>", "", s, flags=re.I)
    s = re.sub(r"<(/?)(em|i|strong|b)\b[^>]*>", r"<\1\2>", s, flags=re.I)
    s = re.sub(r"<br\s*/?>", "<br>", s, flags=re.I)
    pezzi = re.split(r"(<[^>]+>)", s)
    ok = re.compile(r"</?(em|i|strong|b|br)>$")
    out = "".join(p if ok.match(p) else H.escape(H.unescape(p), quote=False) for p in pezzi)
    return out.replace("\xa0", " ").strip()


def estrai_preghiere(pagina):
    i0 = pagina.find("entry-content")
    corpo = pagina[max(i0, 0):]
    m = re.search(r"Preghiere dei fedeli", corpo, re.I)
    if not m:
        raise SystemExit("preghiere non trovate")
    resto = corpo[m.start():]
    resto = resto[resto.lower().find("</p>") + 4:]          # salta il paragrafo del titolo
    hr = re.search(r"<hr", resto, re.I)
    if hr:
        resto = resto[:hr.start()]
    out = []
    for x in re.finditer(r"<p[^>]*>([\s\S]*?)</p>", resto, re.I):
        p = pulisci(x.group(1))
        nudo = re.sub(r"\s", "", re.sub(r"<[^>]+>", "", p))
        if nudo and nudo not in (">", "&gt;"):
            out.append(p)
    if not out:
        raise SystemExit("preghiere vuote")
    return out


def main():
    lista = scarica(BASE + PAGINA)
    m = re.search(r'<h2[^>]*class="entry-title"[^>]*>\s*<a href="([^"]+)"[^>]*>([\s\S]*?)</a>', lista)
    if not m:
        raise SystemExit("articolo non trovato")
    link = m.group(1)
    titolo = re.sub(r"<[^>]+>", "", pulisci(m.group(2))).replace("&amp;", "&")
    dati = {"titolo": titolo, "link": link, "p": estrai_preghiere(scarica(link))}
    with open(USCITA, "w", encoding="utf-8") as f:
        json.dump(dati, f, ensure_ascii=False, indent=1)
    print("OK:", titolo, "-", len(dati["p"]), "paragrafi")


if __name__ == "__main__":
    main()
