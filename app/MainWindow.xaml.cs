using System.Collections.ObjectModel;
using System.Diagnostics;
using System.Text;
using System.Text.Json;
using Microsoft.UI;
using Microsoft.UI.Windowing;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media;
using Microsoft.UI.Xaml.Media.Animation;
using Microsoft.UI.Xaml.Media.Imaging;
using Microsoft.Web.WebView2.Core;
using Windows.ApplicationModel.DataTransfer;
using Windows.Graphics.Imaging;
using Windows.Media.Capture;
using Windows.Media.Core;
using Windows.Media.MediaProperties;
using Windows.Storage;
using Windows.Storage.Pickers;
using static MediaCreationTool.Lang;

namespace MediaCreationTool;

/// <summary>Field of a generic mode form. Advanced fields go into the T("Erweitert", "Advanced") expander.</summary>
record Field(string Key, string Label, string Kind, object Default, double Min = 0, double Max = 0,
             (string Value, string Text)[]? Options = null, bool Advanced = false, string Placeholder = "");

record Mode(string Tool, string Title, string Hint, string Need, string Duration, Field[] Fields, string[] Samples);

public class StripItem
{
    public string Path { get; init; } = "";
    public string Name => System.IO.Path.GetFileName(Path);
    public string Kind { get; init; } = "";  // image | video | audio | 3d
    public string Label { get; init; } = "";
    public string Glyph => Kind switch { "3d" => "\uE7B8", "image" => "", "video" => "", _ => "" };
    public ImageSource? Thumb { get; set; }
    public override string ToString() => Label;  // name read by screen readers
}

public class VoiceItem
{
    public string Id { get; init; } = "";
    public string Name { get; init; } = "";
    public string Detail { get; init; } = "";
    public string Initial => Name.Length > 0 ? Name[..1].ToUpperInvariant() : "?";
    public Brush Badge { get; init; } = new SolidColorBrush(Colors.Gray);
    public override string ToString() => $"{Name}, {Detail}";  // name read by screen readers
}

public sealed partial class MainWindow : Window
{
    static readonly string[] ImageExt = [".png", ".jpg", ".jpeg", ".webp", ".bmp"];
    static readonly string[] VideoExt = [".mp4", ".webm", ".avi"];
    static readonly string[] AudioExt = [".wav", ".mp3", ".flac", ".ogg", ".m4a"];
    static readonly string[] Model3DExt = [".glb"];
    static readonly (string, string)[] SpeechLangs =
        [("de", T("Deutsch", "German")), ("en", T("Englisch", "English")), ("fr", T("Französisch", "French")), ("es", T("Spanisch", "Spanish")), ("it", T("Italienisch", "Italian")),
         ("pt", T("Portugiesisch", "Portuguese")), ("ru", T("Russisch", "Russian")), ("ja", T("Japanisch", "Japanese")), ("ko", T("Koreanisch", "Korean")), ("zh", T("Chinesisch", "Chinese"))];

    static readonly Dictionary<string, Mode> Modes = new()
    {
        ["image"] = new("generate_image", T("Bild erstellen", "Create image"), T("Beschreibe, was zu sehen sein soll. Englisch klappt am besten, Text im Bild in Anführungszeichen.", "Describe what should be visible. Text inside the image goes in quotes."),
            "image", T("Je nach Modell wenige Sekunden bis 3 Minuten.", "A few seconds to 3 minutes, depending on the model."),
            [new("prompt", T("Beschreibung", "Description"), "area", "", Placeholder: "z. B. a cozy cabin in a snowy forest at dusk"),
             new("model", T("Modell", "Model"), "model", "image"),
             new("width", T("Breite", "Width"), "number", 1024, 256, 2048, Advanced: true),
             new("height", T("Höhe", "Height"), "number", 1024, 256, 2048, Advanced: true),
             new("seed", T("Seed (-1 = zufällig)", "Seed (-1 = random)"), "number", -1, -1, int.MaxValue, Advanced: true)],
            ["a cozy wooden cabin in a snowy forest at dusk, warm light in the windows",
             "studio photo of a vintage film camera on an oak table, soft window light",
             "colorful festival poster with the text \"SOMMERFEST\" in bold letters"]),
        ["edit"] = new("edit_image", T("Bild bearbeiten", "Edit image"), T("Wähle ein Bild und beschreibe die Änderung. Eigene Bilder kannst du importieren oder hierher ziehen.", "Choose an image and describe the change. You can import your own images or drop them here."),
            "edit", T("Dauert je nach Modell 1–3 Minuten.", "Takes 1–3 minutes depending on the model."),
            [new("image_path", T("Bild", "Image"), "image", ""),
             new("instruction", T("Was soll sich ändern?", "What should change?"), "area", "", Placeholder: "z. B. make it winter with snow"),
             new("model", T("Modell", "Model"), "model", "edit"),
             new("seed", T("Seed (-1 = zufällig)", "Seed (-1 = random)"), "number", -1, -1, int.MaxValue, Advanced: true)],
            ["make it a snowy winter scene", "replace the background with a sunny beach", "turn it into a watercolor painting"]),
        ["video"] = new("generate_video", T("Video erstellen", "Create video"), T("Beschreibe Szene, Bewegung und Kamera. Kurze Clips gelingen am besten.", "Describe scene, motion and camera. Short clips work best."),
            "video", T("2 Sekunden dauern etwa 5 Minuten.", "2 seconds take about 5 minutes."),
            [new("prompt", T("Beschreibung", "Description"), "area", "", Placeholder: "z. B. a red fox trotting through fresh snow, slow tracking shot"),
             new("seconds", T("Länge (Sekunden)", "Length (seconds)"), "slider", 2.0, 1, 5),
             new("model", T("Modell", "Model"), "model", "video"),
             new("width", T("Breite", "Width"), "number", 832, 256, 1280, Advanced: true),
             new("height", T("Höhe", "Height"), "number", 480, 256, 1280, Advanced: true),
             new("seed", T("Seed (-1 = zufällig)", "Seed (-1 = random)"), "number", -1, -1, int.MaxValue, Advanced: true)],
            ["a red fox trotting through fresh snow, slow tracking shot, golden hour",
             "waves crashing on black volcanic rocks, drone shot circling slowly",
             "steam rising from a cup of coffee on a rainy window sill, close-up"]),
        ["music"] = new("generate_music", T("Musik erstellen", "Create music"), T("Beschreibe Stil, Stimmung und Instrumente. Mit Songtext wird gesungen, ohne bleibt es instrumental.", "Describe style, mood and instruments. With lyrics it is sung, without it stays instrumental."),
            "music", T("Eine Minute Musik dauert etwa 1–2 Minuten.", "One minute of music takes about 1–2 minutes."),
            [new("caption", "Stil und Stimmung", "area", "", Placeholder: "z. B. upbeat synth pop, female vocals, 120 bpm"),
             new("lyrics", T("Songtext (optional)", "Lyrics (optional)"), "area", "", Placeholder: "[Verse]\n…\n[Chorus]\n…"),
             new("seconds", T("Länge (Sekunden)", "Length (seconds)"), "slider", 60.0, 10, 180),
             new("model", T("Modell", "Model"), "model", "music"),
             new("language", T("Gesangssprache", "Vocal language"), "choice", "de", Options: [("de", T("Deutsch", "German")), ("en", T("Englisch", "English")), ("fr", T("Französisch", "French")), ("es", T("Spanisch", "Spanish")), ("it", T("Italienisch", "Italian"))], Advanced: true)],
            ["warm lo-fi hip hop beat with soft piano and vinyl crackle",
             "epic orchestral trailer music, big drums, choir",
             "upbeat german pop song, female vocals, summer feeling"]),
        ["song"] = new("edit_song", T("Song bearbeiten", "Edit song"), T("Importiere einen Song und ändere Text, Stil oder nur einen Teil davon. Leere Felder übernehmen, was der Song schon hat.", "Import a song and change its lyrics, style or just one part of it. Empty fields keep what the song already has."),
            "music", T("Dauert je nach Länge 1–5 Minuten.", "Takes 1–5 minutes depending on the length."),
            [new("song_path", "Song", "audio", ""),
             new("how", T("Was soll neu werden?", "What should be new?"), "choice", "cover", Options: [("cover", T("Ganzer Song (neuer Text oder Stil)", "Whole song (new lyrics or style)")), ("repaint", T("Nur ein Teil (von–bis)", "Only a part (from–to)"))]),
             new("caption", T("Stil (leer = wie das Original)", "Style (empty = like the original)"), "area", "", Placeholder: "z. B. acoustic guitar ballad, soft female vocals"),
             new("lyrics", T("Neuer Songtext (leer = alter Text)", "New lyrics (empty = original lyrics)"), "area", "", Placeholder: "[Verse]\n…\n[Chorus]\n…"),
             new("closeness", T("Nähe zum Original (%)", "Closeness to the original (%)"), "slider", 50.0, 5, 100),
             new("start", T("Teil ab Sekunde", "Part from second"), "number", 0, 0, 600),
             new("end", T("Teil bis Sekunde (-1 = bis zum Ende)", "Part to second (-1 = to the end)"), "number", -1, -1, 600),
             new("model", T("Modell", "Model"), "model", "music"),
             new("language", T("Gesangssprache", "Vocal language"), "choice", "de", Options: [("de", T("Deutsch", "German")), ("en", T("Englisch", "English")), ("fr", T("Französisch", "French")), ("es", T("Spanisch", "Spanish")), ("it", T("Italienisch", "Italian"))], Advanced: true)],
            ["acoustic guitar ballad, soft female vocals",
             "rock version with distorted electric guitars and live drums",
             "lo-fi remix with mellow piano and vinyl crackle"]),
        ["sfx"] = new("generate_sfx", T("Sound-Effekt erstellen", "Create sound effect"), T("Beschreibe das Geräusch möglichst konkret, am besten auf Englisch.", "Describe the sound as concretely as possible."),
            "sfx", T("Dauert meist unter einer Minute.", "Usually takes less than a minute."),
            [new("prompt", T("Beschreibung", "Description"), "area", "", Placeholder: "z. B. heavy wooden door creaking open"),
             new("seconds", T("Länge (Sekunden, Medium bis 120)", "Length (seconds, Medium up to 120)"), "slider", 6.0, 1, 120),
             new("model", T("Modell", "Model"), "model", "sfx")],
            ["thunder rolling in the distance with light rain", "heavy wooden door creaking open slowly", "sci-fi laser gun firing three times"]),
        ["3d"] = new("generate_3d", T("3D-Objekt erstellen", "Create 3D object"), T("Beschreibe ein Objekt oder nimm ein Bild (z. B. das Foto einer Tasse). Das Ergebnis drehst du rechts in 3D und exportierst es für Blender oder den 3D-Druck.", "Describe an object or take a picture (e.g. a photo of a cup). Rotate the result in 3D on the right and export it for Blender or 3D printing."),
            "3d", T("Dauert je nach Modell 2–15 Minuten.", "Takes 2–15 minutes depending on the model."),
            [new("prompt", T("Beschreibung (leer lassen, wenn du ein Bild nimmst)", "Description (leave empty when using a picture)"), "area", "", Placeholder: "z. B. a ceramic coffee mug with a handle"),
             new("image_path", T("Oder aus einem Bild", "Or from a picture"), "image", ""),
             new("model", T("Modell", "Model"), "model", "3d"),
             new("texture", T("Farben und Material", "Colors and material"), "choice", "true", Options: [("true", T("Ja", "Yes")), ("false", T("Nein, nur Form (schneller)", "No, shape only (faster)"))], Advanced: true),
             new("seed", T("Seed (-1 = zufällig)", "Seed (-1 = random)"), "number", -1, -1, int.MaxValue, Advanced: true)],
            ["a ceramic coffee mug with a handle", "a cute cartoon fox figurine", "a medieval wooden treasure chest", "a modern desk lamp"]),
        ["voice"] = new("generate_speech", T("Stimme", "Voice"), T("Lass Text in 10 Sprachen vorlesen oder klone eine Stimme aus einer kurzen Aufnahme.", "Have text read aloud in 10 languages or clone a voice from a short recording."),
            "voice", T("Dauert etwa 20–60 Sekunden, schnelle Stimmen nur wenige.", "Takes about 20–60 seconds, fast voices only a few."), [], []),
    };

    readonly string home, python, cli, settingsFile;
    readonly ObservableCollection<StripItem> strip = [];
    readonly ObservableCollection<VoiceItem> voiceItems = [];
    readonly Dictionary<string, FrameworkElement> inputs = [];
    List<StripItem> all = [];
    JsonElement status;
    string? backendError;  // why the last status call failed; shown on the Models page
    string mode = "image", outDir = "", samplePath = "";
    StripItem? current;
    Process? job;
    readonly DispatcherTimer ticker = new() { Interval = TimeSpan.FromSeconds(1) };
    DateTime started;
    MediaCapture? recorder;
    Dictionary<string, string> settings = [];

