## 0.2.2 – Live-validierte Part-Design-Korrekturen (03.10.2026)

Alle Punkte wurden gegen ein laufendes CATIA V5 gemessen (Volumen-Nachweis), 43 Offline-Tests bestanden.

### Behoben
- `catia_fillet`, `catia_chamfer`, `catia_shell`, `catia_draft`: übergaben ein Feature statt einer Referenz auf Kante bzw. Fläche; Chamfer, Draft und Shell hatten zudem falsche Argumentzahlen. Alle nutzen jetzt explizit gewählte Kanten/Flächen.
- `catia_hole`: `Diameter` wurde als Zahl statt über `.Value` gesetzt (Typenkonflikt), der Boden war ein Kegel; jetzt flacher Boden, Position über `position` oder Skizzenpunkt.
- `catia_rect_pattern`, `catia_circ_pattern`: übergaben Python-Objekte statt COM-Objekten und fehlende Richtungs-/Achsreferenzen; jetzt explizite Weltachsen.
- `catia_mirror`: `feature_name` wurde ignoriert und wird jetzt abgelehnt (CATIA spiegelt den ganzen Körper).
- `catia_list_edges` liefert Kanten (Suchtyp `Topology.CGMEdge`), neu `catia_list_faces`.
- Out-Arrays (`GetCOG`, `GetPlane`, `GetAbsoluteAxisData` ...) über VBScript/`SystemService.Evaluate`; behebt `catia_get_inertia` (Trägheit) und `catia_get_bounding_box`.

### Geändert
- Skizzen sind immer vollständig bemaßt: Bogen (Mittelpunkt, Radius, je eine Koordinate von Start/Ende), Punkt und Spline (alle Punkte, schließende Linie) bekommen treibende Bemaßungen. `constrain=false` wird abgelehnt. `catia_close_sketch` meldet `fully_dimensioned` (nur "by construction", CATIA liefert keinen Freiheitsgrad-Zähler).
- Fillet/Chamfer/Shell/Draft verlangen eine explizite Auswahl und raten kein Ziel mehr.
- Nicht unterstützt und abgelehnt statt ignoriert: Bohrungstypen außer `simple`, Gewinde, `feature_name` bei Mirror.

## 0.2.1 – experimentelle Nutzerüberarbeitung

Siehe AENDERUNGEN.md und START_HIER.md. 32 Offline-Tests bestanden; CATIA-/MCP-Livetest ausstehend.

# Changelog

All notable changes to this project are documented here.

## [0.2.0] — 2026-08-20

### Added
- **Generative Shape Design (GSD) module** — 24 new wireframe/surface tools
  (geometrical sets, 3D points/lines/planes/splines/circles, multi-sections
  surface, sweep, extrude, revolve, fill, blend, offset, join, split, trim,
  symmetry, ThickSurface/CloseSurface), bringing the server to **78 tools**.
  Contributed by @gaoflow in #4, runtime-tested against a live CATIA V5
  instance (30/30 smoke tests).
- GSD smoke test script (`scripts/gsd_smoke_test.py`).
- CI workflow running the offline test suite on Windows (Python 3.10/3.12).

### Fixed
- **All 14 Part Design tools raised `AttributeError`**: `Body` has no
  `ShapeFactory` in the CATIA V5 automation model — now uses
  `part.ShapeFactory`. Reported in #1 by @wuqing8577-netizen, fixed via #4
  (also proposed in #2 by @amirhossein199741).
- `Application.ActiveEditor` does not exist in CATIA V5 — view refresh,
  screenshot, set-view and fit-all now go through `ActiveWindow.ActiveViewer`
  (#4).
- Screenshots: CATIA V5 cannot capture PNG; the format is now chosen from the
  file extension (JPEG/BMP/TIFF) with a JPEG fallback for `.png` paths (#4).
- `pip install -e .` failed: invalid `build-backend` replaced with
  `setuptools.build_meta` (#4, also proposed in #2 and #5).
- Log file is written next to the package instead of the process working
  directory (which is `System32` when launched by Claude Desktop) (#4).
- `catia_new_part` / `catia_new_product` no longer crash when CATIA rejects
  the requested name (read-only `Part.Name` on some versions); the actual
  outcome is reported honestly. Contributed by @ewhenbula-svg in #5.
- **mcp SDK pinned to `<2`**: mcp 2.0.0 removed the low-level
  `Server.list_tools`/`call_tool` decorator API, breaking the server at
  startup on fresh installs.

## [0.1.0] — 2026-02-25

Initial release: 54 tools covering documents, 2D sketching, Part Design,
assembly, measurement, export and view control over CATIA V5 COM automation.
