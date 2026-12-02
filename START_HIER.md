# CATIA-MCP – experimentelle Testversion 0.2.1

Grundlage ist deine hochgeladene Version 0.2.0 von daiemon12/catia-v5-mcp-server. Dies ist eine eigene Überarbeitung, NICHT CadPilot. Stand: 03.10.2026.

## Installation – alte Installation behalten

1. Claude vollständig beenden.
2. Diesen Ordner beispielsweise nach `C:\Users\wiesner_m\catia-v5-mcp-improved` entpacken. Nicht über den alten Projektordner kopieren.
3. `INSTALL_TEST.cmd` doppelklicken. Das erstellt eine eigene `.venv312`, installiert Abhängigkeiten und führt Offline- sowie MCP-Protokolltests aus. Internet wird für die Paketinstallation benötigt. Keine Adminrechte vorgesehen.
4. Nur wenn alle Prüfungen erfolgreich sind: PowerShell im neuen Ordner öffnen und ausführen:

```powershell
.\.venv312\Scripts\python.exe scripts\configure_claude.py --apply
```

Dieses Skript findet die bereits vorhandene Claude-Konfiguration auch im Paketordner der Store-App. Es sichert sie und ersetzt ausschließlich `mcpServers.catia-v5`. Es verändert keine anderen Einstellungen oder MCP-Einträge. Bei mehreren Konfigurationsdateien stoppt es ohne Änderung; dann den richtigen Pfad mit `--config` angeben.

5. CATIA normal starten und Claude neu starten. Zuerst nur `catia_get_context` aufrufen lassen. Danach TESTPROMPTS.md verwenden.

Zurück zur alten Version: Claude schließen und die vom Konfigurationsskript angezeigte Sicherungsdatei wieder unter dem ursprünglichen Namen `claude_desktop_config.json` ablegen. Der alte Projektordner bleibt erhalten.

## Automatischer Live-Test

Eigene Arbeit vorher speichern. Der Test nutzt eigene neue Teile und schließt nur diese ohne Speichern. CATIA muss schon laufen; der Test startet es nicht selbst. Währenddessen nicht in CATIA arbeiten. Claude sollte für diesen Test geschlossen sein.

```powershell
.\.venv312\Scripts\python.exe scripts\live_acceptance.py --run
```

Der Bericht liegt unter `live-results/acceptance.json`. Beim COM-Timeout wird nicht behauptet, der laufende Befehl sei abgebrochen. Dann CATIA prüfen und nur die eigenen MCP-Testdokumente manuell schließen; der MCP muss neu gestartet werden.

## Was hier tatsächlich geprüft wurde

- 32 Offline-Tests bestanden: Kontextwechsel, falsche/mehrdeutige Ziele, Referenzen und Constraint-Konstanten, Standardbemaßung, Zentrierungskonstruktion, Dimensionsänderung, symmetrische Höhenübergabe, Pocket-Limitzuordnung, Mess-Einheiten, Bounding-Box-Ablauf und Bereinigung mit Testdoubles, Datei-/Bildprüfung, Parameterwiederherstellung, Skriptfreigabe, STA-Serialisierung und Timeout-Sperre.
- Alle Python-Dateien syntaktisch kompiliert.
- Kein CATIA auf diesem Rechner verfügbar: KEINE Live-Freigabe, weder deutsch noch englisch.
- Das echte MCP-SDK war hier nicht installiert; der Paketdownload wurde durch die Netzwerkbeschränkung verhindert. Daher wurden SDK-Import, Serverstart und stdio-Handshake hier NICHT ausgeführt. `INSTALL_TEST.cmd` führt genau diese zusätzlichen Prüfungen bei dir aus.
- Testdoubles belegen Python-Abläufe, keine CATIA-COM-Signaturen, Solver-Konvergenz oder geometrische Richtigkeit.

## Wichtige Grenzen

Die Bounding Box verwendet jetzt einen experimentellen GSD-Extrema-Weg: sechs Extremwerte, anschließend Entfernung der temporären Geometrie. Er benötigt passende GSD-Fähigkeiten und kann das Dokument als geändert markieren. Fehler bleiben explizit; es gibt keine erfundenen Nullwerte. Bei fehlgeschlagener Bereinigung wird der temporäre Setname genannt.

Der Skizzenstatus meldet Constraint-Zustände, aber keinen erfundenen Freiheitsgradwert. `determination: unknown` ist beabsichtigt. Ob die Skizze vollständig bestimmt ist, muss vorerst in CATIA geprüft werden.

Bestehende komplexe Verrundungs-, Fasen-, Schalen-, Muster- und Baugruppenwerkzeuge aus dem Ursprungsprojekt sind nicht umfassend repariert oder live validiert. Insbesondere deren Topologieauswahl bleibt eingeschränkt. Keine Gleichsetzung mit den zusätzlichen Werkzeugen von CadPilot.

Ein globales Journal/Undo und CadPilots Safe Mode sind nicht enthalten. Fehlerhafte Features können gezielt mit `catia_delete` entfernt werden; Parameteränderungen versuchen bei Updatefehlern die alten Werte wiederherzustellen. Speichern/Export aus dem Ursprungsprojekt ist nicht auf einen Arbeitsordner beschränkt.

`catia_run_script` ist standardmäßig deaktiviert. Nur für geprüften, vertrauenswürdigen Python-Code: lokal `CATIA_MCP_ENABLE_SCRIPTS=1` konfigurieren, `prepare` ausführen, Code lesen und den ausgegebenen Hash separat mit `scripts/approve_script.py` freigeben. Die Freigabe gilt einmal. AST-Filter sind KEINE Sicherheits-Sandbox; CATIA selbst kann Dateien lesen/schreiben. Für die Basistests nicht aktivieren.

## Unterlagen

- TESTPROMPTS.md: Tests in sinnvoller Reihenfolge samt Sollwerten und Rückmeldung.
- AENDERUNGEN.md: Zuordnung zu allen 17 Punkten deines Berichts und CadPilot-Abgleich.
- tests/test_reliability.py: ausführbare Offline-Tests.
- scripts/protocol_check.py: echter MCP-Verbindungstest ohne CATIA.
- catia_mcp.log: lokale strukturierte Ergebnisse; enthält Modellnamen und Parameter. Vor Weitergabe prüfen.
