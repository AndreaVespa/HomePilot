# Verifica v0.1.0

- 14 test Python: passati (parser, cartelle, duplicati, elementi speciali, mantenimento app, validazione AI, adapter USB con mock, HTTP, snapshot/import, protezione endpoint).
- Sintassi JavaScript: passata con node --check.
- Browser E2E: non eseguito. Chromium disponibile solo come launcher senza binario nel runtime.
- Hardware USB Windows e iPhone iOS 27: da verificare.
- Ollama reale e velocità GPU: da verificare. Test del contratto effettuati con mock.
- Nessuna chiamata a servizi di scrittura del layout durante i test.

## v0.2.0

- 25 test Python passati (inclusi alberi originali e proposti, preservazione elementi protetti, app selezionate e cartelle ancorate, API immagini con mock, stato Ollama e inferenza simulata).
- Verificata la sintassi JS e la corrispondenza degli ID HTML utilizzati dal frontend.
- Ambiente senza binario browser funzionante: collaudo grafico browser non effettuato.
- Icone e wallpaper reali via USB e inferenza GPU da verificare sul PC Windows dell'utente; il collegamento HomePilot v0.1.1 precedente è stato confermato dall'utente.
- Nessun endpoint di modifica del dispositivo.
