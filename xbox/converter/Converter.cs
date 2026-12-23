// EQOA-X 0.15.1 | Windows offline disc converter
using System;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Markup;
using System.Windows.Media;
using System.Windows.Threading;
using Microsoft.Win32;
using FolderBrowser = System.Windows.Forms.FolderBrowserDialog;

[assembly: AssemblyTitle("EQOA-X Disc Converter")]
[assembly: AssemblyProduct("EQOA-X")]
[assembly: AssemblyVersion("0.15.1.0")]
[assembly: AssemblyFileVersion("0.15.1.0")]

namespace Frontiers {
    static class Package {
        public static Stream Data(string name) {
            return Assembly.GetExecutingAssembly().GetManifestResourceStream(name);
        }

        public static string NewLog() {
            string dir = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                                      "EQOA-X", "Converter");
            Directory.CreateDirectory(dir);
            return Path.Combine(dir, DateTime.Now.ToString("yyyyMMdd-HHmmss-fff") + ".log");
        }

        public static void Unpack(string target, bool notices) {
            using (var stream = Data("kit.zip"))
            using (var reader = new StreamReader(Data("digest")))
            using (var sha = SHA256.Create()) {
                string sum = BitConverter.ToString(sha.ComputeHash(stream)).Replace("-", "").ToLowerInvariant();
                if (sum != reader.ReadToEnd().Trim())
                    throw new InvalidDataException("Damaged converter. Download a fresh copy.");
                stream.Position = 0;
                if (Directory.Exists(target) || File.Exists(target))
                    throw new IOException("Choose a new folder. " + target + " already exists.");
                Directory.CreateDirectory(target);
                string root = Path.GetFullPath(target).TrimEnd('\\') + "\\";
                using (var zip = new ZipArchive(stream, ZipArchiveMode.Read)) {
                    foreach (var entry in zip.Entries) {
                        string name = entry.FullName;
                        if (notices) {
                            if (!name.StartsWith("notices/",StringComparison.Ordinal)) continue;
                            name = name.Substring("notices/".Length);
                        }
                        string output = Path.GetFullPath(Path.Combine(root, name));
                        if (!output.StartsWith(root,StringComparison.OrdinalIgnoreCase))
                            throw new InvalidDataException("Invalid resource path.");
                        Directory.CreateDirectory(Path.GetDirectoryName(output));
                        using (var f = new FileStream(output, FileMode.CreateNew, FileAccess.Write, FileShare.None))
                        using (var input = entry.Open()) input.CopyTo(f);
                    }
                }
            }
        }

        static ProcessStartInfo Worker(string temp, string iso, string output) {
            string runtime = Path.Combine(temp, "runtime");
            var p = new ProcessStartInfo(Path.Combine(runtime, "python.exe")) {
                WorkingDirectory = temp,
                Arguments = "-B -u xbox/offline.py \"" + iso + "\" \"" + output + "\"",
                UseShellExecute = false, CreateNoWindow = true, RedirectStandardError = true,
                RedirectStandardOutput = true, StandardOutputEncoding = Encoding.UTF8,
                StandardErrorEncoding = Encoding.UTF8
            };
            // Give child tools only the bundled programs and Windows runtime.
            var env = p.EnvironmentVariables;
            env.Clear();
            string system = Environment.GetFolderPath(Environment.SpecialFolder.System);
            string windows = Environment.GetFolderPath(Environment.SpecialFolder.Windows);
            env["SystemRoot"] = env["WINDIR"] = windows;
            env["COMSPEC"] = Path.Combine(system,"cmd.exe");
            env["PATH"] = Path.Combine(temp,"toolchain","bin") + ";" + system + ";" + windows;
            env["TEMP"] = env["TMP"] = temp;
            env["PYTHONHOME"] = runtime;
            env["PYTHONNOUSERSITE"] = env["PYTHONDONTWRITEBYTECODE"] = env["PYTHONUTF8"] = "1";
            env["PYTHONIOENCODING"] = "utf-8";
            return p;
        }

        static void Space(string folder, long gib) {
            string drive = Path.GetPathRoot(folder);
            if (drive.StartsWith(@"\\")) return;
            if (new DriveInfo(drive).AvailableFreeSpace < gib * (1L << 30))
                throw new IOException("Allow at least " + gib + " GiB of free space on " + drive);
        }

        public static void CheckImage(string iso) {
            if (!File.Exists(iso) || new FileInfo(iso).Length != 3056369664L)
                throw new IOException("Select the uncompressed North American Frontiers PS2 ISO (version 1.02).");
        }

