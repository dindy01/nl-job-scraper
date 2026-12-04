"""One module per ATS type. Every module exposes fetch(company, http) -> list[job dict]."""
from . import ashby, getnoticed, greenhouse, html, jibe, lever, phenom, recruitee, sitecore, sitemap, smartrecruiters, workday

SOURCES = {
    "greenhouse": greenhouse,
    "lever": lever,
    "ashby": ashby,
    "recruitee": recruitee,
    "smartrecruiters": smartrecruiters,
    "workday": workday,
    "jibe": jibe,
    "sitecore": sitecore,
    "getnoticed": getnoticed,
    "sitemap": sitemap,
    "html": html,
    "phenom": phenom,
}
