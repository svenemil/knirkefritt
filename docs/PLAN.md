# Plan for Knirkefritt

Denne planen bygger videre på [README](../README.md). Den beskriver hvordan Knirkefritt skal se ut på mobil og hvordan den kobles til Home Assistant.

## Forutsetninger

- Home Assistant kjører på **HAOS**, så Knirkefritt leveres som et **HA-tillegg (add-on)**.
- Det finnes **ingen MQTT-broker ennå**, men den kommer snart. Løsningen fungerer uten, og tar MQTT i bruk av seg selv når Mosquitto er installert.
- **Fjerntilgang ordnes med Twingate.** Knirkefritt trenger derfor ingen egen innlogging. Den er bare tilgjengelig på hjemmenettet, eller via Twingate.

## Arkitektur

```
┌──────────────────────── HA-tillegg: Knirkefritt ──────────────────────────┐
│  innhenting (hvert 1. min i rush, ellers 5)  →  SQLite  →  beregning      │
│                                                    ↓                      │
│          FastAPI:  /api/...   +   PWA-filer   +   (MQTT når tilgjengelig) │
└──────────────┬──────────────────────────┬─────────────────────────┬───────┘
     ingress (HA-sidemeny)        port 8099 (LAN/Twingate)      HA REST/MQTT
                                   → PWA på hjemskjerm           → sensorer
```

| Del | Valg |
|---|---|
| Backend | Python + FastAPI, APScheduler, SQLite (SQLModel) |
| Frontend | SvelteKit (statisk bygg) som PWA, egne CSS-variabler |
| Kjøring | HA-tillegg (Docker-image), `ingress: true` og `services: [mqtt:want]` |

### To veier inn til appen

1. **Ingress:** Knirkefritt vises i sidemenyen i HA og i HA-appen på mobilen.
2. **Direkte port (8099):** Dette er adressen som brukes når appen legges på hjemskjermen som PWA, for eksempel `http://homeassistant.local:8099`. Med ingress går det dårlig, fordi adressen der ligger bak HA-innloggingen. Twingate gir tilgang utenfra.

## Mobilgrensesnittet

### «Nå»-skjermen

```
┌─────────────────────────────┐
│ Brakerøya → Oslo S  ▾   ◐   │  ← trykk for å bytte strekning · tema
│ Auto · morgen               │  ← hvorfor denne strekningen vises
│                             │
│  ┌───────────────────────┐  │
│  │ ✅ Knirkefritt        │  │
│  │ Ta 08:38              │  │
│  └───────────────────────┘  │
│                             │
│  08:08  ⚠️ +6 min           │
│         Kort togsett (3/6)  │
│  ─────────────────────────  │
│  08:38  ✅ I rute           │
│         Normal kapasitet    │
│                             │
│  ℹ️ Signalfeil Lysaker      │
├─────────────────────────────┤
│   Nå     Statistikk   Innst.│
└─────────────────────────────┘
```

### Velge strekning

Når du trykker på strekningsnavnet, åpnes et ark nederfra:

```
┌─────────────────────────────┐
│ Velg strekning              │
│                             │
│ ● Auto (følger døgnet)      │
│ ─────────────────────────── │
│ ○ Brakerøya → Oslo S        │
│ ○ Oslo S → Brakerøya        │
│                       [ ⇅ ] │  ← snu retning med ett trykk
│ + Legg til strekning        │
└─────────────────────────────┘
```

Du kan også sveipe sidelengs på overskriften for å snu retningen.

### Automatisk retning ut fra tid på døgnet

I innstillingene lager du en **pendlerprofil**. Den bestemmer hvilken strekning som vises når:

```yaml
pendling:
  - navn: Jobb
    morgen:
      strekning: Brakerøya → Oslo S
      fra: "05:00"
      til: "11:00"
      mine_avganger: ["08:08", "08:38"]
    ettermiddag:
      strekning: Oslo S → Brakerøya
      fra: "11:00"
      til: "23:59"
      mine_avganger: ["16:12", "16:42"]
    dager: [man, tir, ons, tor, fre]
helg: siste_valgte   # i helgen vises strekningen du valgte sist
```

