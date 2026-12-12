using Microsoft.UI.Xaml;

namespace MediaCreationTool;

public partial class App : Application
{
    Window? window;
    static readonly string CrashLog = Path.Combine(Path.GetTempPath(), "MediaCreationTool-crash.txt");

    public App()
    {
        InitializeComponent();
        UnhandledException += (_, e) => File.AppendAllText(CrashLog, $"{DateTime.Now}: {e.Exception}\n\n");
    }

    protected override void OnLaunched(LaunchActivatedEventArgs args)
    {
        try
        {
            Lang.Load();
            window = new MainWindow();
            window.Activate();
        }
        catch (Exception e)
        {
            File.AppendAllText(CrashLog, $"{DateTime.Now}: {e}\n\n");
            throw;
        }
    }
}
