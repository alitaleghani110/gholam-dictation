"""Portable local TinyASR engine reused from the Windows edition."""
from pathlib import Path
import math, json, os, queue, shutil, subprocess, threading, base64, wave
ROOT=Path(__file__).resolve().parents[1]
CLI=ROOT/"bin/tinyasr/transcribe.cjs"
WARM_CLI=ROOT/"bin/tinyasr/transcribe-warm.cjs"
STREAM_CLI=ROOT/"bin/tinyasr/transcribe-stream.cjs"

def node_path():
    custom=os.environ.get("GHOLAM_NODE")
    if custom and Path(custom).is_file():
        return custom
    p=shutil.which("node")
    if p: return p
    raise RuntimeError("Install Node.js 24 and ensure node is on PATH.")

def recognize(path,lang):
    r=subprocess.run([node_path(),str(CLI),lang,str(path)],
                     stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=240)
    if r.returncode:
        raise RuntimeError(r.stderr.decode("utf-8",errors="replace")[-600:])
    j=json.loads(r.stdout.decode("utf-8"))
    if not isinstance(j.get("text"),str):
        raise RuntimeError("Invalid transcription result.")
    return j["text"].strip()

class WarmRecognizer:
    """Preload one pinned model during recording, use it for that recording only."""
    def __init__(self,lang):
        self.proc=subprocess.Popen([node_path(),str(WARM_CLI),"--warm",lang],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    def close(self):
        if self.proc.poll() is None:
            try:self.proc.terminate()
            except OSError:pass
        try:self.proc.wait(timeout=1)
        except subprocess.TimeoutExpired:
            self.proc.kill();self.proc.wait(timeout=2)
    def transcribe(self,path,lang):
        try:
            request=(json.dumps({"file":str(path)})+"\n").encode("utf-8")
            out,err=self.proc.communicate(request,timeout=240)
            lines=[json.loads(line) for line in out.decode("utf-8").splitlines() if line.strip()]
            if self.proc.returncode or len(lines)<2 or lines[0].get("ready") is not True or not isinstance(lines[-1].get("text"),str):
                raise RuntimeError("Warm engine unavailable")
            return lines[-1]["text"].strip()
        except (OSError,ValueError,RuntimeError,subprocess.TimeoutExpired):
            self.close()
            # Cold fallback, at most once; no remote service.
            return recognize(path,lang)

class StreamRecognizer:
    """One local file session with the same 80,000-sample chunks as the offline API."""
    CHUNK_BYTES=160000
    def __init__(self,lang):
        self.proc=subprocess.Popen([node_path(),str(STREAM_CLI),"--stream",lang],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
        self.audio=queue.SimpleQueue();self.failed=False;self.finished=False;self.closed=False
        self.lines=[];self.reader=threading.Thread(target=lambda:self.lines.extend(self.proc.stdout.readlines()),daemon=True);self.reader.start()
        self.writer=threading.Thread(target=self._write,daemon=True);self.writer.start()
    def feed(self,data):
        if not self.closed and not self.failed:self.audio.put(data)
    def _send(self,value):
        self.proc.stdin.write((json.dumps(value,separators=(",",":"))+"\n").encode("ascii"));self.proc.stdin.flush()
    def _write(self):
        buf=bytearray()
        try:
            while True:
                data=self.audio.get()
                if data is None:break
                buf.extend(data)
                while len(buf)>=self.CHUNK_BYTES:
                    ch=bytes(buf[:self.CHUNK_BYTES]);del buf[:self.CHUNK_BYTES]
                    self._send({"chunk":base64.b64encode(ch).decode("ascii")})
            if not self.closed:
                if buf:self._send({"chunk":base64.b64encode(buf).decode("ascii")})
                self._send({"finish":True});self.proc.stdin.close()
        except (OSError,ValueError):
            self.failed=True
    def finish_result(self):
        if self.finished:raise RuntimeError("Stream already finished")
        self.finished=True;self.audio.put(None)
        try:
            self.writer.join(timeout=240)
            if self.writer.is_alive() or self.failed:raise RuntimeError("Local stream failed")
            self.proc.wait(timeout=240);self.reader.join(2)
            lines=[json.loads(line.decode("utf-8")) for line in self.lines if line.strip()]
            if self.proc.returncode or len(lines)<2 or lines[0].get("ready") is not True or not isinstance(lines[-1].get("text"),str):raise RuntimeError("Local stream result invalid")
            return lines[-1]["text"].strip()
        finally:self.close()
    def close(self):
        if self.closed:return
        self.closed=True;self.audio.put(None)
        if self.proc.poll() is None:
            try:self.proc.terminate()
            except OSError:pass
        try:self.proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            self.proc.kill();self.proc.wait(timeout=2)
        # The writer is daemonized and never blocks the audio callback.

def write_audio(path, chunks, rate):
    raw=b"".join(chunks)
    if not raw: raise RuntimeError("No audio was captured.")
    if rate!=16000:
        import numpy as np
        from scipy.signal import resample_poly
        g=math.gcd(rate,16000)
        data=np.frombuffer(raw,dtype="<i2").astype(np.float32)
        data=resample_poly(data,16000//g,rate//g)
        raw=np.clip(np.rint(data),-32768,32767).astype("<i2").tobytes()
    with wave.open(str(path),"wb") as w:
        w.setparams((1,2,16000,0,"NONE","not compressed"))
        w.writeframes(raw)

