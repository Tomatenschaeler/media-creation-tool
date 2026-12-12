using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Windows.Foundation;

namespace MediaCreationTool;

/// <summary>Wraps children into rows. With ColumnWidth > 0: equal, stretched columns (as many of at least ColumnWidth
/// as fit), all items of a row as tall as the tallest. Otherwise each child keeps its own width and wraps when the row is full.</summary>
public sealed class FlowPanel : Panel
{
    public double ColumnWidth { get; set; }
    public double Spacing { get; set; } = 12;

    protected override Size MeasureOverride(Size available) => Layout(available, false);

    protected override Size ArrangeOverride(Size final)
    {
        Layout(final, true);
        return final;  // returning less would make the framework center the panel in its slot
    }

    Size Layout(Size size, bool place)
    {
        var cols = ColumnWidth > 0 && !double.IsInfinity(size.Width)
            ? Math.Max(1, (int)((size.Width + Spacing) / (ColumnWidth + Spacing))) : 0;
        var colW = cols > 0 ? (size.Width - Spacing * (cols - 1)) / cols : double.PositiveInfinity;
        // first pass: rows of (child, x, width); second pass: place each row at its tallest child's height
        var rows = new List<List<(UIElement C, double X, double W)>> { new() };
        double x = 0, maxW = 0;
        foreach (var c in Children)
        {
            if (c.Visibility == Visibility.Collapsed) continue;
            if (!place) c.Measure(new Size(colW, double.PositiveInfinity));
            var w = cols > 0 ? colW : c.DesiredSize.Width;
            var row = rows[^1];
            if (row.Count > 0 && (cols > 0 ? row.Count == cols : x + w > size.Width))
            {
                rows.Add(row = new()); x = 0;
            }
            row.Add((c, x, w));
            x += w + Spacing; maxW = Math.Max(maxW, x - Spacing);
        }
        double y = 0;
        foreach (var row in rows.Where(r => r.Count > 0))
        {
            var h = row.Max(i => i.C.DesiredSize.Height);
            if (place) foreach (var (c, cx, w) in row) c.Arrange(new Rect(cx, y, w, cols > 0 ? h : c.DesiredSize.Height));
            y += h + Spacing;
        }
        return new Size(cols > 0 ? size.Width : maxW, Math.Max(0, y - Spacing));
    }
}
