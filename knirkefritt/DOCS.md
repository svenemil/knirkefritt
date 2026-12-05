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

Sensorene viser alltid **den aktive strekningen**, altså den samme som appen viser. Om morgenen gjelder de Brakerøya → Oslo S, om ettermiddagen Oslo S → Brakerøya.

> Får du ikke kontakt med `localhost:8099`, kan du bruke vertsnavnet til tillegget i stedet. Det står på tilleggets infoside, for eksempel `http://a1b2c3d4-knirkefritt:8099/api/ha`.

Slik ser svaret fra `/api/ha` ut:

```json
{
  "strekning": "Brakerøya → Oslo S",
  "modus": "auto",
  "status": "knirkefritt",
  "tittel": "Knirkefritt",
  "anbefalt": "08:38",
  "beskrivelse": "Ta 08:38 · 08:08 har avvik",
  "avvik": true,
  "neste_tid": "08:08",
  "neste_forsinkelse_min": 6,
  "avganger": [
    {"tid": "08:08", "status": "knirk", "forsinkelse_min": 6, "spor": "2", "forventet": "08:14", "grunner": ["+6 min"]},
    {"tid": "08:38", "status": "knirkefritt", "forsinkelse_min": 0, "spor": "2", "forventet": "08:38", "grunner": []}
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

## Statusord

| Status | Betyr |
|---|---|
| `knirkefritt` | Avgangen går som planlagt (mindre enn terskelen forsinket, som standard 3 min) |
| `knirk` | Forsinket, eller det er en hendelse på strekningen |
| `innstilt` | Avgangen er innstilt |
