# Endringslogg

## 0.7.5

- **Stolpe per dag i Statistikk.** Trykk på en avgang for å se hvordan den gikk hver dag i perioden. Høyden er forsinkelsen ved ankomst, og fargen er status: grønn (knirkefri), gul (kort tog, avvik eller ståplass), rød (forsinket over terskelen) og rød ✕ (innstilt). En stiplet linje viser terskelen. Trykk på en stolpe for detaljene: «Tor 26. nov · fremme 09:21 · +10 min».
- Raden viser også den største forsinkelsen: «verst +12 min».
- Rettet manglende mellomrom i «siste 3 dager (av 20)».
- **«Kort tog» som gul overskrift** når du åpner en avgang i listen, på samme måte som andre varsler, med antall vogner når Vy oppgir det: «Kort tog: 5 av 10 vogner», i samme form som Vy sine titler («Stengt: …», «Færre spor: …»), og Vy sin forklaring under.

## 0.7.4

Lærdom fra stengt Vestfossen–Mjøndalen på R12 (21. desember 2026).

- **Tog + bytte + buss vises.** Når bare en del av strekningen har buss for tog, viser Knirkefritt reisen med bytte, for eksempel «R12 til Mjøndalen, buss videre» fra Drammen til Hokksund. Før sto bare det innstilte toget der.
- **Usikre tog når strekningen er stengt.** Kjører et tog gjennom en stengt strekning uten å ha fått varselet selv (F5 Kongsberg → Oslo S), vises det som knirk med «Usikker: Vestfossen–Mjøndalen stengt», og anbefales ikke som knirkefritt.
- **Riktig varsel på raden.** Har et tog flere varsler, står «Buss for tog …» først, så «Stengt …» og «Innstilt …». «Planlegger alternativ transport» kommer sist.
- **Gange etter bussen** regnes med i ankomsten, for eksempel fra Strømsø torg til Drammen stasjon.
- **Tomme varsler fra Vy:** «på grunn av .» uten grunn fjernes, og historikken viser ikke kolon når varselet ikke har tekst.

## 0.7.3

- **Rettet: statistikken mistet forsinkelser.** Utpå dagen slutter Entur å sende sanntid for morgenens tog og svarer med rutetidene i stedet. Knirkefritt lagret da rutetidene over de ekte forsinkelsene, så avganger som hadde vært forsinket, ble talt som i rute. Nå får et svar uten sanntid aldri overskrive en avgang som er lagret med sanntid.
- Avganger som aldri fikk sanntid fra Entur, telles ikke med i statistikken, fordi vi ikke vet hvordan de gikk.
- **Statistikken starter på nytt.** Data lagret før 0.7.3 kan ha overskrevne forsinkelser, så de slettes én gang når du oppdaterer. Tapte forsinkelser kan ikke hentes tilbake fra Entur.

## 0.7.2

- **Fremover viser alle avgangene**, ikke bare pendlervinduene: resten av dagen i dag, og hele døgnet for hver dag til og med neste pendlerdag, i begge pendlerretningene.
- **Sammenleggbare seksjoner:** Hver dag og hver retning kan åpnes og lukkes. Alt er lukket når du åpner fanen.
- **Merke med dårligste status** på hver dag og hver retning, så du ser uten å åpne om alt er i orden: ✓ (alt i orden), «1 halvknirk», «2 knirk» (avvik, buss for tog, ståplass, kort tog uten mye plass, forsinket), «1 innstilt», eller «varsel» når det finnes et varsel uten at en bestemt avgang er rammet.
- Prikken på fanen lyser fortsatt bare ved knirk og innstilte avganger, ikke ved halvknirk.

## 0.7.1

- **Innstillinger lagres av seg selv.** Appen lagrer 1 sekund etter siste endring, og med én gang hvis du bytter fane før det. Lagre-knappen nederst er borte.
- En lapp over menyen viser «Lagrer …» og «✓ Lagret». Er noe galt, for eksempel at Fra er etter Til, blir en rød lapp stående med feilen til du har rettet det. Det du har skrevet beholdes.

## 0.7.0

