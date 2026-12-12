from knirkefritt_app.status import del_opp, knirkefri, lag_dom, skynd_deg, til_avgang


def leg(avgang: str, forventet: str | None = None, innstilt: bool = False, situasjoner=None,
        belegg: str | None = None) -> dict:
    dato = "2026-12-08T"
    return {
        "mode": "rail",
        "line": {"publicCode": "R13"},
        "serviceJourney": {"id": f"VYG:ServiceJourney:{avgang}"},
        "fromEstimatedCall": {
            "aimedDepartureTime": f"{dato}{avgang}:00+01:00",
            "expectedDepartureTime": f"{dato}{forventet or avgang}:00+01:00",
            "realtime": True, "cancellation": innstilt, "occupancyStatus": belegg,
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


def test_begge_innstilt():
    alle = [til_avgang(leg(t, innstilt=True), 3, MINE) for t in MINE]
    assert lag_dom(alle, KL("07:00")).status == "innstilt"


# ---------- gangtid ----------
from datetime import datetime  # noqa: E402
from zoneinfo import ZoneInfo  # noqa: E402

from knirkefritt_app.status import kan_rekkes  # noqa: E402

KL = lambda k: datetime.fromisoformat(f"2026-12-08T{k}:00+01:00").astimezone(ZoneInfo("Europe/Oslo"))  # noqa: E731


def test_gaa_senest_er_avgang_minus_gangtid():
    a = til_avgang(leg("08:38"), 3, MINE, gangtid_min=18)
    assert a.gaa_senest == KL("08:20")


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


def test_skynd_deg_fra_samme_minutt_som_vanlig_gaatid():
    from knirkefritt_app.status import maa_skynde
    a = til_avgang(leg("08:08"), 3, MINE, 18, 11)
    assert not maa_skynde(a, KL("07:49"))
    assert maa_skynde(a, KL("07:50"))   # «Gå 07:50 · om 0 min» betyr at du allerede må skynde deg


# ---------- knirkefritt: tidligste tog du rekker uten å løpe ----------

def tog(*tider, gangtid=18, rask=11):
    """tog("08:08", ("08:23", "08:26"), ("08:38", None, True)) → (planlagt, forventet, innstilt)"""
    ut = []
    for t in tider:
        t = t if isinstance(t, tuple) else (t,)
        ut.append(til_avgang(leg(t[0], t[1] if len(t) > 1 else None, t[2] if len(t) > 2 else False),
                             3, MINE, gangtid, rask))
    return ut


def test_god_tid_forste_tog_er_knirkefritt():
    alle = tog("08:08", "08:38", "09:08")
    dom = lag_dom(alle, KL("07:40"))
    assert (dom.status, dom.anbefalt, dom.undertekst) == ("knirkefritt", "08:08", "Ta 08:08, gå 07:50")
    hoved, senere = del_opp(alle, KL("07:40"))
    assert [a.tid for a in hoved] == ["08:08"]
    assert [a.tid for a in senere] == ["08:38", "09:08"]


def test_maa_skynde_deg_da_er_neste_knirkefritt_og_forste_gul():
    alle = tog("08:08", "08:38", "09:08")
    naa = KL("07:53")
    assert knirkefri(alle, naa).tid == "08:38"
    assert [a.tid for a in skynd_deg(alle, naa)] == ["08:08"]
    hoved, senere = del_opp(alle, naa)
    assert [a.tid for a in hoved] == ["08:08", "08:38"]     # sortert etter tid, begge med detaljer
    assert [a.tid for a in senere] == ["09:08"]


def test_litt_forsinket_er_fortsatt_knirkefritt():
    # Valg C: forsinkelsen vises i listen, men morgenen er knirkefri så lenge du rekker toget rolig.
    alle = tog(("08:08", "08:12"), "08:38")
    dom = lag_dom(alle, KL("07:40"))
    assert (dom.status, dom.anbefalt, dom.gaa_senest) == ("knirkefritt", "08:08", "07:54")
    assert alle[0].status == "knirk"


def test_innstilt_hoppes_over_men_vises():
    alle = tog("07:53", ("08:08", None, True), "08:23", "08:38")
    naa = KL("07:40")       # 07:53 krever at du skynder deg (gå 07:35 / 07:42)
    assert lag_dom(alle, naa).anbefalt == "08:23"
    assert [a.tid for a in skynd_deg(alle, naa)] == ["07:53"]
    hoved, _ = del_opp(alle, naa)
    assert [a.tid for a in hoved] == ["07:53", "08:08", "08:23"]


def test_bare_skynd_deg_igjen_gir_knirk():
    alle = tog("08:08", ("08:38", None, True))
    dom = lag_dom(alle, KL("07:53"))
    assert (dom.status, dom.tittel, dom.anbefalt, dom.undertekst) == \
        ("knirk", "Skynd deg", "08:08", "Ta 08:08, gå senest 07:57")


def test_uten_gangtid_er_forste_tog_knirkefritt():
    alle = tog("08:08", "08:38", gangtid=0, rask=None)
    assert lag_dom(alle, KL("08:00")).undertekst == "Ta 08:08"


def test_mine_avganger_merkes_men_styrer_ikke_rekkefolgen():
    alle = tog("07:38", "08:08", "08:38")
    hoved, senere = del_opp(alle, KL("07:00"))
    assert [a.tid for a in hoved] == ["07:38"]
    assert [(a.tid, a.min_avgang) for a in senere] == [("08:08", True), ("08:38", True)]


# ---------- på vei: toget blir stående til det har gått ----------

def test_avgang_blir_staaende_til_toget_har_gaatt():
    from knirkefritt_app.status import ikke_gaatt, paa_vei
    alle = [til_avgang(leg(t), 3, MINE, 18, 11) for t in ["08:08", "08:38", "09:08"]]

    # 08:00: for sent å gå hjemmefra til 08:08, men toget står fortsatt i listen
    hoved, _ = del_opp(alle, KL("08:00"))
    assert [a.tid for a in hoved] == ["08:08", "08:38"]
    assert paa_vei(hoved, KL("08:00")).tid == "08:08"

    # Anbefalingen gjelder bare tog du rekker hjemmefra
    assert lag_dom(alle, KL("08:00")).anbefalt == "08:38"

    # Toget går 08:08, og fra 08:09 er det borte
    assert [a.tid for a in ikke_gaatt(alle, KL("08:08"))][0] == "08:08"
    assert [a.tid for a in ikke_gaatt(alle, KL("08:09"))][0] == "08:38"


def test_forsinkelse_mens_du_gaar_holder_toget_synlig():
    from knirkefritt_app.status import ikke_gaatt, paa_vei
    a = til_avgang(leg("08:08", "08:13"), 3, MINE, 18, 11)   # 5 min forsinket
    assert ikke_gaatt([a], KL("08:12")) == [a]
    assert paa_vei([a], KL("08:12")) is a
    assert a.grunner == ["+5 min"]


def test_innstilt_mens_du_gaar_vises():
    from knirkefritt_app.status import ikke_gaatt, paa_vei
    a = til_avgang(leg("08:08", innstilt=True), 3, MINE, 18, 11)
    assert paa_vei(ikke_gaatt([a], KL("08:00")), KL("08:00")).status == "innstilt"


def test_paa_vei_er_tomt_naar_du_rekker_toget():
    from knirkefritt_app.status import paa_vei
    a = til_avgang(leg("08:08"), 3, MINE, 18, 11)
    assert paa_vei([a], KL("07:57")) is None   # siste minutt: «Gå nå!», ikke «på vei»
    assert paa_vei([a], KL("07:58")) is a


# ---------- belegg: ståplass er knirk ----------

def tog_b(*tider, gangtid=18, rask=11):
    """tog_b(("08:08", "standingRoomOnly"), "08:23") → avganger med belegg der du går på."""
    return [til_avgang(leg(t[0], belegg=t[1]) if isinstance(t, tuple) else leg(t), 3, MINE, gangtid, rask)
            for t in tider]


def test_belegg_fra_entur():
    a, b, c, d = tog_b(("08:08", "manySeatsAvailable"), ("08:23", "fewSeatsAvailable"),
                       ("08:38", "crushedStandingRoomOnly"), ("08:53", "noData"))
    assert [x.belegg for x in (a, b, c, d)] == ["mye_plass", "faa_seter", "staaplass", None]


def test_staaplass_er_ikke_knirkefritt():
    alle = tog_b(("08:08", "standingRoomOnly"), ("08:23", "manySeatsAvailable"))
    naa = KL("07:40")
    dom = lag_dom(alle, naa)
    assert (dom.status, dom.anbefalt) == ("knirkefritt", "08:23")
    from knirkefritt_app.status import staaplass
    assert [a.tid for a in staaplass(alle, naa)] == ["08:08"]
    hoved, _ = del_opp(alle, naa)
    assert [a.tid for a in hoved] == ["08:08", "08:23"]      # ståplass-toget vises før det grønne


def test_faa_seter_er_knirkefritt_men_nevnes():
    dom = lag_dom(tog_b(("08:08", "fewSeatsAvailable")), KL("07:40"))
    assert (dom.status, dom.undertekst) == ("knirkefritt", "Ta 08:08, gå 07:50 · få seter")


def test_bare_staaplass_igjen_gir_knirk():
    dom = lag_dom(tog_b(("08:08", "full")), KL("07:40"))
    assert (dom.status, dom.tittel, dom.anbefalt) == ("knirk", "Fullt", "08:08")


def test_uten_beleggsdata_er_alt_som_for():
    assert lag_dom(tog_b("08:08"), KL("07:40")).anbefalt == "08:08"


# ---------- kort tog ----------
from knirkefritt_app.status import samle_meldinger, staaplass  # noqa: E402

FAERRE = {"id": "s1", "reportType": "general",
          "summary": [{"value": "Færre vogner", "language": "no"}, {"value": "Fewer carriages", "language": "en"}],
          "description": [{"value": "Denne avgangen kjører dessverre med 5 vogner i stedet for 10 vogner. "
                                    "Dette skyldes at vi mangler et togsett.", "language": "no"}]}


def kort(avgang, belegg):
    return til_avgang(leg(avgang, situasjoner=[FAERRE], belegg=belegg), 3, [], 18, 11)


def test_faerre_vogner_gir_kort_tog():
    a = kort("08:08", "manySeatsAvailable")
    assert (a.kort_tog, a.vogner, a.status) == (True, "5 av 10", "knirkefritt")


def test_kort_tog_med_mye_plass_er_halvknirk():
    alle = [kort("08:08", "manySeatsAvailable"), til_avgang(leg("08:38"), 3, [], 18, 11)]
    dom = lag_dom(alle, KL("07:30"))
    assert (dom.status, dom.tittel, dom.anbefalt) == ("halvknirk", "Halvknirk", "08:08")
    assert dom.undertekst == "Ta 08:08, gå 07:50 · kort tog (5 av 10 vogner), mye plass"


def test_kort_tog_uten_mye_plass_hoppes_over():
    for belegg in ("fewSeatsAvailable", None):
        alle = [kort("08:08", belegg), til_avgang(leg("08:38"), 3, [], 18, 11)]
        assert knirkefri(alle, KL("07:30")).tid == "08:38"
        assert [a.tid for a in staaplass(alle, KL("07:30"))] == ["08:08"]
    dom = lag_dom([kort("08:08", "fewSeatsAvailable")], KL("07:30"))
    assert (dom.status, dom.tittel) == ("knirk", "Kort tog")


def test_meldinger_samles_per_tittel_med_avganger():
    andre = FAERRE | {"id": "s2"}
    alle = [kort("08:08", None), til_avgang(leg("08:38", situasjoner=[andre]), 3, []),
            til_avgang(leg("09:08"), 3, [])]
    [m] = samle_meldinger(alle)
    assert (m.tittel, m.avganger) == ("Færre vogner", ["08:08", "08:38"])


def test_melding_for_alle_avganger_lister_dem_ikke():
    spor = {"id": "s3", "reportType": "general", "summary": [{"value": "Færre spor: Oslo S", "language": "no"}]}
    alle = [til_avgang(leg(t, situasjoner=[spor]), 3, []) for t in ("08:08", "08:38")]
    assert samle_meldinger(alle)[0].avganger == []


def test_hendelse_pa_alle_avganger_star_ikke_pa_radene():
    from knirkefritt_app.status import uten_felles_hendelser
    spor = {"id": "s4", "reportType": "incident", "summary": [{"value": "Færre spor: Oslo S", "language": "no"}]}
    alle = uten_felles_hendelser([til_avgang(leg("08:08", "08:14", situasjoner=[spor]), 3, []),
                                  til_avgang(leg("08:38", situasjoner=[spor]), 3, [])])
    assert [(a.status, a.grunner) for a in alle] == [("knirk", ["+6 min"]), ("knirkefritt", [])]
    assert samle_meldinger(alle)[0].avganger == []  # vises én gang, øverst


def test_senere_viser_avganger_frem_til_horisonten():
    alle = [til_avgang(leg(t), 3, [], 18, 11) for t in
            ("08:08", "08:38", "09:08", "09:38", "10:08", "10:38", "11:08", "11:38")]
    hoved, senere = del_opp(alle, KL("07:30"))
    assert [a.tid for a in senere] == ["08:38", "09:08", "09:38", "10:08"]  # minst 4, som før
    _, senere = del_opp(alle, KL("07:30"), til=KL("11:00"))
    assert [a.tid for a in senere][-1] == "10:38"


def test_forsinkelsen_stemmer_med_klokkeslettene_som_vises():
    """12:38 → 12:39:40 vises som «12:39», så forsinkelsen er +1 min, ikke +2."""
    from knirkefritt_app.status import _minutter
    t = lambda k: datetime.fromisoformat(f"2026-12-12T{k}+01:00")  # noqa: E731
    assert _minutter(t("12:38:00"), t("12:39:40")) == 1
    assert _minutter(t("12:38:00"), t("12:38:50")) == 0
    assert _minutter(t("12:38:30"), t("12:40:10")) == 2


def test_forsinket_avgang_sorteres_etter_ny_tid_og_anbefales_ikke_foran_en_som_gar_for():
    """4 Vestli planlagt 13:10, nå 13:14 · 2 Østerås 13:13. Begge fremme 23:00: ta Østerås 13:13."""
    vestli = til_avgang(leg("13:10", "13:14"), 3, [])
    oster = til_avgang(leg("13:13"), 3, [])
    naa = datetime.fromisoformat("2026-12-08T13:00:00+01:00")
    hoved, senere = del_opp([vestli, oster], naa)
    assert [a.tid for a in hoved + senere] == ["13:13", "13:10"]
    assert lag_dom([vestli, oster], naa).anbefalt == "13:13"


STENGT = {"id": "s", "reportType": "incident", "summary": [{"value": "Stengt: Ål–Geilo", "language": "no"}],
          "description": []}


def test_avvik_er_aldri_knirkefritt():
    """«Stengt: Ål–Geilo» på eneste tog: knirk med avviket som tittel, ikke knirkefritt."""
    a = til_avgang(leg("15:04", situasjoner=[STENGT]), 3, [])
    assert a.avvik == "Stengt: Ål–Geilo" and a.status == "knirk"
    naa = datetime.fromisoformat("2026-12-08T13:00:00+01:00")
    dom = lag_dom([a], naa)
    assert (dom.status, dom.tittel, dom.anbefalt) == ("knirk", "Stengt: Ål–Geilo", "15:04")


def test_avgang_uten_avvik_anbefales_foran_en_med():
    med = til_avgang(leg("15:04", situasjoner=[STENGT]), 3, [])
    uten = til_avgang(leg("15:34"), 3, [])
    naa = datetime.fromisoformat("2026-12-08T13:00:00+01:00")
    assert lag_dom([med, uten], naa).anbefalt == "15:34"


def test_felles_avvik_gjor_hele_strekningen_knirkete():
    """Gjelder avviket alle avgangene, står radene «I rute», men statusen er knirk."""
    from knirkefritt_app.status import uten_felles_hendelser
    alle = uten_felles_hendelser([til_avgang(leg(t, situasjoner=[STENGT]), 3, []) for t in ("15:04", "15:34")])
    assert [a.status for a in alle] == ["knirkefritt", "knirkefritt"]
    naa = datetime.fromisoformat("2026-12-08T13:00:00+01:00")
    assert lag_dom(alle, naa).tittel == "Stengt: Ål–Geilo"