        public static void Run(string iso, string output, string logfile, Action<string> progress) {
            using (var stream = new FileStream(logfile,FileMode.CreateNew,FileAccess.Write,FileShare.Read))
            using (var log = new StreamWriter(stream, new UTF8Encoding(false))) {
                log.AutoFlush = true;
                string parent = Path.GetFullPath(Path.GetTempPath());
                string temp = Path.Combine(parent,"EQX-" + Path.GetRandomFileName());
                bool created = false;
                try {
                    log.WriteLine("EQOA-X Converter 0.15.1   " + DateTime.Now.ToString("s"));
                    iso = Path.GetFullPath(iso);
                    output = Path.GetFullPath(output).TrimEnd('\\');
                    CheckImage(iso);
                    if (output.Length < 4 || Directory.Exists(output) || File.Exists(output))
                        throw new IOException("Destination already exists. Choose a different location.");
                    bool shared = String.Equals(Path.GetPathRoot(output),Path.GetPathRoot(temp),
                                                StringComparison.OrdinalIgnoreCase);
                    Space(temp, shared ? 12 : 9);
                    if (!shared) Space(output,3);
                    progress("Unpacking offline tools");
                    if (Directory.Exists(temp) || File.Exists(temp)) throw new IOException("Temporary folder is occupied.");
                    created = true;
                    Unpack(temp,false);
                    string error = null;
                    using (var process = new Process()) {
                        process.StartInfo = Worker(temp,iso,output);
                        DataReceivedEventHandler receive = delegate(object sender,DataReceivedEventArgs e) {
                            if (String.IsNullOrWhiteSpace(e.Data)) return;
                            lock (log) {
                                log.WriteLine(e.Data);
                                if (e.Data.Contains("Unsupported disc image"))
                                    error = "Disc verification failed. Check that you have an unmodified SLUS_207.44 v1.02 image.";
                                progress(e.Data);
                            }
                        };
                        process.OutputDataReceived += receive;
                        process.ErrorDataReceived += receive;
                        if (!process.Start()) throw new IOException("Could not start conversion.");
                        process.BeginOutputReadLine();
                        process.BeginErrorReadLine();
                        process.WaitForExit();
                        if (process.ExitCode != 0)
                            throw new IOException(error ?? "Conversion stopped. View the log for details.");
                    }
                    if (!File.Exists(Path.Combine(output,"EQOA","default.xbe")) ||
                        !File.Exists(Path.Combine(output,"EQOA","client.xbe")) ||
                        !File.Exists(Path.Combine(output,"SHA256SUMS.txt")))
                        throw new IOException("Output verification did not complete.");
                    log.WriteLine("Ready: " + Path.Combine(output,"EQOA"));
                } catch (Exception ex) {
                    log.WriteLine(ex);
                    throw;
                } finally {
                    if (created && Directory.Exists(temp) &&
                            Directory.GetParent(temp).FullName.TrimEnd('\\') == parent.TrimEnd('\\') &&
                            (File.GetAttributes(temp) & FileAttributes.ReparsePoint) == 0) {
                        try { Directory.Delete(temp,true); }
                        catch (Exception e) { log.WriteLine("Temporary files remain at " + temp + "  " + e.Message); }
                    }
                }
            }
        }
    }

    sealed class Converter {
        readonly Window window;
        readonly TextBlock step, status, detail;
        readonly TextBox disc, destination;
        readonly Button chooseDisc, browse, convert, notices, log;
        readonly ProgressBar bar;
        readonly Stopwatch elapsed = new Stopwatch();
        readonly DispatcherTimer timer = new DispatcherTimer { Interval = TimeSpan.FromSeconds(1) };
        readonly Brush failure = new SolidColorBrush(Color.FromRgb(0xA1,0x2B,0x19));
        string iso, folder, logFile;
        int stage;
        bool working, finished;
        string OutputPath { get { return Path.Combine(folder,"XboxBuild"); } }
        T Resolve<T>(string name) where T : class {
            return (T)window.FindName(name);
        }

        Converter(string initial) {
            using (var xaml = Package.Data("Main.xaml")) window = (Window)XamlReader.Load(xaml);
            step = Resolve<TextBlock>("Step");
            status = Resolve<TextBlock>("Status");
            detail = Resolve<TextBlock>("Detail");
            disc = Resolve<TextBox>("Disc");
            destination = Resolve<TextBox>("Destination");
            chooseDisc = Resolve<Button>("ChooseDisc");
            browse = Resolve<Button>("ChooseFolder");
            convert = Resolve<Button>("Convert");
            notices = Resolve<Button>("Notices");
            log = Resolve<Button>("Log");
            bar = Resolve<ProgressBar>("Bar");
            timer.Tick += delegate { UpdateTime(); };

            folder = Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments);
            if (String.IsNullOrEmpty(folder)) folder = Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
            BindPath(disc,delegate { return iso; });
            BindPath(destination,delegate { return OutputPath; });
            SetFolder(folder);
            chooseDisc.Click += delegate {
                var picker = new OpenFileDialog { Title="Choose your Frontiers PS2 image", Filter="Disc images (*.iso)|*.iso|All files (*.*)|*.*" };
                if (picker.ShowDialog(window) == true) SetDisc(picker.FileName);
            };
            browse.Click += delegate {
                using (var picker = new FolderBrowser {
                    Description="Choose a folder. The converter will create XboxBuild inside it.", SelectedPath=folder
                }) {
                    if (picker.ShowDialog() == System.Windows.Forms.DialogResult.OK)
                        SetFolder(picker.SelectedPath);
                }
            };
            notices.Click += ShowNotices;
            log.Click += delegate { Open(logFile); };
            convert.Click += Convert;
            window.PreviewDragOver += delegate(object sender, DragEventArgs e) {
                e.Effects = !working && e.Data.GetDataPresent(DataFormats.FileDrop) ? DragDropEffects.Copy : DragDropEffects.None;
                e.Handled = true;
            };
            window.PreviewDrop += delegate(object sender, DragEventArgs e) {
                if (working) return;
                var paths = e.Data.GetData(DataFormats.FileDrop) as string[];
                if (paths != null && paths.Length == 1) {
                    if (Directory.Exists(paths[0])) SetFolder(paths[0]);
                    else if (File.Exists(paths[0])) SetDisc(paths[0]);
                }
                e.Handled = true;
            };
            window.Closing += delegate(object sender, System.ComponentModel.CancelEventArgs e) {
                if (!working) return;
                e.Cancel = true;
                MessageBox.Show(window,"Please wait for conversion to finish. You can minimize this window.",
                                window.Title,MessageBoxButton.OK,MessageBoxImage.Information);
            };
            if (initial != null) SetDisc(initial);
        }

        void Open(string path) {
            try { Process.Start(new ProcessStartInfo(path) {UseShellExecute=true}); }
            catch (Exception e) { MessageBox.Show(window,e.Message,window.Title); }
        }

        async void ShowNotices(object sender, RoutedEventArgs e) {
            string dir;
            using (var picker = new FolderBrowser {Description="Save a copy of the license notices here."}) {
                if (picker.ShowDialog() != System.Windows.Forms.DialogResult.OK) return;
                dir = Path.Combine(picker.SelectedPath,"EQOA-X Notices");
            }
            notices.IsEnabled = false;
            try {
                await Task.Run(delegate { Package.Unpack(dir,true); });
                Open(dir);
            } catch (Exception ex) { MessageBox.Show(window,ex.Message,window.Title); }
            finally { notices.IsEnabled = true; }
        }

        // Compact only the display. Focusing the field reveals the whole
        // path for copying. Conversion always uses iso and OutputPath.
        static void BindPath(TextBox field, Func<string> source) {
            field.SizeChanged += delegate { ShowPath(field,source()); };
            field.LostKeyboardFocus += delegate { ShowPath(field,source()); };
            field.GotKeyboardFocus += delegate { field.Text = source(); field.SelectAll(); };
        }

        static void ShowPath(TextBox field,string path) {
            if (path == null) return;
            field.ToolTip = path;
            if (field.IsKeyboardFocused) { field.Text = path; return; }
            var sample = new TextBlock { FontFamily=field.FontFamily, FontSize=field.FontSize };
            string root = Path.GetPathRoot(path);
            string label = path;
            int cut = root.Length;
            while (field.ActualWidth > 0) {
                sample.Text = label;
                sample.Measure(new Size(Double.PositiveInfinity,Double.PositiveInfinity));
                if (sample.DesiredSize.Width <= field.ActualWidth-20) break;
                cut = path.IndexOf('\\',cut);
                if (cut < 0) { label = Path.GetFileName(path); break; }
                label = Path.Combine(root,"…") + path.Substring(cut++);
            }
            field.Text = label;
        }

        void SetDisc(string file) {
            iso = Path.GetFullPath(file);
            ShowPath(disc,iso);
            Reset();
        }

        void SetFolder(string parent) {
            folder = parent;
            ShowPath(destination,OutputPath);
            Reset();
        }

        void UpdateTime() {
            step.Text = (stage == 0 ? "" : "Step " + stage + " of 8     ") +
                        elapsed.Elapsed.ToString(@"hh\:mm\:ss");
        }

        void Update(string title,string info,int progress,bool error=false) {
            if (error) status.Foreground = failure;
            else status.ClearValue(TextBlock.ForegroundProperty);
            status.Text = title;
            status.ToolTip = title;
            detail.Text = info;
            detail.ToolTip = info;
            if (working) UpdateTime();
            else step.Text = "";
            bar.Value = progress;
        }

        void Reset() {
            finished = false;
            convert.Content = "Convert";
            convert.IsEnabled = false;
            if (iso != null) {
                try { Package.CheckImage(iso); }
                catch (Exception ex) {
                    Update("Check the disc image",ex.Message,0,true);
                    return;
                }
            }
            if (Directory.Exists(OutputPath) || File.Exists(OutputPath)) {
                Update("Choose another output folder","XboxBuild already exists in this location. Choose a different parent folder.",0,true);
            } else if (iso != null) {
                convert.IsEnabled = true;
                Update("Ready to convert","The converter will verify the ISO before extracting any files.",0);
            } else Update("Waiting for a disc image","Conversion runs offline and leaves the original ISO untouched.",0);
        }

        void Report(string line) {
            if (!working) return;
            Match m = Regex.Match(line, @"^\[([1-8])/8\] (.+)");
            if (m.Success) {
                stage = Int32.Parse(m.Groups[1].Value);
                Update(m.Groups[2].Value,"You can minimize this window while conversion runs.",
                       new int[]{0,4,12,19,24,74,80,90,94}[stage]);
            } else if (line.StartsWith("Converting game data (")) {
                string[] ids = {"interface","rings","actors","disc","atlas","flora"};
                string[] desc = {"Interface and labels","Targeting rings","Characters and clothing",
                                 "Terrain and scenery","World maps","Foliage"};
                for (int i=0;i<ids.Length;i++) if (line.Contains("(" + ids[i] + ")"))
                    Update(status.Text,desc[i],new int[]{25,27,29,34,47,61}[i]);
            } else if (line.StartsWith("DATA") && line.Length > 5) {
                string[] zones = {"TUNARIA","RATHE","ODUS","LAVASTM","PLANESKY","SECRETS"};
                string[] names = {"Tunaria","Rathe","Odus","Lavastorm","Plane of Sky","Secrets"};
                for (int i=0;i<zones.Length;i++) if (line.Contains("/"+zones[i])) {
                    string prefix = detail.Text.Split('·')[0].Trim();
                    Update(status.Text,prefix + "   ·   " + names[i],(int)bar.Value);
                }
            }
        }

        async void Convert(object sender, RoutedEventArgs e) {
            if (working) return;
            string output = OutputPath;
            if (finished) {
                Open(Path.Combine(output,"EQOA"));
                return;
            }
            working = true;
            chooseDisc.IsEnabled = browse.IsEnabled = convert.IsEnabled = false;
            stage = 0;
            elapsed.Restart();
            timer.Start();
            convert.Content = "Converting…";
            Update("Preparing offline tools","Checking and unpacking the converter files.",1);
            try {
                logFile = Package.NewLog();
                log.IsEnabled = true;
                await Task.Run(delegate {
                    Package.Run(iso,output,logFile,delegate(string line) {
                        window.Dispatcher.BeginInvoke(new Action(delegate { Report(line); }));
                    });
                });
                finished = true;
                stage = 0;
                Update("All 317 Xbox files verified","Copy the entire EQOA folder to your Xbox and launch default.xbe.",100);
            } catch (Exception ex) {
                Update("Conversion stopped",ex.Message,0,true);
                log.IsEnabled = File.Exists(logFile);
            } finally {
                timer.Stop();
                elapsed.Stop();
                working = false;
                chooseDisc.IsEnabled = browse.IsEnabled = convert.IsEnabled = true;
                convert.Content = finished ? "Open folder" : "Try again";
            }
        }

        [STAThread]
        static int Main(string[] args) {
            bool gui = args.Length == 0 || (args.Length == 1 && !args[0].StartsWith("--"));
            try {
                if (gui) {
                    var app = new Application();
                    var ui = new Converter(args.Length == 0 ? null : args[0]);
                    return app.Run(ui.window);
                }
                if (args.Length == 2 && args[0]=="--notices") {
                    Package.Unpack(Path.GetFullPath(args[1]),true);
                    return 0;
                }
                string iso=null, output=null, log=null;
                for (int i=0;i<args.Length;i+=2) {
                    if (i+1>=args.Length) return 2;
                    switch (args[i]) {
                        case "--iso": iso=args[i+1]; break;
                        case "--output": output=args[i+1]; break;
                        case "--log": log=args[i+1]; break;
                        default: return 2;
                    }
                }
                if (iso==null || output==null) return 2;
                Package.Run(iso,output,log ?? Package.NewLog(),delegate(string line){});
                return 0;
            } catch (Exception ex) {
                if (gui) MessageBox.Show(ex.Message,"EQOA-X",MessageBoxButton.OK,MessageBoxImage.Error);
                return 1;
            }
        }
    }
}
