# IDEA: lotta Pokémon in realtà mista a partire da una carta reale

## Problema

Per un esame universitario sulla UI/UX in realtà mista serve una demo su Meta Quest 3 (modello base, un
solo visore) in cui il ciclo completo, cioè scansione della stanza → carta sul tavolo → comparsa dei due
Pokémon → lotta a turni → rivincita, risulti chiaro, fluido e piacevole per chi la prova.

Si valuta l'esperienza utente. Il riconoscimento della carta e l'avversario non sono valutati: servono
a far funzionare la demo.

Vincoli: Unity, 4 persone, circa un mese a partire dall'11/12/2026 (data esatta della demo da
confermare).

## Visione

Il ciclo della demo:

1. Il giocatore indossa il visore. L'app usa la scansione della stanza e trova il tavolo.
2. Sul tavolo compare un riquadro virtuale: "appoggia qui la carta".
3. Il giocatore appoggia una carta del set Megaevoluzione – Equilibrio Perfetto (edizione italiana,
   sigla POR, TCGdex `me03`), anche a testa in giù.
4. La carta viene riconosciuta. Sul tavolo compaiono il Pokémon del giocatore e un avversario casuale
   tra i Pokémon disponibili nella demo.
5. Lotta a turni. Le mosse del giocatore sono gli attacchi stampati sulla sua carta, con PS, danni,
   debolezza e resistenza della carta. Regole semplificate: conta solo il danno stampato, non si
   applicano i costi in Energia né gli effetti scritti sulle carte. Le mosse stanno su un pannello: il
   giocatore prende una mossa con la mano e la trascina sull'avversario per usarla. L'avversario sceglie
   la sua mossa e la commenta con una frase in italiano, che l'app mostra al giocatore.
6. A fine lotta l'app propone un'altra lotta.

Componenti:

- **App in realtà mista (Unity)**: UI, interazione, modelli 3D, e la lotta come la vede il giocatore.
  Non calcola le regole: mostra gli eventi che riceve dal portatile. È la parte valutata.
- **Portatile (Mac con Apple Silicon o PC Windows con GPU AMD)**: ospita il riconoscimento e l'avversario. Il visore gli parla in
  rete.
- **Riconoscimento della carta**: il visore ritaglia la carta dal riquadro usando la camera e manda il
  ritaglio al classificatore sul portatile. La classificazione avviene una volta, quando la carta viene
  appoggiata, e restituisce il Pokémon (id Pokédex). Si parte dal lavoro già presente in questa repo
  (`riconoscimento/`, dataset in `riconoscimento/data/` e `riconoscimento/dataset/`, risultati in `.claude/valutazione.md`). Sul portatile si
  può usare un modello più potente di DINOv2-S.
- **Avversario e regole della lotta** (`avversario/`, già esistente, dettagli in
  `avversario/README.md`): un modulo separato e sostituibile, con un membro del gruppo come
  responsabile.
  - `lotta.py` calcola tutte le regole: PS, danni, debolezze, KO.
  - Un LLM locale (Qwen3-8B, senza addestramento) sceglie la mossa dell'avversario e scrive il
    commento.
  - `server.py` espone la lotta al visore via HTTP.
- **Rete di sicurezza**: un menu nascosto per scegliere a mano il Pokémon. Serve se il riconoscimento
  o il portatile falliscono durante la demo, e per sviluppare la lotta prima che il riconoscimento sia
  pronto. Non fa parte dell'esperienza mostrata.

Perimetro: 6–10 Pokémon con modello 3D, cioè quelli delle carte possedute più un gruppo ristretto di
avversari. Il riconoscimento resta addestrato su tutto il set. I modelli 3D si prendono online. La demo
non viene mai pubblicata. Sono esclusi i Pokémon senza mosse con danno (Spewpa, Haunter,
Mega Skarmory-ex), perché le loro lotte finiscono in pareggio dopo 30 mosse.

Repo: una sola, questa. Una cartella per i modelli di ML, una per il progetto Unity, e alla radice
`AGENTS.md`, `docs/` e il resto. Un membro del gruppo riorganizza la repo e ci unisce le altre repo.

Divisione del lavoro per aree (i nomi li sceglie il gruppo): 2 persone su UX e Unity, 1 sul
riconoscimento, 1 sull'avversario.

## Cosa la rende diversa

- La carta fisica è il gesto d'ingresso: la appoggi e il Pokémon compare. Non ci sono QR code né marker
  stampati sulla carta. I precedenti noti, The Eye of Judgment (PS3) e Invizimals (PSP), usavano codici
  o marker stampati. Non risulta un'app ufficiale Pokémon che faccia questo.
- Coerenza tra carta e gioco: le mosse che vedi stampate sulla carta sono quelle che usi in lotta.
- Interazione con le mani: la mossa si trascina sull'avversario invece di premere un pulsante.
- Un avversario che parla: ogni sua mossa arriva con un commento in italiano.

## Strumenti e scoperte

