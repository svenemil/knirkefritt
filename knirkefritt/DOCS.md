# Knirkefritt

Knirkefritt svarer på spørsmålet **«Går toget mitt som det skal i dag?»** med sanntid fra Entur.

## Installasjon

1. Gå til **Innstillinger → Tillegg → Tilleggsbutikk** i Home Assistant.
2. Velg **⋮ → Repositories** og legg til `https://github.com/svenemil/knirkefritt`.
3. Finn **Knirkefritt** i listen og trykk **Installer**. Første bygging tar noen minutter.
4. Slå på **Vis i sidepanelet** og trykk **Start**.

## Valg

| Valg | Standard | Forklaring |
|---|---|---|
| `et_client_name` | `privat-knirkefritt` | Navnet Entur ser i `ET-Client-Name`. Entur ber om formatet `firma-app`, for eksempel `sven-knirkefritt`. |
| `log_level` | `info` | Hvor mye som logges. |

Strekninger og pendlerprofil endrer du i appen, under **Innstillinger**.

## Strekninger og favoritter

Trykk på strekningsnavnet øverst på Nå-siden for å bytte strekning.

- **Favoritter** vises øverst, med status og neste avgang. Trykk ★ for å legge til eller fjerne en favoritt.
- **Andre** strekninger ligger sammenfoldet under favorittene.
- **Legg til strekning:** Søk opp fra- og til-holdeplass. Hver holdeplass viser hvilke transportmidler som stopper der, for eksempel «Majorstuen · bane trikk buss». Appen sjekker hva som går direkte, for eksempel «bane 1, 2, 3, 4, 5 · hvert 2. min · ca. 5 min». Går flere transportmidler direkte, velger du ett. Sett gangtid til hver holdeplass. Motsatt retning legges til samtidig hvis du ikke slår det av.

Transportmidlene er **tog**, **bane** (T-bane), **trikk**, **buss** og **båt**. Har du strekninger med flere transportmidler, vises en merkelapp ved hver av dem i strekningsvelgeren.

Bare direkte avganger støttes. Bytter du underveis, legger du inn hver del som en egen strekning, for eksempel tog fra Brakerøya til Oslo S og bane fra Jernbanetorget til Majorstuen. Bytt mellom dem med ⇄ eller strekningsvelgeren.

Strekninger som brukes i pendlerprofilen må byttes ut der før du kan slette dem.

## Går ofte

Går det en avgang minst hvert 10. minutt, viser appen en enklere liste. Grensen endrer du under **Innstillinger → Går ofte**, og 0 slår funksjonen av.

```
● Knirkefritt · hvert 2. min · gå når du vil

21:45  4 Vestli via Majorstuen   ✓   om 2 min
21:48  2 Østerås                 ✓   gå 21:44    ← knirkefri
21:50  5 Sognsvann               ✓   gå 21:46
```

Avvik som «Stans i tunnelen» vises øverst, over listen.

## Bruk på mobilen

Appen finnes på to adresser:

- **I sidepanelet i Home Assistant** (ingress). Dette fungerer også i HA-appen på mobilen.
- **Som egen app på hjemskjermen.** Åpne `http://<ip-til-ha>:8099` i nettleseren på telefonen, for eksempel `http://homeassistant.local:8099`.
  - **iPhone:** Del → *Legg til på Hjem-skjerm*
  - **Android:** ⋮ → *Installer app*

  Utenfor hjemmenettet når du samme adresse via Twingate.

Port 8099 har ingen innlogging. Ikke åpne den mot internett. Bruk Twingate eller VPN.

## Sensorer i Home Assistant

Legg dette til i `configuration.yaml` og start Home Assistant på nytt:

```yaml
rest:
  - resource: http://localhost:8099/api/ha
    scan_interval: 60
    sensor:
      - name: Knirkefritt status
        unique_id: knirkefritt_status
        value_template: "{{ value_json.status }}"
        json_attributes: [tittel, beskrivelse, avganger, meldinger, modus, oppdatert]
      - name: Knirkefritt strekning
        unique_id: knirkefritt_strekning
        value_template: "{{ value_json.strekning }}"
      - name: Knirkefritt anbefalt avgang
        unique_id: knirkefritt_anbefalt
        value_template: "{{ value_json.anbefalt }}"
      - name: Knirkefritt gå senest
        unique_id: knirkefritt_gaa_senest
        value_template: "{{ value_json.gaa_senest }}"
        device_class: timestamp
      - name: Knirkefritt gå om
        unique_id: knirkefritt_gaa_om
        value_template: "{{ value_json.gaa_om_min }}"
        unit_of_measurement: min
      - name: Knirkefritt neste avgang
        unique_id: knirkefritt_neste_tid
        value_template: "{{ value_json.neste_tid }}"
      - name: Knirkefritt neste forsinkelse
        unique_id: knirkefritt_neste_forsinkelse
        value_template: "{{ value_json.neste_forsinkelse_min }}"
        unit_of_measurement: min
    binary_sensor:
      - name: Knirkefritt avvik
        unique_id: knirkefritt_avvik
        value_template: "{{ value_json.avvik }}"
        device_class: problem
```