- **Statistikk, del 1:** Knirkefritt lagrer hvordan pendleravgangene faktisk gikk. Hvert 10. minutt, fra et pendlervindu starter til to timer etter at det slutter, hentes avgangene i vinduet og lagres i `statistikk.db` i datamappen. Entur har bare faktiske tider for i dag, så tallene starter fra du oppdaterer. Data eldre enn ett år slettes.
- **Oppsummering** per pendlerstrekning: andel i rute, innstilte, kort tog, «Knirkefrie avganger: 164 av 214» og «Knirkefrie dager med ⭐ 08:08: 11 av 19».
- **Per avgang:** stolpe med andel i rute (grønn fra 90 %, gul fra 70 %, ellers rød), median forsinkelse ved ankomst, innstilte og kort tog. ⭐ markerer «mine avganger».
- Velg strekning (bare pendlerstrekningene) og periode: 20 dager eller 3 måneder.
- Definisjoner: **I rute** er fremme mindre enn terskelen (3 min) forsinket og ikke innstilt. **Knirkefri** er i rute, uten avvik, ståplass eller kort tog. **Knirkefri dag** er når din første faste avgang (⭐) var knirkefri.
- `/api/statistikk?strekning=…&periode=20` gir tallene.

## 0.6.3

- Testbanneret for buss for tog forsvinner når bussen det viser til har gått. Backend ser da etter en ny med én gang, i stedet for å vente på neste sjekk annenhver time.

## 0.6.2

- **Buss for tog står alltid i listen**, også når toget er raskere. Står du på stasjonen og det går en buss for tog, skal appen vise den. Bussen er fortsatt knirk, så toget anbefales foran den. Før ble bussen bare vist når den var fremme før neste tog.
- Bussen viser linjenummeret fra Entur, for eksempel «buss R23x» og «🚌 R23x 07:01 Ås → Oslo S Trelastgata 07:34».
- Sjekket mot ekte data (R23x Ås → Oslo S, 14. des.): bussen går fra stasjonen uten eget gangledd, og Entur foreslår bare rene bussreiser når toget også går. Reiser med to bytter er ennå ikke sett.

## 0.6.1

- Fremover sier øverst at fanen bare viser pendlerstrekningene dine. Lenken «Endre pendlerprofil ›» åpner Innstillinger, ruller til pendlerprofilen og markerer kortene kort i blått.
- Fremover uten nett: Får ikke appen kontakt med Home Assistant, vises siste svar med «Viser lagret fra 22:16», som på Nå-fanen.

## 0.6.0

- **Ny fane: Fremover.** Viser pendlerturene som Nå-fanen ikke viser ennå: først pendlervinduene i dag som ikke har startet («I dag · resten av dagen»), så dagene fra i morgen til og med neste pendlerdag. Mandag 07:15 er det hjemturen i dag og tirsdag. En ukedagskveld er det i morgen. Lørdag kveld er det søndag, med bare varsler, og mandag, med avgangene.
  - Avgangene i hvert pendlervindu, med samme rader som under Senere: kort tog, innstilte avganger, avvik og buss for tog. Ingen gå-tider.
  - Varsler som planlagt arbeid står over avgangene.
  - Oransje prikk på fanen når det finnes varsler, innstilte avganger, avvik, buss for tog, ståplass eller kort tog uten mye plass. Halvknirk gir ikke prikk alene.
  - Bare pendlerstrekningene er med.
- `/api/fremover` gir det samme som fanen. `/api/ha` har `fremover` med `varsel`, `dager` og `varsler`, til et varsel kvelden før. Se «Varsel kvelden før» i dokumentasjonen.
- Kort tog, beleggsprognose og planlagt arbeid ligger ofte i Entur kvelden før. Akutte avvik kommer først samme morgen.

## 0.5.7

- **Buss for tog som avganger i listen (enkel versjon):** Går det buss for tog, står bussene i listen sammen med togene, med bussikon og merket BUSS FOR TOG, eller «buss · 1 bytte» under Senere.
  - Bytte er lov når minst én del er buss for tog, for eksempel buss Sande → Drammen og R13 videre. Reiser med bare tog og bytte er fortsatt ikke med.
  - De to første delene vises med tider, holdeplass og spor: «🚌 22:54 Sande (buss) → Drammen 23:25», «🚆 R13 23:35 Drammen spor 3 → Oslo S 23:58». Er det flere bytter, står det «… 1 bytte til · fremme Oslo S 23:58».
  - Buss for tog er alltid knirk. Går det tog, anbefales toget, og bussen vises bare når den er fremme før neste tog. Går det bare buss: «🟠 Buss for tog · ta 22:54, gå 22:41 · neste vanlige tog man. 06:34».
  - Går bussen fra en holdeplass utenfor stasjonen, legges gangtiden Entur oppgir til din egen gangtid.
