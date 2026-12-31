"""Synthetic GUI sanity check, never captures audio or touches user state."""
import queue,tempfile,tkinter as tk
from pathlib import Path
from progress_view import atomic_json,now
def run_gui_test(App):
    with tempfile.TemporaryDirectory(prefix="gholam-ui-test-") as tmp:
        base=Path(tmp);state=base/"progress";config=base/"config";state.mkdir(mode=0o700);config.mkdir(mode=0o700)
        atomic_json(state/"demo.json",dict(version=1,id="demo",title="نمونه",title_i18n={"en":"Sample","fa":"نمونه"},status="running",percent=33,action="آزمون",action_i18n={"en":"Testing"},updated=now(),logs=[dict(at=now(),text="آزمون",text_i18n={"en":"Test"},source_language="fa")],source_language="fa"))
        atomic_json(state/"done.json",dict(version=1,id="done",title="Completed",status="complete",percent=100,updated=now(),logs=[]))
        root=tk.Tk();a=App(root,queue.Queue(),state,config,test=True)
        try:
            root.update()
            assert a.progress.active_archive()[0][0]["id"]=="demo"
            assert a.progress.active_archive()[1][0]["id"]=="done"
            a.toggle_section("dictation");root.update();assert not a.dict_frame.winfo_ismapped()
            a.toggle_section("progress");root.update();assert not a.progress.frame.winfo_ismapped()
            a.toggle_help();root.update();assert a.help.frame.winfo_ismapped() and not a.main.winfo_ismapped()
            a.help.set_language("en");assert "Linux" in a.help.text.get("1.0","end")
            a.toggle_help();root.update();assert a.main.winfo_ismapped() and not a.dict_frame.winfo_ismapped()
            a.toggle_section("dictation");a.toggle_section("progress");root.update()
            before=a.progress.lang;a.progress.switch_language();root.update();assert before!=a.progress.lang
            a.progress.toggle_archive();root.update();assert a.progress.archive_open
            r=a.progress.reset_all(confirmed=True);assert {v["project_id"] for v in r}=={"demo"}
            assert a.progress.reset_all(confirmed=True)[0]["request_id"]==r[0]["request_id"]
            a.transcript.insert("1.0","Synthetic transcript");a.copy();root.update();assert root.clipboard_get()=="Synthetic transcript"
            a.root.geometry("400x300");root.update();assert a.root.winfo_height()==300
            assert a.canvas.bbox("all")
            print("LINUX_GUI_TEST_PASS sections=true help=true bilingual=true archive=true reset=true copy=true resize=true")
        finally:a.exit()
