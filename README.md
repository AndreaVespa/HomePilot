# HomePilot — v0.9.0

Prototipo per Windows 11 che legge la Home di un iPhone autorizzato, progetta cartelle e, dalla v0.9, offre applicazione USB sperimentale dopo un clic esplicito. Nessun account o chiave API obbligatori. L'assistente iPhoneMirror rimane opzionale.

## Avvio su Windows

1. Installa Python 3.12 x64 con il Python Launcher da https://www.python.org/downloads/windows/.
2. Per l'USB, installa Apple Devices dal Microsoft Store. Verifica che il telefono sia riconosciuto dall'app Apple.
3. Estrai l'intera cartella; avvia `Setup-Windows.cmd` (installa la dipendenza Python fissata nel file requirements).
4. Avvia `Start-HomePilot.cmd`. Si apre una pagina locale nel browser. La finestra del terminale deve restare aperta. Ctrl+C chiude il servizio.
5. Premi **Prova demo** per provare le funzioni con dati fittizi, oppure collega via USB un solo iPhone, sbloccalo, autorizza il PC e premi **Leggi iPhone USB**.
6. Seleziona eventuali app da mantenere fuori dalla riorganizzazione. Scegli Categorie offline oppure Ollama. Genera il piano ed esportalo se desideri conservarlo.

La demo funziona anche senza installare la dipendenza USB, purché Python sia presente. Puoi importare il plist originale o un JSON nel formato SpringBoard `[dock, pagina1, pagina2, ...]`.

## AI locale facoltativa

- Installa Ollama da https://ollama.com/download/windows.
- Per disabilitare le funzioni cloud, in PowerShell esegui `[Environment]::SetEnvironmentVariable("OLLAMA_NO_CLOUD", "1", "User")` e chiudi completamente Ollama dalla tray, quindi riavvialo.
- Scarica il modello con `ollama pull qwen3:4b`. Il download iniziale richiede Internet. Su RTX 3060 il modello da 4B è un punto di partenza ragionevole; la velocità effettiva non è ancora misurata.
- HomePilot cerca esclusivamente il modello scaricato `qwen3:4b` sull'endpoint loopback `127.0.0.1:11434`. Non usa proxy HTTP, rifiuta i redirect, non accetta URL o chiavi API. Le richieste contengono solo nomi e identificatori delle app selezionate e la preferenza di classificazione, controllati in batch.
- Ollama è un processo separato: HomePilot non può verificare la configurazione di rete del server Ollama. Se desideri isolamento strettamente offline, disconnetti Internet dopo aver scaricato il modello.
- Il modello propone categorie; il motore verifica identificatori, completezza e categorie. Le preferenze valgono solo per la classificazione nelle categorie disponibili. Nessuna azione arbitraria è eseguita.

## Cosa implementa

