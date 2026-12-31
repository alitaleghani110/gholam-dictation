using System;
using System.Windows.Automation;
class FocusProbeWarm {
    static string Probe() {
        try {
            var e=AutomationElement.FocusedElement;
            if(e==null) return "DENY";
            var c=e.Current;
            if(!c.IsEnabled || c.IsPassword || !c.HasKeyboardFocus) return "DENY";
            var type=c.ControlType;
            bool editable=type==ControlType.Edit; object o;
            if(e.TryGetCurrentPattern(ValuePattern.Pattern,out o)){
                var v=(ValuePattern)o;
                if(v.Current.IsReadOnly) return "DENY";
                editable=editable||type==ControlType.Document;
            } else if(type==ControlType.Document && e.TryGetCurrentPattern(TextPattern.Pattern,out o)){
                var readOnly=((TextPattern)o).DocumentRange.GetAttributeValue(TextPattern.IsReadOnlyAttribute);
                editable=readOnly is bool && !(bool)readOnly;
            }
            if(!editable) return "DENY";
            var rt=e.GetRuntimeId();
            if(rt==null || rt.Length==0) return "DENY";
            return c.ProcessId+"|"+type.Id+"|"+String.Join(",",rt);
        }catch { return "DENY"; }
    }
    [STAThread] static int Main(string[] args) {
        if(args.Length>0 && args[0]=="--server"){
            string line;while((line=Console.ReadLine())!=null){
                if(line=="quit")break;
                Console.WriteLine(line=="ping"?"PONG":line=="probe"?Probe():"DENY");Console.Out.Flush();
            }
            return 0;
        }
        var result=Probe();Console.WriteLine(result);return result=="DENY"?3:0;
    }
}