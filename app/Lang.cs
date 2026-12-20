using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Automation;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Documents;

namespace MediaCreationTool;

/// <summary>UI language: lang.txt in the install folder ("de" or "en"; the English release ships "en").
/// Code uses T(de, en); the static XAML is German and translated once by walking the tree with Xaml.</summary>
static class Lang
{
    public static bool En;
    public static readonly string Home = FindHome();

    /// <summary>Must run before MainWindow is touched: its static texts are built with T().</summary>
    public static void Load()
    {
        try { En = File.ReadAllText(Path.Combine(Home, "lang.txt")).Trim() == "en"; } catch { En = false; }
    }

    public static void Save(string lang) => File.WriteAllText(Path.Combine(Home, "lang.txt"), lang);

    static string FindHome()
    {
        var env = Environment.GetEnvironmentVariable("MCT_HOME");
        if (!string.IsNullOrEmpty(env)) return env;
        for (var d = new DirectoryInfo(AppContext.BaseDirectory); d != null; d = d.Parent)
            if (File.Exists(Path.Combine(d.FullName, "mct", "cli.py"))) return d.FullName;
        return AppContext.BaseDirectory;
    }

    public static string T(string de, string en) => En ? en : de;

    static string L(string s) => En && Xaml.TryGetValue(s, out var e) ? e : s;

    /// <summary>Translates static XAML text in place (Text, Content, Header, placeholders, tooltips, labels).</summary>
    public static void Translate(object? o)
    {
        if (!En || o == null) return;
        if (o is FrameworkElement fe)
        {
            if (ToolTipService.GetToolTip(fe) is string tip) ToolTipService.SetToolTip(fe, L(tip));
            var name = AutomationProperties.GetName(fe);
            if (!string.IsNullOrEmpty(name)) AutomationProperties.SetName(fe, L(name));
        }
        switch (o)
        {
            case TextBlock t:
                if (t.Inlines.Count > 0) foreach (var r in t.Inlines.OfType<Run>()) r.Text = L(r.Text);
                else t.Text = L(t.Text);
                break;
            case TextBox b: b.Header = b.Header is string h ? L(h) : b.Header; b.PlaceholderText = L(b.PlaceholderText); break;
            case ToggleSwitch s: s.Header = s.Header is string h2 ? L(h2) : s.Header; break;
            case AppBarButton a: a.Label = L(a.Label); break;
            case SelectorBar sb: foreach (var i in sb.Items) i.Text = L(i.Text); break;
            case InfoBar ib: ib.Title = L(ib.Title); ib.Message = L(ib.Message); break;
            case NavigationView nv:
                foreach (var i in nv.MenuItems.Concat(nv.FooterMenuItems)) Translate(i);
                Translate(nv.Content);
                return;
            case CommandBar cb: foreach (var c in cb.PrimaryCommands) Translate(c); return;
            case ComboBox c:
                c.Header = c.Header is string h3 ? L(h3) : c.Header;
                foreach (var i in c.Items) Translate(i);
                return;
        }
        switch (o)
        {
            case Panel p: foreach (var c in p.Children) Translate(c); break;
            case Border b: Translate(b.Child); break;
            case ContentControl cc:
                if (cc.Content is string s) cc.Content = L(s); else Translate(cc.Content);
                break;
        }
    }