    public MainWindow()
    {
        InitializeComponent();
        Lang.Translate(Root);
        home = Lang.Home;
        python = Path.Combine(home, ".venv", "Scripts", "python.exe");
        cli = Path.Combine(home, "mct", "cli.py");
        settingsFile = Path.Combine(home, "settings.json");
        outDir = Path.Combine(home, "out");

        ExtendsContentIntoTitleBar = true;
        SetTitleBar(AppTitleBar);
        SystemBackdrop = new MicaBackdrop();
        AppWindow.SetIcon(Path.Combine(AppContext.BaseDirectory, "Assets", "app.ico"));
        AppWindow.Resize(new Windows.Graphics.SizeInt32(1500, 940));
        if (AppWindow.Presenter is OverlappedPresenter p) { p.PreferredMinimumWidth = 960; p.PreferredMinimumHeight = 640; }

        Strip.ItemsSource = strip;
        VoiceGrid.ItemsSource = voiceItems;
        foreach (var (code, name) in SpeechLangs) LangBox.Items.Add(new ComboBoxItem { Content = name, Tag = code });
        LangBox.SelectedIndex = 0;
        ticker.Tick += (_, _) => BusyText.Text = T($"Läuft seit {(int)(DateTime.Now - started).TotalSeconds} s · {Modes[mode].Duration} Die Engine läuft nur während dieses Auftrags.", $"Running for {(int)(DateTime.Now - started).TotalSeconds} s · {Modes[mode].Duration} The engine only runs during this job.");

        LoadSettings();
        ApplyTheme(settings.GetValueOrDefault("theme", "system"));
        ThemeBox.SelectedIndex = settings.GetValueOrDefault("theme", "system") switch { "light" => 1, "dark" => 2, _ => 0 };
        OutPathText.Text = outDir;
        UiLangBox.SelectedIndex = Lang.En ? 1 : 0;
        if (settings.GetValueOrDefault("webui") == "1") WebUiToggle.IsOn = true;  // starts it
        WebResearch.IsOn = settings.GetValueOrDefault("web_research") == "1";
        LegalText.Text = T(
            "Software ohne jede Gewährleistung (MIT-Lizenz). Für alle Inhalte, die du mit diesem Programm erstellst, bist allein du verantwortlich; " +
            "die Entwickler distanzieren sich ausdrücklich von allen von Nutzern erstellten Inhalten. Halte dich an geltendes Recht und an die " +
            "Lizenzen der Modelle. Verboten sind u. a. rechtswidrige Inhalte, Darstellungen von Minderjährigen in sexuellem Kontext, " +
            "Inhalte, die Rechte Dritter verletzen, und das Klonen fremder Stimmen ohne Einwilligung. Kennzeichne KI-Inhalte, wo das Gesetz es " +
            "verlangt (z. B. Deepfakes). Modelle werden von ihren Originalquellen geladen und nicht von uns verbreitet. Alle Marken gehören ihren " +
            "Inhabern; keine Verbindung zu Anthropic, LM Studio, Ollama oder den Modellanbietern. Details: TERMS.md im Ordner.",
            "Software without any warranty (MIT license). You alone are responsible for all content you create with this program; " +
            "the developers expressly disassociate themselves from all user-generated content. Follow applicable law and the model " +
            "licenses. Prohibited uses include unlawful content, sexual depictions of minors, content that infringes the rights of others, " +
            "and cloning someone's voice without consent. Label AI content where the law requires it (e.g. deepfakes). Models are " +
            "downloaded from their original sources and not distributed by us. All trademarks belong to their owners; no affiliation with " +
            "Anthropic, LM Studio, Ollama or the model providers. Details: TERMS.md in the folder.");

        Nav.Loaded += (_, _) => { if (Nav.SettingsItem is NavigationViewItem s) s.Content = T("Einstellungen", "Settings"); };
        Nav.SelectedItem = Nav.MenuItems[0];
        Closed += (_, _) => { StopChatServer(); StopWebUi(); };
        _ = InitAsync();
        var file = Environment.GetCommandLineArgs().Skip(1).FirstOrDefault(File.Exists);
        if (file != null) _ = ShowFileAsync(file);
    }

    async Task InitAsync()
    {
        try
        {
            status = await RunCliAsync(["status"], track: false);
            backendError = null;
            outDir = status.GetProperty("out").GetString() ?? outDir;
            OutPathText.Text = outDir;
            if (status.TryGetProperty("gpu", out var gpu) && !gpu.GetBoolean()) CpuFilter.IsOn = true;  // no GPU found: show what runs here
            ReloadVoices();
            var st = status.GetProperty("status");
            var names = new Dictionary<string, string> { ["image"] = T("Bilder", "Images"), ["edit"] = T("Bild bearbeiten", "Edit image"),
                ["video"] = "Video", ["music"] = T("Musik", "Music"), ["sfx"] = T("Sound-Effekte", "Sound effects"), ["3d"] = T("3D-Objekte", "3D objects"),
                ["voices"] = T("Stimmen und Klonen (Qwen3-TTS)", "Voices and cloning (Qwen3-TTS)"), ["speech"] = T("Schnelle Stimmen (Piper)", "Fast voices (Piper)") };
            ModelStatus.Text = string.Join("\n", names.Select(n =>
                $"{(st.TryGetProperty(n.Key, out var v) && v.GetBoolean() ? "✓" : T("✗ kein Modell –", "✗ no model –"))} {n.Value}")) + T("\nWeitere Modelle installierst du unter Modelle.", "\nInstall more models under Models.");
            if (chatOn) ShowChat(); else ShowMode(mode);
            if (!Catalog().Any(m => m.GetProperty("installed").GetBoolean())) OpenModels();  // first start: pick models
        }
        catch (Exception e)
        {
            backendError = e.Message;
            ShowInfo(InfoBarSeverity.Error, T("Backend nicht gefunden", "Backend not found"), e.Message);
            RenderModels();
        }
        await ReloadStripAsync();
    }

    bool Installed(string need) =>
        status.ValueKind == JsonValueKind.Object && status.GetProperty("status").TryGetProperty(need, out var v) && v.GetBoolean();

    // ---------------- settings & theme ----------------

    void LoadSettings()
    {
        try { settings = JsonSerializer.Deserialize<Dictionary<string, JsonElement>>(File.ReadAllText(settingsFile))!
                  .ToDictionary(k => k.Key, k => k.Value.ToString()); }
        catch { settings = []; }
    }

    void SaveSetting(string key, string value)
    {
        settings[key] = value;
        try { File.WriteAllText(settingsFile, JsonSerializer.Serialize(settings)); } catch { /* settings are optional */ }
    }

    void ApplyTheme(string theme)
    {
        Root.RequestedTheme = theme switch { "light" => ElementTheme.Light, "dark" => ElementTheme.Dark, _ => ElementTheme.Default };
        AppWindow.TitleBar.PreferredTheme = theme switch
        { "light" => TitleBarTheme.Light, "dark" => TitleBarTheme.Dark, _ => TitleBarTheme.UseDefaultAppMode };
    }

    void UiLangBox_SelectionChanged(object sender, SelectionChangedEventArgs e)
    {
        if (UiLangBox.SelectedItem is not ComboBoxItem { Tag: string l } || l == (Lang.En ? "en" : "de")) return;
        try { Lang.Save(l); } catch { /* read-only folder: keep the current language */ }  // the card says: after a restart
    }

    void ThemeBox_SelectionChanged(object sender, SelectionChangedEventArgs e)
    {
        if (ThemeBox.SelectedItem is ComboBoxItem { Tag: string t }) { ApplyTheme(t); SaveSetting("theme", t); }
    }

    // ---------------- navigation & forms ----------------

    void Nav_SelectionChanged(NavigationView sender, NavigationViewSelectionChangedEventArgs args)
    {
        var tag = (args.SelectedItem as NavigationViewItem)?.Tag as string;
        SettingsPage.Visibility = args.IsSettingsSelected ? Visibility.Visible : Visibility.Collapsed;
        ModelsPage.Visibility = tag == "models" ? Visibility.Visible : Visibility.Collapsed;
        if (tag == "models") RenderModels();
        else if (tag == "chat") ShowChat();
        else if (!args.IsSettingsSelected && tag != null) ShowMode(tag);
    }

    void ShowMode(string m)
    {
        mode = m;
        chatOn = false;
        ChatPanel.Visibility = Visibility.Collapsed;
        Desk.Visibility = Visibility.Visible;
        var md = Modes[m];
        ModeTitle.Text = md.Title;
        ModeHint.Text = md.Hint;
        Info.IsOpen = false;
        VoicePanel.Visibility = m == "voice" ? Visibility.Visible : Visibility.Collapsed;
        Form.Visibility = m == "voice" ? Visibility.Collapsed : Visibility.Visible;
        if (m != "voice") BuildForm(md);
        UpdateGoButton();
        if (status.ValueKind == JsonValueKind.Object && !Installed(md.Need))
            ShowInfo(InfoBarSeverity.Warning, T("Noch kein Modell installiert", "No model installed yet"), T("Installiere unter Modelle eins für diesen Bereich.", "Install one for this area under Models."), toModels: true);
        else if (m == "voice" && status.ValueKind == JsonValueKind.Object && !Installed("voices"))
            ShowInfo(InfoBarSeverity.Informational, T("Nur schnelle Stimmen", "Fast voices only"), T("Für 10 Sprachen, 9 Stimmen und das Klonen installiere Qwen3-TTS unter Modelle.", "For 10 languages, 9 voices and cloning, install Qwen3-TTS under Models."), toModels: true);
    }

    void BuildForm(Mode md)
    {
        Form.Children.Clear();
        inputs.Clear();
        var advanced = new StackPanel { Spacing = 12 };
        foreach (var f in md.Fields)
        {
            FrameworkElement input = f.Kind switch
            {
                "area" => new TextBox { Header = f.Label, AcceptsReturn = true, TextWrapping = TextWrapping.Wrap, MinHeight = f.Key == "lyrics" ? 96 : 132, MaxHeight = 300, PlaceholderText = f.Placeholder },
                "choice" => MakeCombo(f),
                "model" => MakeModelCombo(f),
                "number" => new NumberBox { Header = f.Label, Value = Convert.ToDouble(f.Default), Minimum = f.Min, Maximum = f.Max, SpinButtonPlacementMode = NumberBoxSpinButtonPlacementMode.Compact, SmallChange = f.Key is "seed" or "start" or "end" ? 1 : 32 },
                "slider" => new Slider { Header = f.Label, Value = Convert.ToDouble(f.Default), Minimum = f.Min, Maximum = f.Max, StepFrequency = f.Max <= 5 ? 0.5 : 1, TickFrequency = f.Max <= 5 ? 1 : f.Max / 6, TickPlacement = Microsoft.UI.Xaml.Controls.Primitives.TickPlacement.Outside },
                "image" => MakeImagePicker(f),
                "audio" => MakeSongPicker(f),
                _ => new TextBox { Header = f.Label, Text = f.Default.ToString() },
            };
            inputs[f.Key] = input;
            (f.Advanced ? advanced.Children : Form.Children).Add(input);
        }
        if (md.Samples.Length > 0)
        {
            var chips = new StackPanel { Spacing = 4 };
            chips.Children.Add(new TextBlock { Text = T("Beispiele", "Examples"), Style = (Style)Application.Current.Resources["CaptionTextBlockStyle"], Foreground = (Brush)Application.Current.Resources["TextFillColorSecondaryBrush"] });
            var mainKey = md.Fields.First(f => f.Kind == "area").Key;
            foreach (var s in md.Samples)
            {
                var b = new HyperlinkButton { Content = new TextBlock { Text = s, TextWrapping = TextWrapping.Wrap }, Padding = new Thickness(6, 3, 6, 3) };
                b.Click += (_, _) => { if (inputs[mainKey] is TextBox t) { t.Text = s; t.Focus(FocusState.Programmatic); } };
                chips.Children.Add(b);
            }
            Form.Children.Insert(Math.Min(Form.Children.Count, md.Fields.Count(f => !f.Advanced && f.Kind is "area" or "image" or "audio")), chips);
        }
        if (advanced.Children.Count > 0)
            Form.Children.Add(new Expander { Header = T("Erweitert", "Advanced"), Content = advanced, HorizontalAlignment = HorizontalAlignment.Stretch, HorizontalContentAlignment = HorizontalAlignment.Stretch });
        if (inputs.GetValueOrDefault("how") is ComboBox how)
        {
            how.SelectionChanged += (_, _) => UpdateSongFields();
            UpdateSongFields();
        }
    }

    // Edit song: "whole song" uses the closeness slider, "only a part" the from/to seconds
    void UpdateSongFields()
    {
        if (inputs.GetValueOrDefault("how") is not ComboBox how) return;
        var part = (how.SelectedItem as ComboBoxItem)?.Tag as string == "repaint";
        inputs["closeness"].Visibility = part ? Visibility.Collapsed : Visibility.Visible;
        inputs["start"].Visibility = inputs["end"].Visibility = part ? Visibility.Visible : Visibility.Collapsed;
    }

