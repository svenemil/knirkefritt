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


# ---------- gangtid ----------
from datetime import datetime  # noqa: E402
from zoneinfo import ZoneInfo  # noqa: E402

from knirkefritt_app.status import kan_rekkes  # noqa: E402

KL = lambda k: datetime.fromisoformat(f"2026-12-08T{k}:00+01:00").astimezone(ZoneInfo("Europe/Oslo"))  # noqa: E731


def test_gaa_senest_er_avgang_minus_gangtid():
    a = til_avgang(leg("08:38"), 3, MINE, gangtid_min=18)
    assert a.gaa_senest == KL("08:20")


def test_tog_du_ikke_rekker_skjules():
    alle = [til_avgang(leg(t), 3, MINE, 18) for t in ["08:08", "08:38", "09:08"]]
    hoved, _ = velg_avganger(kan_rekkes(alle, KL("07:55")))
    assert [a.tid for a in hoved] == ["08:38", "09:08"]


def test_skynder_du_deg_rekker_du_mer():
    # 18 min vanlig, 11 min raskt: 08:08 kan rekkes til 07:57.
    alle = [til_avgang(leg(t), 3, MINE, 18, 11) for t in ["08:08", "08:38"]]
    assert [a.tid for a in kan_rekkes(alle, KL("07:55"))] == ["08:08", "08:38"]
    assert [a.tid for a in kan_rekkes(alle, KL("07:57"))] == ["08:08", "08:38"]
    assert [a.tid for a in kan_rekkes(alle, KL("07:58"))] == ["08:38"]
    assert alle[0].gaa_senest_rask == KL("07:57")


def test_forsinket_tog_kan_rekkes_likevel():
    # 08:08 er 6 min forsinket: må gå senest 07:56, så kl. 07:55 rekker du den.
    alle = [til_avgang(leg("08:08", "08:14"), 3, MINE, 18), til_avgang(leg("08:38"), 3, MINE, 18)]
    assert [a.tid for a in kan_rekkes(alle, KL("07:55"))] == ["08:08", "08:38"]


def test_dom_viser_naar_du_maa_gaa():
    alle = [til_avgang(leg(t, f), 3, MINE, 18) for t, f in [("08:08", "08:14"), ("08:38", None)]]
    dom = lag_dom(alle, 18)
    assert (dom.undertekst, dom.gaa_senest) == ("Ta 08:38 · 08:08 har avvik", "08:20")


def test_rolig_alternativ_naar_du_maa_skynde_deg():
    from knirkefritt_app.status import maa_skynde, rolig_alternativ
    alle = [til_avgang(leg(t), 3, MINE, 18, 11) for t in ["08:08", "08:38", "09:08"]]
    tidlig, rolig_tog = alle[0], alle[1]

    assert not maa_skynde(tidlig, KL("07:45"))           # god tid: ingen valg å ta
    assert rolig_alternativ(tidlig, alle, KL("07:45")) is None

    assert maa_skynde(tidlig, KL("07:53"))                # må skynde seg til 08:08
    assert rolig_alternativ(tidlig, alle, KL("07:53")) is rolig_tog

    # Det siste minuttet («Gå nå!») vises fortsatt begge valg
    assert rolig_alternativ(tidlig, alle, KL("07:57")) is rolig_tog
    # Fra 07:58 rekkes ikke 08:08, og den er ute av listen
    assert [a.tid for a in kan_rekkes(alle, KL("07:58"))] == ["08:38", "09:08"]


def test_skynd_deg_fra_samme_minutt_som_vanlig_gaatid():
    from knirkefritt_app.status import maa_skynde
    a = til_avgang(leg("08:08"), 3, MINE, 18, 11)
    assert not maa_skynde(a, KL("07:49"))
    assert maa_skynde(a, KL("07:50"))   # «Gå 07:50 · om 0 min» betyr at du allerede må skynde deg


def test_rolig_alternativ_hopper_over_innstilte():
    from knirkefritt_app.status import rolig_alternativ
    alle = [til_avgang(leg("08:08"), 3, MINE, 18, 11),
            til_avgang(leg("08:38", innstilt=True), 3, MINE, 18, 11),
            til_avgang(leg("09:08"), 3, MINE, 18, 11)]
    assert rolig_alternativ(alle[0], alle, KL("07:53")).tid == "09:08"
