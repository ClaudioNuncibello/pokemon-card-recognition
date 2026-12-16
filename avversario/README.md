# avversario

Lotta Pokémon 1 contro 1 tra la carta del giocatore e quella dell'avversario, entrambe riconosciute dal visore.
L'avversario è un LLM locale sul portatile, Mac o PC Windows con GPU AMD (il Quest 3 non può eseguirlo): sceglie la mossa e la commenta.

## File

```
pokemon.json        dati di lotta delle 67 classi Pokémon del dataset (91 carte), da TCGdex in italiano
scarica_pokemon.py  rigenera pokemon.json a partire da riconoscimento/data/raw/me03_it/cards.csv
lotta.py            motore: PS, danni, debolezze, resistenze, turni. Tutta l'aritmetica sta qui
llm.py              avversario LLM (Qwen3-8B Q4_K_M via llama-cpp-python, Metal o Vulkan) e gioca_turno()
gioca.py            lotta da terminale contro l'LLM
server.py           server HTTP per il visore
```

## Dati (`pokemon.json`)

Una voce per **classe** del dataset (id Pokédex a 4 cifre, come le cartelle e l'output del riconoscitore):
`nome, carte, ps, tipo, debolezza, resistenza, mosse[{nome, danno, effetto}]`. `carte` elenca i `card_id` di
`cards.csv` di quella classe. Lo script verifica che:

- le carte siano esattamente le 91 Pokémon di `cards.csv` (nome e id Pokédex coincidono con TCGdex);
- ogni carta abbia PS, un solo tipo e almeno una mossa;
- le carte della stessa classe (versioni rare) abbiano dati identici, così la classe basta a sapere le mosse.

`danno` è quello stampato: intero, `"70×"`/`"120+"`, oppure `null` (mossa senza danno). Le carte Allenatore
ed Energia (classe `none`) non hanno voce: non fanno comparire nessun Pokémon.

## Regole (semplificate)

- Un Pokémon per parte, niente energie, panchina, premi o abilità. Il giocatore attacca per primo.
- Danno = numero stampato (`"70×"` vale 70, `null` vale 0). Gli effetti scritti sulle carte **non** si applicano.
- Debolezza al tipo dell'attaccante ×2, resistenza −30 (mai sotto 0).
- Vince chi porta l'altro a 0 PS. Dopo 30 mosse senza KO è pareggio: Spewpa, Haunter e Mega Skarmory-ex non
  hanno mosse con danno numerico.

## Avversario LLM

Per ogni mossa dell'avversario, due chiamate separate:

1. **scelta**: `lotta.richiesta("avversario")` (stato, mosse con danno già calcolato e `manda_ko`), temperatura 0,2,
   output vincolato da un JSON schema in cui `move_id` è un enum delle mosse disponibili;
2. **commento**: temperatura 0,9, testo libero in italiano. L'LLM riceve una cronaca del turno scritta dal motore
   in prima persona ("Io ho risposto con Supervolt: 200 danni al suo Rattata, che è andato KO. Ho vinto io la
   lotta."), con i numeri già calcolati e senza gli effetti delle carte (che non si applicano). Con un JSON a
   campi "giocatore"/"avversario" il modello confondeva i ruoli.

Il modello non è addestrato. Seed fisso (0). La modalità di ragionamento di Qwen3 è disattivata (`/no_think`).
Su M3 Pro: caricamento ~6 s, un turno dell'avversario (scelta + commento) ~3-4 s.
Su Windows 11 con Radeon RX 9060 XT 16 GB (Vulkan): caricamento 3,7 s, un turno 1,9 s in media (min 1,5, max 3,6,
su 8 turni; il più lento è il primo dopo il caricamento), ~5,3 GB di VRAM usata.

Prove fatte (2026-11-30): 12 scelte su 12 ottimali su 8 lotte casuali (mossa da KO quando c'è, altrimenti la
più dannosa). I commenti hanno ruoli e tono giusti, ma ogni tanto sbagliano un fatto (es. "non ti basta" dopo
un KO): sono colore, la verità sta sempre negli eventi restituiti dal motore.

## Installazione

Il codice è lo stesso su entrambi i sistemi: cambia solo il backend GPU di llama-cpp-python.
Al primo avvio `llm.py` scarica da HuggingFace `Qwen/Qwen3-8B-GGUF` / `Qwen3-8B-Q4_K_M.gguf` (~5 GB).

### Mac Apple Silicon (Metal)

```
uv venv --python 3.12 avversario/venv
CMAKE_ARGS="-DGGML_METAL=on" uv pip install --python avversario/venv/bin/python -r avversario/requirements.txt
```

### Windows con GPU AMD (Vulkan)

Vulkan funziona con i normali driver AMD Adrenalin, senza ROCm/HIP. Serve:

- GPU AMD con almeno 8 GB di VRAM (modello ~5 GB + contesto 4096). Con meno, abbassare `n_gpu_layers` in `llm.py`;
- driver AMD Adrenalin aggiornati;
- `uv`.

Si installa la wheel già compilata con Vulkan. Da PowerShell, nella radice della repo:

```
uv venv --python 3.12 avversario\venv
uv pip install --python avversario\venv\Scripts\python.exe --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/vulkan --only-binary llama-cpp-python -r avversario\requirements.txt
```

Per controllare che usi la GPU: con `verbose=True` in `Avversario.__init__` il log deve mostrare il nome della
scheda AMD e tutti i layer caricati su GPU (`offloaded 37/37 layers to GPU`). Il numero nella riga
`ggml_vulkan: Found N Vulkan devices` dipende da quante GPU sono visibili.

Se il PC ha due GPU (es. scheda dedicata e grafica integrata), llama.cpp sceglie comunque la scheda dedicata. Per
escludere l'altra, prima dell'avvio, nella stessa PowerShell:

```
$env:GGML_VK_VISIBLE_DEVICES = "0"
```

`0` è un esempio: il numero giusto della scheda dedicata si vede con `vulkaninfo --summary`.

Il visore raggiunge il server solo se Windows Defender Firewall consente Python sulle **reti private** (lo chiede
al primo avvio di `server.py`) e se la Wi-Fi è impostata come rete privata.

#### Alternativa: compilare da sorgente (non provata su Windows)

Oltre ai requisiti sopra, solo per questa alternativa servono:

- Visual Studio 2022 Build Tools con il carico "Sviluppo di applicazioni desktop C++", CMake e Git;
- [Vulkan SDK](https://vulkan.lunarg.com/sdk/home) di LunarG (l'installer imposta `VULKAN_SDK`; serve `glslc`).

Da un "Developer PowerShell for VS 2022", nella radice della repo, al posto dei comandi sopra:

```
uv venv --python 3.12 avversario\venv
$env:CMAKE_ARGS = "-DGGML_VULKAN=on"
uv pip install --python avversario\venv\Scripts\python.exe --no-cache -r avversario\requirements.txt
```

## Uso

```
avversario/venv/bin/python avversario/gioca.py 0405 0121     # tu Luxray, l'LLM Mega Starmie-ex
avversario/venv/bin/python avversario/server.py --porta 8000
```

Su Windows il Python del venv è `avversario\venv\Scripts\python.exe`.

Server (una lotta alla volta):

```
POST /lotta  {"giocatore": "0405", "avversario": "0121"}  -> {"stato": ...}
POST /mossa  {"move_id": "Supervolt"}                      -> {"eventi": [...], "stato": ...}
```

Rigenerare i dati (serve la rete): `python3 avversario/scarica_pokemon.py`.