    FrameworkElement MakeSongPicker(Field f)
    {
        var label = new TextBlock { Text = T("Noch kein Song gewählt", "No song chosen yet"), TextWrapping = TextWrapping.Wrap, VerticalAlignment = VerticalAlignment.Center, Foreground = (Brush)Application.Current.Resources["TextFillColorSecondaryBrush"] };
        var pick = new Button { Content = T("Song importieren …", "Import song …") };
        var read = new Button { Content = T("Text und Stil auslesen", "Read lyrics and style"), IsEnabled = false };
        ToolTipService.SetToolTip(read, T("Erkennt Songtext und Stil des Songs und trägt sie unten ein. Dann änderst du nur noch, was anders werden soll.", "Recognises the song's lyrics and style and fills them in below. Then you only change what should be different."));
        var buttons = new StackPanel { Orientation = Orientation.Horizontal, Spacing = 8 };
        buttons.Children.Add(pick);
        buttons.Children.Add(read);
        var right = new StackPanel { Spacing = 8, VerticalAlignment = VerticalAlignment.Center };
        right.Children.Add(label);
        right.Children.Add(buttons);
        var box = new Border { Width = 72, Height = 72, CornerRadius = new CornerRadius(4), Background = (Brush)Application.Current.Resources["ControlAltFillColorTertiaryBrush"],
                               Child = new FontIcon { Glyph = "\uEC4F", FontSize = 28 } };
        var row = new StackPanel { Orientation = Orientation.Horizontal, Spacing = 12 };
        row.Children.Add(box);
        row.Children.Add(right);
        var wrap = new StackPanel { Spacing = 6, Tag = "" };
        wrap.Children.Add(new TextBlock { Text = f.Label });
        wrap.Children.Add(row);
        pick.Click += async (_, _) => { var p = await PickFileAsync(AudioExt); if (p != null) SetSongSource(wrap, p); };
        read.Click += async (_, _) => await ReadSongAsync(wrap, read);
        if (current?.Kind == "audio") SetSongSource(wrap, current.Path);
        return wrap;
    }

    static void SetSongSource(StackPanel picker, string path)
    {
        picker.Tag = path;
        var right = (StackPanel)((StackPanel)picker.Children[1]).Children[1];
        ((TextBlock)right.Children[0]).Text = Path.GetFileName(path);
        ((Button)((StackPanel)right.Children[1]).Children[1]).IsEnabled = true;
    }

    async Task ReadSongAsync(StackPanel picker, Button read)
    {
        if (job != null || picker.Tag is not string path || path.Length == 0) return;
        var args = new List<string> { "song-info", path };
        if ((inputs.GetValueOrDefault("model") as ComboBox)?.SelectedItem is ComboBoxItem { Tag: string id } && id.Length > 0) args.Add(id);
        read.IsEnabled = false;
        Info.IsOpen = false;
        SetBusy(true);
        try
        {
            var res = await RunCliAsync([.. args]);
            if (res.TryGetProperty("caption", out var c) && inputs.GetValueOrDefault("caption") is TextBox ct) ct.Text = c.GetString() ?? "";
            if (res.TryGetProperty("lyrics", out var l) && inputs.GetValueOrDefault("lyrics") is TextBox lt) lt.Text = l.GetString() ?? "";
            if (res.TryGetProperty("vocal_language", out var v) && inputs.GetValueOrDefault("language") is ComboBox lc &&
                lc.Items.OfType<ComboBoxItem>().FirstOrDefault(i => (string)i.Tag == v.GetString()) is { } hit)
                lc.SelectedItem = hit;
            ShowInfo(InfoBarSeverity.Success, T("Song ausgelesen", "Song read"), T("Songtext und Stil stehen jetzt unten. Ändere, was anders werden soll, und klick auf Erstellen.", "Lyrics and style are now filled in below. Change what should be different and click Create."));
        }
        catch (OperationCanceledException) { ShowInfo(InfoBarSeverity.Informational, T("Abgebrochen", "Cancelled"), T("Der Auftrag wurde beendet.", "The job was stopped.")); }
        catch (Exception ex) { ShowInfo(InfoBarSeverity.Error, T("Auslesen hat nicht geklappt", "Reading did not work"), ex.Message); }
        finally { SetBusy(false); read.IsEnabled = true; }
    }

    static ComboBox MakeCombo(Field f)
    {
        var c = new ComboBox { Header = f.Label, HorizontalAlignment = HorizontalAlignment.Stretch };
        foreach (var (v, t) in f.Options!) c.Items.Add(new ComboBoxItem { Content = t, Tag = v });
        c.SelectedIndex = Math.Max(0, Array.FindIndex(f.Options!, o => o.Value == (string)f.Default));
        return c;
    }

    FrameworkElement MakeImagePicker(Field f)
    {
        var thumb = new Image { Stretch = Stretch.UniformToFill };
        var label = new TextBlock { Text = T("Noch kein Bild gewählt", "No image chosen yet"), TextWrapping = TextWrapping.Wrap, VerticalAlignment = VerticalAlignment.Center, Foreground = (Brush)Application.Current.Resources["TextFillColorSecondaryBrush"] };
        var pick = new Button { Content = T("Bild importieren …", "Import image …") };
        pick.Click += (_, _) => Import_Click(this, new RoutedEventArgs());
        var clear = new Button { Content = T("Kein Bild", "No picture"), Visibility = mode == "3d" ? Visibility.Visible : Visibility.Collapsed };
        var box = new Border { Width = 96, Height = 72, CornerRadius = new CornerRadius(4), Background = (Brush)Application.Current.Resources["ControlAltFillColorTertiaryBrush"], Child = thumb };
        var right = new StackPanel { Spacing = 8, VerticalAlignment = VerticalAlignment.Center };
        right.Children.Add(label);
        var buttons = new StackPanel { Orientation = Orientation.Horizontal, Spacing = 8 };
        buttons.Children.Add(pick);
        buttons.Children.Add(clear);
        right.Children.Add(buttons);
        var row = new StackPanel { Orientation = Orientation.Horizontal, Spacing = 12 };
        row.Children.Add(box);
        row.Children.Add(right);
        var wrap = new StackPanel { Spacing = 6, Tag = "" };
        wrap.Children.Add(new TextBlock { Text = f.Label });
        wrap.Children.Add(row);
        clear.Click += (_, _) => { wrap.Tag = ""; thumb.Source = null; label.Text = T("Noch kein Bild gewählt", "No image chosen yet"); };
        if (current?.Kind == "image" && mode != "3d") _ = SetEditSourceAsync(wrap, current.Path);
        return wrap;
    }

    async Task SetEditSourceAsync(StackPanel picker, string path)
    {
        picker.Tag = path;
        var row = (StackPanel)picker.Children[1];
        ((Image)((Border)row.Children[0]).Child).Source = await LoadBitmapAsync(path, 200);
        ((TextBlock)((StackPanel)row.Children[1]).Children[0]).Text = Path.GetFileName(path);
    }

    Dictionary<string, object> CollectArgs()
    {
        var a = new Dictionary<string, object>();
        foreach (var (k, el) in inputs)
            a[k] = el switch
            {
                TextBox t => t.Text.Trim(),
                ComboBox c => (c.SelectedItem as ComboBoxItem)?.Tag as string ?? "",
                NumberBox n => double.IsNaN(n.Value) ? -1 : (int)n.Value,
                Slider s => s.Value,
                StackPanel p => (string)p.Tag,
                _ => "",
            };
        return a;
    }

    void UpdateGoButton()
    {
        var cloning = mode == "voice" && CloneTab;
        GoLabel.Text = cloning ? T("Stimme speichern", "Save voice") : mode == "voice" ? T("Vorlesen", "Read aloud") : T("Erstellen", "Create");
        GoGlyph.Glyph = cloning ? "" : mode == "voice" ? "" : "";
        GoButton.IsEnabled = job == null && (status.ValueKind != JsonValueKind.Object || Installed(Modes[mode].Need));
    }

    // ---------------- voice ----------------

    bool CloneTab => VoiceTabs.SelectedItem is SelectorBarItem { Tag: "clone" };

    void VoiceTabs_SelectionChanged(SelectorBar sender, SelectorBarSelectionChangedEventArgs args)
    {
        SpeakPanel.Visibility = CloneTab ? Visibility.Collapsed : Visibility.Visible;
        ClonePanel.Visibility = CloneTab ? Visibility.Visible : Visibility.Collapsed;
        UpdateGoButton();
    }

    void ReloadVoices(string? select = null)
    {
        var keep = select ?? (VoiceGrid.SelectedItem as VoiceItem)?.Id ?? "ryan";
        voiceItems.Clear();
        var female = new SolidColorBrush(ColorHelper.FromArgb(255, 0xC0, 0x4A, 0x7A));
        var male = new SolidColorBrush(ColorHelper.FromArgb(255, 0x2F, 0x6B, 0xB0));
        var own = new SolidColorBrush(ColorHelper.FromArgb(255, 0xC2, 0x57, 0x0C));
        var lang = (LangBox.SelectedItem as ComboBoxItem)?.Tag as string ?? "de";
        foreach (var v in status.GetProperty("voices").EnumerateArray()
                     .Where(v => !v.TryGetProperty("langs", out var ls) || ls.EnumerateArray().Any(l => l.GetString() == lang)).OrderBy(v => v.GetProperty("gender").GetString() switch { "f" => 0, "m" => 1, _ => 2 }))
        {
            var g = v.GetProperty("gender").GetString();
            voiceItems.Add(new VoiceItem
            {
                Id = v.GetProperty("id").GetString()!, Name = v.GetProperty("name").GetString()!,
                Detail = (g == "f" ? T("weiblich · ", "female · ") : g == "m" ? T("männlich · ", "male · ") : "") + v.GetProperty("style").GetString(),
                Badge = g == "f" ? female : g == "m" ? male : own,
            });
        }
        VoiceGrid.SelectedItem = voiceItems.FirstOrDefault(v => v.Id == keep) ?? voiceItems.FirstOrDefault();
    }

    async void Record_Click(object sender, RoutedEventArgs e)
    {
        try
        {
            if (recorder == null)
            {
                Directory.CreateDirectory(outDir);
                var folder = await StorageFolder.GetFolderFromPathAsync(outDir);
                var file = await folder.CreateFileAsync($"aufnahme_{DateTime.Now:yyyyMMdd_HHmmss}.wav", CreationCollisionOption.GenerateUniqueName);
                recorder = new MediaCapture();
                await recorder.InitializeAsync(new MediaCaptureInitializationSettings { StreamingCaptureMode = StreamingCaptureMode.Audio });
                await recorder.StartRecordToStorageFileAsync(MediaEncodingProfile.CreateWav(AudioEncodingQuality.High), file);
                samplePath = file.Path;
                RecordLabel.Text = T("Aufnahme beenden", "Stop recording");
                RecordGlyph.Glyph = "";
                ShowInfo(InfoBarSeverity.Informational, T("Aufnahme läuft", "Recording"), T("Sprich ruhig und deutlich, 10 bis 20 Sekunden sind ideal.", "Speak calmly and clearly, 10 to 20 seconds is ideal."));
            }
            else
            {
                await recorder.StopRecordAsync();
                recorder.Dispose();
                recorder = null;
                RecordButton.IsChecked = false;
                RecordLabel.Text = T("Aufnehmen", "Record");
                RecordGlyph.Glyph = "";
                Info.IsOpen = false;
                SetSample(samplePath);
                await ReloadStripAsync();
            }
        }
        catch (Exception ex)
        {
            recorder?.Dispose();
            recorder = null;
            RecordButton.IsChecked = false;
            RecordLabel.Text = T("Aufnehmen", "Record");
            ShowInfo(InfoBarSeverity.Error, T("Mikrofon nicht verfügbar", "Microphone not available"),
                T("Prüfe unter Windows-Einstellungen › Datenschutz › Mikrofon, ob Desktop-Apps zugreifen dürfen. ", "Check under Windows Settings › Privacy › Microphone that desktop apps have access. ") + ex.Message);
        }
    }

    async void PickSample_Click(object sender, RoutedEventArgs e)
    {
        var f = await PickFileAsync(AudioExt);
        if (f != null) SetSample(f);
    }

    void SetSample(string path)
    {
        samplePath = path;
        SampleName.Text = Path.GetFileName(path);
        SampleCard.Visibility = Visibility.Visible;
        if (string.IsNullOrWhiteSpace(CloneName.Text)) CloneName.Text = "Meine Stimme";
    }

    async void PlaySample_Click(object sender, RoutedEventArgs e)
    {
        if (File.Exists(samplePath)) await ShowFileAsync(samplePath);
    }

    // ---------------- jobs ----------------