- Bygget med testdata i samme format som Entur, siden Vy ikke hadde lagt inn planlagt buss for tog da. Sjekkes mot ekte data neste gang.
- `/api/ha` har `buss_for_tog` og `bytter` (for eksempel `["Drammen"]`), både for den anbefalte avgangen og for hver avgang.
- **Midlertidig testvarsel:** Annenhver time ser backend etter buss for tog i Entur på togstrekningene dine, nå og kl. 10 og 23 hver dag den neste uka. Finner den noe, vises et blått banner øverst på Nå-skjermen: «🧪 Test: Buss for tog i Entur for Sande → Oslo S, lør. 19. des. 10:00. Si fra til Claude.» Fjernes når buss for tog er testet på ekte data.

## 0.5.6

- **Avvik er aldri knirkefritt:** En avgang med et pågående avvik, som «Stengt: Ål–Geilo», «Signalfeil» eller «Færre spor: Oslo S», hoppes over når den grønne avgangen velges, på samme måte som ståplass og kort tog. Den får merket AVVIK. Finnes det ingen avganger uten avvik, sier statuslinjen hva som er galt: «🟠 Stengt: Ål–Geilo · ta 15:04». Før ble F4 fra Gol vist som KNIRKEFRITT selv om Ål–Geilo var stengt.
- Gjelder avviket alle avgangene, står det fortsatt én gang øverst og radene viser «I rute», men statuslinjen er knirk.
- Forsinkelse under terskelen din gjør fortsatt ikke en avgang knirkete.
- `/api/ha` har feltet `avvik` på hver avgang, og `beskrivelse` nevner avviket når et tidligere tog har ett.

## 0.5.5

- **Avgangene sorteres etter når de faktisk går:** Listen sorteres etter forventet avgang, som en avgangstavle. Før ble den sortert etter planlagt tid, så 4 Vestli (planlagt 13:10, nå 13:14) sto foran 2 Østerås (13:13) og ble anbefalt, selv om Østerås gikk først og var fremme samtidig. Nå anbefales Østerås.

## 0.5.4

- **Reisen først når du åpner en avgang i den enkle visningen:** Første linje er «13:00 → 13:05», altså når den går og når du er fremme. Linjen har samme dempede farge som resten av teksten. «fremme 13:05» er tatt bort fra linjen med spor, siden tiden står over.

## 0.5.3

- **Forsinkelsen stemmer med klokkeslettene:** Forsinkelsen regnes ut fra tidene slik de vises, uten sekunder. Før kunne det stå «~~12:38~~ +2 min → 12:39» når toget var 1 min 40 s forsinket. Nå står det «+1 min».
- **Trykk på en avgang i den enkle visningen** (for linjer som går ofte, som T-banen) for mer informasjon: «Gå 12:41 · om 3 min», så «Spor 2 · fremme 12:51 · avgang om 9 min», og eventuelt avvik med hele teksten og Vy sin forklaring på kort tog. Raden er like lav som før når den er lukket.
- Forsinkede avganger i den enkle visningen har planlagt tid overstrøket og ny tid i gult, som i resten av appen. «+6 min» står ikke lenger i raden. På smal skjerm står bare ⚠ i raden, og årsaken vises når du åpner den.
- **«om 3 min» i blått:** Avganger som går straks, og som du ikke rekker å gå til i vanlig tempo, har tiden i blått, som kanten til venstre. Er det under ett minutt igjen, står det «nå» i stedet for «om 0 min».

## 0.5.2

- **Åpnede rader under Senere ligner de store kortene:** Informasjonen står venstrejustert under tiden, med «Gå 14:24 · om 50 min» først og «Spor 2 · RE11 · avgang om 2 t 7 min · mye plass» under. Teksten får hele bredden, så den sjelden brytes over to linjer.

## 0.5.1

- **Varslene sier hvilken avgang de gjelder:** Når du åpner et varsel i «Siste 24 timer», begynner hver versjon med linje og avgangstid fra stasjonen din: «R13 10:08: Toget kjørte 19 minutter forsinket fra Oslo S.» Gjelder varselet mange avganger, vises de tre første og «+2».
- **Bare varsler som angår strekningen:** Historikken tar med et varsel når det gjelder hele linjen, en stasjon på strekningen, eller et tog som stopper på strekningen der problemet oppstår før du er fremme. «Innstilt Hauerseter–Dal» på R13 vises altså ikke lenger for Brakerøya → Oslo S, mens «Forsinket» ved Drammen gjør det. Entur bruker to id-er for mange stasjoner (Oslo S er både 59872 og 337), og begge gjelder.
- **De store kortene har samme oppsett som listen:** Øverst står «12:38 → 13:11 ✓» med merket til høyre, så gå-teksten, så eventuelt en årsak i gult (for eksempel «Signalfeil Lysaker»), og nederst spor, linje og belegg. Er toget forsinket, står «+6 min» i gult etter den overstrøkne tiden: «~~12:08~~ +6 min». «I rute» er borte, siden ikonet sier det samme.
- **Trykk på en avgang under Senere for mer informasjon:** spor, linje, når toget går («avgang om 36 min»), belegg, når du må gå, hele avviksteksten og Vy sin forklaring på kort tog.

