# Änderungen und Abgrenzung

Alle neuen COM-Funktionen: experimentell, Live-Test ausstehend. Offline-Ergebnis siehe START_HIER.md.

| Bericht | Umsetzung | Noch zu prüfen / Grenze |
|---|---|---|
| 1 Arbeitsobjekt | Neues Part aktiviert MainBody; Part-Design-Vorbereitung setzt und prüft Body; catia_set_in_work_object und catia_get_context | Dokumentwechsel und mehrere Bodies live prüfen |
| 2 Drehachse | Shaft/Groove verlangen axis; sketch_h/sketch_v erzeugen definierte Konstruktionsachse vor Featureerzeugung, RevoluteAxis wird gesetzt; FirstAngle.Value korrigiert | Alle Achsvarianten live testen; bei Scheitern können angelegte Achsen erhalten bleiben |
| 3 Bedingungen | Korrigierte Enums, echte References, Namen/Indizes/Endpunkte/H-/V-Achsen/Ursprung, treibende Bemaßung standardmäßig für Rechteck/Kreis/Linie; zentriertes Rechteck mit Mittelpunktbedingung | Vollständige Bestimmtheit wird nicht aus der Anzahl erfüllter Bedingungen abgeleitet; Solverzustand live prüfen |
| 4 Messen | GetWorkbench am Dokument; Volumen m³→mm³ und Fläche m²→mm²; Trägheit aus Product; Arrays müssen tatsächlich beschrieben werden; Bounding Box über GSD-Extrema statt nicht existierender API | ByRef-Arrays und Extrema brauchen Live-Test; Product-Trägheit gilt für ganzes Part, nicht nur Zielbody |
| 5 Eigene Skripte | Standardmäßig aus, einmalige lokale Hash-Freigabe, Codeanzeige, Prozess-/Importfilter | Vertrauenswürdiger Code mit Windows-Rechten, keine vollständige Sandbox |
| 6 Screenshot | Frische BMP-Zwischendatei, Existenz-/Größen-/Bildprüfung, Konvertierung inkl. PNG, echte Zielgröße mit Padding; MCP-Bildvorschau | CATIA CaptureToFile bei deiner Installation prüfen |
| 7 Namen | Alle Skizzenprimitive geben tatsächliche Namen aus; Featureantworten behalten Namen; GSD-Namen waren bereits enthalten | Geometrische Effekte nicht aus dem Namen ableiten |
| 8 Lokalisierung | Hauptkörper per API, exakte Namen aus Collections, COM-Typinfo statt lokalisierter Typnamen | Deutsch/Englisch-Livetests offen |
| 9 Partname | Product.PartNumber statt Part.Name | Dokumenttitel/Dateiname bleiben eigene Konzepte |
| 10 Bearbeitung | Skizze öffnen, löschen, umbenennen, sichtbar/unsichtbar, Arbeitsobjekt, ausgewählte Featureparameter und vorhandene Skizzenmaße ändern | Löschen kann abhängige Features betreffen; kein universelles Undo |
| 11 Skizzenträger | Ursprungsebenen, eindeutig benannte Datumsebenen; @selected_face prüft eine aktuell ausgewählte planare Fläche | Keine dauerhaften Face-Tokens; Auswahl muss unmittelbar gültig sein |
| 12 Pocket | Symmetrisch (depth=Gesamttiefe), zweite Tiefe, up_to_last/through_all über LimitMode | CATIA-Limitverhalten live nachmessen |
| 13 Richtung | Dokumentierte Ursprungsebenennormalen; relative Featureorientierung; Volumendifferenz bei Grundfeatures, separate Bounding-Box-Prüfung | Kein pauschales Weltkoordinatenversprechen bei umgedrehten Skizzen |
| 14 Erfolg | Grundfeatures: Part.Update, IsUpToDate, Materialeffekt wenn messbar; keine Wirkung/falsches Vorzeichen als Fehler | Keine automatische allgemeine Feature-Rücknahme; bei fehlendem Volumen explizit unbestätigt |
| 15 Fehler | Strukturiertes ok/code, MCP isError, aktives Dokument/Arbeitsobjekt, Hinweise auf mögliche Teiländerungen | Tiefe native CAA-Fehlerdiagnose nicht verfügbar |
| 16 Primitive | Konstruktion bei Linien, horizontales Langloch mit Tangential-/Koinzidenzbedingungen, Radius/Länge/Lage | Langloch-Solver live prüfen |
| 17 Modellzustand | COM-Typ, verfügbare Profile und Hauptparameter in Featureliste/Dokumentinfo | Manche COM-Typinfos liefern nur Basistyp; dann keine erfundene Typzuordnung |

Zusätzlich: alle MCP-COM-Aufrufe auf einem seriellen STA-Thread; nach Timeout oder Abbruch keine weitere Operation ohne Neustart; offene Skizzen blockieren fremde Modelländerungen.

## CadPilot-Abgleich

Die vom Nutzer beigefügte Anleitung ist eine erweiterte Abzweigung desselben Ursprungsprojekts. Ihre 118 Werkzeuge, Journale, Safe-Mode-Konfiguration und Testskripte sind nicht Bestandteil der hochgeladenen Basis. Das öffentliche Handbuch nennt an anderer Stelle 117; Werkzeugzahlen sind daher keine verlässliche Versionskennung.

Übernommen als Prüfkriterien (keine Übernahme fremden Quellcodes): 100×60×5-Platte mit 30000 mm³, echte R12-Bedingung, definierte symmetrische Gesamthöhe 10 mm mit 60000 mm³, ehrliche Messfehler, aktive CATIA-Sitzung im Live-Test, eigene Testteile und Berichte. Safe Mode, Bohrbildvarianten, Schweißpunktwerkzeuge und Journal wurden nicht als vorhanden ausgegeben.

## API-Grundlagen zum Nachschlagen

Die verlinkten CAA-V5-Automation-Seiten sind Spiegel der Dassault-Dokumentation:
- https://catiadesign.org/_doc/V5Automation/generated/interfaces/MecModInterfaces/enum_CatConstraintType_27587.htm
- https://catiadesign.org/_doc/V5Automation/generated/interfaces/MecModInterfaces/enum_CatConstraintStatus_31578.htm
- https://catiadesign.org/_doc/V5Automation/generated/interfaces/SketcherInterfaces/interface_Axis2D_20839.htm
- https://catiadesign.org/_doc/V5Automation/generated/interfaces/PartInterfaces/enum_CatLimitMode_16875.htm
- https://catiadesign.org/_doc/V5Automation/generated/interfaces/InfInterfaces/enum_CatCaptureFormat_21416.htm
- https://catiadesign.org/_doc/V5Automation/generated/interfaces/SpaceAnalysisInterfaces/interface_Measurable_34815.htm
- Vergleich: https://www.cadpilot.org/handbuch/ und vom Nutzer gelieferte Live-Test-Anleitung.
