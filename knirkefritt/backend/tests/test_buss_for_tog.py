"""Buss for tog: reiser med buss, kanskje med bytte, som avganger i listen.

Testdataene følger formatet fra Entur slik vi så det for Sande → Oslo S under planlagt arbeid
Drammen–Stokke (desember 2026): buss Sande → Drammen og R13 videre, eller buss hele veien.
"""

from datetime import datetime, timedelta

from knirkefritt_app.status import (
    del_opp, lag_dom, nyttige_bussreiser, til_avgang, til_bussreise,
)

DATO = "2026-12-19T"
KL = lambda k: datetime.fromisoformat(f"{DATO}{k}:00+01:00")  # noqa: E731
ARBEID = {"id": "NSB:SX:1", "reportType": "general",
          "summary": [{"value": "Planlagt arbeid: Drammen–Stokke", "language": "no"}], "description": []}


def gange(minutter: int, fra="Sande stasjon", til="Sande stasjon (buss)") -> dict:
    return {"mode": "foot", "duration": minutter * 60, "fromPlace": {"name": fra}, "toPlace": {"name": til},
            "fromEstimatedCall": None, "toEstimatedCall": None, "situations": []}


def kjoring(fra: str, til: str, avgang: str, ankomst: str, linje: str | None = None,
            forventet: str | None = None, spor: str | None = None, situasjoner=None) -> dict:
    buss = linje is None
    return {
        "mode": "bus" if buss else "rail",
        "transportSubmode": "railReplacementBus" if buss else "regionalRail",
        "duration": 0,
        "fromPlace": {"name": fra}, "toPlace": {"name": til},
        "line": {"id": "VYG:Line:BFT1" if buss else f"VYG:Line:{linje}", "publicCode": None if buss else linje},
        "serviceJourney": {"id": f"VYG:ServiceJourney:{linje or 'buss'}-{avgang}"},
        "fromEstimatedCall": {
            "aimedDepartureTime": f"{DATO}{avgang}:00+01:00",
            "expectedDepartureTime": f"{DATO}{forventet or avgang}:00+01:00",
            "realtime": True, "cancellation": False, "occupancyStatus": None,
            "quay": {"publicCode": spor}, "destinationDisplay": {"frontText": til},
        },
        "toEstimatedCall": {"aimedArrivalTime": f"{DATO}{ankomst}:00+01:00",
                            "expectedArrivalTime": f"{DATO}{ankomst}:00+01:00", "cancellation": False},
        "situations": situasjoner or [],
    }


BUSS_OG_TOG = [gange(3), kjoring("Sande stasjon (buss)", "Drammen stasjon", "22:54", "23:25",
                                 situasjoner=[ARBEID]),
               gange(4, "Drammen stasjon", "Drammen stasjon"),
               kjoring("Drammen stasjon", "Oslo S", "23:35", "23:58", linje="R13", spor="3")]
BARE_BUSS = [kjoring("Sande stasjon", "Oslo S", "22:40", "23:50")]
TRE_DELER = [kjoring("Gol stasjon", "Ål stasjon", "14:05", "14:22", linje="F4", spor="1"),
             kjoring("Ål stasjon", "Geilo stasjon", "14:35", "15:20"),
             kjoring("Geilo stasjon", "Finse stasjon", "15:40", "16:40", linje="F4", spor="2")]


def test_buss_og_tog_blir_en_avgang_med_to_deler():
    a = til_bussreise(BUSS_OG_TOG, 3, [], gangtid_min=10)
    assert (a.tid, a.forventet_ankomst, a.bytter) == ("22:54", KL("23:58"), 1)
    assert a.linje == "Buss til Drammen, R13 videre"
    assert [(d.buss, d.fra, d.til, d.linje, d.spor) for d in a.deler] == [
        (True, "Sande (buss)", "Drammen", None, None), (False, "Drammen", "Oslo S", "R13", "3")]
    assert a.linje_id == "VYG:Line:R13"  # varslene på R13 gjelder også denne reisen


def test_buss_for_tog_er_alltid_knirk():
    a = til_bussreise(BUSS_OG_TOG, 3, [], gangtid_min=10)
    assert (a.status, a.avvik, a.grunner, a.buss_for_tog) == ("knirk", "Buss for tog", ["Buss for tog"], True)
    assert [m.tittel for m in a.meldinger] == ["Planlagt arbeid: Drammen–Stokke"]


def test_gangtid_til_bussholdeplassen_legges_til():
    """10 min til stasjonen + 3 min fra stasjonen til bussen: gå 22:41, ikke 22:44."""
    a = til_bussreise(BUSS_OG_TOG, 3, [], gangtid_min=10, gangtid_rask_min=6)
    assert (a.gaa_senest, a.gaa_senest_rask) == (KL("22:41"), KL("22:45"))
    b = til_bussreise(BARE_BUSS, 3, [], gangtid_min=10)  # bussen går fra stasjonen
    assert b.gaa_senest == KL("22:30")


def test_navn_pa_reisen():
    assert til_bussreise(BARE_BUSS, 3, []).linje == "Buss"
    a = til_bussreise(TRE_DELER, 3, [])
    assert (a.linje, a.bytter, a.spor) == ("F4 til Ål, buss videre · 2 bytter", 2, "1")


def test_forsinket_buss_viser_forsinkelsen():
    forsinket = [kjoring("Sande stasjon", "Oslo S", "22:40", "23:50", forventet="22:46")]
    a = til_bussreise(forsinket, 3, [])
    assert a.grunner == ["+6 min", "Buss for tog"]


