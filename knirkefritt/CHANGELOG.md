# Endringslogg

## 0.1.3

- Raden «På vei?» er fjernet fra statuskortet. Toget du er på vei til vises fortsatt i listen under («Toget går om 8 min»), med forsinkelse eller innstilling, til det har gått.

## 0.1.2

- Avganger blir stående til toget faktisk har gått fra perrongen, ikke bare til det er for sent å gå hjemmefra. Da kan du følge med mens du går.
- Ny rad «På vei?» i statuskortet: når toget går, spor og ankomst, og om det blir forsinket eller innstilt mens du går.
- Anbefalingen gjelder fortsatt bare tog du rekker hjemmefra.

## 0.1.1

- Begge valgene («Skynd deg» og «Gå rolig») vises nå helt til den første avgangen forsvinner, også i det siste minuttet når det står «Gå nå!».

## 0.1.0

- Gangtid til perrongen per strekning, i vanlig tempo og når du skynder deg. Appen viser «Gå 08:20 · om 12 min» eller «Skynd deg · gå 08:27». Tog du ikke rekker, skjules.
- Når du må skynde deg, vises begge valgene side om side: skynd deg til første tog, eller gå rolig til neste, med når du er fremme.

- Første versjon: de neste avgangene med status (knirkefritt, knirk eller innstilt) fra Entur.
- Mobilvennlig webapp (PWA) med lyst og mørkt tema.
- Strekningsvelger og pendlerprofil som bytter retning ut fra tid på døgnet.
- `/api/ha` for REST-sensorer i Home Assistant.