Slik virker det:

| Tidspunkt | Hva appen viser |
|---|---|
| Tirsdag 07:50 | Brakerøya → Oslo S, «Auto · morgen» |
| Tirsdag 15:30 | Oslo S → Brakerøya, «Auto · ettermiddag» |
| Tirsdag 15:30, etter at du har valgt motsatt retning selv | Brakerøya → Oslo S, «Manuelt · tilbake til auto 23:59». Et manuelt valg varer til neste tidsvindu starter. |
| Lørdag 12:00 | Strekningen du valgte sist |

Logikken ligger i backend (`GET /api/aktiv-strekning`). Dermed velger PWA-en og Home Assistant alltid samme strekning.

### Tema

- Du kan velge mellom **Auto** (følger telefonen), **Lys** og **Mørk**. Valget lagres på enheten.
- Alle farger er CSS-variabler (`--bg`, `--fg`, `--ok`, `--warn`, `--bad`), og mørkt tema bruker bare andre verdier for de samme variablene.
- `theme-color` oppdateres, så statuslinjen på telefonen får samme farge som appen.

### Øvrige prinsipper

- Status vises alltid med både **farge og ikon**: ✅ knirkefritt, ⚠️ knirk, ❌ innstilt.
- Trekk ned for å oppdatere. Uten nett vises siste kjente status, med teksten «oppdatert 08:02».
- Store trykkflater (minst 44 px). Navigasjonen ligger nederst, innen rekkevidde for tommelen.

## Home Assistant

### Nå: REST-sensorer

Tillegget har et API som HA kan lese. Eksempel på oppsett i `configuration.yaml`:

```yaml
rest:
  - resource: http://localhost:8099/api/ha
    scan_interval: 60
    sensor:
      - name: Knirkefritt status
        value_template: "{{ value_json.status }}"          # knirkefritt / knirk / innstilt
      - name: Knirkefritt anbefalt avgang
        value_template: "{{ value_json.anbefalt }}"
      - name: Knirkefritt aktiv strekning
        value_template: "{{ value_json.strekning }}"
      - name: Knirkefritt forsinkelse neste
        value_template: "{{ value_json.avganger[0].forsinkelse_min }}"
        unit_of_measurement: min
    binary_sensor:
      - name: Knirkefritt avvik
        value_template: "{{ value_json.avvik }}"
```

Sensorene følger **den aktive strekningen**. Om morgenen gjelder de Brakerøya → Oslo S, om ettermiddagen Oslo S → Brakerøya.

### Snart: MQTT Discovery av seg selv

Tillegget er satt opp med `services: [mqtt:want]`. Når Mosquitto er installert, får tillegget tilgang fra Supervisor, og HA oppretter enhetene selv. Da kan REST-blokken fjernes.

### Varsler via HA-appen

```yaml
automation:
  - alias: "Knirk-varsel"
    trigger:
      - platform: state
        entity_id: binary_sensor.knirkefritt_avvik
        to: "on"
    condition:
      - condition: time
        after: "07:30:00"
        before: "17:00:00"
        weekday: [mon, tue, wed, thu, fri]
    action:
      - service: notify.mobile_app_telefon
        data:
          title: "Knirk: {{ states('sensor.knirkefritt_aktiv_strekning') }}"
          message: "Ta {{ states('sensor.knirkefritt_anbefalt_avgang') }}."
```

En ferdig **blueprint** følger med i v0.8.

## Veikart

