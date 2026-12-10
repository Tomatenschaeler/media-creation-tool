# Media Creation Tool – Design-Brief (WinUI 3, eigene Markenoptik)

**Archetyp:** Medien-Werkbank, als Studio-Pult aufgebaut. Links liegt das Pult mit der Eingabe, in der Mitte die Bühne mit dem Ergebnis, unten ein Filmstreifen mit allem, was bisher entstanden ist. Bewusst gibt es keine Seitenleiste mit Karten und Tabelle.

```
┌ Titelleiste (Mica, in den Inhalt gezogen) ─ App-Name ───────────── [Snap-Layouts] ┐
│ Nav │ Pult (380 px)           │ Bühne                                       │
│ Bild│  Überschrift + Satz      │  CommandBar: Exportieren · Ordner ·         │
│ Bea.│  Großes Prompt-Feld      │             Bearbeiten · Als Stimme nutzen  │
│ Vid.│  Beispiel-Chips          │  Bild: Zoomen mit Mausrad, Verschieben,     │
│ Mus.│  ▸ Erweitert (Expander)  │        Doppelklick = einpassen              │
│ SFX │  [ Erstellen ]  Strg+↵  │  Video/Audio: MediaPlayerElement mit         │
│ Stim│  Fortschritt + Abbrechen │        Transportleiste                       │
│ ─── │                          │                                             │
│ ⚙   ├──────────────────────────┴─────────────────────────────────────────────┤
│     │ Filmstreifen: SelectorBar Alle/Bilder/Videos/Audio + Miniaturen       │
└─────┴───────────────────────────────────────────────────────────────────────┘
```

- **Navigation:** Das `NavigationView` links wechselt den Modus. Unten im Footer liegen die Einstellungen (Darstellung: System, Hell, Dunkel).
- **Stimme:** Eine `SelectorBar` schaltet zwischen „Vorlesen“ und „Stimme klonen“.
  - Beim Vorlesen wählt man die Sprache und klickt eine Stimm-Kachel an. Die Kacheln sind nach Weiblich, Männlich und Eigene gruppiert.
  - Beim Klonen nimmt man eine Probe auf oder importiert sie, gibt optional ein Transkript ein und vergibt einen Namen. Danach erscheint die Stimme unter „Eigene“.
- **Zustände:** Die App kennt die Zustände leer (mit Beispiel-Prompts), läuft (Ring, Sekunden, Abbrechen), fertig (das Ergebnis steht auf der Bühne) und Fehler.
  - Fehler und Erfolg meldet eine `InfoBar` im Pult.
  - Ist ein Modell nicht installiert, zeigt die `InfoBar` einen Hinweis, und „Erstellen“ ist gesperrt.
- **Tastatur:**
  - Strg+Enter erstellt.
  - Strg+I importiert.
  - Strg+E exportiert.
  - Esc bricht ab.
  - Die Tab-Reihenfolge ist Navigation → Pult → Bühne → Filmstreifen.
- **Marke:**
  - Bernstein-Akzent über `SystemAccentColor`-Overrides in den Theme-Dictionaries, mit Varianten für Hell, Dunkel und hohen Kontrast.
  - Schriften: Segoe UI Variable, Überschriften in Display.
  - Icons: Segoe Fluent Icons.
  - Ecken: 8 px an Flächen, 4 px an Steuerelementen.
  - Tiefe entsteht über Tonflächen, nicht über Schatten.
- **Bewegung:** Nur die Standard-Übergänge von WinUI, keine eigenen Animationen.
- **Verhalten bei Fenstergröße:**
  - Unter 1000 px Breite wird die Navigation kompakt (`LeftCompact`).
  - Das Pult behält immer seine Mindestbreite von 340 px.
  - Die Bühne füllt den restlichen Platz.
- **Backend:** Jeder Auftrag startet `.venv\Scripts\python.exe mct\cli.py run <tool> <args.json>` als eigenen Prozess. Abbrechen beendet den ganzen Prozessbaum. Zwischen den Aufträgen läuft nichts.