    async void Go_Click(object sender, RoutedEventArgs e)
    {
        if (job != null || !GoButton.IsEnabled) return;
        string tool;
        Dictionary<string, object> args;
        if (mode == "voice" && CloneTab)
        {
            if (!File.Exists(samplePath)) { ShowInfo(InfoBarSeverity.Warning, T("Keine Probe", "No sample"), T("Nimm zuerst eine Probe auf oder wähle eine Audiodatei.", "Record a sample or choose an audio file first.")); return; }
            if (string.IsNullOrWhiteSpace(CloneName.Text)) { ShowInfo(InfoBarSeverity.Warning, T("Name fehlt", "Name missing"), T("Gib der Stimme einen Namen.", "Give the voice a name.")); return; }
            tool = "save_voice";
            args = new() { ["name"] = CloneName.Text.Trim(), ["audio_path"] = samplePath, ["transcript"] = CloneTranscript.Text.Trim() };
        }
        else if (mode == "voice")
        {
            if (string.IsNullOrWhiteSpace(SpeakText.Text)) { ShowInfo(InfoBarSeverity.Warning, T("Text fehlt", "Text missing"), T("Schreib den Text, der gesprochen werden soll.", "Write the text that should be spoken.")); return; }
            tool = "generate_speech";
            args = new() { ["text"] = SpeakText.Text.Trim(), ["lang"] = (string)((ComboBoxItem)LangBox.SelectedItem).Tag,
                           ["voice"] = (VoiceGrid.SelectedItem as VoiceItem)?.Id ?? "ryan" };
        }
        else
        {
            tool = Modes[mode].Tool;
            args = CollectArgs();
            var missing = Modes[mode].Fields.Where(f => !f.Advanced && f.Key != "lyrics" && !(mode == "song" && f.Key == "caption") && mode != "3d" && args[f.Key] is string s && s.Length == 0).Select(f => f.Label).ToList();
            if (missing.Count > 0) { ShowInfo(InfoBarSeverity.Warning, T("Bitte ausfüllen", "Please fill in"), string.Join(", ", missing)); return; }
            if (mode == "3d" && args["prompt"] is "" && args["image_path"] is "") { ShowInfo(InfoBarSeverity.Warning, T("Beschreibung oder Bild fehlt", "Description or picture missing"), T("Beschreibe ein Objekt oder wähle ein Bild.", "Describe an object or choose a picture.")); return; }
        }

        var argFile = Path.Combine(Path.GetTempPath(), $"mct_args_{Environment.ProcessId}.json");
        await File.WriteAllTextAsync(argFile, JsonSerializer.Serialize(args), new UTF8Encoding(false));
        Info.IsOpen = false;
        SetBusy(true);
        try
        {
            var res = await RunCliAsync(["run", tool, argFile]);
            var outPath = res.GetProperty("path").GetString()!;
            if (tool == "save_voice")
            {
                status = await RunCliAsync(["status"], track: false);
                VoiceTabs.SelectedItem = VoiceTabs.Items[0];
                ReloadVoices(outPath);
                ShowInfo(InfoBarSeverity.Success, T("Stimme gespeichert", "Voice saved"), T($"„{CloneName.Text.Trim()}“ steht jetzt unter den Stimmen. Schreib einen Text und klick auf Vorlesen.", $"“{CloneName.Text.Trim()}” is now among the voices. Write a text and click Read aloud."));
            }
            else
            {
                await ReloadStripAsync();
                await ShowFileAsync(outPath);
                ShowInfo(InfoBarSeverity.Success, T("Fertig", "Done"), T($"Erstellt in {(int)(DateTime.Now - started).TotalSeconds} s.", $"Created in {(int)(DateTime.Now - started).TotalSeconds} s."));
            }
        }
        catch (OperationCanceledException) { ShowInfo(InfoBarSeverity.Informational, T("Abgebrochen", "Cancelled"), T("Der Auftrag wurde beendet.", "The job was stopped.")); }
        catch (Exception ex) { ShowInfo(InfoBarSeverity.Error, T("Das hat nicht geklappt", "That did not work"), ex.Message); }
        finally { SetBusy(false); File.Delete(argFile); }
    }

    void SetBusy(bool on)
    {
        if (on) { started = DateTime.Now; ticker.Start(); ticker_Tick(); } else ticker.Stop();
        Busy.Visibility = CancelButton.Visibility = on ? Visibility.Visible : Visibility.Collapsed;
        UpdateGoButton();
        GoButton.IsEnabled = !on && GoButton.IsEnabled;
    }

    void ticker_Tick() => BusyText.Text = T($"Läuft … {Modes[mode].Duration}", $"Running … {Modes[mode].Duration}");

    void Cancel_Click(object sender, RoutedEventArgs e)
    {
        try { job?.Kill(entireProcessTree: true); } catch { /* already gone */ }
    }

    /// <summary>Runs mct\cli.py in a hidden process and returns its JSON answer.</summary>
    async Task<JsonElement> RunCliAsync(string[] args, bool track = true)
    {
        if (!File.Exists(python)) throw new FileNotFoundException(T("Python-Umgebung fehlt. Bitte install.bat ausführen.", "Python environment missing. Please run install.bat."), python);
        var psi = new ProcessStartInfo(python) { CreateNoWindow = true, UseShellExecute = false, RedirectStandardOutput = true,
            RedirectStandardError = true, StandardOutputEncoding = Encoding.UTF8, WorkingDirectory = home };
        psi.ArgumentList.Add(cli);
        foreach (var a in args) psi.ArgumentList.Add(a);
        psi.Environment["PYTHONIOENCODING"] = "utf-8";
        var p = Process.Start(psi)!;
        if (track) job = p;
        try
        {
            var stdout = p.StandardOutput.ReadToEndAsync();
            var stderr = p.StandardError.ReadToEndAsync();
            await p.WaitForExitAsync();
            var text = (await stdout).Trim().Split('\n').LastOrDefault() ?? "";
            if (text.Length == 0)
            {
                var crash = (await stderr).Trim();  // a Python crash before any JSON (a killed job leaves this empty)
                if (crash.Length > 0) throw new InvalidOperationException(crash.Length > 800 ? "…" + crash[^800..] : crash);
                throw new OperationCanceledException();
            }
            var doc = JsonDocument.Parse(text).RootElement.Clone();
            if (doc.TryGetProperty("error", out var err)) throw new InvalidOperationException(err.GetString());
            return doc;
        }
        finally { if (track) job = null; }
    }

    // ---------------- stage ----------------

    async Task ShowFileAsync(string path)
    {
        var ext = Path.GetExtension(path).ToLowerInvariant();
        current = all.FirstOrDefault(i => i.Path.Equals(path, StringComparison.OrdinalIgnoreCase))
                  ?? new StripItem { Path = path, Kind = KindOf(ext) };
        Player.Source = null;
        Empty.Visibility = Visibility.Collapsed;
        ImageScroller.Visibility = AudioArt.Visibility = Player.Visibility = Viewer3D.Visibility = Visibility.Collapsed;
        StageBar.IsEnabled = true;
        OpenWith.Visibility = current.Kind == "3d" ? Visibility.Visible : Visibility.Collapsed;
        EditThis.Visibility = FitThis.Visibility = current.Kind == "image" ? Visibility.Visible : Visibility.Collapsed;
        CloneThis.Visibility = SongThis.Visibility = current.Kind == "audio" ? Visibility.Visible : Visibility.Collapsed;
        if (current.Kind == "3d")
        {
            Viewer3D.Visibility = Visibility.Visible;
            try { await Show3DAsync(path); }
            catch (Exception ex) { ShowInfo(InfoBarSeverity.Error, T("3D-Ansicht nicht verfügbar", "3D view not available"), T("Die 3D-Ansicht braucht die Microsoft Edge WebView2-Laufzeit. ", "The 3D view needs the Microsoft Edge WebView2 runtime. ") + ex.Message); }
        }
        else if (current.Kind == "image")
        {
            ImageView.Source = await LoadBitmapAsync(path, 0);
            ImageScroller.Visibility = Visibility.Visible;
            ImageScroller.UpdateLayout();
            FitImage();
        }
        else
        {
            if (current.Kind == "audio")
            {
                AudioArt.Visibility = Visibility.Visible;
                AudioGlyph.Glyph = Path.GetFileName(path).StartsWith("speech") ? "" : Path.GetFileName(path).StartsWith("sfx") ? "" : "";
                AudioTitle.Text = Path.GetFileNameWithoutExtension(path);
                Player.VerticalAlignment = VerticalAlignment.Bottom;
            }
            else Player.VerticalAlignment = VerticalAlignment.Stretch;
            Player.Visibility = Visibility.Visible;
            Player.Source = MediaSource.CreateFromStorageFile(await StorageFile.GetFileFromPathAsync(path));
            Player.MediaPlayer.IsLoopingEnabled = current.Kind == "video";
        }
        var info = new FileInfo(path);
        Caption.Text = $"{info.Name}  ·  {info.Length / 1e6:0.0} MB  ·  {info.LastWriteTime:dd.MM.yyyy HH:mm}" +
                       (current.Kind == "image" ? "  ·  Mausrad + Strg = Zoom, Doppelklick = einpassen" : "");
        var hit = strip.FirstOrDefault(i => i.Path.Equals(path, StringComparison.OrdinalIgnoreCase));
        if (hit != null && Strip.SelectedItem != hit) { Strip.SelectedItem = hit; Strip.ScrollIntoView(hit); }
        if (mode == "edit" && current.Kind == "image" && inputs.GetValueOrDefault("image_path") is StackPanel picker)
            await SetEditSourceAsync(picker, path);
        if (mode == "song" && current.Kind == "audio" && inputs.GetValueOrDefault("song_path") is StackPanel songPicker)
            SetSongSource(songPicker, path);
    }

    // ---------------- 3D view (WebView2 + <model-viewer>, the same page the WebUI uses) ----------------

    bool viewerReady;

    async Task Show3DAsync(string path)
    {
        await Viewer3D.EnsureCoreWebView2Async();
        var core = Viewer3D.CoreWebView2;
        if (!viewerReady)
        {
            // everything is served from memory under one made-up origin: no web server, no network, no CORS
            core.AddWebResourceRequestedFilter("https://mct.app/*", CoreWebView2WebResourceContext.All);
            core.WebResourceRequested += Viewer_WebResourceRequested;
            core.Settings.AreDevToolsEnabled = false;
            core.Settings.IsStatusBarEnabled = false;
            core.Settings.AreDefaultContextMenusEnabled = false;
            viewerReady = true;
        }
        var dark = Root.ActualTheme == ElementTheme.Dark;
        Viewer3D.Source = new Uri($"https://mct.app/viewer3d.html?src={Uri.EscapeDataString("/files/" + Uri.EscapeDataString(Path.GetFileName(path)))}" +
                                  $"&theme={(dark ? "dark" : "light")}&lang={(Lang.En ? "en" : "de")}");
    }

    void Viewer_WebResourceRequested(CoreWebView2 sender, CoreWebView2WebResourceRequestedEventArgs e)
    {
        var p = Uri.UnescapeDataString(new Uri(e.Request.Uri).AbsolutePath);
        string? file = null;
        var type = "model/gltf-binary";
        if (p is "/viewer3d.html" or "/model-viewer.min.js")
        {
            file = Path.Combine(home, "mct", "web", p[1..]);
            type = p.EndsWith(".html") ? "text/html; charset=utf-8" : "text/javascript";
        }
        else if (p.StartsWith("/files/"))
            file = Path.Combine(outDir, Path.GetFileName(p[7..]));
        if (file == null || !File.Exists(file))
        {
            e.Response = sender.Environment.CreateWebResourceResponse(null, 404, "Not Found", "");
            return;
        }
        e.Response = sender.Environment.CreateWebResourceResponse(File.OpenRead(file).AsRandomAccessStream(), 200, "OK", $"Content-Type: {type}");
    }

    void OpenWith_Click(object sender, RoutedEventArgs e)
    {
        // Windows' "Open with" dialog: Blender, 3D Viewer, Paint 3D, a slicer … whatever is installed
        if (current != null) Process.Start(new ProcessStartInfo("rundll32.exe", $"shell32.dll,OpenAs_RunDLL {current.Path}") { UseShellExecute = false });
    }

    void FitImage()
    {
        if (ImageView.Source is not BitmapImage bmp || bmp.PixelWidth == 0) return;
        var scale = (float)Math.Min(1.0, Math.Min((ImageScroller.ActualWidth - 8) / bmp.PixelWidth, (ImageScroller.ActualHeight - 8) / bmp.PixelHeight));
        ImageScroller.ChangeView(0, 0, Math.Max(0.1f, scale), disableAnimation: true);
    }

    void Fit_Click(object sender, object e) => FitImage();

    void ImageScroller_SizeChanged(object sender, SizeChangedEventArgs e) => FitImage();

    static async Task<BitmapImage> LoadBitmapAsync(string path, int decodeWidth)
    {
        var bmp = new BitmapImage();
        if (decodeWidth > 0) bmp.DecodePixelWidth = decodeWidth;
        using var stream = File.OpenRead(path).AsRandomAccessStream();
        await bmp.SetSourceAsync(stream);
        return bmp;
    }

    void EditThis_Click(object sender, RoutedEventArgs e)
    {
        Nav.SelectedItem = Nav.MenuItems.OfType<NavigationViewItem>().First(i => (string)i.Tag == "edit");
    }

    void SongThis_Click(object sender, RoutedEventArgs e)
    {
        Nav.SelectedItem = Nav.MenuItems.OfType<NavigationViewItem>().First(i => (string)i.Tag == "song");
    }

    void CloneThis_Click(object sender, RoutedEventArgs e)
    {
        if (current == null) return;
        Nav.SelectedItem = Nav.MenuItems.OfType<NavigationViewItem>().First(i => (string)i.Tag == "voice");
        VoiceTabs.SelectedItem = VoiceTabs.Items[1];
        SetSample(current.Path);
    }

