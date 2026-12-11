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
using Windows.ApplicationModel.DataTransfer;
using Windows.Graphics.Imaging;
using Windows.Media.Capture;
using Windows.Media.Core;
using Windows.Media.MediaProperties;
using Windows.Storage;
using Windows.Storage.Pickers;

namespace MediaCreationTool;

/// <summary>Field of a generic mode form. Advanced fields go into the "Erweitert" expander.</summary>
record Field(string Key, string Label, string Kind, object Default, double Min = 0, double Max = 0,
             (string Value, string Text)[]? Options = null, bool Advanced = false, string Placeholder = "");

record Mode(string Tool, string Title, string Hint, string Need, string Duration, Field[] Fields, string[] Samples);

public class StripItem
{
    public string Path { get; init; } = "";
    public string Name => System.IO.Path.GetFileName(Path);
    public string Kind { get; init; } = "";  // image | video | audio
    public string Label { get; init; } = "";
    public string Glyph => Kind switch { "image" => "", "video" => "", _ => "" };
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
    static readonly (string, string)[] SpeechLangs =
        [("de", "Deutsch"), ("en", "Englisch"), ("fr", "Französisch"), ("es", "Spanisch"), ("it", "Italienisch"),
         ("pt", "Portugiesisch"), ("ru", "Russisch"), ("ja", "Japanisch"), ("ko", "Koreanisch"), ("zh", "Chinesisch")];

    static readonly Dictionary<string, Mode> Modes = new()
    {
        ["image"] = new("generate_image", "Bild erstellen", "Beschreibe, was zu sehen sein soll. Englisch klappt am besten, Text im Bild in Anführungszeichen.",
            "image", "Je nach Modell wenige Sekunden bis 3 Minuten.",
            [new("prompt", "Beschreibung", "area", "", Placeholder: "z. B. a cozy cabin in a snowy forest at dusk"),
             new("model", "Modell", "model", "image"),
             new("width", "Breite", "number", 1024, 256, 2048, Advanced: true),
             new("height", "Höhe", "number", 1024, 256, 2048, Advanced: true),
             new("seed", "Seed (-1 = zufällig)", "number", -1, -1, int.MaxValue, Advanced: true)],
            ["a cozy wooden cabin in a snowy forest at dusk, warm light in the windows",
             "studio photo of a vintage film camera on an oak table, soft window light",
             "colorful festival poster with the text \"SOMMERFEST\" in bold letters"]),
        ["edit"] = new("edit_image", "Bild bearbeiten", "Wähle ein Bild und beschreibe die Änderung. Eigene Bilder kannst du importieren oder hierher ziehen.",
            "edit", "Dauert je nach Modell 1–3 Minuten.",
            [new("image_path", "Bild", "image", ""),
             new("instruction", "Was soll sich ändern?", "area", "", Placeholder: "z. B. make it winter with snow"),
             new("model", "Modell", "model", "edit"),
             new("seed", "Seed (-1 = zufällig)", "number", -1, -1, int.MaxValue, Advanced: true)],
            ["make it a snowy winter scene", "replace the background with a sunny beach", "turn it into a watercolor painting"]),
        ["video"] = new("generate_video", "Video erstellen", "Beschreibe Szene, Bewegung und Kamera. Kurze Clips gelingen am besten.",
            "video", "2 Sekunden dauern etwa 5 Minuten.",
            [new("prompt", "Beschreibung", "area", "", Placeholder: "z. B. a red fox trotting through fresh snow, slow tracking shot"),
             new("seconds", "Länge (Sekunden)", "slider", 2.0, 1, 5),
             new("model", "Modell", "model", "video"),
             new("width", "Breite", "number", 832, 256, 1280, Advanced: true),
             new("height", "Höhe", "number", 480, 256, 1280, Advanced: true),
             new("seed", "Seed (-1 = zufällig)", "number", -1, -1, int.MaxValue, Advanced: true)],
            ["a red fox trotting through fresh snow, slow tracking shot, golden hour",
             "waves crashing on black volcanic rocks, drone shot circling slowly",
             "steam rising from a cup of coffee on a rainy window sill, close-up"]),
        ["music"] = new("generate_music", "Musik erstellen", "Beschreibe Stil, Stimmung und Instrumente. Mit Songtext wird gesungen, ohne bleibt es instrumental.",
            "music", "Eine Minute Musik dauert etwa 1–2 Minuten.",
            [new("caption", "Stil und Stimmung", "area", "", Placeholder: "z. B. upbeat synth pop, female vocals, 120 bpm"),
             new("lyrics", "Songtext (optional)", "area", "", Placeholder: "[Verse]\n…\n[Chorus]\n…"),
             new("seconds", "Länge (Sekunden)", "slider", 60.0, 10, 180),
             new("language", "Gesangssprache", "choice", "de", Options: [("de", "Deutsch"), ("en", "Englisch"), ("fr", "Französisch"), ("es", "Spanisch"), ("it", "Italienisch")], Advanced: true)],
            ["warm lo-fi hip hop beat with soft piano and vinyl crackle",
             "epic orchestral trailer music, big drums, choir",
             "upbeat german pop song, female vocals, summer feeling"]),
        ["sfx"] = new("generate_sfx", "Sound-Effekt erstellen", "Beschreibe das Geräusch möglichst konkret, am besten auf Englisch.",
            "sfx", "Dauert meist unter einer Minute.",
            [new("prompt", "Beschreibung", "area", "", Placeholder: "z. B. heavy wooden door creaking open"),
             new("seconds", "Länge (Sekunden)", "slider", 6.0, 1, 30)],
            ["thunder rolling in the distance with light rain", "heavy wooden door creaking open slowly", "sci-fi laser gun firing three times"]),
        ["voice"] = new("generate_speech", "Stimme", "Lass Text in 10 Sprachen vorlesen oder klone eine Stimme aus einer kurzen Aufnahme.",
            "voice", "Dauert etwa 20–60 Sekunden, schnelle Stimmen nur wenige.", [], []),
    };

