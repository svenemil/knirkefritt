"""Stengt strekning med buss for tog, slik det var på R12 21. desember 2026.

Vestfossen–Mjøndalen var stengt på grunn av strømproblemer. R12 hadde varslene, F5 kjørte samme
vei uten å stoppe der og hadde ingen varsler, og Vy kjørte busser i skytteltrafikk.
"""

import asyncio

from knirkefritt_app import entur as entur_modul
from knirkefritt_app.status import marker_usikre, til_avgang, til_bussreise, til_melding

DATO = "2026-12-21T"


def sit(tittel: str, tekst: str = "", rapport: str = "incident") -> dict:
    return {"id": tittel, "reportType": rapport, "summary": [{"value": tittel, "language": "no"}],
            "description": [{"value": tekst, "language": "no"}] if tekst else []}


STENGT = sit("Stengt: Vestfossen–Mjøndalen", "Vestfossen–Mjøndalen er stengt for togtrafikk.")
BFT = sit("Buss for tog Mjøndalen–Vestfossen", "Vi kjører busser i skytteltrafikk.")
PLANLEGGER = sit("Planlegger alternativ transport Vestfossen–Mjøndalen")
INNSTILT = sit("Innstilt Vestfossen–Mjøndalen")
ASKER = sit("Færre spor: Asker stasjon")


def tog(linje: str, avgang: str, ankomst: str, mellom: list[str], situasjoner=None,
        fra="Kongsberg stasjon", til="Oslo S") -> dict:
    return {
        "mode": "rail", "transportSubmode": "local",
        "line": {"id": f"VYG:Line:{linje}", "publicCode": linje},
        "serviceJourney": {"id": f"{linje}-{avgang}"},
        "fromPlace": {"name": fra}, "toPlace": {"name": til},
        "intermediateQuays": [{"name": f"{n} stasjon"} for n in mellom],
        "fromEstimatedCall": {"aimedDepartureTime": f"{DATO}{avgang}:00+01:00",
                              "expectedDepartureTime": f"{DATO}{avgang}:00+01:00",
                              "realtime": True, "cancellation": False, "quay": {"publicCode": "1"}},
        "toEstimatedCall": {"aimedArrivalTime": f"{DATO}{ankomst}:00+01:00",
                            "expectedArrivalTime": f"{DATO}{ankomst}:00+01:00", "cancellation": False},
        "situations": situasjoner or [],
    }


R12_STOPP = ["Darbu", "Vestfossen", "Hokksund", "Steinberg", "Mjøndalen", "Gulskogen", "Drammen"]


def avganger(legs):
    return [til_avgang(leg, 3, []) for leg in legs]


def test_buss_for_tog_vinner_over_planlegger_paa_raden():
    a = til_avgang(tog("R12", "08:35", "09:51", R12_STOPP, [PLANLEGGER, ASKER, INNSTILT, STENGT, BFT]), 3, [])
    assert a.avvik == "Buss for tog Mjøndalen–Vestfossen"
    b = til_avgang(tog("R12", "09:34", "10:51", R12_STOPP, [PLANLEGGER, INNSTILT, STENGT]), 3, [])
    assert b.avvik == "Stengt: Vestfossen–Mjøndalen"


def test_tog_uten_varsel_gjennom_stengt_strekning_er_usikkert():
    """F5 11:17 stopper ikke på Vestfossen eller Mjøndalen, men kjører samme vei."""
    alle = marker_usikre(avganger([
        tog("R12", "10:35", "11:51", R12_STOPP, [BFT, STENGT]),
        tog("F5", "11:17", "12:25", ["Drammen", "Asker", "Lysaker"]),
    ]))
    f5 = alle[1]
    assert (f5.status, f5.avvik) == ("knirk", "Usikker: Vestfossen–Mjøndalen stengt")
    assert alle[0].avvik == "Buss for tog Mjøndalen–Vestfossen"


def test_stengt_utenfor_din_strekning_gir_ingen_usikre():
    """Drammen → Oslo S: varselet følger R12-linjen, men strekningen din går ikke der."""
    alle = marker_usikre(avganger([
        tog("R12", "09:17", "09:53", ["Asker", "Sandvika", "Lysaker"], [STENGT], fra="Drammen stasjon"),
        tog("R13", "09:35", "10:11", ["Brakerøya", "Lier", "Asker"], fra="Drammen stasjon"),
    ]))
    assert alle[1].status == "knirkefritt" and alle[1].avvik is None


def test_tom_grunn_fra_vy_fjernes():
    m = til_melding(sit("Toget er innstilt mellom Oslo S og Kongsberg på grunn av ."))
    assert m.tittel == "Toget er innstilt mellom Oslo S og Kongsberg."
    assert til_melding(sit("Innstilt", "   ")).tekst is None


def _bit(mode, fra, til, avgang=None, ankomst=None, sekunder=0, linje=None):
    if mode == "foot":
        return {"mode": "foot", "duration": sekunder, "fromPlace": {"name": fra}, "toPlace": {"name": til},
                "fromEstimatedCall": None, "toEstimatedCall": None, "situations": []}
    leg = tog(linje, avgang, ankomst, [], fra=fra, til=til)
    if mode == "bus":
        leg |= {"mode": "bus", "transportSubmode": "railReplacementBus"}
    return leg


def test_tog_gange_og_buss_drammen_hokksund():
    """R12 til Mjøndalen, 103 m fra spor 2 til holdeplass C, buss 09:04 videre."""
    a = til_bussreise([
        _bit("rail", "Drammen stasjon", "Mjøndalen stasjon", "08:43", "08:52", linje="R12"),
        _bit("foot", "Mjøndalen stasjon", "Mjøndalen stasjon", sekunder=90),
        _bit("bus", "Mjøndalen stasjon", "Hokksund stasjon", "09:04", "09:14", linje="R12"),
    ], 3, [], 10)
    assert a.linje == "R12 til Mjøndalen, buss videre" and a.bytter == 1
    assert (f"{a.forventet_avgang:%H:%M}", f"{a.forventet_ankomst:%H:%M}") == ("08:43", "09:14")


def test_gange_etter_bussen_kommer_med_i_ankomsten():
    """F5-bussen stopper på Strømsø torg 09:20; du er på Drammen stasjon 09:22."""
    a = til_bussreise([
        _bit("bus", "Kongsberg stasjon Baneveien", "Strømsø torg", "08:40", "09:20", linje="F5"),
        _bit("foot", "Strømsø torg", "Drammen stasjon", sekunder=100),
    ], 3, [], 10)
    assert f"{a.forventet_ankomst:%H:%M}" == "09:22" and a.deler[0].til == "Strømsø torg"


def test_bussreiser_spør_uten_innstilte_tog():
    sendt = []

    class Svar:
        def raise_for_status(self):
            pass

        def json(self):
            return {"data": {"trip": {"tripPatterns": []}}}

    class Http:
        async def post(self, url, json):
            sendt.append(json["query"])
            return Svar()

    klient = entur_modul.EnturKlient("test")
    klient._http = Http()
    asyncio.run(klient.bussreiser("a", "b"))
    asyncio.run(klient.direkte_reiser("a", "b"))
    assert "includeRealtimeCancellations" not in sendt[0]
    assert "includeRealtimeCancellations" in sendt[1]