    async void Export_Click(object sender, RoutedEventArgs e)
    {
        if (current == null) return;
        if (current.Kind == "3d") { await Export3DAsync(current.Path); return; }
        var ext = Path.GetExtension(current.Path);
        var picker = new FileSavePicker { SuggestedFileName = Path.GetFileNameWithoutExtension(current.Path), SuggestedStartLocation = PickerLocationId.Desktop };
        picker.FileTypeChoices.Add(ext.TrimStart('.').ToUpperInvariant(), [ext]);
        WinRT.Interop.InitializeWithWindow.Initialize(picker, WinRT.Interop.WindowNative.GetWindowHandle(this));
        var target = await picker.PickSaveFileAsync();
        if (target == null) return;
        File.Copy(current.Path, target.Path, overwrite: true);
        ShowInfo(InfoBarSeverity.Success, T("Exportiert", "Exported"), target.Path);
    }

    async Task Export3DAsync(string src)
    {
        var picker = new FileSavePicker { SuggestedFileName = Path.GetFileNameWithoutExtension(src), SuggestedStartLocation = PickerLocationId.Desktop };
        picker.FileTypeChoices.Add(T("GLB – Blender, Windows 3D-Viewer, Web", "GLB – Blender, Windows 3D Viewer, web"), [".glb"]);
        picker.FileTypeChoices.Add(T("STL – 3D-Druck", "STL – 3D printing"), [".stl"]);
        picker.FileTypeChoices.Add(T("3MF – 3D-Druck (PrusaSlicer, Cura, Bambu Studio)", "3MF – 3D printing (PrusaSlicer, Cura, Bambu Studio)"), [".3mf"]);
        picker.FileTypeChoices.Add(T("OBJ – Blender, Maya, 3ds Max, Cinema 4D (mit Textur)", "OBJ – Blender, Maya, 3ds Max, Cinema 4D (with texture)"), [".obj"]);
        picker.FileTypeChoices.Add("PLY – MeshLab, CloudCompare", [".ply"]);
        WinRT.Interop.InitializeWithWindow.Initialize(picker, WinRT.Interop.WindowNative.GetWindowHandle(this));
        var target = await picker.PickSaveFileAsync();
        if (target == null) return;
        var fmt = Path.GetExtension(target.Path).TrimStart('.').ToLowerInvariant();
        double size = 100;
        if (fmt is "stl" or "3mf")
        {
            var box = new NumberBox { Header = T("Größe in Millimetern (längste Seite)", "Size in millimetres (longest side)"), Value = 100, Minimum = 1, Maximum = 2000,
                                      SpinButtonPlacementMode = NumberBoxSpinButtonPlacementMode.Inline, SmallChange = 5 };
            var text = new TextBlock { Text = T("Das Objekt wird auf die Druckplatte gestellt (Z oben) und kleine Löcher werden geschlossen. Farben gehen bei STL verloren.",
                                                "The object is placed on the build plate (Z up) and small holes are closed. STL keeps no colors."), TextWrapping = TextWrapping.Wrap };
            var panel = new StackPanel { Spacing = 12 };
            panel.Children.Add(text);
            panel.Children.Add(box);
            var dlg = new ContentDialog { Title = T("Für den 3D-Druck", "For 3D printing"), Content = panel, PrimaryButtonText = T("Exportieren", "Export"),
                                          CloseButtonText = T("Abbrechen", "Cancel"), DefaultButton = ContentDialogButton.Primary, XamlRoot = Root.XamlRoot };
            if (await dlg.ShowAsync() != ContentDialogResult.Primary) return;
            size = double.IsNaN(box.Value) ? 100 : box.Value;
        }
        var argFile = Path.Combine(Path.GetTempPath(), $"mct_export_{Environment.ProcessId}.json");
        await File.WriteAllTextAsync(argFile, JsonSerializer.Serialize(new Dictionary<string, object> { ["path"] = src, ["format"] = fmt, ["dest"] = target.Path, ["size_mm"] = size }), new UTF8Encoding(false));
        SetBusy(true);
        try
        {
            var res = await RunCliAsync(["run", "export_3d", argFile]);
            ShowInfo(InfoBarSeverity.Success, T("Exportiert", "Exported"), res.GetProperty("path").GetString() ?? target.Path);
        }
        catch (OperationCanceledException) { ShowInfo(InfoBarSeverity.Informational, T("Abgebrochen", "Cancelled"), T("Der Auftrag wurde beendet.", "The job was stopped.")); }
        catch (Exception ex) { ShowInfo(InfoBarSeverity.Error, T("Export hat nicht geklappt", "Export did not work"), ex.Message); }
        finally { SetBusy(false); File.Delete(argFile); }
    }

    void Reveal_Click(object sender, RoutedEventArgs e)
    {
        if (current != null) Process.Start("explorer.exe", $"/select,\"{current.Path}\"");
    }

    void OpenFolder_Click(object sender, RoutedEventArgs e)
    {
        Directory.CreateDirectory(outDir);
        Process.Start("explorer.exe", $"\"{outDir}\"");
    }

    // ---------------- import, drag & drop ----------------

    async void Import_Click(object sender, RoutedEventArgs e)
    {
        var f = await PickFileAsync([.. ImageExt, .. AudioExt]);
        if (f != null) await ImportAsync(f);
    }

    async Task ImportAsync(string path)
    {
        var ext = Path.GetExtension(path).ToLowerInvariant();
        try
        {
            if (ImageExt.Contains(ext) && mode == "3d" && inputs.GetValueOrDefault("image_path") is StackPanel picker3d)
            {
                var dst = await ConvertToPngAsync(path);
                await ReloadStripAsync();
                await SetEditSourceAsync(picker3d, dst);
                ShowInfo(InfoBarSeverity.Success, T("Bild übernommen", "Picture taken"), T("Klick auf Erstellen, um daraus ein 3D-Objekt zu machen.", "Click Create to turn it into a 3D object."));
            }
            else if (ImageExt.Contains(ext))
            {
                var dst = await ConvertToPngAsync(path);  // the engine reads PNG reliably, whatever came in
                await ReloadStripAsync();
                Nav.SelectedItem = Nav.MenuItems.OfType<NavigationViewItem>().First(i => (string)i.Tag == "edit");
                await ShowFileAsync(dst);
                ShowInfo(InfoBarSeverity.Success, T("Bild importiert", "Image imported"), T("Beschreibe jetzt die Änderung und klick auf Erstellen.", "Now describe the change and click Create."));
            }
            else if (AudioExt.Contains(ext) && mode == "song" && inputs.GetValueOrDefault("song_path") is StackPanel songPicker)
            {
                SetSongSource(songPicker, path);
                ShowInfo(InfoBarSeverity.Success, T("Song übernommen", "Song taken"), T("Gib neuen Text oder Stil ein oder lies den Song zuerst aus.", "Enter new lyrics or a style, or read the song out first."));
            }
            else if (AudioExt.Contains(ext))
            {
                Nav.SelectedItem = Nav.MenuItems.OfType<NavigationViewItem>().First(i => (string)i.Tag == "voice");
                VoiceTabs.SelectedItem = VoiceTabs.Items[1];
                SetSample(path);
                ShowInfo(InfoBarSeverity.Success, T("Audio als Stimm-Probe übernommen", "Audio taken as voice sample"), T("Gib der Stimme einen Namen und klick auf Stimme speichern.", "Give the voice a name and click Save voice."));
            }
            else ShowInfo(InfoBarSeverity.Warning, T("Dateityp nicht unterstützt", "File type not supported"), Path.GetFileName(path));
        }
        catch (Exception ex) { ShowInfo(InfoBarSeverity.Error, T("Import fehlgeschlagen", "Import failed"), ex.Message); }
    }

    async Task<string> ConvertToPngAsync(string src)
    {
        Directory.CreateDirectory(outDir);
        var name = $"import_{DateTime.Now:yyyyMMdd_HHmmss}_{Path.GetFileNameWithoutExtension(src)}.png";
        var folder = await StorageFolder.GetFolderFromPathAsync(outDir);
        var outFile = await folder.CreateFileAsync(name, CreationCollisionOption.GenerateUniqueName);
        using (var input = await (await StorageFile.GetFileFromPathAsync(src)).OpenReadAsync())
        using (var output = await outFile.OpenAsync(FileAccessMode.ReadWrite))
        {
            var decoder = await BitmapDecoder.CreateAsync(input);
            var bitmap = await decoder.GetSoftwareBitmapAsync(BitmapPixelFormat.Bgra8, BitmapAlphaMode.Premultiplied,
                new BitmapTransform(), ExifOrientationMode.RespectExifOrientation, ColorManagementMode.ColorManageToSRgb);
            var encoder = await BitmapEncoder.CreateAsync(BitmapEncoder.PngEncoderId, output);
            encoder.SetSoftwareBitmap(bitmap);
            await encoder.FlushAsync();
        }
        return outFile.Path;
    }

    async Task<string?> PickFileAsync(string[] exts)
    {
        var picker = new FileOpenPicker { SuggestedStartLocation = PickerLocationId.PicturesLibrary };
        foreach (var x in exts) picker.FileTypeFilter.Add(x);
        WinRT.Interop.InitializeWithWindow.Initialize(picker, WinRT.Interop.WindowNative.GetWindowHandle(this));
        return (await picker.PickSingleFileAsync())?.Path;
    }

    void Root_DragOver(object sender, DragEventArgs e)
    {
        if (e.DataView.Contains(StandardDataFormats.StorageItems))
        {
            e.AcceptedOperation = DataPackageOperation.Copy;
            e.DragUIOverride.Caption = T("Importieren", "Import");
        }
    }

    async void Root_Drop(object sender, DragEventArgs e)
    {
        if (!e.DataView.Contains(StandardDataFormats.StorageItems)) return;
        var item = (await e.DataView.GetStorageItemsAsync()).OfType<StorageFile>().FirstOrDefault();
        if (item != null) await ImportAsync(item.Path);
    }

    // ---------------- filmstrip ----------------

    static string KindOf(string ext) => ImageExt.Contains(ext) ? "image" : VideoExt.Contains(ext) ? "video" : Model3DExt.Contains(ext) ? "3d" : "audio";

    async Task ReloadStripAsync()
    {
        if (!Directory.Exists(outDir)) { all = []; ApplyStripFilter(); return; }
        var files = new DirectoryInfo(outDir).EnumerateFiles()
            .Where(f => ImageExt.Concat(VideoExt).Concat(AudioExt).Concat(Model3DExt).Contains(f.Extension.ToLowerInvariant()))
            .Where(f => !(f.Extension == ".jpg" && VideoExt.Any(v => File.Exists(Path.ChangeExtension(f.FullName, v)))))  // video posters
            .OrderByDescending(f => f.LastWriteTime).Take(300).ToList();
        var old = all.ToDictionary(i => i.Path, StringComparer.OrdinalIgnoreCase);
        all = files.Select(f => old.GetValueOrDefault(f.FullName) ?? new StripItem
        {
            Path = f.FullName, Kind = KindOf(f.Extension.ToLowerInvariant()),
            Label = f.Name.Split('_')[0] switch { "image" or "img" => T("Bild", "Image"), "edit" => T("Bearbeitet", "Edited"), "video" => "Video", "music" => T("Musik", "Music"), "song" => T("Song (verändert)", "Song (changed)"), "model3d" => "3D",
                "sfx" => "Sound", "speech" => T("Stimme", "Voice"), "import" => "Import", "aufnahme" => T("Aufnahme", "Recording"), var s => s } + $" · {f.LastWriteTime:dd.MM. HH:mm}",
        }).ToList();
        ApplyStripFilter();
        foreach (var item in all.Where(i => i.Thumb == null && i.Kind != "audio").Take(60).ToList())
        {
            var src = item.Kind switch
            {
                "video" => Path.ChangeExtension(item.Path, ".jpg"),
                "3d" => Directory.Exists(Path.Combine(outDir, ".3d")) ? Directory.EnumerateFiles(Path.Combine(outDir, ".3d"), Path.GetFileNameWithoutExtension(item.Path) + ".*").FirstOrDefault() ?? "" : "",
                _ => item.Path,
            };
            if (!File.Exists(src)) continue;
            try
            {
                item.Thumb = await LoadBitmapAsync(src, 264);
                var i = strip.IndexOf(item);
                if (i >= 0) strip[i] = item;  // re-render the tile with its thumbnail
            }
            catch { /* unreadable file: keep the glyph */ }
        }
    }

    void ApplyStripFilter()
    {
        var tag = (StripFilter.SelectedItem as SelectorBarItem)?.Tag as string ?? "all";
        var keep = current?.Path;
        strip.Clear();
        foreach (var i in all.Where(i => tag == "all" || i.Kind == tag)) strip.Add(i);
        Strip.SelectedItem = strip.FirstOrDefault(i => i.Path == keep);
    }

    void StripFilter_SelectionChanged(SelectorBar sender, SelectorBarSelectionChangedEventArgs args) => ApplyStripFilter();

    async void Strip_SelectionChanged(object sender, SelectionChangedEventArgs e)
    {
        if (Strip.SelectedItem is StripItem item && item.Path != current?.Path) await ShowFileAsync(item.Path);
    }

    void ShowInfo(InfoBarSeverity sev, string title, string message, bool toModels = false)
    {
        Info.Severity = sev;
        Info.Title = title;
        Info.Message = message;
        Info.ActionButton = toModels ? MakeLinkButton(T("Zu den Modellen", "Go to models"), OpenModels) : null;
        Info.IsOpen = true;
    }