Sensorene viser alltid **den aktive strekningen**, altså den samme som appen viser, også når du har valgt en annen strekning manuelt. Om morgenen gjelder de Brakerøya → Oslo S, om ettermiddagen Oslo S → Brakerøya.

> Får du ikke kontakt med `localhost:8099`, kan du bruke vertsnavnet til tillegget i stedet. Det står på tilleggets infoside, for eksempel `http://a1b2c3d4-knirkefritt:8099/api/ha`.

Slik ser svaret fra `/api/ha` ut:

```json
{
  "strekning": "Brakerøya → Oslo S",
  "modus": "auto",
  "status": "knirkefritt",
  "tittel": "Knirkefritt",
  "anbefalt": "08:38",
  "beskrivelse": "Ta 08:38, gå 08:20",
  "gangtid_min": 18,
  "gaa_senest": "2026-12-08T08:20:00+01:00",
  "gaa_om_min": 12,
  "gaa_senest_rask": "2026-12-08T08:27:00+01:00",
  "skynd_deg": false,
  "skynd_alternativ": null,
  "paa_vei": null,
  "avvik": true,
  "neste_tid": "08:08",
  "neste_forsinkelse_min": 6,
  "avganger": [
    {"tid": "08:08", "status": "knirk", "forsinkelse_min": 6, "spor": "2", "forventet": "08:14", "grunner": ["+6 min"], "gaa_senest": "07:56", "knirkefri": false},
    {"tid": "08:38", "status": "knirkefritt", "forsinkelse_min": 0, "spor": "2", "forventet": "08:38", "grunner": [], "gaa_senest": "08:20", "knirkefri": true}
  ],
  "meldinger": ["Signalfeil ved Lysaker"]
}
```

## Eksempel: varsel på mobilen

```yaml
automation:
  - alias: "Knirk på toget"
    trigger:
      - platform: state
        entity_id: binary_sensor.knirkefritt_avvik
        to: "on"
    condition:
      - condition: time
        after: "06:30:00"
        before: "17:30:00"
        weekday: [mon, tue, wed, thu, fri]
    action:
      - service: notify.mobile_app_telefon   # bytt til din telefon
        data:
          title: "Knirk: {{ states('sensor.knirkefritt_strekning') }}"
          message: "{{ state_attr('sensor.knirkefritt_status', 'beskrivelse') }}"
```

## Slik leser du listen

Avgangene står sortert etter avgangstid. Fargen viser hvordan **morgenen din** går, ikke bare toget:

| Farge | Betyr | Eksempel |
|---|---|---|
| Grønn, **KNIRKEFRITT** | Den tidligste avgangen du rekker uten å løpe, og som ikke er innstilt | 08:38 · «Gå 08:20 · om 14 min» |
| Gul, **SKYND DEG** | Et tidligere tog du rekker hvis du skynder deg | 08:23 · «Gå 08:12 · om 6 min» |
| Gul ramme, **HALVKNIRK** | Som KNIRKEFRITT, men toget er kort (færre vogner) og har mye plass | 08:38 · «5 av 10 vogner» |
| Oransje, **STÅPLASS** | Et tidligere tog du rekker, men med ståplass eller fullt der du går på | 08:08 · «Gå 07:50 · om 10 min» |
| Oransje, **KORT TOG** | Et tidligere tog med færre vogner enn vanlig, og ikke mye plass (eller ukjent belegg) | 08:08 · «5 av 10 vogner» |
| Blå kant | For sent å gå hjemmefra, men toget har ikke gått. Blir stående til det går. | 08:08 · «Toget går om 2 min» |
| Nedtonet | Innstilt | 08:08 · Innstilt |

Avganger etter den grønne vises kompakt under **Senere**. Listen går frem til pendlervinduet for strekningen slutter, men høyst 3 timer frem (minst 4 og høyst 8 avganger).

Grønn krever sitteplass: 30 minutter stående er ikke en knirkefri morgen. Toget med ståplass blir likevel stående i listen, så du kan ta det hvis du må rekke noe.

Kort tog finner appen fra Vy sitt varsel «Færre vogner» på avgangen. Antall vogner vises i oransje på raden når Vy oppgir det. Trykk på teksten for å se Vy sin forklaring.

### Siste 24 timer