| Versjon | Data | Grensesnitt | HA |
|---|---|---|---|
| **v0.1** ✅ | Entur: de neste to avgangene, begge retninger | «Nå»-skjermen, strekningsvelger, pendlerprofil, tema, PWA | HA-tillegg med ingress og port 8099, REST-endepunkt |
| **v0.2** ✅ | Søk etter stasjoner, sjekk av direkte tog | Legge til, slette og velge favoritter blant strekningene | Sensorene følger den aktive strekningen |
| **v0.3** ✅ | Knirkefri avgang: tidligste tog du rekker uten å løpe | Én sortert liste med farger og en kort statuslinje | `status` gjelder morgenen din, `skynd_alternativ` |
| **v0.4** ✅ | Alle transportmidler: tog, bane, trikk, buss og båt | Merkelapper, enklere visning når det går ofte | `transportmiddel`, `intervall_min` |
| **v0.5** | Buss for tog, Entur SX-avvik og Bane NOR | Status «Buss for tog», avviksmeldinger med årsak, planlagt arbeid på forhånd | Varsel kvelden før planlagt arbeid, MQTT Discovery når broker finnes |
| **v0.6** | Pendlerturene de neste dagene | Fanen Fremover med varselprikk | `fremover` i `/api/ha`, varsel kvelden før |
| **v0.7** | Lagrer observasjoner og regner ut punktlighet | Statistikkskjermen | Punktlighet i `/api/ha` |
| **v0.8** | Togsett (antall sett, redusert tog) | Togsett i listen | Attributter for togsett, blueprint for varsler |

## v0.1: ferdig

- Strukturen er `repository.yaml` og `knirkefritt/` med `backend/` og `frontend/` inni. Alt ligger i tilleggsmappen fordi HA bygger Docker-imaget med den mappen som utgangspunkt.
- NSR-ID-er: Brakerøya stasjon `NSR:StopPlace:58830`, Oslo S `NSR:StopPlace:59872`. Toget er R13 fra spor 2.
- API: `/api/naa`, `/api/aktiv-strekning` (GET/POST), `/api/innstillinger` (GET/PUT), `/api/ha`.
- PWA: «Nå»-skjermen, arket for å velge strekning (også ved sveip), pendlerprofil, tema (auto/lys/mørk) og offline med siste kjente status.
- I v0.1 hentes data når appen eller HA spør, og svaret mellomlagres i 30 sekunder. Fast innhenting kommer i v0.6, sammen med lagring.

## v0.2: ferdig

- Bare tog, og bare direkte reiser. Reiser med bytte avvises i forhåndsvisningen.
- En strekning lagres som to retninger. Favoritt gjelder paret.
- Hovedvisningen viser fortsatt bare én strekning. Favorittene, med status, ligger i strekningsvelgeren. Andre strekninger ligger sammenfoldet under «Andre».
- Ny API: `/api/sok`, `/api/forhandsvis`, `POST /api/strekninger`, `DELETE /api/strekninger/{id}`, `/api/oversikt`.
- Appen husker hvilken retning du brukte sist for hvert par.

## v0.3: ferdig

- «Knirkefritt» betyr at morgenen din går uten knirk: det finnes et tog du rekker uten å løpe, og som ikke er innstilt. Litt forsinkelse vises, men endrer ikke valget.
- Nå-siden: én statuslinje og én liste sortert etter avgangstid. Grønn for den knirkefrie, gul for tidligere tog du må skynde deg til, blå kant for toget du er på vei til.
- Merkingen regnes ut i appen hvert 15. sekund, så den følger klokka mellom oppdateringene.

## v0.3.2: belegg

- `occupancyStatus` fra Entur (Vy sin prognose) for stasjonen du går på.
- Ståplass og fullt gjør at toget ikke blir knirkefritt. Det vises med oransje merke, og neste tog med sitteplass blir grønt.
- Togsett finnes ikke i Journey Planner (bare tognummer). Mulige kilder er Entur Scheduled stock API (beta) og Seatmap API, som krever avtale, og Bane NOR sin API-portal, som krever registrering. Må undersøkes.

## v0.4: ferdig