    static Button MakeLinkButton(string text, Action onClick)
    {
        var b = new Button { Content = text };
        b.Click += (_, _) => onClick();
        return b;
    }

    void OpenModels() => Nav.SelectedItem = Nav.FooterMenuItems.OfType<NavigationViewItem>().First(i => (string)i.Tag == "models");

    // ---------------- models ----------------

    static readonly Dictionary<string, string> KindNames = new()
    { ["image"] = T("Bild", "Image"), ["edit"] = T("Bearbeiten", "Edit"), ["video"] = "Video", ["music"] = T("Musik", "Music"), ["sfx"] = T("Sound-Effekte", "Sound effects"), ["voice"] = T("Stimmen", "Voices"), ["chat"] = T("Assistent", "Assistant"), ["3d"] = "3D" };
    static readonly Dictionary<string, (string Text, string Brush)> FilterBadges = new()
    {
        ["offen"] = (T("Ohne Inhaltsfilter", "No content filter"), "SystemFillColorCautionBackgroundBrush"),
        ["wenig"] = (T("Wenig gefiltert", "Lightly filtered"), "SystemFillColorNeutralBackgroundBrush"),
        ["gefiltert"] = (T("Gefiltert", "Filtered"), "SystemFillColorSuccessBackgroundBrush"),
    };
    string? installing;  // model id being downloaded; one at a time
    Process? installJob;

    IEnumerable<JsonElement> Catalog() =>
        status.ValueKind == JsonValueKind.Object && status.TryGetProperty("models", out var m) ? m.EnumerateArray() : [];

    static string[] KindsOf(JsonElement m) => m.GetProperty("kinds").EnumerateArray().Select(k => k.GetString()!).ToArray();

    /// <summary>Model picker for a generator form: installed models of the field's kind; remembers the last choice.</summary>
    ComboBox MakeModelCombo(Field f)
    {
        var kind = (string)f.Default;
        var c = new ComboBox { Header = f.Label, HorizontalAlignment = HorizontalAlignment.Stretch };
        foreach (var m in Catalog().Where(m => KindsOf(m).Contains(kind) && m.GetProperty("installed").GetBoolean()))
            c.Items.Add(new ComboBoxItem { Content = $"{m.GetProperty("name").GetString()} · {FilterText(m)}", Tag = m.GetProperty("id").GetString() });
        if (c.Items.Count == 0) { c.Items.Add(new ComboBoxItem { Content = T("Kein Modell installiert", "No model installed"), Tag = "" }); c.IsEnabled = false; }
        var last = settings.GetValueOrDefault("model_" + kind, "");
        c.SelectedItem = c.Items.OfType<ComboBoxItem>().FirstOrDefault(i => (string)i.Tag == last) ?? c.Items[0];
        c.SelectionChanged += (_, _) => { if (c.SelectedItem is ComboBoxItem { Tag: string id } && id.Length > 0) SaveSetting("model_" + kind, id); };
        return c;
    }

    static string FilterText(JsonElement m) =>
        m.GetProperty("filter").ValueKind == JsonValueKind.String ? FilterBadges[m.GetProperty("filter").GetString()!].Text : "Audio";

    void ModelFilter_Changed(object sender, object e) => RenderModels();

    void RenderModels()
    {
        if (ModelList == null) return;  // filters fire during InitializeComponent
        ModelList.Children.Clear();
        if (status.ValueKind == JsonValueKind.Object && status.TryGetProperty("free_gb", out var free))
            ModelsHint.Text = T($"Installiere weitere Modelle mit einem Klick. Alles läuft lokal. Frei auf dem Laufwerk: {free.GetDouble():0} GB.", $"Install more models with one click. Everything runs locally. Free on the drive: {free.GetDouble():0} GB.");
        var kind = (KindFilter.SelectedItem as ComboBoxItem)?.Tag as string ?? "";
        var censor = (CensorFilter.SelectedItem as ComboBoxItem)?.Tag as string ?? "";
        var maxSize = double.Parse((SizeFilter.SelectedItem as ComboBoxItem)?.Tag as string ?? "99");
        var shown = Catalog().Where(m =>
        {
            var kinds = KindsOf(m);
            var filter = m.GetProperty("filter").ValueKind == JsonValueKind.String ? m.GetProperty("filter").GetString() : null;
            return (kind == "" || kinds.Contains(kind))
                && (censor == "" || filter == censor)
                && m.GetProperty("size").GetDouble() <= maxSize
                && (InstalledFilter.IsOn != true || m.GetProperty("installed").GetBoolean())
                && (CpuFilter.IsOn != true || IsCpu(m));
        }).ToList();
        foreach (var m in shown) ModelList.Children.Add(ModelCard(m));
        if (!Catalog().Any())
        {
            ModelList.Children.Add(BackendErrorCard());
            return;
        }
        if (shown.Count == 0)
            ModelList.Children.Add(new TextBlock { Text = T("Kein Modell passt zu diesen Filtern.", "No model matches these filters."), Margin = new Thickness(0, 24, 0, 0),
                Foreground = (Brush)Application.Current.Resources["TextFillColorSecondaryBrush"] });
    }

    /// <summary>Shown instead of an empty list when the Python backend did not answer, with the reason and a retry.</summary>
    FrameworkElement BackendErrorCard()
    {
        var panel = new StackPanel { Spacing = 8, Margin = new Thickness(0, 24, 0, 0), MaxWidth = 720, HorizontalAlignment = HorizontalAlignment.Left };
        panel.Children.Add(new TextBlock { Text = T("Die Modellliste konnte nicht geladen werden", "The model list could not be loaded"),
            Style = (Style)Application.Current.Resources["BodyStrongTextBlockStyle"] });
        panel.Children.Add(new TextBlock { TextWrapping = TextWrapping.Wrap, IsTextSelectionEnabled = true,
            Text = (backendError ?? T("Das Backend antwortet noch nicht.", "The backend has not answered yet.")) + "\n\n" +
                   T($"Ordner: {home}\nFalls das Problem bleibt: install.bat in diesem Ordner erneut ausführen.",
                     $"Folder: {home}\nIf this keeps happening: run install.bat in this folder again.") });
        var retry = new Button { Content = T("Erneut versuchen", "Try again"), Style = (Style)Application.Current.Resources["AccentButtonStyle"] };
        retry.Click += async (_, _) => { retry.IsEnabled = false; await RefreshStatusAsync(); };
        panel.Children.Add(retry);
        return panel;
    }

    static bool IsCpu(JsonElement m) => m.TryGetProperty("cpu", out var c) && c.GetBoolean();