Nederst på Nå-skjermen ligger historikken over varsler fra Vy og Bane NOR de siste 24 timene, for linjene på strekningen. Panelet er lukket som standard. Trykk på en linje for å se hver versjon av teksten. Knirkefritt henter varslene hvert 5. minutt og lagrer dem selv, fordi Entur bare viser siste versjon.

### Fremover

Fanen **Fremover** viser alle avgangene i begge pendlerretningene: resten av dagen i dag, og hele døgnet for hver dag til og med neste pendlerdag. Mandag kveld er det resten av dagen og tirsdag. Lørdag kveld er det resten av dagen, søndag og mandag.

- Hver dag og hver retning er en seksjon du kan åpne og lukke. Alt er lukket når du åpner fanen.
- **Merket** på seksjonen viser den dårligste statusen og hvor mange avganger som har den:
  | Merke | Betyr |
  |---|---|
  | ✓ | Alt i orden |
  | 1 halvknirk | Kort tog med mye plass |
  | 2 knirk | Avvik, buss for tog, ståplass, kort tog uten mye plass, eller forsinket |
  | varsel | Et varsel, for eksempel planlagt arbeid, uten at en bestemt avgang er rammet |
  | 1 innstilt | Innstilte avganger |
- Radene er som under **Senere**, men uten gå-tider. Varsler står over avgangene.
- Fanen får en **oransje prikk** ved knirk eller innstilte avganger. Halvknirk gir ikke prikk.
- Bare pendlerstrekningene er med.

Dette er en prognose. Rutetider, planlagt arbeid, buss for tog, kort tog og beleggsprognose ligger ofte i Entur kvelden før, men akutte avvik kommer først samme morgen.

### Statistikk

Fanen **Statistikk** viser hvordan pendleravgangene har gått. Knirkefritt lagrer selv hvordan hver avgang i pendlervinduene gikk, fra du installerte versjon 0.7.3 (data fra 0.7.0–0.7.2 ble slettet, se endringsloggen), fordi Entur bare har faktiske tider for i dag.

- **Oppsummering:** andel i rute, innstilte, kort tog, knirkefrie avganger og knirkefrie dager med din første faste avgang (⭐).
- **Per avgang:** andel i rute, median og største forsinkelse ved ankomst, innstilte og kort tog. Trykk på en avgang for en stolpe per dag: høyden er forsinkelsen, fargen er status (grønn knirkefri, gul kort tog/avvik, rød forsinket, ✕ innstilt).
- **I rute** betyr fremme mindre enn terskelen forsinket (standard 3 min). **Knirkefri** betyr i rute, uten avvik, ståplass eller kort tog.
- Velg strekning og periode (20 dager eller 3 måneder) øverst. Bare pendlerstrekningene er med.
- Bare avganger med sanntid fra Entur telles. Utpå dagen sender Entur bare rutetider for morgenens tog, og de får ikke overskrive det som ble lagret i sanntid.

### Belegg

Tre små personer viser hvor fullt toget er der du går på. Dataene er Vy sin prognose, via Entur.

| Ikon | Betyr |
|---|---|
| ● ○ ○ | Mye plass |
| ● ● ○ (oransje) | Få seter. Står også i statuslinjen: «· få seter» |
| ● ● ● (rød) | Ståplass eller fullt |

Mangler data, vises ikke ikonet.

Litt forsinkelse gjør ikke morgenen knirkete. Et tog som er 3 minutter forsinket kan være grønt, og forsinkelsen vises med ⚠ og ny tid på samme rad.

Øverst står én statuslinje:

- **● Knirkefritt · ta 08:38, gå 08:20**: det finnes et tog du rekker rolig
- **● Knirkefritt · ta 08:08, gå 07:50 · få seter**: som over, men det er få ledige seter
- **● Halvknirk · ta 08:38, gå 08:20 · kort tog (5 av 10 vogner), mye plass**: toget er kort, men har mye plass
- **● Ståplass · ta 08:08, gå 07:50**: togene du rekker rolig har bare ståplass
- **● Kort tog · ta 08:08, gå 07:50**: togene du rekker rolig er korte og har ikke mye plass
- **● Buss for tog · neste vanlige tog i morgen 05:35**: det går ingen tog akkurat nå
- **● Skynd deg · ta 08:23, gå senest 08:12**: du rekker bare et tog hvis du skynder deg
- **● Ingen tog du rekker**: alt du rekker er innstilt

Gangtiden setter du under **Innstillinger → Strekninger**, både i vanlig tempo og når du skynder deg.

### I Home Assistant

