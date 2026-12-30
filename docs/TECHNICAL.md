# Protocollo e confini di esecuzione

V0.1 usa USBMux → Lockdown → com.apple.springboardservices → getIconState (formatVersion 2).
Il parser mantiene il raw plist e assegna riferimenti di posizione distinti. Le categorie sono una proposta concettuale. Il sistema non espone setIconState/reloadIconState; non è un vincolo imposto al futuro progetto, ma una scelta per questa prova di fattibilità.

Per il mirroring futuro, iPhone Link v5.1.0 documenta CoreDeviceProxy, tunnel IPv6 in userspace, RemoteXPC su HTTP/2 e DisplayService (stream HEVC). Input virtuali tramite universalhidservice e servizio Indigo. Implementare come adattatore separato con test hardware, non come simulazione. La sessione agente dovrebbe essere limitata alle azioni di riordino Home; dopo ogni gesto verificare lo stato e interrompere su schermate inattese. Un eventuale metodo di scrittura diretta richiede validazione dell'archivio SpringBoard completo, inclusi widget e App Library, prima dell'uso su dati reali.