    FrameworkElement ModelCard(JsonElement m)
    {
        var res = Application.Current.Resources;
        var id = m.GetProperty("id").GetString()!;
        var name = m.GetProperty("name").GetString()!;
        var installed = m.GetProperty("installed").GetBoolean();
        var card = new Grid
        {
            Padding = new Thickness(16, 14, 16, 14), ColumnSpacing = 16, RowSpacing = 6, CornerRadius = new CornerRadius(4), BorderThickness = new Thickness(1),
            Background = (Brush)res["CardBackgroundFillColorDefaultBrush"], BorderBrush = (Brush)res["CardStrokeColorDefaultBrush"],
        };
        card.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(1, GridUnitType.Star) });
        card.ColumnDefinitions.Add(new ColumnDefinition { Width = GridLength.Auto });

        var head = new FlowPanel { Spacing = 8, HorizontalAlignment = HorizontalAlignment.Left };  // badges wrap in narrow columns
        head.Children.Add(new TextBlock { Text = name, Style = (Style)res["BodyStrongTextBlockStyle"], VerticalAlignment = VerticalAlignment.Center });
        if (m.TryGetProperty("default", out var d) && d.GetBoolean()) head.Children.Add(MakeTag(T("Empfohlen", "Recommended"), "AccentFillColorDefaultBrush", "TextOnAccentFillColorPrimaryBrush"));
        if (m.GetProperty("filter").ValueKind == JsonValueKind.String)
        {
            var (text, brush) = FilterBadges[m.GetProperty("filter").GetString()!];
            head.Children.Add(MakeTag(text, brush, "TextFillColorPrimaryBrush"));
        }
        if (installed) head.Children.Add(new FontIcon { Glyph = "", FontSize = 14, Foreground = (Brush)res["SystemFillColorSuccessBrush"] });
        var vram = m.GetProperty("vram").GetDouble();
        var facts = string.Join(" · ", KindsOf(m).Select(k => KindNames[k])) + $" · {m.GetProperty("size").GetDouble():0.#} GB"
                    + (vram > 0 ? T($" · ab {vram:0} GB Grafikspeicher", $" · from {vram:0} GB graphics memory") : "")
                    + (IsCpu(m) ? T($" · läuft ohne Grafikkarte ab {m.GetProperty("ram").GetDouble():0} GB RAM", $" · runs without a graphics card from {m.GetProperty("ram").GetDouble():0} GB RAM") : "") + T(" · Lizenz ", " · License ") + m.GetProperty("license").GetString();
        var info = new StackPanel { Spacing = 4 };
        info.Children.Add(head);
        info.Children.Add(new TextBlock { Text = m.GetProperty("desc").GetString(), TextWrapping = TextWrapping.Wrap });
        info.Children.Add(new TextBlock { Text = facts, TextWrapping = TextWrapping.Wrap, Style = (Style)res["CaptionTextBlockStyle"], Foreground = (Brush)res["TextFillColorSecondaryBrush"] });
        card.Children.Add(info);

        var actions = new StackPanel { Spacing = 6, VerticalAlignment = VerticalAlignment.Center, MinWidth = 150 };
        Grid.SetColumn(actions, 1);
        if (installing == id)
        {
            var bar = new ProgressBar { IsIndeterminate = true, Tag = "progress:" + id };
            var label = new TextBlock { Text = T("Wird geladen …", "Loading …"), Style = (Style)res["CaptionTextBlockStyle"], Tag = "label:" + id };
            actions.Children.Add(label);
            actions.Children.Add(bar);
            actions.Children.Add(MakeLinkButton(T("Abbrechen", "Cancel"), () => { try { installJob?.Kill(entireProcessTree: true); } catch { } }));
        }
        else if (installed)
            actions.Children.Add(MakeLinkButton(T("Entfernen", "Remove"), () => _ = RemoveModelAsync(id, name)));
        else
        {
            var b = new Button { Content = T("Installieren", "Install"), Style = (Style)res["AccentButtonStyle"], IsEnabled = installing == null, HorizontalAlignment = HorizontalAlignment.Stretch };
            b.Click += (_, _) => _ = InstallModelAsync(id, name);
            actions.Children.Add(b);
        }
        card.Children.Add(actions);
        return card;
    }

    static Border MakeTag(string text, string background, string foreground) => new()
    {
        Padding = new Thickness(6, 1, 6, 2), CornerRadius = new CornerRadius(4), VerticalAlignment = VerticalAlignment.Center,
        Background = (Brush)Application.Current.Resources[background],
        Child = new TextBlock { Text = text, Style = (Style)Application.Current.Resources["CaptionTextBlockStyle"], Foreground = (Brush)Application.Current.Resources[foreground] },
    };

    async Task InstallModelAsync(string id, string name)
    {
        installing = id;
        RenderModels();
        ModelsInfo.IsOpen = false;
        try
        {
            var psi = new ProcessStartInfo(python) { CreateNoWindow = true, UseShellExecute = false, RedirectStandardOutput = true,
                RedirectStandardError = true, StandardOutputEncoding = Encoding.UTF8, WorkingDirectory = home };
            foreach (var a in new[] { cli, "install", id }) psi.ArgumentList.Add(a);
            psi.Environment["PYTHONIOENCODING"] = "utf-8";
            installJob = Process.Start(psi)!;
            _ = installJob.StandardError.ReadToEndAsync();
            string? line, last = null;
            while ((line = await installJob.StandardOutput.ReadLineAsync()) != null)
            {
                last = line;
                using var doc = JsonDocument.Parse(line);
                if (!doc.RootElement.TryGetProperty("file", out var file)) continue;
                double done = doc.RootElement.GetProperty("done").GetDouble(), total = doc.RootElement.GetProperty("total").GetDouble();
                foreach (var el in ModelList.Children.OfType<Grid>().SelectMany(g => g.Children.OfType<StackPanel>()).SelectMany(s => s.Children))
                {
                    if (el is ProgressBar { Tag: string t } bar && t == "progress:" + id && total > 0) { bar.IsIndeterminate = false; bar.Value = done * 100 / total; }
                    if (el is TextBlock { Tag: string l } label && l == "label:" + id) label.Text = $"{file.GetString()}: {done / 1e9:0.0} / {total / 1e9:0.0} GB";
                }
            }
            await installJob.WaitForExitAsync();
            if (last == null) throw new OperationCanceledException();
            using var res = JsonDocument.Parse(last);
            if (res.RootElement.TryGetProperty("error", out var err)) throw new InvalidOperationException(err.GetString());
            ShowModelsInfo(InfoBarSeverity.Success, T($"{name} ist installiert", $"{name} is installed"), T("Du findest es jetzt bei der Modellwahl.", "You can now pick it in the model selection."));
        }
        catch (OperationCanceledException) { ShowModelsInfo(InfoBarSeverity.Informational, T("Abgebrochen", "Cancelled"), T("Beim nächsten Klick auf Installieren geht der Download weiter.", "The download resumes the next time you click Install.")); }
        catch (Exception ex) { ShowModelsInfo(InfoBarSeverity.Error, T($"{name} konnte nicht installiert werden", $"{name} could not be installed"), ex.Message); }
        finally { installing = null; installJob = null; await RefreshStatusAsync(); }
    }

    async Task RemoveModelAsync(string id, string name)
    {
        var ok = await new ContentDialog
        {
            XamlRoot = Content.XamlRoot, Title = T($"{name} entfernen?", $"Remove {name}?"), PrimaryButtonText = T("Entfernen", "Remove"), CloseButtonText = T("Behalten", "Keep"),
            DefaultButton = ContentDialogButton.Close,
            Content = T("Die Modelldateien werden gelöscht. Dateien, die ein anderes installiertes Modell braucht, bleiben. Du kannst es jederzeit neu installieren.", "The model files are deleted. Files another installed model needs are kept. You can reinstall it at any time."),
        }.ShowAsync();
        if (ok != ContentDialogResult.Primary) return;
        try { await RunCliAsync(["remove", id], track: false); ShowModelsInfo(InfoBarSeverity.Success, T($"{name} entfernt", $"{name} removed"), ""); }
        catch (Exception ex) { ShowModelsInfo(InfoBarSeverity.Error, T("Entfernen fehlgeschlagen", "Removing failed"), ex.Message); }
        await RefreshStatusAsync();
    }

    void ShowModelsInfo(InfoBarSeverity sev, string title, string message)
    {
        ModelsInfo.Severity = sev;
        ModelsInfo.Title = title;
        ModelsInfo.Message = message;
        ModelsInfo.IsOpen = true;
    }

    async Task RefreshStatusAsync()
    {
        try { status = await RunCliAsync(["status"], track: false); backendError = null; }
        catch (Exception e) { backendError = e.Message; /* keep the old status */ }
        if (status.ValueKind == JsonValueKind.Object && status.TryGetProperty("problems", out var probs))
            ShowModelsInfo(InfoBarSeverity.Warning, T("Teile des Status fehlen", "Parts of the status are missing"),
                string.Join("\n", probs.EnumerateArray().Select(x => x.GetString())));
        if (status.ValueKind == JsonValueKind.Object) ReloadVoices();
        RenderModels();
    }

    void LangBox_SelectionChanged(object sender, SelectionChangedEventArgs e)
    {
        if (status.ValueKind == JsonValueKind.Object) ReloadVoices();
    }

    // ---------------- assistant (chat) ----------------

    static readonly Dictionary<string, (string Title, string Glyph, string Mode)> ToolInfo = new()
    {
        ["generate_music"] = ("Song", "", "music"), ["generate_image"] = (T("Bild", "Image"), "", "image"),
        ["edit_image"] = (T("Bildbearbeitung", "Image edit"), "", "edit"), ["generate_video"] = ("Video", "", "video"),
        ["edit_song"] = (T("Song-Bearbeitung", "Song edit"), "\uEC4F", "song"),
        ["generate_3d"] = (T("3D-Objekt", "3D object"), "\uE7B8", "3d"),
        ["generate_speech"] = (T("Sprachaufnahme", "Speech"), "", "voice"), ["generate_sfx"] = (T("Sound-Effekt", "Sound effect"), "", "sfx"),
    };
    static readonly Dictionary<string, string> ArgNames = new()
    {
        ["caption"] = T("Stil", "Style"), ["lyrics"] = T("Songtext", "Lyrics"), ["seconds"] = T("Länge (s)", "Length (s)"), ["language"] = T("Gesangssprache", "Vocal language"),
        ["prompt"] = T("Beschreibung", "Description"), ["width"] = T("Breite", "Width"), ["height"] = T("Höhe", "Height"), ["quality"] = T("Qualität", "Quality"),
        ["song_path"] = "Song", ["texture"] = T("Farben", "Colors"), ["how"] = T("Art", "Kind"), ["closeness"] = T("Nähe", "Closeness"), ["start"] = T("ab (s)", "from (s)"), ["end"] = T("bis (s)", "to (s)"),
        ["instruction"] = T("Änderung", "Change"), ["image_path"] = T("Bild", "Image"), ["text"] = "Text", ["lang"] = T("Sprache", "Language"), ["voice"] = T("Stimme", "Voice"),
    };
    static readonly string[] ChatSamples =
        [T("Erstelle einen Gangster-Rap-Song", "Create a gangster rap song"), T("Mal ein Poster für ein Sommerfest am See", "Paint a poster for a summer festival at the lake"),
         T("Lies „Herzlich willkommen bei uns!“ mit einer Frauenstimme vor", "Read “Welcome to our place!” aloud with a female voice"), T("Ein Gewitter mit Regen, 10 Sekunden", "A thunderstorm with rain, 10 seconds"),
         T("Ein kurzes Video von Wellen an einem Felsen", "A short video of waves hitting a rock")];
    readonly List<JsonElement> chatHistory = [];
    readonly List<string> chatRecent = [];
    bool chatOn, chatLoading;

    string ChatProviderId => (ChatProvider.SelectedItem as ComboBoxItem)?.Tag as string ?? "builtin";

    void ShowChat()
    {
        chatOn = true;
        Desk.Visibility = Visibility.Collapsed;
        ChatPanel.Visibility = Visibility.Visible;
        chatLoading = true;
        var prov = settings.GetValueOrDefault("chat_provider", "builtin");
        ChatProvider.SelectedItem = ChatProvider.Items.OfType<ComboBoxItem>().FirstOrDefault(i => (string)i.Tag == prov) ?? ChatProvider.Items[0];
        chatLoading = false;
        _ = LoadChatModelsAsync();
        if (ChatList.Children.Count == 0) ShowChatSamples();
    }

    void ChatProvider_SelectionChanged(object sender, SelectionChangedEventArgs e)
    {
        if (chatLoading || ChatModel == null) return;
        SaveSetting("chat_provider", ChatProviderId);
        _ = LoadChatModelsAsync();
    }

    void ChatModel_SelectionChanged(object sender, SelectionChangedEventArgs e)
    {
        if (!chatLoading && ChatModel.SelectedItem is ComboBoxItem { Tag: string id } && id.Length > 0)
            SaveSetting("chat_model_" + ChatProviderId, id);
    }

    async Task LoadChatModelsAsync()
    {
        var prov = ChatProviderId;
        var items = new List<(string Id, string Name)>();
        if (prov == "builtin")
            items = Catalog().Where(m => KindsOf(m).Contains("chat") && m.GetProperty("installed").GetBoolean())
                             .Select(m => (m.GetProperty("id").GetString()!, $"{m.GetProperty("name").GetString()} · {FilterText(m)}")).ToList();
        else
            try { items = (await RunCliAsync(["chat-models", prov], track: false)).GetProperty("models").EnumerateArray().Select(m => (m.GetString()!, m.GetString()!)).ToList(); }
            catch { /* shown below as "not running" */ }
        if (prov != ChatProviderId) return;  // user switched again meanwhile
        chatLoading = true;
        ChatModel.Items.Clear();
        foreach (var (id, name) in items) ChatModel.Items.Add(new ComboBoxItem { Content = name, Tag = id });
        var last = settings.GetValueOrDefault("chat_model_" + prov, "");
        ChatModel.SelectedItem = ChatModel.Items.OfType<ComboBoxItem>().FirstOrDefault(i => (string)i.Tag == last) ?? ChatModel.Items.FirstOrDefault();
        ChatModel.IsEnabled = items.Count > 0;
        chatLoading = false;
        ChatInfo.IsOpen = items.Count == 0 && status.ValueKind == JsonValueKind.Object;
        ChatInfo.Severity = InfoBarSeverity.Warning;
        ChatInfo.ActionButton = prov == "builtin" ? MakeLinkButton(T("Zu den Modellen", "Go to models"), OpenModels) : MakeLinkButton(T("Erneut prüfen", "Check again"), () => _ = LoadChatModelsAsync());
        (ChatInfo.Title, ChatInfo.Message) = prov switch
        {
            "builtin" => (T("Kein Sprachmodell installiert", "No language model installed"), T("Installiere unter Modelle › Assistent zum Beispiel Qwen3 4B Instruct (2,5 GB).", "Install for example Qwen3 4B Instruct (2.5 GB) under Models › Assistant.")),
            "lmstudio" => (T("LM Studio antwortet nicht", "LM Studio is not responding"), T("Starte in LM Studio unter Developer den Server (Port 1234) und lade ein Modell mit Werkzeug-Unterstützung, z. B. Qwen3.", "In LM Studio, start the server under Developer (port 1234) and load a model with tool support, e.g. Qwen3.")),
            _ => (T("Ollama antwortet nicht", "Ollama is not responding"), T("Starte Ollama und lade ein Modell mit Werkzeug-Unterstützung, z. B. mit: ollama pull qwen3:4b", "Start Ollama and load a model with tool support, e.g. with: ollama pull qwen3:4b")),
        };
        ChatSend.IsEnabled = items.Count > 0 && job == null;
    }

    void ShowChatSamples()
    {
        var res = Application.Current.Resources;
        var panel = new StackPanel { Spacing = 4, Tag = "samples" };
        panel.Children.Add(new TextBlock { Text = T("Probier zum Beispiel", "Try for example"), Style = (Style)res["CaptionTextBlockStyle"], Foreground = (Brush)res["TextFillColorSecondaryBrush"] });
        foreach (var s in ChatSamples)
        {
            var b = new HyperlinkButton { Content = new TextBlock { Text = s, TextWrapping = TextWrapping.Wrap }, Padding = new Thickness(6, 3, 6, 3) };
            b.Click += (_, _) => { ChatInput.Text = s; _ = SendChatAsync(); };
            panel.Children.Add(b);
        }
        ChatList.Children.Add(panel);
    }

    void NewChat_Click(object sender, RoutedEventArgs e)
    {
        if (job != null) return;
        chatHistory.Clear();
        chatRecent.Clear();
        ChatList.Children.Clear();
        ShowChatSamples();
        ChatInput.Focus(FocusState.Programmatic);
    }

    void ChatInput_PreviewKeyDown(object sender, Microsoft.UI.Xaml.Input.KeyRoutedEventArgs e)
    {
        var shift = Microsoft.UI.Input.InputKeyboardSource.GetKeyStateForCurrentThread(Windows.System.VirtualKey.Shift)
                        .HasFlag(Windows.UI.Core.CoreVirtualKeyStates.Down);
        if (e.Key == Windows.System.VirtualKey.Enter && !shift) { e.Handled = true; _ = SendChatAsync(); }
    }

    void ChatSend_Click(object sender, RoutedEventArgs e) => _ = SendChatAsync();

    async Task SendChatAsync()
    {
        var text = ChatInput.Text.Trim();
        if (text.Length == 0 || job != null || !ChatSend.IsEnabled) return;
        foreach (var s in ChatList.Children.OfType<StackPanel>().Where(p => (p.Tag as string) == "samples").ToList()) ChatList.Children.Remove(s);
        ChatInput.Text = "";
        ChatInfo.IsOpen = false;
        AddBubble(text, user: true);
        var userMsg = JsonSerializer.SerializeToElement(new { role = "user", content = text });
        chatHistory.Add(userMsg);
        var recent = chatRecent.ToList();
        if (current != null && !recent.Contains(current.Path)) recent.Add(current.Path);  // "bearbeite das Bild" = the one on stage
        var req = new { messages = chatHistory, provider = ChatProviderId, model = (ChatModel.SelectedItem as ComboBoxItem)?.Tag as string ?? "", recent, web = WebResearch.IsOn };
        var reqFile = Path.Combine(Path.GetTempPath(), $"mct_chat_{Environment.ProcessId}.json");
        await File.WriteAllTextAsync(reqFile, JsonSerializer.Serialize(req), new UTF8Encoding(false));

        var res = Application.Current.Resources;
        var statusText = new TextBlock { Text = T("Assistent startet …", "Assistant starting …"), VerticalAlignment = VerticalAlignment.Center, TextWrapping = TextWrapping.Wrap, Foreground = (Brush)res["TextFillColorSecondaryBrush"] };
        var statusRow = new StackPanel { Orientation = Orientation.Horizontal, Spacing = 10 };
        statusRow.Children.Add(new ProgressRing { IsActive = true, Width = 16, Height = 16 });
        statusRow.Children.Add(statusText);
        ChatList.Children.Add(statusRow);
        ScrollChatDown();
        var phase = T("Assistent startet …", "Assistant starting …");
        var t0 = DateTime.Now;
        var timer = new DispatcherTimer { Interval = TimeSpan.FromSeconds(1) };
        timer.Tick += (_, _) => statusText.Text = $"{phase} {(int)(DateTime.Now - t0).TotalSeconds} s";
        timer.Start();
        ChatSend.Visibility = Visibility.Collapsed;
        ChatStop.Visibility = Visibility.Visible;
        StackPanel? card = null;
        try
        {
            var final = await StreamCliAsync(["chat", reqFile], async ev =>
            {
                if (ev.TryGetProperty("status", out var st)) phase = st.GetString()!;
                else if (ev.TryGetProperty("say", out var say)) AddBubble(say.GetString()!, user: false);
                else if (!ev.TryGetProperty("path", out _) && ev.TryGetProperty("tool", out var tool))  // "path" events name their tool too
                {
                    card = AddToolCard(tool.GetString()!, ev.GetProperty("args"));
                    phase = $"{ToolInfo.GetValueOrDefault(tool.GetString()!).Title ?? T("Auftrag", "Job")}" + T(" wird erstellt …", " is being created …");
                    t0 = DateTime.Now;
                }
                else if (ev.TryGetProperty("path", out var path))
                {
                    var p = path.GetString()!;
                    chatRecent.Add(p);
                    if (card != null) MarkToolDone(card, p, (int)(DateTime.Now - t0).TotalSeconds);
                    await ReloadStripAsync();
                    await ShowFileAsync(p);
                }
                else if (ev.TryGetProperty("tool_error", out var err))
                {
                    if (card != null) ((TextBlock)((StackPanel)card.Children[0]).Children[1]).Text = T("Fehlgeschlagen", "Failed");
                    AddBubble(T("Das hat nicht geklappt: ", "That did not work: ") + err.GetString(), user: false, error: true);
                }
                ChatList.Children.Remove(statusRow);
                ChatList.Children.Add(statusRow);
                ScrollChatDown();
            });
            chatHistory.AddRange(final.GetProperty("messages").EnumerateArray().Select(m => m.Clone()));
        }
        catch (OperationCanceledException) { chatHistory.Remove(userMsg); AddBubble(T("Abgebrochen.", "Cancelled."), user: false, error: true); }
        catch (Exception ex) { chatHistory.Remove(userMsg); AddBubble(ex.Message, user: false, error: true); }
        finally
        {
            timer.Stop();
            ChatList.Children.Remove(statusRow);
            ChatSend.Visibility = Visibility.Visible;
            ChatStop.Visibility = Visibility.Collapsed;
            File.Delete(reqFile);
            ScrollChatDown();
            ChatInput.Focus(FocusState.Programmatic);
        }
    }

    /// <summary>Like RunCliAsync, but hands every event line to onEvent; the last line is the result.
    /// Mid-run failures come as "tool_error", so a final "error" always means the whole call failed.</summary>
    async Task<JsonElement> StreamCliAsync(string[] args, Func<JsonElement, Task> onEvent)
    {
        if (!File.Exists(python)) throw new FileNotFoundException(T("Python-Umgebung fehlt. Bitte install.bat ausführen.", "Python environment missing. Please run install.bat."), python);
        var psi = new ProcessStartInfo(python) { CreateNoWindow = true, UseShellExecute = false, RedirectStandardOutput = true,
            RedirectStandardError = true, StandardOutputEncoding = Encoding.UTF8, WorkingDirectory = home };
        psi.ArgumentList.Add(cli);
        foreach (var a in args) psi.ArgumentList.Add(a);
        psi.Environment["PYTHONIOENCODING"] = "utf-8";
        var p = Process.Start(psi)!;
        job = p;
        try
        {
            _ = p.StandardError.ReadToEndAsync();
            JsonElement? last = null;
            string? line;
            while ((line = await p.StandardOutput.ReadLineAsync()) != null)
            {
                JsonElement ev;
                try { ev = JsonDocument.Parse(line).RootElement.Clone(); } catch { continue; }  // stray engine output
                last = ev;
                if (ev.ValueKind == JsonValueKind.Object && !ev.TryGetProperty("error", out _) && !ev.TryGetProperty("messages", out _)) await onEvent(ev);
            }
            await p.WaitForExitAsync();
            if (last is not { } res) throw new OperationCanceledException();
            if (res.TryGetProperty("error", out var err)) throw new InvalidOperationException(err.GetString());
            return res;
        }
        finally { job = null; }
    }

    void AddBubble(string text, bool user, bool error = false)
    {
        var res = Application.Current.Resources;
        var tb = new TextBlock { Text = text, TextWrapping = TextWrapping.Wrap, IsTextSelectionEnabled = true };
        if (user) tb.Foreground = (Brush)res["TextOnAccentFillColorPrimaryBrush"];
        ChatList.Children.Add(new Border
        {
            Child = tb, Padding = new Thickness(12, 8, 12, 9), CornerRadius = new CornerRadius(8), MaxWidth = 330,
            HorizontalAlignment = user ? HorizontalAlignment.Right : HorizontalAlignment.Left, BorderThickness = new Thickness(user ? 0 : 1),
            Background = (Brush)res[user ? "AccentFillColorDefaultBrush" : error ? "SystemFillColorCriticalBackgroundBrush" : "CardBackgroundFillColorDefaultBrush"],
            BorderBrush = (Brush)res["CardStrokeColorDefaultBrush"],
        });
        ScrollChatDown();
    }

    /// <summary>Card showing what the assistant chose; long values (lyrics) fold away.</summary>
    StackPanel AddToolCard(string tool, JsonElement args)
    {
        var res = Application.Current.Resources;
        var (title, glyph, _) = ToolInfo.GetValueOrDefault(tool, (T("Auftrag", "Job"), "", ""));
        var body = new StackPanel { Spacing = 6 };
        var head = new StackPanel { Orientation = Orientation.Horizontal, Spacing = 8 };
        head.Children.Add(new FontIcon { Glyph = glyph, FontSize = 16, Foreground = (Brush)res["AccentTextFillColorPrimaryBrush"] });
        head.Children.Add(new TextBlock { Text = title + T(" wird erstellt …", " is being created …"), Style = (Style)res["BodyStrongTextBlockStyle"] });
        body.Children.Add(head);
        foreach (var a in args.EnumerateObject())
        {
            var val = a.Value.ValueKind == JsonValueKind.String ? a.Value.GetString()! : a.Value.ToString();
            var label = ArgNames.GetValueOrDefault(a.Name, a.Name);
            if (a.Name == "image_path") val = Path.GetFileName(val);
            if (val.Length > 140 || val.Contains('\n'))
                body.Children.Add(new Expander
                {
                    Header = label, HorizontalAlignment = HorizontalAlignment.Stretch, HorizontalContentAlignment = HorizontalAlignment.Stretch,
                    Content = new ScrollViewer { MaxHeight = 260, Content = new TextBlock { Text = val, TextWrapping = TextWrapping.Wrap, IsTextSelectionEnabled = true } },
                });
            else
            {
                var line = new TextBlock { TextWrapping = TextWrapping.Wrap, IsTextSelectionEnabled = true };
                line.Inlines.Add(new Microsoft.UI.Xaml.Documents.Run { Text = label + ": ", Foreground = (Brush)res["TextFillColorSecondaryBrush"] });
                line.Inlines.Add(new Microsoft.UI.Xaml.Documents.Run { Text = val });
                body.Children.Add(line);
            }
        }
        var buttons = new StackPanel { Orientation = Orientation.Horizontal, Spacing = 8, Margin = new Thickness(0, 2, 0, 0) };
        var argsCopy = args.Clone();
        if (ToolInfo.ContainsKey(tool)) buttons.Children.Add(MakeLinkButton(T("Im Formular anpassen", "Adjust in form"), () => OpenInForm(tool, argsCopy)));
        body.Children.Add(buttons);
        ChatList.Children.Add(new Border
        {
            Child = body, Padding = new Thickness(14, 12, 14, 12), CornerRadius = new CornerRadius(8), BorderThickness = new Thickness(1),
            Background = (Brush)res["CardBackgroundFillColorDefaultBrush"], BorderBrush = (Brush)res["CardStrokeColorDefaultBrush"],
        });
        ScrollChatDown();
        return body;
    }

    void MarkToolDone(StackPanel card, string path, int seconds)
    {
        var head = (TextBlock)((StackPanel)card.Children[0]).Children[1];
        head.Text = head.Text.Replace(T(" wird erstellt …", " is being created …"), T($" fertig ({seconds} s)", $" done ({seconds} s)"));
        var buttons = (StackPanel)card.Children[^1];
        buttons.Children.Insert(0, MakeLinkButton(T("Anzeigen", "Show"), () => _ = ShowFileAsync(path)));
    }

    /// <summary>Opens the generator page with the assistant's settings filled in, to tweak and run again.</summary>
    void OpenInForm(string tool, JsonElement args)
    {
        var m = ToolInfo[tool].Mode;
        Nav.SelectedItem = Nav.MenuItems.OfType<NavigationViewItem>().First(i => (string)i.Tag == m);
        string Str(string k) => args.TryGetProperty(k, out var v) ? (v.ValueKind == JsonValueKind.String ? v.GetString()! : v.ToString()) : "";
        if (m == "voice")
        {
            VoiceTabs.SelectedItem = VoiceTabs.Items[0];
            SpeakText.Text = Str("text");
            LangBox.SelectedItem = LangBox.Items.OfType<ComboBoxItem>().FirstOrDefault(i => (string)i.Tag == Str("lang")) ?? LangBox.SelectedItem;
            ReloadVoices(Str("voice"));
            return;
        }
        foreach (var a in args.EnumerateObject())
        {
            var s = Str(a.Name);
            var num = double.TryParse(s, System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out var d) ? d : double.NaN;
            switch (inputs.GetValueOrDefault(a.Name))
            {
                case TextBox t: t.Text = s; break;
                case Slider sl when !double.IsNaN(num): sl.Value = num; break;
                case NumberBox n when !double.IsNaN(num): n.Value = num; break;
                case ComboBox c: c.SelectedItem = c.Items.OfType<ComboBoxItem>().FirstOrDefault(i => (string)i.Tag == s) ?? c.SelectedItem; break;
                case StackPanel pk when File.Exists(s): _ = SetEditSourceAsync(pk, s); break;
            }
        }
        ShowInfo(InfoBarSeverity.Informational, T("Einstellungen vom Assistenten übernommen", "Settings taken from the assistant"), T("Passe sie an und klick auf Erstellen.", "Adjust them and click Create."));
    }

    void ScrollChatDown()
    {
        ChatScroll.UpdateLayout();
        ChatScroll.ChangeView(null, ChatScroll.ScrollableHeight, null);
    }

    // ---------------- WebUI (mct/web.py, same tools in the browser) ----------------

    Process? webUi;
    string webUrl = "";

    void WebResearch_Toggled(object sender, RoutedEventArgs e) => SaveSetting("web_research", WebResearch.IsOn ? "1" : "0");

    void WebUiToggle_Toggled(object sender, RoutedEventArgs e)
    {
        SaveSetting("webui", WebUiToggle.IsOn ? "1" : "0");
        if (WebUiToggle.IsOn) StartWebUi(); else StopWebUi();
    }

    void StartWebUi()
    {
        if (webUi is { HasExited: false }) return;
        // stdin stays open while the app lives; web.py exits when it closes, so a crashed app leaves no server behind
        var psi = new ProcessStartInfo(python) { CreateNoWindow = true, UseShellExecute = false, WorkingDirectory = home,
            RedirectStandardOutput = true, RedirectStandardError = true, RedirectStandardInput = true,
            ArgumentList = { Path.Combine(home, "mct", "web.py"), "--exit-on-stdin-eof" } };
        psi.Environment["PYTHONIOENCODING"] = "utf-8";
        try { webUi = Process.Start(psi)!; }
        catch (Exception ex) { ShowWebUi(null, ex.Message); return; }
        var p = webUi;
        p.ErrorDataReceived += (_, _) => { };
        p.BeginErrorReadLine();
        _ = Task.Run(async () =>
        {
            var line = await p.StandardOutput.ReadLineAsync();
            DispatcherQueue.TryEnqueue(() => ShowWebUi(line, null));
        });
    }

    void ShowWebUi(string? line, string? error)
    {
        WebUiInfo.Visibility = Visibility.Visible;
        try
        {
            var j = JsonDocument.Parse(line ?? throw new Exception(error)).RootElement;
            webUrl = j.GetProperty("urls")[0].GetString()!;
            WebUiInfo.Text = T($"Adresse: {webUrl.Split('?')[0]}\nZugangscode: {j.GetProperty("key").GetString()}\nDirekt angemeldet: {webUrl}",
                               $"Address: {webUrl.Split('?')[0]}\nAccess code: {j.GetProperty("key").GetString()}\nSigned in directly: {webUrl}");
            WebUiOpen.Visibility = Visibility.Visible;
        }
        catch
        {
            WebUiInfo.Text = T("Die WebUI konnte nicht starten (ist Port 7860 schon belegt?).", "The WebUI could not start (is port 7860 already in use?).")
                             + (error != null ? " " + error : "");
            WebUiOpen.Visibility = Visibility.Collapsed;
        }
    }

    void StopWebUi()
    {
        try { webUi?.Kill(true); } catch { /* already gone */ }
        webUi = null;
        WebUiInfo.Visibility = WebUiOpen.Visibility = Visibility.Collapsed;
    }

    void WebUiOpen_Click(object sender, RoutedEventArgs e)
    {
        if (webUrl.Length > 0) Process.Start(new ProcessStartInfo(webUrl) { UseShellExecute = true });
    }

    void StopChatServer()
    {
        try
        {
            Process.Start(new ProcessStartInfo(python) { CreateNoWindow = true, UseShellExecute = false, WorkingDirectory = home,
                ArgumentList = { cli, "chat-stop" } });
        }
        catch { /* nothing running */ }
    }
}
