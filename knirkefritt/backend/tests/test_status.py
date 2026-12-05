from knirkefritt_app.status import lag_dom, til_avgang, velg_avganger


def leg(avgang: str, forventet: str | None = None, innstilt: bool = False, situasjoner=None) -> dict:
    dato = "2026-12-08T"
    return {
        "mode": "rail",
        "line": {"publicCode": "R13"},
        "serviceJourney": {"id": f"VYG:ServiceJourney:{avgang}"},
        "fromEstimatedCall": {
            "aimedDepartureTime": f"{dato}{avgang}:00+01:00",
            "expectedDepartureTime": f"{dato}{forventet or avgang}:00+01:00",
            "realtime": True, "cancellation": innstilt,
            "quay": {"publicCode": "2"}, "destinationDisplay": {"frontText": "Dal"},
        },
        "toEstimatedCall": {
            "aimedArrivalTime": f"{dato}23:00:00+01:00",
            "expectedArrivalTime": f"{dato}23:00:00+01:00",
            "cancellation": innstilt,
        },
        "situations": situasjoner or [],
    }


MINE = ["08:08", "08:38"]


def test_forsinket_gir_knirk():
    a = til_avgang(leg("08:08", "08:14"), 3, MINE)
    assert (a.status, a.forsinkelse_min, a.grunner, a.min_avgang) == ("knirk", 6, ["+6 min"], True)


def test_liten_forsinkelse_er_knirkefritt():
    assert til_avgang(leg("08:08", "08:10"), 3, MINE).status == "knirkefritt"


def test_innstilt():
    assert til_avgang(leg("08:08", innstilt=True), 3, MINE).status == "innstilt"


def test_hendelse_gir_knirk_men_info_gjor_ikke():
    hendelse = {"id": "1", "reportType": "incident", "summary": [{"value": "Signalfeil Lysaker", "language": "no"}]}
    info = {"id": "2", "reportType": "general", "summary": [{"value": "Sporarbeid i jula", "language": "no"}]}
    assert til_avgang(leg("08:08", situasjoner=[hendelse]), 3, MINE).grunner == ["Signalfeil Lysaker"]
    assert til_avgang(leg("08:08", situasjoner=[info]), 3, MINE).status == "knirkefritt"


def test_mine_avganger_vises_forst_og_anbefaling():
    alle = [til_avgang(leg(t, f), 3, MINE) for t, f in
            [("07:38", None), ("08:08", "08:14"), ("08:38", None), ("09:08", None)]]
    hoved, senere = velg_avganger(alle)
    assert [a.tid for a in hoved] == ["08:08", "08:38"]
    assert [a.tid for a in senere] == ["09:08"]

    dom = lag_dom(hoved)
    assert (dom.status, dom.anbefalt, dom.undertekst) == ("knirkefritt", "08:38", "Ta 08:38 · 08:08 har avvik")


def test_bare_en_min_avgang_igjen_fylles_paa():
    alle = [til_avgang(leg(t), 3, MINE) for t in ["08:38", "09:08", "09:38"]]
    hoved, _ = velg_avganger(alle)
    assert [a.tid for a in hoved] == ["08:38", "09:08"]


def test_begge_innstilt():
    alle = [til_avgang(leg(t, innstilt=True), 3, MINE) for t in MINE]
    assert lag_dom(alle).status == "innstilt"
