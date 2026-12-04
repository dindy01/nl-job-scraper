"""Loose prefilter. The LLM does the real judgment later, so this only drops the
obvious misses: jobs outside the Netherlands and clearly senior titles."""
from __future__ import annotations

import re

SENIOR_WORDS = ["senior", "sr", "lead", "principal", "staff", "manager", "director", "head of"]
SENIOR_RE = re.compile(r"\b(" + "|".join(re.escape(w) for w in SENIOR_WORDS) + r")\b\.?", re.I)

NL_WORDS = [
    "netherlands", "nederland", "the netherlands", "holland", "dutch",
    # cities / campuses where the tracked employers have offices
    "amsterdam", "amstelveen", "eindhoven", "veldhoven", "best", "helmond", "son", "nuenen",
    "waalre", "geldrop", "high tech campus", "delft", "rotterdam", "den haag", "the hague",
    "'s-gravenhage", "utrecht", "leiden", "haarlem", "hoofddorp", "schiphol", "nijmegen",
    "arnhem", "apeldoorn", "enschede", "hengelo", "almelo", "zwolle", "groningen", "breda",
    "tilburg", "den bosch", "'s-hertogenbosch", "maastricht", "venlo", "maasdijk", "harderwijk",
    "hapert", "swalmen", "amersfoort", "huizen", "zoetermeer", "deventer", "ede", "wageningen",
    "drachten", "emmen", "heerlen", "sittard", "roermond", "weert", "oss", "uden", "veghel",
    "zaandam", "alkmaar", "almere", "lelystad", "dordrecht", "gouda", "hilversum", "naarden",
    "rijswijk", "capelle aan den ijssel", "barendrecht", "vlaardingen", "schiedam", "zeist",
    "nieuwegein", "houten", "eersel", "oirschot", "boxtel", "valkenswaard", "noord-brabant",
    "north brabant", "noord-holland", "north holland", "zuid-holland", "south holland",
    "gelderland", "overijssel", "mijdrecht", "heijningen", "nieuw-vennep", "drunen", "beuningen",
    "maassluis", "dongen", "goes", "vlissingen", "middelburg", "assen", "leeuwarden",
]
NL_RE = re.compile(r"(?<![a-z])(" + "|".join(re.escape(w) for w in NL_WORDS) + r")(?![a-z])", re.I)
# country codes only when written in capitals (avoid matching 'nl' inside words)
NL_CODE_RE = re.compile(r"(?<![A-Za-z])(NL|NLD)(?![A-Za-z])")


def is_nl(location: str) -> bool:
    if not location:
        return False
    return bool(NL_RE.search(location) or NL_CODE_RE.search(location))


def is_too_senior(title: str) -> bool:
    return bool(SENIOR_RE.search(title or ""))


def keep(job: dict, company: dict | None = None) -> bool:
    if is_too_senior(job.get("title", "")):
        return False
    if company and company.get("nl_only"):
        # The source itself is already restricted to the Netherlands (country facet / NL-only site).
        return True
    return is_nl(job.get("location", ""))