## 0.5.0

- **Historikk over avvik, de siste 24 timene:** Nederst på Nå-skjermen ligger panelet «Siste 24 timer». Det er lukket som standard og viser varslene som har gjeldt linjene på strekningen, med tidsrom, for eksempel «17:09–nå · Normal hastighet: Skøyen · 2 versjoner».
  - Trykk på en linje for å se hver versjon av teksten med klokkeslett, også versjoner som er erstattet, for eksempel «Redusert hastighet: Skøyen» før den ble til «Normal hastighet».
  - Varsler med samme tittel slås sammen, for eksempel «Færre vogner · 3 varsler».
- Knirkefritt henter varslene fra Entur hvert 5. minutt, også når appen ikke er åpen, og lagrer dem i `historikk.json`. Entur tar selv ikke vare på gamle versjoner, så historikken starter når du har oppdatert.
- **Ankomsttid under Senere:** De kompakte radene viser avgang og ankomst som «13:08 → 13:41», med ikonet etter. Forsinket avgang har overstrøket planlagt tid over og gule tider: «13:44 → 14:17 ⚠». En ekte årsak, som «Signalfeil», står etter ikonet når det er plass.
- `/api/ha` har feltet `historikk`, med linjer som «17:09–nå Normal hastighet: Skøyen».

## 0.4.6

- **Flere avganger under Senere:** Listen viser avgangene frem til pendlervinduet for strekningen slutter, men høyst 3 timer frem. Uten vindu viser den 3 timer frem. Den viser minst 4 og høyst 8 avganger. Har du et morgenvindu 05:00–11:00 og åpner appen 08:00, ser du for eksempel avgangene fra Brakerøya frem til 10:38.
- Entur får nå et søkevindu på fire timer. Før valgte Entur et kort vindu selv og ga bare tre tog fra Brakerøya.
- **Kort tog uten eget panel:** «Færre vogner» står på avgangen. Trykk på «kort tog» eller «5 av 10 vogner» for å se Vy sin forklaring.

## 0.4.5

- **Kort tog:** Når Vy melder «Færre vogner» på en avgang, ser du det på selve avgangen, for eksempel «5 av 10 vogner» i oransje. Når det går ofte, står det «kort tog».
- **Halvknirk:** Et kort tog med mye plass kan fortsatt anbefales, men statuslinjen sier «Halvknirk», og avgangen får merket HALVKNIRK. Et kort tog med få seter eller ukjent belegg er knirk. Det hoppes over på samme måte som ståplass, og får merket KORT TOG.
- **Varsler med avganger:** Varsler med samme tittel slås sammen, og panelet viser hvilke avganger de gjelder, for eksempel «Færre vogner · 05:38, 06:38». Gjelder varselet alle avgangene, vises ingen tider.
- **Home Assistant:** `/api/ha` har `status: halvknirk` og feltene `kort_tog` og `vogner` (for den anbefalte avgangen og per avgang). Under `staaplass_alternativ` står `grunn`. Meldingene har tidene i parentes.
- **Felles avvik øverst:** En hendelse som gjelder alle avgangene, for eksempel «Færre spor: Oslo S», vises én gang rett under statuslinjen. Radene viser «I rute» eller forsinkelsen, slik at det som gjelder ett tog, som «5 av 10 vogner», ikke drukner.
- Rettet: `skynd_deg` i `/api/ha` ble `true` når status var «Ståplass».

## 0.4.4

- Statuslinjen bryter nå lang tekst over to linjer, slik at tidspunktet ikke blir kuttet. Før kunne for eksempel «Buss for tog · neste vanlige tog i morgen 05:35» bli kuttet på smale skjermer, og tittelen ble delt i to.

## 0.4.3

- **Buss for tog på Nå-skjermen:** Før sto det «Ingen avganger» i rødt når det gikk buss for tog. Nå viser statuslinjen «Buss for tog» i gult, sammen med når neste vanlige tog går, for eksempel «neste vanlige tog i morgen 05:35». Har Entur en varseltekst, vises den under. Bussene i listen kommer i v0.5.

## 0.4.2

- **Buss for tog:** «Ny strekning» avviste en vanlig togstrekning når det gikk buss for tog, for eksempel Sande–Oslo S under planlagt arbeid. Nå ser appen på neste hverdag, viser linjene og tidene derfra og forteller at det går buss for tog akkurat nå. Du kan lagre strekningen som vanlig.