- Acquisizione USB tramite pairing Apple già disponibile o richiesta di autorizzazione, `pymobiledevice3` 11.84.0 e `SpringBoardServicesService.get_icon_state(format_version="2")`.
- Parsing di Dock, pagine e cartelle, protezione degli elementi non riconosciuti, identificativi per occorrenza (anche app duplicate).
- Salvataggio locale a richiesta del plist originale e della proposta JSON.
- Classificazione deterministica oppure Qwen 3 4B via Ollama, mantenimento del Dock e delle app selezionate, anteprima cartelle (massimo 9 app per pagina cartella nell'anteprima).
- Server HTTP su loopback con token per sessione e controllo Host/Origin. Dati del dispositivo conservati in RAM fino alla chiusura o alla nuova acquisizione, nessuna persistenza automatica.
- Test di regressione e workflow CI Windows.

## Limiti / stato

- Prova del protocollo sul telefono reale ancora da effettuare. Le API della dipendenza sono state verificate nel sorgente del tag v11.84.0; i test USB usano mock.
- La Home legacy non contiene necessariamente App Library, app nascoste, widget completi, spazi liberi o stato Focus. Non è un backup di ripristino garantito. La proposta è una lista di raggruppamenti, non un piano di pagine fisiche applicabile.
- Il supporto al mirroring e al controllo HID via CoreDevice è previsto per la fase successiva. Nessun componente di iPhone Link è stato copiato o installato.
- I nomi delle app possono non essere restituiti; in quel caso mostriamo il loro identificatore. Le regole offline sono euristiche e non conoscono le frequenze d'uso.
- Le dipendenze devono essere installate sul PC per provare il collegamento. Il modello non è incluso nell'archivio.

## Milestone successive

1. Validare cattura USB su iOS 27 e confrontare il plist con la Home visibile. Verificare anche più dispositivi, widget e cartelle.
2. Integrare un adattatore CoreDevice/UniversalHID isolato, partendo dal codice open source iPhone Link (GPL-3.0). Stream video e primitive tap, hold, drag con coordinate calibrate; test su iPhone personale esplicitamente autorizzato.
3. Implementare editor di disposizione e agente locale. L'agente propone un piano strutturato, l'esecutore ne controlla limiti, stato e risultato. Evitare scrittura SpringBoard finché App Library, widget e ripristino non sono validati. Una singola cartella di prova prima delle modifiche estese.
4. App desktop distribuita con installer dopo validazione, eventuale frontend Tauri.

## Test

```powershell
py -3.12 -m unittest discover -s tests -v
```

## Licenza e riferimenti

GPL-3.0. Progetto indipendente da Apple.
- https://github.com/doronz88/pymobiledevice3/tree/v11.84.0
- https://github.com/kelvindaniyar/iphone-link/tree/v5.1.0
- https://github.com/kats1123/homescreen-mcp (limiti del formato legacy e App Library)
- https://docs.ollama.com/capabilities/structured-outputs

## Aggiornamento v0.1.1

Il rilevamento viene eseguito automaticamente all'apertura e può essere ripetuto con il pulsante Rileva di nuovo. Su Windows interroga in sola lettura Apple Mobile Device Service sulla porta locale 27015, come iPhone Link. Il pulsante Leggi iPhone USB resta necessario per acquisire il layout. Rilevamento e lettura sono due passaggi distinti.

**Installazione Ollama automatica:** esegui `Install-Ollama.cmd` sul PC. Configura le impostazioni locali dell'utente, usa il pacchetto ufficiale `Ollama.Ollama` da WinGet, avvia il server locale se necessario e scarica/verifica `qwen3:4b`. Il download iniziale necessita di Internet. Se Ollama era già aperto, chiudilo dalla tray e riaprilo perché le nuove impostazioni abbiano effetto. Lo script non arresta processi esistenti.

## Aggiornamento v0.2.0 — anteprima visiva

HomePilot mostra ora i layout originale e proposto affiancati, come griglie di icone navigabili, con cartelle apribili e Dock comune. Il layout proposto mantiene le posizioni ricostruite di app selezionate e cartelle ancorate; può riempire gli slot liberi e ridurre le pagine finali vuote. Il formato legacy non restituisce tutte le posizioni libere o misure dei widget, quindi il rendering è indicativo.

Le prime 24 icone vengono richieste automaticamente al dispositivo dopo la lettura; il pulsante Carica icone prova a scaricare le altre. Le immagini non disponibili sono rappresentate da iniziali. Il wallpaper viene richiesto opportunisticamente via SpringBoard; può essere non disponibile. Tutte le immagini rimangono in RAM. È possibile aggiungere uno screenshot reale per ogni pagina, importandolo localmente come riferimento e passando dalla foto alla ricostruzione. Non è mirroring live.

Per aggiornare una versione già installata, chiudi HomePilot e **sovrascrivi i file del progetto nella cartella originale**, lasciando intatta `.venv`. Se hai estratto in un'altra cartella, esegui `Update-Existing-HomePilot.cmd` e indica la cartella originale. Non ripetere l'installazione di Python o Ollama. Lo script Setup verifica anche la dipendenza esistente prima di installarla.

La nuova interfaccia indica lo stato di Ollama, se il modello locale è installato e se è caricato in memoria. **Test AI** invia una breve richiesta senza dati dell'iPhone e verifica che il modello risponda. Il modello non deve essere già caricato in memoria: viene avviato quando richiesto.

## v0.3.0 — cartella permanente, finestra dedicata e rendering corretto

**Una sola configurazione:** estrai l'archivio e avvia `Install-Permanent.cmd`. Copia i file in Documenti\HomePilot (cartella Documenti effettiva di Windows), crea un collegamento Desktop e prepara l'ambiente Python in `%LOCALAPPDATA%\HomePilot\venv`. La migrazione può installare le dipendenze in questo ambiente una sola volta; tutti gli aggiornamenti futuri riutilizzano quel percorso. Ollama e il modello già presenti non vengono reinstallati o riscaricati.

Per avere aggiornamenti senza ZIP, avvia `Collega-GitHub.cmd` dalla cartella permanente. Il collegamento può richiedere l'autenticazione nel browser e l'installazione una tantum della CLI GitHub. Crea esclusivamente il repository privato AndreaVespa/HomePilot (non sovrascrive repository preesistenti). Dopo che esiste, comunicare il suo URL. Per scaricare le modifiche, chiudi HomePilot e avvia `Aggiorna-HomePilot.cmd` (pull fast-forward, riavvio). Il refresh della pagina può mostrare i file frontend già aggiornati, ma le modifiche Python necessitano del riavvio del processo. Nessuna sincronizzazione diretta del filesystem Windows dalla sessione Codex cloud.

HomePilot si apre in una finestra app di Edge su Windows, usando un profilo dedicato; se Edge non è disponibile apre il browser predefinito. Nessuna nuova dipendenza grafica.

La ricostruzione usa intenzionalmente uno sfondo neutro: il servizio Apple può restituire un'anteprima già comprensiva di icone; questa viene visualizzata in un pannello separato, non sotto la griglia. Il caricamento delle icone procede in background, dando priorità alle pagine visibili; si può navigare e generare il piano contemporaneamente. Il motore bilanciato crea cartelle con categorie più specifiche, mantiene separate le app non classificate o uniche, e suddivide i raggruppamenti troppo grandi. La modalità compatta resta disponibile. Il mirroring live e l'applicazione del piano restano da realizzare.


## v0.4.0 — classificazione più affidabile e anteprima pulita

- Identità note classificate con un catalogo locale: Prime Video → Media, Alexa → Casa, REPVARA → Fitness. Ollama riceve solo le app non riconosciute, con nome, bundle ID e contesto originale in piccoli gruppi; deve scegliere Altro quando non riesce a identificarle.
- Le app sconosciute restano singole anche nella modalità Compatta. La sezione di verifica mostra l'assegnazione e la sua provenienza.
- Widget ed elementi autonomi non interpretabili sono elencati separatamente con pagina d'origine: non occupano le pagine simulate delle app. Gli elementi restano nel layout originale; non sono eliminati. Le cartelle con elementi protetti e le app bloccate mantengono le ancore. L'anteprima non rappresenta una disposizione completa dei widget.
- Nessuna nuova dipendenza o reinstallazione del modello. Chiudi HomePilot e avvia Aggiorna-HomePilot.cmd.


## v0.5.0 — collegamento monitorato e modifiche manuali

- HomePilot controlla periodicamente la presenza USB senza inviare eventi touch o richiedere pairing in background. Su Windows prova il rilevamento SDK se il collegamento USBMux diretto non risponde e la dipendenza è installata. La presenza USB non equivale all'autorizzazione.
- L'acquisizione si lega al dispositivo originale (identificatore conservato solo in memoria server). Le richieste immagini verificano dispositivo e stato Home, e non leggono automaticamente un altro iPhone. Se la connessione cade, l'ultima acquisizione resta consultabile e il caricamento interrotto può riprendere alla riconnessione.
- Aggiornare la pagina ripristina l'ultima acquisizione e proposta nel processo HomePilot, incluse le icone già in cache (fino a 24 MiB di dati codificati). Chiudere il servizio cancella questa sessione; non è un salvataggio permanente su disco. Gli screenshot importati nel browser non sono inclusi.
- La lista delle categorie è ricercabile e modificabile. L'anteprima viene ricalcolata localmente senza Ollama; le correzioni sono marcate Manuale. Una nuova generazione riparte dalle categorie suggerite. La riclassificazione ricompone le pagine.
- Si possono trascinare cartelle suggerite e app singole nella stessa pagina, scambiando celle libere o modificabili; Dock, ancore e cartelle protette non si spostano. L'esportazione include le posizioni simulate aggiornate. Le pagine sono navigabili anche cliccando i puntini sotto la griglia.
- Nessuna nuova dipendenza, modifica al telefono o installazione del modello. Il passaggio futuro all'applicazione reale richiederà verifica su iPhone autorizzato.



## v0.6.0 — memoria personale e accesso rapido

- Su un'acquisizione USB reale, le correzioni esplicitamente confermate con "Ricorda le mie correzioni sul PC" vengono salvate per bundle ID esatto. La memoria ha precedenza sul catalogo e su Ollama, anche dopo aver riavviato HomePilot. Il modello non viene riaddestrato.
- Nell'inventario, ★ mantiene un'app singola nelle prime celle libere della proposta; il blocco tradizionale mantiene invece la posizione originale e ha precedenza. Le app rapide selezionate si possono ricordare quando si genera la proposta. Le posizioni trascinate restano solo nella sessione corrente.
- File locale: `%LOCALAPPDATA%\HomePilot\preferences.json`. Contiene esclusivamente bundle ID delle app preferite e categorie confermate, senza seriale del telefono, screenshot, layout o credenziali. È fuori dalla cartella Git. Demo e import non leggono né scrivono questa memoria personale. Ripristina memoria richiede conferma e cancella le preferenze, non i dati del telefono.
- La scrittura è atomica, con validazione e limiti. Un file corrotto non viene sovrascritto implicitamente; la generazione continua senza memoria e mostra l'avviso. Le correzioni con bundle ID contrastanti nella stessa operazione non vengono memorizzate.
- Se Ollama non restituisce una classificazione valida, la proposta viene generata con memoria e catalogo offline, indicando chiaramente il fallback. Le app non riconosciute restano singole.
- Nessuna nuova dipendenza. Esegui `Aggiorna-HomePilot.cmd` dopo aver chiuso il servizio.



## v0.7.0 — pagine tematiche, widget, modelli e assistente iPhoneMirror

- Pagine tematiche predefinite: Quotidiano, Produttività, Casa e servizi, Tempo libero, Da verificare. Le app rapide precedono le altre nella pagina Quotidiano; gruppi piccoli rimangono singoli, gruppi più grandi formano cartelle di massimo 12 app. Non si comprime tutto in una pagina: massimo 16 nuove celle per pagina tematica. Le pagine ancorate non vengono riempite da altre categorie. La panoramica mostra tutte le pagine e permette di selezionarle.
- Widget: riconosce le dimensioni iPhone small/medium/large quando SpringBoard fornisce `gridSize` e un indicatore widget. La pagina contenente un widget riconosciuto è mantenuta interamente. La forma disegnata è indicativa, non il contenuto vero; metadati ignoti restano protetti. Per vedere il contenuto reale, associa esplicitamente un fotogramma a una pagina originale: una pagina widget mantenuta usa lo stesso riferimento. Non si indovinano spazi liberi o pagine nascoste.
- Modelli: Qwen3 4B resta il default locale. Se desideri confrontarlo con 8B, esegui manualmente `ollama pull qwen3:8b` e selezionalo. Nessun download automatico. Il modello non decide le coordinate; il motore applica regole e memoria. In modalità ChatGPT/Claude, genera e copia il prompt nell'abbonamento che già usi, poi incolla la risposta JSON. Vengono condivisi manualmente nomi app e preferenze (non seriale, bundle ID o screenshot); il payload è validato e le categorie note/memorizzate mantengono precedenza. Le app rapide AI importate non sono salvate automaticamente nella memoria.
- Mirroring: usa la [Local Automation API di iPhoneMirror/Mirract](https://github.com/RayrenSX/iPhoneMirror/blob/main/docs/api/README.md), se presente nella versione installata. Avvia il mirroring nel programma, apri Developer tools cliccando cinque volte la versione nella pagina About, abilita Automation API e copia la chiave locale (porta predefinita 17890). Inseriscila nel campo HomePilot: rimane in memoria e non è una chiave cloud. Seleziona il dispositivo esplicitamente. La visione aggiorna fotogrammi PNG ogni circa 0,8 secondi oltre al tempo di acquisizione; non è streaming video nativo.
- Applicazione assistita sperimentale: blocca un fotogramma, seleziona un gesto e i punti sull'immagine reale, conferma che il telefono è tuo, poi invia. Per spostare icone, entra prima nella modalità modifica Home e usa Sposta icona. Ogni azione usa un lease breve, geometria verificata, coordinate limitate alla cornice e nessun retry automatico. L'API conferma il dispatch, non l'effetto sul dispositivo. Verifica sul telefono rilegge via USB lo stesso iPhone acquisito e confronta le occorrenze per pagina, Dock e nome della cartella; non certifica ordine esatto, widget, identità di cartelle omonime, spazi o App Library.
- Non è ancora l'applicazione automatica dell'intero piano. Non si invia `setIconState` sul formato legacy: vi sono rischi documentati di perdita di impaginazione o di elementi della Libreria app (vedi [limiti del formato](https://github.com/kats1123/homescreen-mcp) e [ricerca SpringBoard](https://github.com/dnicolson/iOS-Home-Screen-Layout-Editor)). Il controllo guidato non richiede una riscrittura del plist.
- Compatibilità da verificare sul dispositivo reale; i test usano fixture e server API simulato. Nessuna nuova dipendenza Python o reinstallazione Ollama. La funzione mirroring richiede un'installazione iPhoneMirror compatibile e configurata dall'utente.


## v0.8.0 — disposizione visiva progettata dall’AI

- In modalità ChatGPT/Claude e **Pagine progettate / tematiche**, il nuovo prompt richiede la Home completa: pagine ordinate, app singole e cartelle con ordine interno. Non solo categorie. Il JSON precedente rimane compatibile, ma genera solo la disposizione tematica automatica.
- Il formato opzionale `pages` contiene oggetti con `title` e `items`; ogni cella è un ref oppure `{"folder":"Nome","apps":["ref","ref"]}`. Massimo 20 celle per pagina, 2–12 app per cartella, una categoria nota per cartella. Tutte le occorrenze devono comparire una volta. Dock, widget riconosciuti e posizioni bloccate restano fuori dal piano AI. Le app rapide devono rimanere singole.
- Le pagine progettate vengono inserite in ordine negli spazi disponibili, senza cambiare l’indice delle pagine ancorate; la proposta si apre sulla prima pagina organizzata. Se modifichi una categoria manualmente, il piano torna tematico: rigenera il prompt per riprogettare le pagine.
- Anteprima con griglia regolare e sfondo neutro senza icone sovrapposte. Inclusi i miglioramenti diagnostici del backend locale (porta stabile e recupero interfaccia). Nessuna nuova dipendenza.
- È una simulazione: non applica automaticamente l’intero layout all’iPhone.

## v0.8.1 — nuove proposte senza riacquisizione

- Incollare un nuovo JSON completo in ChatGPT/Claude avvia l'importazione della proposta nell'anteprima; il pulsante Applica JSON permette di ripeterla manualmente. Il numero di revisione identifica la nuova proposta. Una risposta non valida mantiene la precedente e mostra l'errore nel pannello JSON.
- Le app rapide suggerite dall'AI non diventano preferiti manuali. Solo quelli selezionati dall'utente (o recuperati dalla memoria locale) sono vincoli per il JSON successivo. Lo stesso ID di acquisizione resta valido per più proposte fino a una nuova lettura. Se è presente `pages`, il layout progettato viene sempre usato, anche quando era selezionata una disposizione diversa.
- Il prompt esterno chiede di ricercare sul web le app ignote prima di assegnare Altro, preferendo App Store e fonti ufficiali e senza indovinare le identità ambigue. La ricerca è eseguita dall'AI esterna, se disponibile, non da HomePilot; nessuna nuova connessione cloud automatica. Il prompt preferisce cartelle utili per finanze e salute.
- Nessuna nuova dipendenza obbligatoria. I test verificano due proposte consecutive, preferiti manuali e AI separati, rifiuto di acquisizioni scadute e listener JavaScript. Il test di browser completo è opzionale se Playwright e Chromium reali sono disponibili.

## v0.9.0 — Applica all’iPhone (sperimentale)

1. Prima di aggiornare, puoi esportare una proposta progettata che ti piace con **Esporta**.
2. Dopo l'aggiornamento leggi lo stesso iPhone via USB; con **Apri proposta salvata** puoi recuperare il JSON esportato se l'impronta del layout è ancora identica. Altrimenti rigenera la proposta.
3. Premi **Applica all’iPhone** una sola volta. Il telefono va mantenuto sbloccato e collegato; non serve iPhoneMirror né Ollama per l'applicazione.
4. Il motore salva l'originale localmente, verifica nuovamente l'acquisizione, invia una sola disposizione USB e rilegge l'ordine delle app/cartelle due volte. In caso di esito incerto non ripete la scrittura. Il pulsante **Ripristina backup** consente un ripristino esplicito con un ulteriore backup prima della scrittura.

Limiti importanti: usa un servizio Apple privato e un formato root archive con `ignored`, che mantiene fuori dalla Home le app installate non presenti nella disposizione. La Libreria app non è direttamente leggibile: app nascoste, web clip mai acquisite, spazi liberi e pagine nascoste non sono interamente verificabili. Il backup della disposizione non è un backup integrale dell'iPhone e non garantisce il recupero degli spazi o delle configurazioni dei widget. I widget con dimensioni non note e gli elementi non serializzabili vengono rifiutati prima della scrittura. Gli elementi speciali renderizzabili ma separati dal piano vengono conservati in pagine aggiuntive, raggruppati per pagina originale. La verifica confronta l'ordine delle app, le cartelle e l'identità/dimensione dei widget quando riportata da iOS, non il loro contenuto. Nessuna installazione o disinstallazione di app.

Protocollo consultato: [Homescreen MCP](https://github.com/kats1123/homescreen-mcp) (root archive e Libreria app), [IconShuffle](https://github.com/YakupEmreYerli/IconShuffle/blob/main/CONTRIBUTING.md) (inventario User/System e scrittura con verifica), [pymobiledevice3](https://github.com/doronz88/pymobiledevice3) (SpringBoardServices e InstallationProxy). Implementazione indipendente. Test simulati, **non ancora collaudato su un iPhone Windows reale**.
