---
description: 3D-Objekt lokal erstellen (TRELLIS.2) – aus einer Beschreibung oder einem Bild
argument-hint: <Beschreibung oder Bildpfad> [--druck stl|3mf] [--mm 100]
allowed-tools: mcp__media-creation-tool__generate_3d, mcp__media-creation-tool__export_3d
---
Nutze das Tool `generate_3d` des MCP-Servers `media-creation-tool`: $ARGUMENTS

- Ist das erste Argument ein Bildpfad (PNG, JPG, WEBP), setze image_path (z. B. Foto einer Tasse -> 3D-Tasse).
- Sonst prompt: EIN Objekt knapp auf Englisch (z. B. "a ceramic coffee mug with a handle").
- Sag vorher, dass es einige Minuten dauert. Ergebnis ist eine GLB-Datei (Blender, Windows 3D-Viewer).
- `--druck stl|3mf` -> danach `export_3d` mit diesem format für den 3D-Druck; `--mm N` -> size_mm (größte Seite).
- Nenne die Pfade der Dateien.
