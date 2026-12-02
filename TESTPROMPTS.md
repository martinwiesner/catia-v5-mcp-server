# Testaufträge für Claude mit CATIA-MCP 0.2.1

Bitte zuerst START_HIER.md installieren. Ein Test pro neuem Chat bzw. klar getrennter Sitzung. Nur neue Testteile nutzen. Bei einem Fehler nicht blind wiederholen: Werkzeugname, Argumente, komplette Antwort und Screenshot aufheben. Keine Skriptfreigabe für diese Tests erforderlich.

## Startprompt für jeden Test

> Wir testen eine experimentelle CATIA-MCP-Version. Arbeite nur im ausdrücklich angelegten neuen Testteil. Speichere oder schließe keine anderen Dokumente. Verwende tatsächliche zurückgegebene Elementnamen. Bei ok=false oder isError stoppe, zeige Werkzeugname, Argumente und vollständige Fehlermeldung. Melde gemessene Werte getrennt von berechneten Sollwerten. Erfinde keine Messwerte oder Aussagen zur vollständigen Bestimmtheit. Verwende keine eigenen Python-Skripte als Ausweichweg.

## 1 – Hauptkörperwechsel aus geometrischem Set und Standardbemaßung

> Erstelle ein neues Part namens MCP_Test_01. Lege ein geometrisches Set Test_Set an und setze es ausdrücklich mit catia_set_in_work_object als Arbeitsobjekt. Zeige catia_get_context. Erstelle jetzt ohne manuellen Eingriff eine Skizze auf XY im Hauptkörper: zentriertes Rechteck 100 × 60 mm, Standardbemaßung eingeschaltet. Nenne die erzeugten Maße und Bedingungen. Schließe die Skizze und erzeuge einen Block mit Höhe 5 mm. Zeige Arbeitsobjekt, Featureliste und gemessenes Volumen.

Soll: Sketch und Block im tatsächlichen Hauptkörper, Volumen **30000 mm³**. In CATIA müssen echte treibende Maße 100/60 und geometrische Bedingungen sichtbar sein. Screenshot von Baum und geöffneter Skizze aufnehmen. Eine grüne Skizze bzw. die CATIA-Skizzenanalyse manuell prüfen; die MCP-Antwort `determination: unknown` ist derzeit normal.

## 2 – Vorhandenes Radiusmaß ändern und Skizze wieder öffnen

> Erstelle ein neues Part MCP_Test_02. Zeichne auf XY einen standardmäßig bemaßten Kreis mit Radius 10 mm und Mittelpunkt im Ursprung. Merke Skizzen- und Constraintnamen. Schließe und öffne dieselbe Skizze mit catia_edit_sketch. Ändere die bereits vorhandene Radiusbedingung mit catia_set_sketch_constraint von 10 auf 12 mm. Lege keine zweite Radiusbedingung an. Schließe die Skizze und erzeuge einen Block mit Höhe 10 mm. Nenne die Bedingungen und das gemessene Volumen.

Soll: genau eine Radiusbedingung R12, Kreis im Ursprung, Volumen **4523,893421 mm³**. Keine überbestimmte Skizze. Falls Kreis R10 bleibt, ist der Test fehlgeschlagen, auch wenn ein Tool Erfolg meldet.

## 3 – Zentriertes Rechteck bleibt bei Maßänderung zentriert

> Öffne die Rechteckskizze aus MCP_Test_01. Ändere die bestehende Breitenbemaßung von 100 auf 120 mm, Höhe bleibt 60. Verwende catia_set_sketch_constraint und keine neue Bedingung. Schließe und aktualisiere. Prüfe, ob der Mittelpunkt weiterhin im Ursprung liegt. Nenne Volumen und, falls messbar, Hüllquader.

Soll bei Blockhöhe 5: **36000 mm³**, X von **−60 bis +60**, Y von **−30 bis +30**. Eine Verschiebung des Mittelpunkts wäre ein Fehler.

## 4 – Symmetrischer Block mit eindeutiger Gesamthöhe

> Neues Part MCP_Test_04. Zentriertes Rechteck 100 × 60 auf XY. Erzeuge mit catia_pad einen symmetrischen Block, height=10 und symmetric=true. Prüfe Volumen und Ausdehnung. Die 10 mm sollen die Gesamthöhe sein.

Soll: **60000 mm³**, Z von **−5 bis +5**. **120000 mm³ ist bei dieser Testversion ein Fehler**, nicht eine alternative gültige Semantik.

## 5 – Durchgehende Tasche in beide Richtungen

> Nutze ausschließlich MCP_Test_04 mit 100 × 60 × 10 mm. Neue Skizze auf XY, bemaßter Kreis R5 im Ursprung. Schließe sie. Erzeuge eine einzige Tasche mit limit=through_all und direction=both. Prüfe Volumenänderung und zeige eine Ansicht, in der das Durchgangsloch erkennbar ist.

Soll: ein durchgehendes Loch Ø10; entnommenes Volumen **785,398163 mm³**, Restvolumen **59214,601837 mm³**. Kein Duplizieren der Skizze und keine zweite Tasche.

## 6 – Drehachse vor Shaft anlegen