- `anbefalt` er den grønne avgangen, og `gaa_senest` er når du må gå.
- Finnes det ingen grønn avgang, er `anbefalt` den gule, `skynd_deg` er `true` og `gaa_senest` er siste frist når du skynder deg.
- `skynd_alternativ` er et tidligere tog du rekker hvis du skynder deg, ellers `null`:

```json
"skynd_alternativ": {
  "tid": "08:23",
  "gaa_senest": "2026-12-08T08:12:00+01:00",
  "gaa_om_min": 6,
  "fremme": "08:56",
  "tidligere_fremme_min": 15,
  "status": "knirkefritt"
}
```

  `beskrivelse` blir da for eksempel:

  > Ta 08:38, gå 08:20 · eller skynd deg til 08:23 (gå senest 08:12, fremme 08:56)

- `paa_vei` er toget du er på vei til, mens det fortsatt ikke har gått (`null` ellers):

```json
"paa_vei": {"tid": "08:08", "forventet": "08:13", "gaar_om_min": 10, "forsinkelse_min": 5,
            "innstilt": false, "status": "knirk", "spor": "2"}
```

- `belegg` er belegget på den anbefalte avgangen: `mye_plass`, `faa_seter`, `staaplass`, `fullt` eller `null`.
- `staaplass_alternativ` er et tidligere tog med ståplass, ellers `null`:

```json
"staaplass_alternativ": {"tid": "08:08", "gaa_senest": "2026-12-08T07:50:00+01:00", "fremme": "08:41", "belegg": "staaplass"}
```

- Hver avgang i `avganger` har `knirkefri: true/false` og `belegg`.
- Går det buss for tog, er `buss_for_tog: true` og `bytter` er stedene du bytter, for eksempel `["Drammen"]` for buss Sande → Drammen og R13 videre. Det samme gjelder hver avgang i `avganger`. `avvik` er da `"Buss for tog"`.
- `transportmiddel` er `tog`, `bane`, `trikk`, `buss` eller `båt`, og `intervall_min` er typisk tid mellom avgangene.

### Varsel kvelden før

`/api/ha` har `fremover` med varslene for dagene i fanen Fremover:

```json
"fremover": {
  "varsel": true,
  "dager": ["Mandag 14. des."],
  "varsler": ["Mandag 14. des. · Brakerøya → Oslo S: Planlagt arbeid Drammen–Stokke",
              "Mandag 14. des. · Brakerøya → Oslo S: 07:08 innstilt"]
}
```

Legg `fremover` til i `json_attributes` på `sensor.knirkefritt_status`, og bruk for eksempel:

```yaml
automation:
  - alias: "Knirk i morgen"
    trigger:
      - platform: time
        at: "21:00:00"
    condition:
      - condition: template
        value_template: "{{ state_attr('sensor.knirkefritt_status', 'fremover').varsel }}"
    action:
      - service: notify.mobile_app_telefon
        data:
          title: "Knirk fremover"
          message: "{{ state_attr('sensor.knirkefritt_status', 'fremover').varsler | join('\n') }}"
```

### Varsel når det er tid for å gå

`sensor.knirkefritt_ga_senest` er et tidspunkt som du kan bruke direkte som trigger:

```yaml
automation:
  - alias: "Tid for å gå til toget"
    trigger:
      - platform: time
        at: sensor.knirkefritt_ga_senest
        offset: "-00:05:00"          # fem minutter før du må gå
    condition:
      - condition: time
        weekday: [mon, tue, wed, thu, fri]
    action:
      - service: notify.mobile_app_telefon
        data:
          title: "Gå om 5 min"
          message: "{{ state_attr('sensor.knirkefritt_status', 'beskrivelse') }}"
```

Navnet på entiteten lages av sensornavnet, så sjekk under **Innstillinger → Enheter og tjenester → Entiteter** at den heter `sensor.knirkefritt_ga_senest` hos deg.

## Statusord

`status` i `/api/ha` sier hvordan morgenen din går:

| Status | Betyr |
|---|---|
| `knirkefritt` | Du rekker et tog uten å løpe, og får sitteplass |
| `halvknirk` | Som `knirkefritt`, men toget er kort (se `kort_tog` og `vogner`) |
| `knirk` | Du rekker bare et tog hvis du skynder deg, bare tog med ståplass eller korte tog, eller det går buss for tog |
| `innstilt` | Ingen tog du rekker går |

Hver avgang har sin egen `status`, som gjelder selve toget:

| Status | Betyr |
|---|---|
| `knirkefritt` | Går som planlagt (mindre enn terskelen forsinket, som standard 3 min) |
| `knirk` | Forsinket, eller det er en hendelse på strekningen |
| `innstilt` | Innstilt |

`binary_sensor.knirkefritt_avvik` slår seg på når et av togene i listen har avvik, også når morgenen din likevel er knirkefri.