def tog(avgang: str, ankomst: str):
    return til_avgang(kjoring("Sande stasjon", "Oslo S", avgang, ankomst, linje="RE11", spor="2"), 3, [])


def test_ekte_buss_for_tog_fra_aas():
    """Slik Entur sendte det 14. des.: R23x Ås stasjon → Oslo S Trelastgata, uten gangledd."""
    leg = kjoring("Ås stasjon", "Oslo S Trelastgata", "07:01", "07:34")
    leg["line"] = {"id": "VYG:Line:R23x", "publicCode": "R23x"}
    a = til_bussreise([leg], 3, [], gangtid_min=7)
    assert (a.linje, a.tid, a.status, a.bytter) == ("Buss R23x", "07:01", "knirk", 0)
    assert (a.deler[0].linje, a.deler[0].fra, a.deler[0].til) == ("R23x", "Ås", "Oslo S Trelastgata")
    assert a.gaa_senest.strftime("%H:%M") == "06:54"
    # R21 07:15 er fremme samtidig og anbefales, men bussen står i listen før den
    t = tog("07:15", "07:34")
    alle = nyttige_bussreiser([a], [t]) + [t]
    assert lag_dom(alle, KL("06:47")).anbefalt == "07:15"
    assert [x.tid for x in del_opp(alle, KL("06:47"))[0]] == ["07:01", "07:15"]


def test_alle_busser_vises_ogsaa_naar_toget_er_raskere():
    tidlig = til_bussreise(BARE_BUSS, 3, [])  # 22:40 → 23:50
    sen = til_bussreise(BUSS_OG_TOG, 3, [])  # 22:54 → 23:58
    # Tog 22:50 → 23:30 er raskere, men bussen 22:40 skal likevel stå i listen
    assert [b.tid for b in nyttige_bussreiser([tidlig, sen], [tog("22:50", "23:30")])] == ["22:40", "22:54"]
    # Uten dobbelt
    assert [b.tid for b in nyttige_bussreiser([tidlig, tidlig, sen], [])] == ["22:40", "22:54"]


def test_bare_buss_gir_buss_for_tog_i_statuslinjen():
    a = til_bussreise(BUSS_OG_TOG, 3, [], gangtid_min=10)
    dom = lag_dom([a], KL("22:00"))
    assert (dom.status, dom.tittel, dom.anbefalt) == ("knirk", "Buss for tog", "22:54")


def test_tog_anbefales_foran_buss():
    buss = til_bussreise(BARE_BUSS, 3, [])  # 22:40
    t = tog("23:05", "23:40")
    assert lag_dom([buss, t], KL("22:00")).anbefalt == "23:05"
    hoved, senere = del_opp([buss, t], KL("22:00"))
    assert [a.tid for a in hoved] == ["22:40", "23:05"]  # bussen vises før toget, som alternativ


# ---------- MIDLERTIDIG: testvarsel ----------
import asyncio  # noqa: E402

from knirkefritt_app.innstillinger import Strekning  # noqa: E402
from knirkefritt_app.main import TZ, aktivt_testvarsel, bft_tider, finn_buss_for_tog  # noqa: E402


def _s(id, fra, til, transport="rail"):
    return Strekning(id=id, fra=fra, fra_navn=id.split("-")[0].title(), til=til,
                     til_navn=id.split("-")[1].title(), transport=transport)


class FalskEntur:
    def __init__(self, treff_etter: int | None):
        self.kall, self.treff_etter = [], treff_etter

    async def bussreiser(self, fra, til, antall=12, tid=None):
        self.kall.append((fra, til, tid))
        if self.treff_etter is not None and len(self.kall) > self.treff_etter:
            return [[gange(3), kjoring("Sande stasjon (buss)", "Drammen", "10:05", "10:35")]]
        return []


def test_bft_tider_er_naa_og_kl_10_og_23_en_uke_frem():
    t = datetime(2026, 12, 12, 14, 0, tzinfo=TZ)
    tider = bft_tider(t)
    assert tider[0] == t and tider[1].hour == 23 and len(tider) == 1 + 1 + 7 * 2


def test_testvarsel_en_retning_per_par_og_bare_tog():
    strekninger = [_s("sande-oslo", "A", "B"), _s("oslo-sande", "B", "A"), _s("x-y", "C", "D", "metro")]
    entur = FalskEntur(None)
    assert asyncio.run(finn_buss_for_tog(entur, strekninger, datetime(2026, 12, 12, 14, tzinfo=TZ))) is None
    assert {(f, t) for f, t, _ in entur.kall} == {("A", "B")}


def test_testvarsel_tekst_ved_treff():
    entur = FalskEntur(2)
    funn = asyncio.run(finn_buss_for_tog(entur, [_s("sande-oslo", "A", "B")],
                                         datetime(2026, 12, 12, 14, tzinfo=TZ)))
    tekst, avgang = funn
    assert tekst.startswith("Buss for tog i Entur for Sande → Oslo, ") and "Si fra til Claude" in tekst
    # Banneret vises til bussen har gått
    assert aktivt_testvarsel(funn, avgang - timedelta(minutes=1)) == tekst
    assert aktivt_testvarsel(funn, avgang + timedelta(minutes=1)) is None
    assert aktivt_testvarsel(None, avgang) is None