    readonly string home, python, cli, settingsFile;
    readonly ObservableCollection<StripItem> strip = [];
    readonly ObservableCollection<VoiceItem> voiceItems = [];
    readonly Dictionary<string, FrameworkElement> inputs = [];
    List<StripItem> all = [];
    JsonElement status;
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
        home = FindHome();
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
        ticker.Tick += (_, _) => BusyText.Text = $"Läuft seit {(int)(DateTime.Now - started).TotalSeconds} s · {Modes[mode].Duration} Die Engine läuft nur während dieses Auftrags.";

        LoadSettings();
        ApplyTheme(settings.GetValueOrDefault("theme", "system"));
        ThemeBox.SelectedIndex = settings.GetValueOrDefault("theme", "system") switch { "light" => 1, "dark" => 2, _ => 0 };
        OutPathText.Text = outDir;

        Nav.Loaded += (_, _) => { if (Nav.SettingsItem is NavigationViewItem s) s.Content = "Einstellungen"; };
        Nav.SelectedItem = Nav.MenuItems[0];
        Closed += (_, _) => StopChatServer();
        _ = InitAsync();
        var file = Environment.GetCommandLineArgs().Skip(1).FirstOrDefault(File.Exists);
        if (file != null) _ = ShowFileAsync(file);
    }

    static string FindHome()
    {
        var env = Environment.GetEnvironmentVariable("MCT_HOME");
        if (!string.IsNullOrEmpty(env)) return env;
        for (var d = new DirectoryInfo(AppContext.BaseDirectory); d != null; d = d.Parent)
            if (File.Exists(Path.Combine(d.FullName, "mct", "cli.py"))) return d.FullName;
        return AppContext.BaseDirectory;
    }

    async Task InitAsync()
    {
        try
        {
            status = await RunCliAsync(["status"], track: false);
            outDir = status.GetProperty("out").GetString() ?? outDir;
            OutPathText.Text = outDir;
            ReloadVoices();
            var st = status.GetProperty("status");
            var names = new Dictionary<string, string> { ["image"] = "Bilder", ["edit"] = "Bild bearbeiten",
                ["video"] = "Video", ["music"] = "Musik", ["sfx"] = "Sound-Effekte",
                ["voices"] = "Stimmen und Klonen (Qwen3-TTS)", ["speech"] = "Schnelle Stimmen (Piper)" };
            ModelStatus.Text = string.Join("\n", names.Select(n =>
                $"{(st.TryGetProperty(n.Key, out var v) && v.GetBoolean() ? "✓" : "✗ kein Modell –")} {n.Value}")) + "\nWeitere Modelle installierst du unter Modelle.";
            if (chatOn) ShowChat(); else ShowMode(mode);
            if (!Catalog().Any(m => m.GetProperty("installed").GetBoolean())) OpenModels();  // first start: pick models
        }
        catch (Exception e) { ShowInfo(InfoBarSeverity.Error, "Backend nicht gefunden", e.Message); }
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
            ShowInfo(InfoBarSeverity.Warning, "Noch kein Modell installiert", "Installiere unter Modelle eins für diesen Bereich.", toModels: true);
        else if (m == "voice" && status.ValueKind == JsonValueKind.Object && !Installed("voices"))
            ShowInfo(InfoBarSeverity.Informational, "Nur schnelle Stimmen", "Für 10 Sprachen, 9 Stimmen und das Klonen installiere Qwen3-TTS unter Modelle.", toModels: true);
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
                "number" => new NumberBox { Header = f.Label, Value = Convert.ToDouble(f.Default), Minimum = f.Min, Maximum = f.Max, SpinButtonPlacementMode = NumberBoxSpinButtonPlacementMode.Compact, SmallChange = f.Key == "seed" ? 1 : 32 },
                "slider" => new Slider { Header = f.Label, Value = Convert.ToDouble(f.Default), Minimum = f.Min, Maximum = f.Max, StepFrequency = f.Max <= 5 ? 0.5 : 1, TickFrequency = f.Max <= 5 ? 1 : f.Max / 6, TickPlacement = Microsoft.UI.Xaml.Controls.Primitives.TickPlacement.Outside },
                "image" => MakeImagePicker(f),
                _ => new TextBox { Header = f.Label, Text = f.Default.ToString() },
            };
            inputs[f.Key] = input;
            (f.Advanced ? advanced.Children : Form.Children).Add(input);
        }
        if (md.Samples.Length > 0)
        {
            var chips = new StackPanel { Spacing = 4 };
            chips.Children.Add(new TextBlock { Text = "Beispiele", Style = (Style)Application.Current.Resources["CaptionTextBlockStyle"], Foreground = (Brush)Application.Current.Resources["TextFillColorSecondaryBrush"] });
            var mainKey = md.Fields.First(f => f.Kind == "area").Key;
            foreach (var s in md.Samples)
            {
                var b = new HyperlinkButton { Content = new TextBlock { Text = s, TextWrapping = TextWrapping.Wrap }, Padding = new Thickness(6, 3, 6, 3) };
                b.Click += (_, _) => { if (inputs[mainKey] is TextBox t) { t.Text = s; t.Focus(FocusState.Programmatic); } };
                chips.Children.Add(b);
            }
            Form.Children.Insert(Math.Min(Form.Children.Count, md.Fields.Count(f => !f.Advanced && f.Kind is "area" or "image")), chips);
        }
        if (advanced.Children.Count > 0)
            Form.Children.Add(new Expander { Header = "Erweitert", Content = advanced, HorizontalAlignment = HorizontalAlignment.Stretch, HorizontalContentAlignment = HorizontalAlignment.Stretch });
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
        var label = new TextBlock { Text = "Noch kein Bild gewählt", TextWrapping = TextWrapping.Wrap, VerticalAlignment = VerticalAlignment.Center, Foreground = (Brush)Application.Current.Resources["TextFillColorSecondaryBrush"] };
        var pick = new Button { Content = "Bild importieren …" };
        pick.Click += (_, _) => Import_Click(this, new RoutedEventArgs());
        var box = new Border { Width = 96, Height = 72, CornerRadius = new CornerRadius(4), Background = (Brush)Application.Current.Resources["ControlAltFillColorTertiaryBrush"], Child = thumb };
        var right = new StackPanel { Spacing = 8, VerticalAlignment = VerticalAlignment.Center };
        right.Children.Add(label);
        right.Children.Add(pick);
        var row = new StackPanel { Orientation = Orientation.Horizontal, Spacing = 12 };
        row.Children.Add(box);
        row.Children.Add(right);
        var wrap = new StackPanel { Spacing = 6, Tag = "" };
        wrap.Children.Add(new TextBlock { Text = f.Label });
        wrap.Children.Add(row);
        if (current?.Kind == "image") _ = SetEditSourceAsync(wrap, current.Path);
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
        GoLabel.Text = cloning ? "Stimme speichern" : mode == "voice" ? "Vorlesen" : "Erstellen";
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
                Detail = (g == "f" ? "weiblich · " : g == "m" ? "männlich · " : "") + v.GetProperty("style").GetString(),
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
                RecordLabel.Text = "Aufnahme beenden";
                RecordGlyph.Glyph = "";
                ShowInfo(InfoBarSeverity.Informational, "Aufnahme läuft", "Sprich ruhig und deutlich, 10 bis 20 Sekunden sind ideal.");
            }
            else
            {
                await recorder.StopRecordAsync();
                recorder.Dispose();
                recorder = null;
                RecordButton.IsChecked = false;
                RecordLabel.Text = "Aufnehmen";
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
            RecordLabel.Text = "Aufnehmen";
            ShowInfo(InfoBarSeverity.Error, "Mikrofon nicht verfügbar",
                "Prüfe unter Windows-Einstellungen › Datenschutz › Mikrofon, ob Desktop-Apps zugreifen dürfen. " + ex.Message);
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
            if (!File.Exists(samplePath)) { ShowInfo(InfoBarSeverity.Warning, "Keine Probe", "Nimm zuerst eine Probe auf oder wähle eine Audiodatei."); return; }
            if (string.IsNullOrWhiteSpace(CloneName.Text)) { ShowInfo(InfoBarSeverity.Warning, "Name fehlt", "Gib der Stimme einen Namen."); return; }
            tool = "save_voice";
            args = new() { ["name"] = CloneName.Text.Trim(), ["audio_path"] = samplePath, ["transcript"] = CloneTranscript.Text.Trim() };
        }
        else if (mode == "voice")
        {
            if (string.IsNullOrWhiteSpace(SpeakText.Text)) { ShowInfo(InfoBarSeverity.Warning, "Text fehlt", "Schreib den Text, der gesprochen werden soll."); return; }
            tool = "generate_speech";
            args = new() { ["text"] = SpeakText.Text.Trim(), ["lang"] = (string)((ComboBoxItem)LangBox.SelectedItem).Tag,
                           ["voice"] = (VoiceGrid.SelectedItem as VoiceItem)?.Id ?? "ryan" };
        }
        else
        {
            tool = Modes[mode].Tool;
            args = CollectArgs();
            var missing = Modes[mode].Fields.Where(f => !f.Advanced && f.Key != "lyrics" && args[f.Key] is string s && s.Length == 0).Select(f => f.Label).ToList();
            if (missing.Count > 0) { ShowInfo(InfoBarSeverity.Warning, "Bitte ausfüllen", string.Join(", ", missing)); return; }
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
                ShowInfo(InfoBarSeverity.Success, "Stimme gespeichert", $"„{CloneName.Text.Trim()}“ steht jetzt unter den Stimmen. Schreib einen Text und klick auf Vorlesen.");
            }
            else
            {
                await ReloadStripAsync();
                await ShowFileAsync(outPath);
                ShowInfo(InfoBarSeverity.Success, "Fertig", $"Erstellt in {(int)(DateTime.Now - started).TotalSeconds} s.");
            }
        }
        catch (OperationCanceledException) { ShowInfo(InfoBarSeverity.Informational, "Abgebrochen", "Der Auftrag wurde beendet."); }
        catch (Exception ex) { ShowInfo(InfoBarSeverity.Error, "Das hat nicht geklappt", ex.Message); }
        finally { SetBusy(false); File.Delete(argFile); }
    }

    void SetBusy(bool on)
    {
        if (on) { started = DateTime.Now; ticker.Start(); ticker_Tick(); } else ticker.Stop();
        Busy.Visibility = CancelButton.Visibility = on ? Visibility.Visible : Visibility.Collapsed;
        UpdateGoButton();
        GoButton.IsEnabled = !on && GoButton.IsEnabled;
    }

    void ticker_Tick() => BusyText.Text = $"Läuft … {Modes[mode].Duration}";

    void Cancel_Click(object sender, RoutedEventArgs e)
    {
        try { job?.Kill(entireProcessTree: true); } catch { /* already gone */ }
    }

    /// <summary>Runs mct\cli.py in a hidden process and returns its JSON answer.</summary>
    async Task<JsonElement> RunCliAsync(string[] args, bool track = true)
    {
        if (!File.Exists(python)) throw new FileNotFoundException("Python-Umgebung fehlt. Bitte install.bat ausführen.", python);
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
            _ = p.StandardError.ReadToEndAsync();
            await p.WaitForExitAsync();
            var text = (await stdout).Trim().Split('\n').LastOrDefault() ?? "";
            if (text.Length == 0) throw new OperationCanceledException();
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
        ImageScroller.Visibility = AudioArt.Visibility = Player.Visibility = Visibility.Collapsed;
        StageBar.IsEnabled = true;
        EditThis.Visibility = FitThis.Visibility = current.Kind == "image" ? Visibility.Visible : Visibility.Collapsed;
        CloneThis.Visibility = current.Kind == "audio" ? Visibility.Visible : Visibility.Collapsed;
        if (current.Kind == "image")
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
        var ext = Path.GetExtension(current.Path);
        var picker = new FileSavePicker { SuggestedFileName = Path.GetFileNameWithoutExtension(current.Path), SuggestedStartLocation = PickerLocationId.Desktop };
        picker.FileTypeChoices.Add(ext.TrimStart('.').ToUpperInvariant(), [ext]);
        WinRT.Interop.InitializeWithWindow.Initialize(picker, WinRT.Interop.WindowNative.GetWindowHandle(this));
        var target = await picker.PickSaveFileAsync();
        if (target == null) return;
        File.Copy(current.Path, target.Path, overwrite: true);
        ShowInfo(InfoBarSeverity.Success, "Exportiert", target.Path);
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
            if (ImageExt.Contains(ext))
            {
                var dst = await ConvertToPngAsync(path);  // the engine reads PNG reliably, whatever came in
                await ReloadStripAsync();
                Nav.SelectedItem = Nav.MenuItems.OfType<NavigationViewItem>().First(i => (string)i.Tag == "edit");
                await ShowFileAsync(dst);
                ShowInfo(InfoBarSeverity.Success, "Bild importiert", "Beschreibe jetzt die Änderung und klick auf Erstellen.");
            }
            else if (AudioExt.Contains(ext))
            {
                Nav.SelectedItem = Nav.MenuItems.OfType<NavigationViewItem>().First(i => (string)i.Tag == "voice");
                VoiceTabs.SelectedItem = VoiceTabs.Items[1];
                SetSample(path);
                ShowInfo(InfoBarSeverity.Success, "Audio als Stimm-Probe übernommen", "Gib der Stimme einen Namen und klick auf Stimme speichern.");
            }
            else ShowInfo(InfoBarSeverity.Warning, "Dateityp nicht unterstützt", Path.GetFileName(path));
        }
        catch (Exception ex) { ShowInfo(InfoBarSeverity.Error, "Import fehlgeschlagen", ex.Message); }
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
            e.DragUIOverride.Caption = "Importieren";
        }
    }

    async void Root_Drop(object sender, DragEventArgs e)
    {
        if (!e.DataView.Contains(StandardDataFormats.StorageItems)) return;
        var item = (await e.DataView.GetStorageItemsAsync()).OfType<StorageFile>().FirstOrDefault();
        if (item != null) await ImportAsync(item.Path);
    }

    // ---------------- filmstrip ----------------

    static string KindOf(string ext) => ImageExt.Contains(ext) ? "image" : VideoExt.Contains(ext) ? "video" : "audio";

    async Task ReloadStripAsync()
    {
        if (!Directory.Exists(outDir)) { all = []; ApplyStripFilter(); return; }
        var files = new DirectoryInfo(outDir).EnumerateFiles()
            .Where(f => ImageExt.Concat(VideoExt).Concat(AudioExt).Contains(f.Extension.ToLowerInvariant()))
            .Where(f => !(f.Extension == ".jpg" && VideoExt.Any(v => File.Exists(Path.ChangeExtension(f.FullName, v)))))  // video posters
            .OrderByDescending(f => f.LastWriteTime).Take(300).ToList();
        var old = all.ToDictionary(i => i.Path, StringComparer.OrdinalIgnoreCase);
        all = files.Select(f => old.GetValueOrDefault(f.FullName) ?? new StripItem
        {
            Path = f.FullName, Kind = KindOf(f.Extension.ToLowerInvariant()),
            Label = f.Name.Split('_')[0] switch { "image" or "img" => "Bild", "edit" => "Bearbeitet", "video" => "Video", "music" => "Musik",
                "sfx" => "Sound", "speech" => "Stimme", "import" => "Import", "aufnahme" => "Aufnahme", var s => s } + $" · {f.LastWriteTime:dd.MM. HH:mm}",
        }).ToList();
        ApplyStripFilter();
        foreach (var item in all.Where(i => i.Thumb == null && i.Kind != "audio").Take(60).ToList())
        {
            var src = item.Kind == "video" ? Path.ChangeExtension(item.Path, ".jpg") : item.Path;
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
        Info.ActionButton = toModels ? MakeLinkButton("Zu den Modellen", OpenModels) : null;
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
    { ["image"] = "Bild", ["edit"] = "Bearbeiten", ["video"] = "Video", ["music"] = "Musik", ["sfx"] = "Sound-Effekte", ["voice"] = "Stimmen", ["chat"] = "Assistent" };
    static readonly Dictionary<string, (string Text, string Brush)> FilterBadges = new()
    {
        ["offen"] = ("Ohne Inhaltsfilter", "SystemFillColorCautionBackgroundBrush"),
        ["wenig"] = ("Wenig gefiltert", "SystemFillColorNeutralBackgroundBrush"),
        ["gefiltert"] = ("Gefiltert", "SystemFillColorSuccessBackgroundBrush"),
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
        if (c.Items.Count == 0) { c.Items.Add(new ComboBoxItem { Content = "Kein Modell installiert", Tag = "" }); c.IsEnabled = false; }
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
            ModelsHint.Text = $"Installiere weitere Modelle mit einem Klick. Alles läuft lokal. Frei auf dem Laufwerk: {free.GetDouble():0} GB.";
        var kind = (KindFilter.SelectedItem as SelectorBarItem)?.Tag as string ?? "";
        var censor = (CensorFilter.SelectedItem as ComboBoxItem)?.Tag as string ?? "";
        var maxSize = double.Parse((SizeFilter.SelectedItem as ComboBoxItem)?.Tag as string ?? "99");
        var shown = Catalog().Where(m =>
        {
            var kinds = KindsOf(m);
            var filter = m.GetProperty("filter").ValueKind == JsonValueKind.String ? m.GetProperty("filter").GetString() : null;
            return (kind == "" || kinds.Contains(kind) || (kind == "audio" && kinds.Any(k => k is "music" or "sfx")))
                && (censor == "" || filter == censor)
                && m.GetProperty("size").GetDouble() <= maxSize
                && (InstalledFilter.IsOn != true || m.GetProperty("installed").GetBoolean());
        }).ToList();
        foreach (var m in shown) ModelList.Children.Add(ModelCard(m));
        if (shown.Count == 0)
            ModelList.Children.Add(new TextBlock { Text = "Kein Modell passt zu diesen Filtern.", Margin = new Thickness(0, 24, 0, 0),
                Foreground = (Brush)Application.Current.Resources["TextFillColorSecondaryBrush"] });
    }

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

        var head = new StackPanel { Orientation = Orientation.Horizontal, Spacing = 8 };
        head.Children.Add(new TextBlock { Text = name, Style = (Style)res["BodyStrongTextBlockStyle"], VerticalAlignment = VerticalAlignment.Center });
        if (m.TryGetProperty("default", out var d) && d.GetBoolean()) head.Children.Add(MakeTag("Empfohlen", "AccentFillColorDefaultBrush", "TextOnAccentFillColorPrimaryBrush"));
        if (m.GetProperty("filter").ValueKind == JsonValueKind.String)
        {
            var (text, brush) = FilterBadges[m.GetProperty("filter").GetString()!];
            head.Children.Add(MakeTag(text, brush, "TextFillColorPrimaryBrush"));
        }
        if (installed) head.Children.Add(new FontIcon { Glyph = "", FontSize = 14, Foreground = (Brush)res["SystemFillColorSuccessBrush"] });
        var vram = m.GetProperty("vram").GetDouble();
        var facts = string.Join(" · ", KindsOf(m).Select(k => KindNames[k])) + $" · {m.GetProperty("size").GetDouble():0.#} GB"
                    + (vram > 0 ? $" · ab {vram:0} GB Grafikspeicher" : " · läuft auf dem Prozessor") + $" · Lizenz {m.GetProperty("license").GetString()}";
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
            var label = new TextBlock { Text = "Wird geladen …", Style = (Style)res["CaptionTextBlockStyle"], Tag = "label:" + id };
            actions.Children.Add(label);
            actions.Children.Add(bar);
            actions.Children.Add(MakeLinkButton("Abbrechen", () => { try { installJob?.Kill(entireProcessTree: true); } catch { } }));
        }
        else if (installed)
            actions.Children.Add(MakeLinkButton("Entfernen", () => _ = RemoveModelAsync(id, name)));
        else
        {
            var b = new Button { Content = "Installieren", Style = (Style)res["AccentButtonStyle"], IsEnabled = installing == null, HorizontalAlignment = HorizontalAlignment.Stretch };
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
            ShowModelsInfo(InfoBarSeverity.Success, $"{name} ist installiert", "Du findest es jetzt bei der Modellwahl.");
        }
        catch (OperationCanceledException) { ShowModelsInfo(InfoBarSeverity.Informational, "Abgebrochen", "Beim nächsten Klick auf Installieren geht der Download weiter."); }
        catch (Exception ex) { ShowModelsInfo(InfoBarSeverity.Error, $"{name} konnte nicht installiert werden", ex.Message); }
        finally { installing = null; installJob = null; await RefreshStatusAsync(); }
    }

    async Task RemoveModelAsync(string id, string name)
    {
        var ok = await new ContentDialog
        {
            XamlRoot = Content.XamlRoot, Title = $"{name} entfernen?", PrimaryButtonText = "Entfernen", CloseButtonText = "Behalten",
            DefaultButton = ContentDialogButton.Close,
            Content = "Die Modelldateien werden gelöscht. Dateien, die ein anderes installiertes Modell braucht, bleiben. Du kannst es jederzeit neu installieren.",
        }.ShowAsync();
        if (ok != ContentDialogResult.Primary) return;
        try { await RunCliAsync(["remove", id], track: false); ShowModelsInfo(InfoBarSeverity.Success, $"{name} entfernt", ""); }
        catch (Exception ex) { ShowModelsInfo(InfoBarSeverity.Error, "Entfernen fehlgeschlagen", ex.Message); }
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
        try { status = await RunCliAsync(["status"], track: false); } catch { /* keep the old status */ }
        ReloadVoices();
        RenderModels();
    }

    void LangBox_SelectionChanged(object sender, SelectionChangedEventArgs e)
    {
        if (status.ValueKind == JsonValueKind.Object) ReloadVoices();
    }

    // ---------------- assistant (chat) ----------------

    static readonly Dictionary<string, (string Title, string Glyph, string Mode)> ToolInfo = new()
    {
        ["generate_music"] = ("Song", "", "music"), ["generate_image"] = ("Bild", "", "image"),
        ["edit_image"] = ("Bildbearbeitung", "", "edit"), ["generate_video"] = ("Video", "", "video"),
        ["generate_speech"] = ("Sprachaufnahme", "", "voice"), ["generate_sfx"] = ("Sound-Effekt", "", "sfx"),
    };
    static readonly Dictionary<string, string> ArgNames = new()
    {
        ["caption"] = "Stil", ["lyrics"] = "Songtext", ["seconds"] = "Länge (s)", ["language"] = "Gesangssprache",
        ["prompt"] = "Beschreibung", ["width"] = "Breite", ["height"] = "Höhe", ["quality"] = "Qualität",
        ["instruction"] = "Änderung", ["image_path"] = "Bild", ["text"] = "Text", ["lang"] = "Sprache", ["voice"] = "Stimme",
    };
    static readonly string[] ChatSamples =
        ["Erstelle einen Gangster-Rap-Song", "Mal ein Poster für ein Sommerfest am See",
         "Lies „Herzlich willkommen bei uns!“ mit einer Frauenstimme vor", "Ein Gewitter mit Regen, 10 Sekunden",
         "Ein kurzes Video von Wellen an einem Felsen"];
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
        ChatInfo.ActionButton = prov == "builtin" ? MakeLinkButton("Zu den Modellen", OpenModels) : MakeLinkButton("Erneut prüfen", () => _ = LoadChatModelsAsync());
        (ChatInfo.Title, ChatInfo.Message) = prov switch
        {
            "builtin" => ("Kein Sprachmodell installiert", "Installiere unter Modelle › Assistent zum Beispiel Qwen3 4B Instruct (2,5 GB)."),
            "lmstudio" => ("LM Studio antwortet nicht", "Starte in LM Studio unter Developer den Server (Port 1234) und lade ein Modell mit Werkzeug-Unterstützung, z. B. Qwen3."),
            _ => ("Ollama antwortet nicht", "Starte Ollama und lade ein Modell mit Werkzeug-Unterstützung, z. B. mit: ollama pull qwen3:4b"),
        };
        ChatSend.IsEnabled = items.Count > 0 && job == null;
    }

    void ShowChatSamples()
    {
        var res = Application.Current.Resources;
        var panel = new StackPanel { Spacing = 4, Tag = "samples" };
        panel.Children.Add(new TextBlock { Text = "Probier zum Beispiel", Style = (Style)res["CaptionTextBlockStyle"], Foreground = (Brush)res["TextFillColorSecondaryBrush"] });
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
        var req = new { messages = chatHistory, provider = ChatProviderId, model = (ChatModel.SelectedItem as ComboBoxItem)?.Tag as string ?? "", recent };
        var reqFile = Path.Combine(Path.GetTempPath(), $"mct_chat_{Environment.ProcessId}.json");
        await File.WriteAllTextAsync(reqFile, JsonSerializer.Serialize(req), new UTF8Encoding(false));

        var res = Application.Current.Resources;
        var statusText = new TextBlock { Text = "Assistent startet …", VerticalAlignment = VerticalAlignment.Center, TextWrapping = TextWrapping.Wrap, Foreground = (Brush)res["TextFillColorSecondaryBrush"] };
        var statusRow = new StackPanel { Orientation = Orientation.Horizontal, Spacing = 10 };
        statusRow.Children.Add(new ProgressRing { IsActive = true, Width = 16, Height = 16 });
        statusRow.Children.Add(statusText);
        ChatList.Children.Add(statusRow);
        ScrollChatDown();
        var phase = "Assistent startet …";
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
                    phase = $"{ToolInfo.GetValueOrDefault(tool.GetString()!).Title ?? "Auftrag"} wird erstellt …";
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
                    if (card != null) ((TextBlock)((StackPanel)card.Children[0]).Children[1]).Text = "Fehlgeschlagen";
                    AddBubble("Das hat nicht geklappt: " + err.GetString(), user: false, error: true);
                }
                ChatList.Children.Remove(statusRow);
                ChatList.Children.Add(statusRow);
                ScrollChatDown();
            });
            chatHistory.AddRange(final.GetProperty("messages").EnumerateArray().Select(m => m.Clone()));
        }
        catch (OperationCanceledException) { chatHistory.Remove(userMsg); AddBubble("Abgebrochen.", user: false, error: true); }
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
        if (!File.Exists(python)) throw new FileNotFoundException("Python-Umgebung fehlt. Bitte install.bat ausführen.", python);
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
        var (title, glyph, _) = ToolInfo.GetValueOrDefault(tool, ("Auftrag", "", ""));
        var body = new StackPanel { Spacing = 6 };
        var head = new StackPanel { Orientation = Orientation.Horizontal, Spacing = 8 };
        head.Children.Add(new FontIcon { Glyph = glyph, FontSize = 16, Foreground = (Brush)res["AccentTextFillColorPrimaryBrush"] });
        head.Children.Add(new TextBlock { Text = $"{title} wird erstellt …", Style = (Style)res["BodyStrongTextBlockStyle"] });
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
        if (ToolInfo.ContainsKey(tool)) buttons.Children.Add(MakeLinkButton("Im Formular anpassen", () => OpenInForm(tool, argsCopy)));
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
        head.Text = head.Text.Replace("wird erstellt …", $"fertig ({seconds} s)");
        var buttons = (StackPanel)card.Children[^1];
        buttons.Children.Insert(0, MakeLinkButton("Anzeigen", () => _ = ShowFileAsync(path)));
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
        ShowInfo(InfoBarSeverity.Informational, "Einstellungen vom Assistenten übernommen", "Passe sie an und klick auf Erstellen.");
    }

    void ScrollChatDown()
    {
        ChatScroll.UpdateLayout();
        ChatScroll.ChangeView(null, ChatScroll.ScrollableHeight, null);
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