- Hobbyapp for Home Assistant. Ingen Docker eller offentlig tjeneste foreløpig.
- Alle transportmidler, men ingen overganger: én strekning er én direkte tur. Bytte legges inn som to strekninger.
- Samme holdeplasser med ulike transportmidler blir ulike par (nøkkelen får «|metro» og lignende; tog beholder den gamle nøkkelen).
- «Går ofte» er en global innstilling (`ofte_min`, standard 10). Pendlerprofilen har fortsatt to tidsvinduer.

## v0.4.2: buss for tog i «Ny strekning»

- Sjekken av direkte avganger spør bare etter tog. Når det går buss for tog, finner den ingenting, og strekningen ble avvist.
- Nå spør vi også etter `railReplacementBus` (bus med transportSubmode). Går det buss for tog, eller finnes ingenting nå, ser vi på neste hverdag kl. 07 og på samme dag uka etter.

## Neste: v0.5 avvik og buss for tog

Byttet med statistikken fordi buss for tog er en stor knirk.

1. ✅ (0.5.0) Historikk over varsler de siste 24 timene. Backend henter varslene fra Entur hvert 5. minutt (`situations` for kodeområdene til linjene, Vy ligger under NSB) og lagrer hver ny versjon i `historikk.json`. Visningen er en tidslinje nederst, lukket som standard.
2. 🟡 (0.5.7, enkel versjon) Nå-skjermen tar med reiser med buss for tog (også bytte, for eksempel buss Sande–Drammen og tog videre). Status «Buss for tog» er alltid knirk. Bussene vises alltid i listen (fra 0.6.2), også når toget er raskere. Gangtid fra stasjonen til bussholdeplassen legges til når Entur sender den som eget gangledd. Bygget med testdata i Entur-format, siden det ikke fantes planlagt buss for tog i Entur da: sjekket mot ekte data 14. des. (R23x Ås → Oslo S): ingen gangledd der, og Entur foreslår bare rene bussreiser når toget også går. Gjenstår: gangledd til en holdeplass utenfor stasjonen, og reiser med to bytter. Testbanneret står til dette er sett.
3. ✅ Varsler (Entur SX) med årsak, for eksempel «Planlagt arbeid: Drammen–Stokke». Gjort underveis: tekstene vises i panelene, på radene og i historikken.
4. ✅ (0.6.0) Planlagt arbeid vises på forhånd, i fanen Fremover, og HA kan varsle kvelden før.

## v0.6 Fremover

✅ (0.6.0) Fanen Fremover viser pendlervinduene i dag som ikke har startet, og dagene fra i morgen til og med neste pendlerdag, med varsler og avganger i hvert pendlervindu. Dager uten pendling viser bare varsler. Prikk på fanen ved varsler, innstilte avganger, avvik, buss for tog, ståplass eller kort tog uten mye plass. `/api/ha` har `fremover`. Bare pendlerstrekningene er med. Fra 0.7.2: alle avgangene hele døgnet i begge retninger (resten av i dag og dagene til neste pendlerdag), i sammenleggbare seksjoner per dag og retning med merke for dårligste status.

## Neste: v0.7 statistikk

Entur har bare faktiske tider for i dag, så Knirkefritt lagrer selv: hvert 10. minutt fra et pendlervindu starter til to timer etter at det slutter, i SQLite (`statistikk.db`). Belegg, kort tog og avvik beholdes fra tidligere observasjoner samme dag.

1. ✅ (0.7.0) Oppsummering: andel i rute, innstilte, kort tog, knirkefrie avganger «x av y» og knirkefrie dager med første ⭐-avgang.
2. ✅ (0.7.0) Per avgang: andel i rute, median forsinkelse ved ankomst, innstilte og kort tog. Velger for strekning og periode (20 dager / 3 mnd).
3. Ukedager: andel i rute per ukedag, og hvilken dag som er verst.
4. De siste dagene: én prikk per dag for din faste avgang (grønn, gul, rød). Trykk på en avgang for å se hver dag.
5. Punktlighet i `/api/ha`.
