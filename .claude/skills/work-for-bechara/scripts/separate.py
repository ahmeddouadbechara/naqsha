#!/usr/bin/env python3
"""separate.py AUDIO_OR_VIDEO OUT_PREFIX  ->  OUT_vocals.wav (الكلام) و OUT_music.wav (الموسيقى والمؤثرات)"""
import sys,os,subprocess,numpy as np
C=os.environ.get('WFB_CACHE',os.path.expanduser('~/.cache/work-for-bechara'));M=C+'/uvr.onnx'
try:import sherpa_onnx as so
except ImportError:subprocess.run([sys.executable,'-m','pip','install','-q','sherpa-onnx'],check=True);import sherpa_onnx as so
import soundfile as sf
if not os.path.exists(M):
    subprocess.run(['curl','-sfL','-o',M+'.tmp','https://github.com/k2-fsa/sherpa-onnx/releases/download/source-separation-models/UVR-MDX-NET-Inst_HQ_3.onnx'],check=True);os.rename(M+'.tmp',M)
i,o=sys.argv[1:3];subprocess.run(['ffmpeg','-v','error','-y','-i',i,'-ar','44100','-ac','2',o+'_mix.wav'],check=True)
s=so.OfflineSourceSeparation(so.OfflineSourceSeparationConfig(model=so.OfflineSourceSeparationModelConfig(uvr=so.OfflineSourceSeparationUvrModelConfig(model=M),num_threads=os.cpu_count() or 2)))
y,sr=sf.read(o+'_mix.wav',dtype='float32',always_2d=True);r=s.process(sample_rate=sr,samples=np.ascontiguousarray(y.T))
for n,t in zip(('vocals','music'),(r.stems[1],r.stems[0])):sf.write(f'{o}_{n}.wav',np.array(t.data).T,r.sample_rate)   # المخرج الأول في هذا النموذج = الموسيقى (تأكدنا بالطيف)
os.remove(o+'_mix.wav');print(o+'_vocals.wav',o+'_music.wav')
