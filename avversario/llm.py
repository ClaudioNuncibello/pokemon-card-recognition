"""
llm.py - l'avversario: un LLM locale (Qwen3-8B quantizzato Q4_K_M, pesi GGUF da HuggingFace) eseguito con
llama-cpp-python su GPU: Metal su Mac, Vulkan su Windows con GPU AMD. Nessun fine-tuning.

Due chiamate separate per ogni mossa dell'avversario:
1. scelta: temperatura bassa, output vincolato da un JSON schema in cui move_id è un enum delle mosse
   disponibili, quindi il modello non può inventare mosse;
2. commento: temperatura più alta, testo libero.
I numeri (danni, PS, KO) li calcola sempre lotta.py e l'LLM li riceve già pronti.
"""
import json

from llama_cpp import Llama

MODELLO = {"repo_id": "Qwen/Qwen3-8B-GGUF", "filename": "Qwen3-8B-Q4_K_M.gguf"}
SEED = 0
TEMPERATURA_SCELTA = 0.2
TEMPERATURA_COMMENTO = 0.9

SISTEMA_SCELTA = (
    "Sei l'allenatore avversario in una lotta Pokémon 1 contro 1. Ricevi lo stato della lotta in JSON. "
    "Il campo `danno` di ogni mossa è già calcolato dal gioco (debolezze e resistenze incluse) e `manda_ko` dice se "
    "la mossa manda KO il Pokémon avversario. Le descrizioni sono solo testo: i loro effetti non si applicano. "
    "Scegli la mossa che ti fa vincere la lotta."
)
SISTEMA_COMMENTO = (
    "Sei un allenatore Pokémon e stai lottando contro il giocatore. Ricevi la cronaca dell'ultimo turno scritta "
    "dal tuo punto di vista: \"io\" e \"il mio Pokémon\" sei tu, \"il giocatore\" è il tuo avversario. Scrivi "
    "la battuta che dici al giocatore: una o due frasi in italiano, dandogli del tu, con il tono sicuro e un po' "
    "spavaldo di un rivale dei videogiochi Pokémon. Non fare complimenti al giocatore. Commenta soprattutto la "
    "tua mossa e il suo effetto. Racconta solo ciò che c'è nella cronaca e non inventare numeri né effetti."
)
# Qwen3: "/no_think" disattiva il ragionamento esplicito. Nel testo libero il modello apre comunque la
# risposta con un blocco <think> vuoto (formato documentato), che commenta() verifica e toglie. Nella scelta
# non compare: la grammatica del JSON schema obbliga la risposta a iniziare con "{".
NO_THINK = " /no_think"
THINK_VUOTO = "<think>\n\n</think>\n\n"


class Avversario:
    def __init__(self):
        # n_gpu_layers=-1: tutti i layer su GPU (Metal o Vulkan, secondo come è compilato llama-cpp-python). La prima volta scarica ~5 GB nella cache di HuggingFace.
        self.llm = Llama.from_pretrained(**MODELLO, n_ctx=4096, n_gpu_layers=-1, seed=SEED, verbose=False)

    def _chat(self, sistema, utente, **opzioni):
        risposta = self.llm.create_chat_completion(
            messages=[{"role": "system", "content": sistema}, {"role": "user", "content": utente}], **opzioni)
        scelta = risposta["choices"][0]
        assert scelta["finish_reason"] == "stop", f"risposta troncata: {scelta}"
        return scelta["message"]["content"]

    def scegli(self, richiesta):
        """richiesta = Lotta.richiesta("avversario"); restituisce il move_id scelto."""
        ids = [m["move_id"] for m in richiesta["mosse_disponibili"]]
        schema = {
            "type": "object",
            "properties": {"move_id": {"type": "string", "enum": ids}},
            "required": ["move_id"],
        }
        testo = self._chat(SISTEMA_SCELTA, json.dumps(richiesta, ensure_ascii=False) + NO_THINK,
                           response_format={"type": "json_object", "schema": schema},
                           temperature=TEMPERATURA_SCELTA, max_tokens=64)
        move_id = json.loads(testo)["move_id"]
        assert move_id in ids, move_id
        return move_id

    def commenta(self, cronaca):
        testo = self._chat(SISTEMA_COMMENTO, cronaca + NO_THINK,
                           temperature=TEMPERATURA_COMMENTO, max_tokens=200)
        assert testo.startswith(THINK_VUOTO), f"risposta senza il blocco <think> vuoto: {testo!r}"
        return testo[len(THINK_VUOTO):].strip()


def gioca_turno(lotta, avversario, move_id_giocatore):
    """Mossa del giocatore e, se la lotta continua, mossa e commento dell'avversario. Restituisce gli eventi."""
    eventi = [lotta.attacca("giocatore", move_id_giocatore)]
    if lotta.finita():
        return eventi
    richiesta = lotta.richiesta("avversario")
    evento = lotta.attacca("avversario", avversario.scegli(richiesta))
    evento["commento"] = avversario.commenta(cronaca(lotta, eventi[0], evento))
    eventi.append(evento)
    return eventi


def cronaca(lotta, mossa_giocatore, mossa_avversario):
    """Il turno raccontato in prima persona dal punto di vista dell'LLM, con i numeri del motore.
    Frasi esplicite invece di JSON: con i campi "giocatore"/"avversario" (o con "tu" riferito all'LLM)
    il modello confondeva chi è chi e si complimentava con il giocatore per la propria vittoria."""
    suo, mio = lotta.pokemon["giocatore"]["nome"], lotta.pokemon["avversario"]["nome"]
    testo = (f"Il giocatore ha usato {mossa_giocatore['mossa']} con il suo {suo}: {mossa_giocatore['danno']} danni "
             f"al mio {mio}, che ora ha {lotta.ps['avversario']} PS su {lotta.pokemon['avversario']['ps']}. "
             f"Io ho risposto con {mossa_avversario['mossa']}: {mossa_avversario['danno']} danni al suo {suo}")
    if not lotta.finita():
        return testo + f", che ora ha {lotta.ps['giocatore']} PS su {lotta.pokemon['giocatore']['ps']}."
    # il giocatore non può vincere con la mossa dell'avversario: o vince l'LLM o è pareggio
    if lotta.vincitore() == "avversario":
        return testo + ", che è andato KO. Ho vinto io la lotta."
    assert lotta.vincitore() is None
    return testo + ". Mosse finite senza KO: la lotta è un pareggio."