Dettagli e fonti in `docs/ideation/RESEARCH-mr-card-game.md` (verificato l'11/12/2026).

- **Passthrough Camera API**: dà a Unity le immagini delle camere frontali del Quest 3 tramite il
  componente `PassthroughCameraAccess` di MRUK. Richiede Horizon OS v74+ e il permesso
  `horizonos.permission.HEADSET_CAMERA`.
- **Image tracking**: AR Foundation non lo supporta su Quest. L'unico marker pronto in MRUK è il QR
  code.
- **MRUK (Mixed Reality Utility Kit)**: riconosce i tavoli a partire dalla scansione della stanza
  (Space Setup) e può far comparire contenuti solo sui tavoli.
- **TCGdex** (licenza MIT): dati in italiano di ogni carta `me03`. Con questi dati è già generato
  `avversario/pokemon.json`, che copre le 67 classi Pokémon. Le carte dello stesso Pokémon hanno dati
  identici, quindi basta riconoscere il Pokémon per conoscerne le mosse.
- **Linee guida Meta**:
  - contenuti a circa 1 m, un po' sotto gli occhi, fissati al tavolo e con ombre;
  - pannelli da toccare a 42–46 cm, oppure da puntare da almeno 0,8 m, mai nella fascia intermedia;
  - pulsanti di almeno 22 mm circa;
  - feedback sonoro e visivo per ogni azione.
- **Proprietà intellettuale** (non è un parere legale): nomi e personaggi Pokémon sono marchi
  Nintendo. Non esistono modelli 3D Pokémon con licenza ufficiale. Esistono creature originali CC0
  (per esempio Quaternius) come ripiego.
- **Lavoro esistente in questa repo**:
  - dataset sorgente di 124 carte e 68 classi;
  - baseline di retrieval con DINOv2-S, valutata solo sul set precedente;
  - 290 screenshot dal Quest 3 in `riconoscimento/data/real/`;
  - modulo `avversario/` funzionante da terminale e via server HTTP: su un M3 Pro un turno
    dell'avversario richiede circa 3–4 s.

  Le immagini sintetiche (augmentation) del set `me03` non ci sono ancora.

## Ipotesi da verificare

1. Il ritaglio della carta preso dalla camera del visore, nel riquadro virtuale, si classifica bene
   nelle condizioni dell'aula: luce, riflessi, carte olografiche, carta a testa in giù. Verifica: gli
   screenshot del Quest 3 in `riconoscimento/data/real/` e i ritagli presi dall'app, usati solo come test. Le
   augmentation del dataset vanno generate imitando questi ritagli. Da verificare anche quanto gli
   screenshot del visore somigliano alle immagini che l'app riceve dalla Passthrough Camera API.
2. Visore e portatile comunicano in modo affidabile nell'aula d'esame, per esempio con un hotspot del
   portatile invece del Wi-Fi dell'università. Il tempo tra appoggio della carta e comparsa del
   Pokémon deve restare abbastanza breve da non rompere l'effetto.
3. L'attesa di circa 3–4 s per il turno dell'avversario si può rendere piacevole nella UX, per esempio
   con un'animazione di "riflessione" del Pokémon avversario.
4. Il portatile usato alla demo regge insieme il classificatore e l'LLM. Il tempo di 3–4 s è misurato
   su un M3 Pro.
5. Prendere e trascinare una mossa con l'hand tracking è affidabile e si capisce senza lunghe
   spiegazioni.
6. Si trovano online modelli 3D animati di 6–10 Pokémon, abbastanza leggeri per il Quest 3.
7. Il docente accetta l'uso di Pokémon (marchi Nintendo) in una demo d'esame non pubblicata. Se non lo
   accetta, si usano creature originali CC0.
8. La scansione della stanza rileva il tavolo dell'aula in poco tempo.
9. Le regole semplificate (solo danno stampato, niente Energia né effetti) producono lotte brevi e
   sensate tra i Pokémon scelti per la demo.

## Fuori perimetro

- **QR code o marker sulla carta**: nasconde la carta e toglie il momento "appoggio la carta e compare
  il Pokémon".
- **Pokémon Showdown come motore della lotta**: gira solo su Node, richiede un server e non ha legame
  con la carta.
- **Regole e mosse dei videogiochi (PokéAPI)**: si usano gli attacchi della carta.
- **Riconoscimento simulato come esperienza principale**: toglie il cuore dell'idea. Resta solo il
  menu nascosto di emergenza.
- **Interazione tutta fisica, senza pannelli**: troppo rischiosa in un mese con l'hand tracking. Il
  pannello con le mosse da trascinare ne tiene la parte affidabile.
- **Due giocatori nello stesso spazio**: c'è un solo visore.
- **Classificatore sul visore (Unity Sentis)**: si sceglie il portatile, per usare un modello più
  potente.
- **Modelli 3D per tutti i 67 Pokémon**, carte di altri set ed estendibilità.
- **Pubblicazione dell'app** (store o sideload pubblico).

## Domande aperte

- **Avversario casuale o seconda carta?** `avversario/README.md` descrive la lotta tra la carta del
  giocatore e quella dell'avversario, "entrambe riconosciute dal visore". Questo documento prevede
  invece un avversario casuale. Il server accetta qualunque coppia di Pokémon, quindi supporta tutti e
  due i modi. Da chiarire con il responsabile dell'avversario.
- **Comunicazione tra visore e portatile**: il server dell'avversario esiste già (`POST /lotta`,
  `POST /mossa`). Manca quello del riconoscimento. Resta da decidere se i due servizi restano separati
  o diventano uno solo. Da decidere nello Skeleton.
- **Comportamento in casi particolari**: carta non Pokémon, carta di un altro set, confidenza bassa.
  Da decidere in Refine.
- **Rivincita**: si gioca con la stessa carta o si appoggia una nuova carta? Da decidere in Refine.
- **Scelte del gruppo**: quali 6–10 Pokémon e quali carte possedete; data esatta della demo; nomi
  per la divisione del lavoro.
- **Modello del classificatore sul portatile**: quale, al posto di DINOv2-S o insieme. Da decidere
  nella milestone del riconoscimento.
