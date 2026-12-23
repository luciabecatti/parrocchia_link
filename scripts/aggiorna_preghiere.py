"""Legge dal sito della parrocchia le preghiere dei fedeli dell'ultimo articolo
del gruppo preghiere e le salva in preghiere.json (lo esegue GitHub ogni ora)."""
import html as H
import json
import re
import http.cookiejar
import time
import urllib.request
import xml.etree.ElementTree as ET

BASE = "https://www.oratoriogasparebertoni.org/2021"
PAGINA = "/author/gruppopreghiere/"   # elenco articoli del gruppo preghiere (il primo è il più recente)
USCITA = "preghiere.json"


HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "it-IT,it;q=0.9",
}


JAR = http.cookiejar.CookieJar()        # ricorda i cookie, come farebbe un browser
OPENER = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(JAR))


def _apri(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with OPENER.open(req, timeout=30) as r:
        return r.read().decode("utf-8", errors="replace")


def e_controllo_antirobot(testo):
    return "Un momento, per favore" in testo or "window.location.reload" in testo[:3000]


def scarica(url, tentativi=5, attesa=7):
    """Il sito a volte mostra una pagina "Un momento, per favore…" che si ricarica da sola dopo
    pochi secondi: si aspetta e si riprova, tenendo i cookie, come farebbe un browser."""
    for n in range(tentativi):
        testo = _apri(url)
        if not e_controllo_antirobot(testo):
            return testo
        print("Controllo anti-robot (tentativo %d di %d), attendo %d secondi..." % (n + 1, tentativi, attesa))
        time.sleep(attesa)
    raise ValueError("il sito risponde solo con il controllo anti-robot")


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
        raise ValueError("preghiere non trovate nel testo")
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
        raise ValueError("preghiere vuote")
    return out


def da_feed():
    """Metodo 1: il feed RSS dell'autore, che contiene già il testo completo degli articoli."""
    testo = scarica(BASE + PAGINA + "feed/")
    ns = {"c": "http://purl.org/rss/1.0/modules/content/"}
    item = ET.fromstring(testo).find("./channel/item")
    if item is None:
        raise ValueError("feed senza articoli")
    contenuto = item.findtext("c:encoded", namespaces=ns) or item.findtext("description") or ""
    return item.findtext("title").strip(), item.findtext("link").strip(), estrai_preghiere(contenuto)


def da_pagine():
    """Metodo 2: legge la pagina dell'autore e poi l'articolo."""
    lista = scarica(BASE + PAGINA)
    m = re.search(r'<h2[^>]*entry-title[^>]*>\s*<a[^>]*href=["\']([^"\']+)["\'][^>]*>([\s\S]*?)</a>', lista)
    if not m:
        print("--- inizio della pagina ricevuta (%d caratteri) ---" % len(lista))
        print(lista[:600])
        raise ValueError("articolo non trovato nella pagina dell'autore")
    link = m.group(1)
    titolo = re.sub(r"<[^>]+>", "", pulisci(m.group(2))).replace("&amp;", "&")
    return titolo, link, estrai_preghiere(scarica(link))


def main():
    errori = []
    for metodo in (da_feed, da_pagine):
        try:
            titolo, link, paragrafi = metodo()
            break
        except Exception as e:
            errori.append("%s: %s" % (metodo.__name__, e))
            print("Metodo", metodo.__name__, "non riuscito:", e)
    else:
        # Non si fa fallire il lavoro: resta valido l'ultimo preghiere.json salvato.
        print("::warning::Lettura non riuscita, resta l'ultimo file salvato:\n" + "\n".join(errori))
        return
    dati = {"titolo": titolo, "link": link, "p": paragrafi}
    with open(USCITA, "w", encoding="utf-8") as f:
        json.dump(dati, f, ensure_ascii=False, indent=1)
    print("OK:", titolo, "-", len(paragrafi), "paragrafi")


if __name__ == "__main__":
    main()
