import numpy as np, scipy.signal as s,scipy.io.wavfile as w,scipy.ndimage as nd,pyloudnorm as py
sr=48000
M=py.Meter(sr)
def read(f):
 rate,x=w.read(f)
 if rate!=sr or x.ndim!=1 or x.dtype!=np.int16:
  raise ValueError("Expected 48 kHz mono PCM16 WAV")
 return x.astype(float)/32768
def db(g):return 10**(g/20)
def level(x,ms):return 10*np.log10(np.maximum(1e-12,nd.uniform_filter1d(x*x,int(ms*48))))
def eq(x,f,q,g):
 a=db(g/2);t=2*np.pi*f/sr;b=np.sin(t)/(2*q);c=-2*np.cos(t)
 return s.lfilter([1+b*a,c,1-b*a],[1+b/a,c,1-b/a],x)
def norm(x,target):
 loud=M.integrated_loudness(x)
 if not np.isfinite(loud): raise ValueError("No measurable speech")
 y=x*db(target-loud)
 pk=nd.maximum_filter1d(abs(y),size=1201)
 y*=nd.uniform_filter1d(np.minimum(1,0.785/(pk+1e-9)),480)
 print(M.integrated_loudness(y),max(abs(y)))
 return y
def save(file,x):w.write(file,sr,np.int16(np.clip(x,-1,1)*32767))

import argparse
from pathlib import Path
p=argparse.ArgumentParser(description="B v1: original speech, locked timing")
p.add_argument("voice",type=Path)
p.add_argument("output",type=Path)
p.add_argument("--music",type=Path)
p.add_argument("--gain",type=float,default=.74)
p.add_argument("--fade",action="store_true",help="200 ms final fade when a tail is available")
args=p.parse_args()
if args.output.exists():p.error("Choose a new output path")
x=read(args.voice)
n=len(x)
if n<sr//2:p.error("Need at least half a second")
x=s.sosfilt(s.butter(2,78,fs=sr,btype='highpass',output='sos'),x)
for pars in [(125,1,0.9),(275,.9,-2.6),(490,1.3,-1.2),(1700,.85,1.6),(3250,.83,3.9),(8100,.75,2.2)]:x=eq(x,*pars)
h=s.sosfilt(s.butter(2,5000,fs=sr,btype='high',output='sos'),x)
x-=h*(1-db(-np.clip((level(h,15)+46)*.38,0,3.5)))
r=level(x,32)
g=-np.clip((-46-r)*.47,0,7)-np.clip((r+32)*.31,0,3.5)-np.clip((level(x,480)+34)*.28,-1.8,1.8)
x*=db(nd.uniform_filter1d(g,1440))
x=norm(x,-17.25)
if args.music:
 bed=read(args.music)[:n]
 x+=np.pad(bed,(0,n-len(bed)))*args.gain
y=norm(x,-17.3)
if args.fade:y[-9600:]*=np.linspace(1,0,9600)
save(args.output,y)
