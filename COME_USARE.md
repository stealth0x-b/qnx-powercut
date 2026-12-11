# Come si usa (in breve)

Questo strumento controlla se un'app QNX perde i dati quando l'auto si spegne di colpo.
Il filesystem di QNX è sicuro, ma i dati dell'app (contachilometri, registri, impostazioni)
sono al sicuro solo se l'app li scrive nel modo giusto. Chi riscrive il file "sopra" senza
fsync può perdere l'ultimo dato a ogni spegnimento. Su Linux ci sono strumenti simili, per QNX no.

## Provarlo subito, senza QNX
Nella cartella `fixtures/` ci sono i registri di due app di esempio (una sbagliata, una giusta):

    python -m powercut check --log fixtures/odometer_bad.log  --target odometer.csv --checker monotonic
    python -m powercut check --log fixtures/odometer_good.log --target odometer.csv --checker monotonic

La prima risulta "CORRUPTS" (0 valori su 3 erano al sicuro), la seconda "SURVIVES" (3 su 3).
I report finiscono in `workspace/` (in parole semplici e in JSON).

## Come funziona
L'app include il file `target/pc_io.h` e usa `pc_open/pc_write/pc_fsync/...` al posto dei soliti.
Così ogni scrittura viene registrata. Lo strumento sul PC prova a "staccare la corrente" in ogni
punto e controlla se i dati restano buoni, e ti dice la prima operazione pericolosa.

## Regole
Niente rete, niente porte, solo libreria standard; tutto resta dentro la cartella di lavoro.
Prima di condividere: `python scripts/check_before_publish.py`.
