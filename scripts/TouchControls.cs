// Read only the foreground application's visible, named buttons on one display.
using System;
using System.Text;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Windows.Automation;

[assembly: System.Reflection.AssemblyProduct("Aethora")]
[assembly: System.Reflection.AssemblyFileVersion("3.0.0.0")]
[assembly: System.Reflection.AssemblyInformationalVersion("3.0.0")]

class TouchControls {
    [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] static extern bool SetProcessDPIAware();

    // INetworkListManager.GetNetworks(NLM_ENUM_NETWORK_CONNECTED).
    // Only private and domain-authenticated networks allow desktop input.
    static int NetworkPolicy() {
        try {
            var cls = Type.GetTypeFromCLSID(new Guid("DCB00C01-570F-4A9B-8D69-199FDBA5723B"));
            dynamic manager = Activator.CreateInstance(cls);
            bool found = false;
            foreach (dynamic network in manager.GetNetworks(1)) {
                int category = (int)network.GetCategory();
                if (category == 0) return 2;
                if (category != 1 && category != 2) return 1;
                found = true;
            }
            return found ? 0 : 1;
        } catch { return 1; }
    }

    static int Main(string[] args) {
        if (args.Length == 1 && args[0] == "--network") return NetworkPolicy();
        if (args.Length == 1 && args[0] == "--check") return ControlType.Button == null ? 1 : 0;
        if (args.Length != 4) return 1;
        try {
            SetProcessDPIAware();
            var hwnd = GetForegroundWindow();
            if (hwnd == IntPtr.Zero) return 0;
            var window = AutomationElement.FromHandle(hwnd);
            var app = Process.GetProcessById(window.Current.ProcessId).ProcessName;
            int left = int.Parse(args[0]), top = int.Parse(args[1]);
            int width = int.Parse(args[2]), height = int.Parse(args[3]);
            var buttons = window.FindAll(TreeScope.Descendants, new PropertyCondition(
                AutomationElement.ControlTypeProperty, ControlType.Button));
            int count = 0;
            foreach (AutomationElement button in buttons) {
                if (GetForegroundWindow() != hwnd) return 2;
                var b = button.Current;
                if (b.IsOffscreen || b.IsPassword || !b.IsEnabled || b.ProcessId != window.Current.ProcessId) continue;
                var name = (b.Name ?? "").Trim();
                if (name.Length < 1 || name.Length > 55) continue;
                var box = b.BoundingRectangle;
                if (box.IsEmpty || box.Width < 4 || box.Height < 4) continue;
                int x = (int)(box.Left + box.Width/2), y = (int)(box.Top + box.Height/2);
                if (x < left || y < top || x >= left+width || y >= top+height) continue;
                var hit = AutomationElement.FromPoint(new System.Windows.Point(x,y));
                if (hit == null || !Automation.Compare(button, hit)) continue;
                Console.WriteLine("{0}|{1}|{2}|{3}|{4}|{5}", hwnd, String.Join(".", button.GetRuntimeId()), x, y,
                    Convert.ToBase64String(Encoding.UTF8.GetBytes(name)), Convert.ToBase64String(Encoding.UTF8.GetBytes(app)));
                if (++count >= 16) break;
            }
            return GetForegroundWindow() == hwnd ? 0 : 2;
        } catch (Exception) { return 2; }
    }
}
