"""Frequency levels of what this PC plays. Spectrum.exe listens, and nothing is saved."""
import binascii, os, subprocess, sys, threading, time
from collections import deque
from pathlib import Path
from band import FIELDS

EXE=Path(sys.executable).parent.parent/"Spectrum.exe" if getattr(sys,"frozen",False) else Path(__file__).parent.parent/"dist/Nadi/Spectrum.exe"
class Spectrum:
    def __init__(self):
        self.proc=None;self.reading=None;self.next_try=0;self.sound=deque(maxlen=60);self.voice=self.lead=self.band=None
    def stop(self):
        proc,self.proc=self.proc,None
        if proc is not None and proc.poll() is None:
            try:proc.terminate()
            except OSError:pass
        self.reading=None
    def _read(self,proc):
        with proc.stdout as pipe:
            for line in pipe:
                if proc is not self.proc:break
                if line[:1]==b'a': # For words.py
                    try:self.sound.append((time.monotonic(),binascii.a2b_base64(line[1:])))
                    except ValueError:pass
                    continue
                try:values=list(map(int,line.split(b',')))
                except ValueError:continue
                if len(values)==27+FIELDS and all(0<=v<=255 for v in values[:24]):
                    self.voice=(time.monotonic(),values[24]) # For voice.py, every report once.
                    self.lead=(self.voice[0],*values[24:27]) # The voice, the leading tone and how clear it is, for moments.py.
                    self.band=(self.voice[0],values[27:]) # The instruments, for band.py.
                    self.reading=(proc,self.voice[0],values[:24])
    def start(self):
        self.proc=subprocess.Popen([str(EXE),'all',str(os.getpid())],
            stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,stdin=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
        threading.Thread(target=self._read,args=(self.proc,),daemon=True).start()
    def levels(self,now):
        """24 levels, or [] when nothing was heard lately."""
        if self.proc is None or self.proc.poll() is not None:
            self.stop()
            if now>=self.next_try:
                self.next_try=now+5
                try:self.start()
                except OSError:pass
        r=self.reading
        return r[2] if r and r[0] is self.proc and now-r[1]<.35 else []
