# Knirkefritt

Går morgenen knirkefritt? Prosjektet samler data om utvalgte kollektivstrekninger, bygger statistikk over tid og svarer på det enkle spørsmålet: **Går toget mitt som det skal i dag?**

Første strekning: **Brakerøya → Oslo S**.

## Hva prosjektet skal svare på

### Nå
- Er de **neste to avgangene** fra Brakerøya problemfrie?
- Har **min neste sannsynlige avgang** (08:08 eller 08:38) forsinkelser, innstillinger eller andre avvik?

Eksempel på varsel:

```
08:08 Brakerøya → Oslo S   ⚠️  +6 min, kort togsett (3 av 6 vogner)
08:38 Brakerøya → Oslo S   ✅  Knirkefritt, normal kapasitet
Neste avgang for deg: 08:38 anbefales
```

### Over tid
- **Punktlighet:** andel avganger innenfor 3 og 5 minutter, per avgang og ukedag
- **Forsinkelser:** gjennomsnitt, median og verste tilfeller
- **Innstillinger:** hvor ofte faller en avgang helt bort
- **Togsett:** kommer toget med fullt eller kort togsett
- **Belegg:** hvor fullt er toget (når data finnes)
- **Årsaker:** signalfeil, sporarbeid, vær, materiellfeil og lignende, koblet til avvikene

Eksempel: *"08:08 har vært mer enn 3 min forsinket 9 av de siste 20 hverdagene. 08:38 bare 2 ganger."*

## Datakilder

| Kilde | Hva vi henter | Tilgang |
|---|---|---|
| **Entur** Journey Planner (GraphQL) | Rutetider, sanntid, innstillinger, belegg der det finnes | Åpent API, krever `ET-Client-Name`-header |
| **Entur** sanntid (SIRI ET / SX) | Faktiske avgangs- og ankomsttider, avviksmeldinger | Åpent API |
| **Bane NOR** (nettsider og appen NÅ) | Trafikkmeldinger, planlagt arbeid på Drammenbanen, sanntid på stasjon | Må undersøkes. NÅ bygger trolig på samme sanntidsdata som Entur, så sjekk hva den gir i tillegg |
| **Vy** | Trafikkvarsler, info om togsett og kapasitet | Må undersøkes, sjekk vilkår før skraping |
| **Nyhetskilder** | Større hendelser og forklaringer | RSS der det finnes |

Prinsipp: bruk åpne API-er først. Skraping bare der vilkårene tillater det.

## Arkitektur (første utkast)

```
innhenting (planlagt jobb, hvert 1-5 min)
   ├─ Entur sanntid
   ├─ Bane NOR meldinger
   └─ Vy varsler
        ↓
lagring (SQLite til å begynne med)
        ↓
beregning (punktlighet, forsinkelse, togsett, belegg)
        ↓
utdata (form avklares)
   ├─ pushvarsel før avreise hvis min avgang har avvik
   ├─ widget eller dashboard
   └─ JSON-API for andre integrasjoner
```

## Konfigurasjon

```yaml
strekninger:
  - navn: Brakerøya-Oslo
    fra: "NSR:StopPlace:<id for Brakerøya>"
    til: "NSR:StopPlace:<id for Oslo S>"
    mine_avganger: ["08:08", "08:38"]
    terskel_forsinkelse_min: 3
```

## Veikart

1. **v0.1** Hent sanntid fra Entur og vis de neste to avgangene med status
2. **v0.2** Lagre alle observasjoner og regn ut punktlighet per avgang
3. **v0.3** Legg til avviksmeldinger fra Entur SX og Bane NOR
4. **v0.4** Togsett og belegg
5. **v0.5** Varsling og flere strekninger

## Lisens

AGPL-3.0, se [LICENSE](LICENSE).