## 0.4.1

- Tidsfeltene i pendlerprofilen (Fra og Til) var for brede på iPhone, overlappet hverandre og gikk utenfor skjermen. Nå ligger de i to like kolonner.

## 0.4.0

- **Alle transportmidler:** tog, bane (T-bane), trikk, buss og båt.
  - Søket finner alle holdeplasser og viser hva som stopper der, for eksempel «Majorstuen · bane trikk buss».
  - Går flere transportmidler direkte mellom to holdeplasser, velger du ett når du legger til strekningen.
  - Merkelapper med korte navn i farger: tog, bane, trikk, buss og båt.
- **Går ofte:** Går det en avgang minst hvert 10. minutt, viser appen en enklere liste med linje og retning, for eksempel «4 Vestli via Majorstuen». Statuslinjen sier «hvert 2. min · gå når du vil». Grensen endrer du under Innstillinger, og 0 slår funksjonen av.
- Linje og retning vises på avgangene for andre transportmidler enn tog.
- Lange holdeplassnavn i overskriften får mindre skrift i stedet for å kuttes.
- Bytter du underveis, legger du inn hver del som en egen strekning.
- Home Assistant: nye felt `transportmiddel` og `intervall_min`.
- Statistikk-fanen sier nå at statistikken kommer i v0.5.

## 0.3.2

- **Belegg.** Hver avgang viser hvor fullt toget er der du går på, med tre små personer: én fylt betyr mye plass, to betyr få seter, tre betyr ståplass. Dataene er Vy sin prognose, hentet fra Entur.
- **Ståplass er knirk.** Et tog med ståplass eller fullt blir ikke grønt. Det får et oransje merke, STÅPLASS, og det neste toget med sitteplass blir KNIRKEFRITT. Du ser begge, så du kan ta det fulle toget hvis du må rekke noe.
- **Få seter** står i statuslinjen: «● Knirkefritt · ta 08:08, gå 07:50 · få seter».
- Er det bare ståplass igjen, viser statuslinjen «● Ståplass · ta 08:08, gå 07:50».
- Home Assistant: nye felt `belegg` og `staaplass_alternativ`, og `belegg` på hver avgang.

## 0.3.1

- Pila mellom stasjonene på Nå-siden er nå en knapp: «Brakerøya ⇄ Oslo S». Trykk på den for å snu retningen. Trykk på et stasjonsnavn for å velge strekning, eller sveip på navnet som før. Pila er bare en knapp når strekningen finnes i begge retninger.
- Lange strekningsnavn kortes av med … i stedet for å skyve knappene ut av skjermen.

## 0.3.0

- **Ny Nå-side.** Det store statuspanelet er erstattet av én statuslinje, for eksempel «● Knirkefritt · ta 08:38, gå 08:20».
- Avgangene står i én liste, sortert etter avgangstid:
  - **Grønn (KNIRKEFRITT):** den tidligste avgangen du rekker uten å løpe
  - **Gul (SKYND DEG):** tidligere tog du rekker hvis du skynder deg
  - **Blå kant:** toget du er på vei til, til det har gått
  - **Nedtonet:** innstilte tog, med årsak
- «Knirkefritt» betyr nå at morgenen din går uten knirk. Litt forsinkelse på toget vises med ⚠ i listen, men endrer ikke hvilket tog som er grønt.
- «Mine avganger» styrer ikke lenger rekkefølgen på Nå-siden. Innstillingen beholdes og skal brukes i statistikken.
- Home Assistant:
  - `status` gjelder nå morgenen din: `knirkefritt`, `knirk` (bare skynd deg) eller `innstilt`.
  - `rolig_alternativ` er erstattet av `skynd_alternativ`.
  - Hver avgang har fått feltet `knirkefri`.

## 0.2.0

- **Legg til strekninger.** Trykk på strekningsnavnet og velg «Legg til strekning». Søk opp to jernbanestasjoner, så sjekker appen at det går direkte tog, og viser linjer, hvor ofte de går og reisetiden. Motsatt retning legges til samtidig, med egen gangtid.
- **Favoritter.** Strekningsvelgeren viser favorittene dine med status og neste anbefalte avgang. Trykk på ★ for å legge til eller fjerne en favoritt. Andre strekninger ligger sammenfoldet under «Andre».
- Hovedvisningen viser fortsatt bare én strekning om gangen.
- Appen husker hvilken retning du brukte sist for hver strekning.
- Under **Innstillinger → Strekninger** endrer du gangtid, favoritt og sletter strekninger. Strekninger som brukes i pendlerprofilen kan ikke slettes.
- Reiser med bytte støttes ikke ennå.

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
