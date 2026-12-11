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
5. Lotta a turni. Le mosse del giocatore sono gli attacchi stampati sulla sua carta, con PS, danni e
   debolezza della carta. I costi in Energia si ignorano. Le mosse stanno su un pannello: il giocatore
   prende una mossa con la mano e la trascina sull'avversario per usarla. L'avversario sceglie le sue
   mosse tramite il modulo avversario.
6. A fine lotta l'app propone un'altra lotta.

Componenti:

- **App in realtà mista (Unity)**: UI, interazione, logica della lotta, modelli 3D. È la parte valutata.
- **Riconoscimento della carta**: il visore ritaglia la carta dal riquadro usando la camera e manda il
  ritaglio a un classificatore che gira su un portatile. La classificazione avviene una volta, quando la
  carta viene appoggiata. Si parte dal lavoro già presente in questa repo (`riconoscimento/`, dataset in
  `data/` e `dataset/`, stato in `.claude/HANDOFF.md`). Sul portatile si può usare un modello più
  potente di DINOv2-S.
- **Modulo avversario**: un modello addestrato, in un modulo separato e sostituibile dentro la stessa
  repo. Le fasi le decide il membro del gruppo che se ne occupa.
- **Rete di sicurezza**: un menu nascosto per scegliere a mano il Pokémon. Serve se il riconoscimento
  o il portatile falliscono durante la demo, e per sviluppare la lotta prima che il riconoscimento sia
  pronto. Non fa parte dell'esperienza mostrata.

Perimetro: 6–10 Pokémon con modello 3D, cioè quelli delle carte possedute più un gruppo ristretto di
avversari. Il riconoscimento resta addestrato su tutto il set. I modelli 3D si prendono online. La demo
non viene mai pubblicata.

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

## Strumenti e scoperte

Dettagli e fonti in `docs/ideation/RESEARCH-mr-card-game.md` (verificato l'11/12/2026).

- **Passthrough Camera API**: dà a Unity le immagini delle camere frontali del Quest 3 tramite il
  componente `PassthroughCameraAccess` di MRUK. Richiede Horizon OS v74+ e il permesso
  `horizonos.permission.HEADSET_CAMERA`.
- **Image tracking**: AR Foundation non lo supporta su Quest. L'unico marker pronto in MRUK è il QR
  code.
- **MRUK (Mixed Reality Utility Kit)**: riconosce i tavoli a partire dalla scansione della stanza
  (Space Setup) e può far comparire contenuti solo sui tavoli.
- **TCGdex** (licenza MIT): dati in italiano di ogni carta `me03`, cioè PS, attacchi, danni e
  debolezza. È la fonte delle regole della lotta.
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
  - baseline di retrieval con DINOv2-S, valutata solo sul set precedente.

  Le immagini sintetiche (augmentation) del set `me03` e le foto reali non ci sono ancora.

## Ipotesi da verificare

1. Il ritaglio della carta preso dalla camera del visore, nel riquadro virtuale, si classifica bene
   nelle condizioni dell'aula: luce, riflessi, carte olografiche, carta a testa in giù. Verifica: foto
   scattate dal visore, usate solo come test. Le augmentation del dataset vanno generate imitando
   questi ritagli.
2. Visore e portatile comunicano in modo affidabile nell'aula d'esame, per esempio con un hotspot del
   portatile invece del Wi-Fi dell'università. Il tempo tra appoggio della carta e comparsa del
   Pokémon deve restare abbastanza breve da non rompere l'effetto.
3. Prendere e trascinare una mossa con l'hand tracking è affidabile e si capisce senza lunghe
   spiegazioni.
4. Si trovano online modelli 3D animati di 6–10 Pokémon, abbastanza leggeri per il Quest 3.
5. Il docente accetta l'uso di Pokémon (marchi Nintendo) in una demo d'esame non pubblicata. Se non lo
   accetta, si usano creature originali CC0.
6. La scansione della stanza rileva il tavolo dell'aula in poco tempo.
7. Gli attacchi delle carte, senza costi in Energia, producono lotte brevi e sensate.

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
- **Pubblicazione dell'app** (store o sideload pubblico) e condivisione delle foto reali.

## Domande aperte

- **Riconoscere la carta precisa, non solo il Pokémon.** Le mosse vengono dalla carta, quindi il
  riconoscimento deve restituire la carta (`card_id`), non solo il Pokémon. Oggi le 68 classi
  raggruppano più carte dello stesso Pokémon (normale, ex, rare), che hanno attacchi diversi.
  Da decidere nello Skeleton o nella milestone del riconoscimento.
- **Regole della lotta per addestrare l'avversario**: esistono in una sola copia (per esempio
  addestramento dentro Unity) o in due (Python per l'addestramento, C# nel gioco), con il rischio che
  divergano? E l'avversario gira sul portatile o sul visore? Decide il responsabile dell'avversario,
  nello Skeleton.
- **Interfaccia tra app e modulo avversario**: cosa riceve e cosa restituisce. Da decidere nello
  Skeleton.
- **Attacchi con effetti speciali** (condizioni di stato, cure, pescare carte): come si traducono
  nella lotta? Da decidere in Refine.
- **Comportamento in casi particolari**: carta non Pokémon, carta di un altro set, confidenza bassa.
  Da decidere in Refine.
- **Rivincita**: si gioca con la stessa carta o si appoggia una nuova carta? Da decidere in Refine.
- **Avversario casuale**: da quale carta prende gli attacchi, se di quel Pokémon esistono più carte?
  Da decidere in Refine.
- **Scelte del gruppo**: quali 6–10 Pokémon e quali carte possedete; data esatta della demo; nomi
  per la divisione del lavoro.
- **Modello del classificatore sul portatile**: quale, al posto di DINOv2-S o insieme. Da decidere
  nella milestone del riconoscimento.