    static readonly Dictionary<string, string> Xaml = new()
    {
        ["Abbrechen"] = "Cancel", ["Abbrechen (Esc)"] = "Cancel (Esc)", ["Alle"] = "All", ["Als Stimm-Probe"] = "Use as voice sample",
        ["Assistent"] = "Assistant", ["Aufnehmen"] = "Record", ["Ausgabeordner"] = "Output folder",
        ["Ausgabeordner öffnen"] = "Open output folder", ["Bearbeiten"] = "Edit", ["Bild"] = "Image", ["Bild bearbeiten"] = "Edit image", ["Song bearbeiten"] = "Edit song", ["3D-Objekt"] = "3D object", ["Öffnen mit …"] = "Open with …",
        ["In einem anderen Programm öffnen, z. B. Blender oder 3D-Viewer"] = "Open in another program, e.g. Blender or 3D Viewer",
        ["Bilder"] = "Images", ["Bis 12 GB"] = "Up to 12 GB", ["Bis 8 GB"] = "Up to 8 GB", ["Darstellung"] = "Appearance",
        ["Datei wählen …"] = "Choose file …", ["Dunkel"] = "Dark",
        ["Eigenes Bild oder Audio importieren (Strg+I)"] = "Import your own image or audio (Ctrl+I)", ["Eingebaut"] = "Built-in",
        ["Eingebaut braucht nichts weiter. LM Studio oder Ollama, wenn du dort schon Modelle hast."] =
            "Built-in needs nothing else. LM Studio or Ollama if you already have models there.",
        ["Einpassen"] = "Fit", ["Einstellungen"] = "Settings", ["Erstellen"] = "Create", ["Exportieren"] = "Export",
        ["Gefiltert"] = "Filtered", ["Genauer Wortlaut macht die Stimme ähnlicher"] = "The exact wording makes the voice closer",
        ["Größe"] = "Size", ["Hell"] = "Light", ["Hell, dunkel oder wie Windows"] = "Light, dark or like Windows",
        ["Hier erscheint dein Ergebnis"] = "Your result appears here", ["Im Ordner zeigen"] = "Show in folder", ["Importieren"] = "Import",
        ["Inhaltsfilter"] = "Content filter",
        ["Installiere weitere Modelle mit einem Klick. Alles läuft lokal; ein abgebrochener Download macht beim nächsten Mal weiter."] =
            "Install more models with one click. Everything runs locally; an interrupted download resumes next time.",
        ["Klein (bis 5 GB)"] = "Small (up to 5 GB)", ["Läuft über"] = "Runs on", ["Modelle"] = "Models",
        ["Modelle ohne Inhaltsfilter wurden ohne Sperren trainiert und können auch freizügige Inhalte erzeugen."] =
            "Models without a content filter were trained without restrictions and can also create explicit content.",
        ["Musik"] = "Music", ["Nachricht an den Assistenten"] = "Message to the assistant", ["Name der Stimme"] = "Voice name",
        ["Neu"] = "New", ["Neuer Chat"] = "New chat",
        ["Nimm 5 bis 30 Sekunden einer Stimme auf oder wähle eine Audiodatei. Eine ruhige Aufnahme ohne Musik klingt am ähnlichsten."] =
            "Record 5 to 30 seconds of a voice or choose an audio file. A calm recording without music sounds closest.",
        ["Nur installierte"] = "Installed only", ["Ohne Grafikkarte"] = "No graphics card", ["Modelltyp"] = "Model type", ["WebUI im Netzwerk"] = "WebUI in the network", ["Im Browser öffnen"] = "Open in browser",
        ["Nutze das Tool im Browser auf Handy, Tablet oder anderen Geräten im selben Netzwerk. Zugang nur mit Zugangscode."] = "Use the tool in the browser on phones, tablets or other devices in the same network. Access only with the access code.",
        ["Nur Modelle, die auf dem Prozessor mit 8 GB RAM laufen. Ist an, wenn keine Grafikkarte erkannt wurde."] = "Only models that run on the CPU with 8 GB RAM. On when no graphics card was found.", ["Öffnen"] = "Open", ["Ohne Inhaltsfilter"] = "No content filter",
        ["Probe anhören"] = "Play sample",
        ["Probier ein Beispiel links aus, wähle etwas im Verlauf oder zieh ein Bild oder eine Audiodatei hierher."] =
            "Try an example on the left, pick something from the history or drop an image or audio file here.",
        ["Sag einfach, was du willst. Der Assistent wählt Text, Stil, Länge und Stimme selbst und erstellt es."] =
            "Just say what you want. The assistant picks text, style, length and voice itself and creates it.",
        ["Senden"] = "Send", ["Senden (Enter, neue Zeile mit Umschalt+Enter)"] = "Send (Enter, new line with Shift+Enter)",
        ["Sound-Effekte"] = "Sound effects", ["Sprache"] = "Language", ["Sprachmodell"] = "Language model", ["Stimme"] = "Voice",
        ["Stimme klonen"] = "Clone voice", ["Stimmen"] = "Voices", ["Verlauf"] = "History", ["Vorlesen"] = "Read aloud",
        ["Was soll gesprochen werden?"] = "What should be spoken?", ["Was wird in der Probe gesagt? (optional)"] = "What is said in the sample? (optional)",
        ["Wenig gefiltert"] = "Lightly filtered", ["Wie Windows"] = "Like Windows",
        ["z. B. erstelle einen Gangster-Rap-Song"] = "e.g. create a gangster rap song", ["z. B. Meine Stimme"] = "e.g. My voice",
        ["Internet-Recherche"] = "Web research",
        ["Der Assistent darf im Internet suchen und Webseiten lesen (Suche über DuckDuckGo, sonst Wikipedia). Aus: alles bleibt auf diesem PC."] =
            "The assistant may search the internet and read web pages (search via DuckDuckGo, else Wikipedia). Off: everything stays on this PC.",
        ["Rechtliches"] = "Legal", ["Oberflächensprache"] = "Interface language", ["Wird nach einem Neustart der App wirksam"] = "Takes effect after restarting the app",
    };
}
