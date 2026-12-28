using System;
using System.IO;
using System.Text;

internal sealed class ThemeStore
{
    private readonly string folder;
    private readonly string file;
    public ThemeStore(string directory)
    {
        folder=directory;
        file=Path.Combine(folder,"theme.txt");
    }
    public static bool Valid(string value)
    {
        return value=="A" || value=="B" || value=="C";
    }
    public string Read()
    {
        try
        {
            if (File.Exists(file) && new FileInfo(file).Length <= 16) {
                string value=File.ReadAllText(file).Trim();
                if (Valid(value)) return value;
            }
        }
        catch(IOException) {}
        catch(UnauthorizedAccessException) {}
        return "B";
    }
    public void Write(string value)
    {
        if(!Valid(value)) throw new ArgumentException("Unknown theme.");
        Directory.CreateDirectory(folder);
        string temp=Path.Combine(folder,Guid.NewGuid().ToString("N")+".tmp");
        try
        {
            File.WriteAllText(temp,value,Encoding.ASCII);
            if(File.Exists(file)) File.Replace(temp,file,null);
            else File.Move(temp,file);
        }
        finally { if(File.Exists(temp)) File.Delete(temp); }
    }
    public string Apply(string html)
    {
        return html.Replace("data-theme=\"B\"","data-theme=\""+Read()+"\"");
    }
}
