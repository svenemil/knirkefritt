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
- **Legg til strekning:** Søk opp fra- og til-stasjon. Appen sjekker at det går direkte tog, for eksempel «Direkte tog: L1, R12, R13 · hvert 10. min · ca. 4 min». Sett gangtid til hver stasjon. Motsatt retning legges til samtidig hvis du ikke slår det av.

Bare direkte tog støttes foreløpig. Strekninger som brukes i pendlerprofilen må byttes ut der før du kan slette dem.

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
  "beskrivelse": "Ta 08:38 · 08:08 har avvik · gå 08:20",
  "gangtid_min": 18,
  "gaa_senest": "2026-12-08T08:20:00+01:00",
  "gaa_om_min": 12,
  "gaa_senest_rask": "2026-12-08T08:27:00+01:00",
  "skynd_deg": false,
  "avvik": true,
  "neste_tid": "08:08",
  "neste_forsinkelse_min": 6,
  "avganger": [
    {"tid": "08:08", "status": "knirk", "forsinkelse_min": 6, "spor": "2", "forventet": "08:14", "grunner": ["+6 min"], "gaa_senest": "07:56"},
    {"tid": "08:38", "status": "knirkefritt", "forsinkelse_min": 0, "spor": "2", "forventet": "08:38", "grunner": [], "gaa_senest": "08:20"}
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

## Eksempel: «tid for å gå»

Under **Innstillinger** i appen setter du gangtiden til perrongen for hver strekning, både i vanlig tempo og når du skynder deg. For eksempel 18 og 11 minutter til Brakerøya, og 12 minutter til Oslo S. Da får du dette:

| Klokka (toget går 08:08) | Appen viser |
|---|---|
| 07:45 | «Gå 07:50 · om 5 min» |
| 07:53 | «Skynd deg · gå 07:57 · om 4 min» (oransje) |
| 07:58 | Toget skjules, fordi du ikke rekker det |

- Er toget forsinket, regnes tidene ut fra når det faktisk går.
- `skynd_deg` er `true` når den anbefalte avgangen bare rekkes hvis du skynder deg.

### Skynde seg eller gå rolig?

Når du bare rekker toget hvis du skynder deg, anbefaler ikke appen noe. Den viser begge valgene, så du kan bestemme selv:

```
Ta 08:08 eller 08:38
SKYND DEG  08:08              Gå 07:57 · om 4 min · fremme 08:41
GÅ ROLIG   08:38  +30 min         Gå 08:20 · om 27 min · fremme 09:11
```

I Home Assistant finner du det samme i `rolig_alternativ`, og `beskrivelse` blir for eksempel:

> Skynd deg til 08:08 (gå senest 07:57, fremme 08:41), eller gå rolig til 08:38 (gå 08:20, fremme 09:11)

```json
"rolig_alternativ": {
  "tid": "08:38",
  "gaa_senest": "2026-12-08T08:20:00+01:00",
  "gaa_om_min": 27,
  "fremme": "09:11",
  "senere_fremme_min": 30,
  "status": "knirkefritt"
}
```

### På vei til stasjonen

Når det er for sent å gå hjemmefra til et tog, forsvinner det ikke fra listen. Det blir stående til det har gått fra perrongen, slik at du kan følge med mens du går. Statuskortet øverst anbefaler bare tog du rekker hjemmefra.

```
08:08 → 08:13   ⚠ +5 min
                Toget går om 10 min
                Spor 2 · R13 · fremme 08:46
```

I Home Assistant ligger dette i `paa_vei` (`null` når det ikke finnes noe slikt tog):

```json
"paa_vei": {"tid": "08:08", "forventet": "08:13", "gaar_om_min": 10, "forsinkelse_min": 5,
            "innstilt": false, "status": "knirk", "spor": "2"}
```

`rolig_alternativ` er `null` når du har god tid, eller når det ikke finnes noe senere tog du rekker i vanlig tempo.
- `sensor.knirkefritt_ga_senest` er et tidspunkt som du kan bruke direkte som trigger:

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

| Status | Betyr |
|---|---|
| `knirkefritt` | Avgangen går som planlagt (mindre enn terskelen forsinket, som standard 3 min) |
| `knirk` | Forsinket, eller det er en hendelse på strekningen |
| `innstilt` | Avgangen er innstilt |