> Neues Part MCP_Test_06. Erzeuge auf XY ein bemaßtes geschlossenes Rechteck von (0,0) bis (50,10). Schließe die Skizze. Erzeuge mit catia_shaft eine 360°-Drehung mit axis=sketch_h. Nenne Feature, verwendete Achse und gemessenes Volumen.

Soll: Zylinder **Länge 50 mm, Durchmesser 20 mm**, Volumen **15707,963268 mm³**. Der Profilrand auf y=0 ist erlaubt; die zusätzliche Drehachse muss Konstruktionselement bleiben. Bei Fehler den Baum zeigen, einschließlich eventuell verbliebener Achse.

## 7 – Offset-Ebene und ausgewählte Fläche

> Neues Part MCP_Test_07. Erzeuge eine Datumsebene 20 mm parallel zu XY und merke ihren tatsächlichen Namen. Erzeuge auf genau dieser benannten Ebene eine Skizze mit Kreis R5 im Ursprung des Skizzensystems, dann Blockhöhe 10 mm. Gib den Skizzenträger, Volumen und räumliche Lage zurück.

Soll: Skizzenträger ist die Offset-Ebene, **785,398163 mm³**. Die Extrusionsrichtung separat in CATIA prüfen.

Zusatztest: In CATIA manuell genau eine planare Fläche eines vorhandenen Testkörpers wählen. Dann:

> Erstelle eine neue Skizze mit plane=@selected_face auf der aktuell ausgewählten planaren Fläche. Zeichne einen Kreis R2. Schließe nur die Skizze und zeige ihren Träger. Keine Tasche erzeugen.

Soll: Skizze liegt auf dieser Fläche. Mehrfachauswahl oder nichtplanare Fläche muss verständlich scheitern, ohne eine Skizze auf einer Ersatzebene anzulegen.

## 8 – Langloch

> Neues Part MCP_Test_08. Skizze auf XY. Erzeuge mit catia_sketch_slot ein horizontales Langloch, Mittelpunkt (0,0), Gesamtlänge 40 mm, Breite 10 mm. Nenne Maße und Constraintzustände. Schließe die Skizze und extrudiere sie 5 mm.

Soll: zwei tangentiale Halbkreise R5 und zwei gerade Abschnitte von je 30 mm; geschlossene Kontur; Volumen **1892,699082 mm³**. In CATIA auf Überbestimmung und doppelte Geometrie prüfen.

## 9 – Messung und Screenshot müssen echt sein

> Nutze MCP_Test_01 vor der Breitenänderung (100 × 60 × 5) oder erstelle ein entsprechendes neues Testteil. Rufe catia_get_inertia und catia_get_bounding_box auf. Nenne gemessene Werte inklusive Einheiten und Einschränkungen. Erzeuge mit catia_screenshot ein PNG im Testordner mit 1280 × 720 Pixeln und zeige die Bildantwort. Prüfe den tatsächlichen Dateipfad. Bei Messfehlern nichts schätzen.

Soll: Volumen **30000 mm³**, Oberfläche **13600 mm²**, Hüllquader **100×60×5 mm**. Schwerpunkt beim einfachen nichtinvertierten Block **(0,0,2,5 mm)**; Product-Schwerpunkt wird im Ergebnis ausdrücklich in Metern ausgegeben. Alternative Vorzeichen nur bei tatsächlich umgekehrter Extrusion. Bounding Box erzeugt temporäre GSD-Geometrie; nach Erfolg darf kein MCP_Measure-Set übrig bleiben. Fehler statt plausibel erfundener Werte ist ein ehrlicher Befund, aber noch kein bestandener Funktionstest.

## 10 – Bearbeiten und Fehlerverhalten

> Neues Part MCP_Test_10: Kreis R5, Blockhöhe 10. Benenne den Block in Testblock um. Ändere dessen FirstLimit.Dimension auf 20 mm und prüfe das Volumen. Blende ihn aus und wieder ein. Erzeuge anschließend eine separate unbenutzte Skizze, schließe sie und lösche nur diese Skizze nach meiner Bestätigung. Rufe zum Schluss catia_set_in_work_object mit name=NICHT_VORHANDEN auf. Stoppe nach der erwarteten Fehlermeldung.

Soll: Blockvolumen nach Änderung **1570,796327 mm³**, exakter Name sichtbar; gelöschte Skizze weg, Block bleibt. Nicht existierendes Ziel liefert Fehler. Kein stiller Wechsel zu einem anderen Objekt.

## Was du zurückschicken sollst

Pro Test:

```text
Testnummer:
CATIA-Version / Service Pack:
Oberflächensprache:
Bestanden / fehlgeschlagen:
Letztes Werkzeug + Argumente:
Komplette Werkzeugantwort:
Was ich in CATIA sehe:
Gemessene Werte:
Manueller Eingriff nötig? Welcher?
```

Dazu möglichst Screenshot vom Modellbaum, der bemaßten Skizze und dem Ergebnis. Bei automatischem Test `live-results/acceptance.json` beilegen. Starte mit Tests 1, 2 und 4; bei Fehlern dort erst diese beheben, bevor du alle weiteren Tests ausführst.
