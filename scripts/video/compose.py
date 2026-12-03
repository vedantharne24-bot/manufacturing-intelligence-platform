"""Joins recorded frames, narration and captions into an MP4. Run from var/video."""
import json
import re
import subprocess
import wave

T = json.load(open('timeline.json'))
N = dict(json.load(open('../../scripts/video/narration.json', encoding='utf8')))
D = json.load(open('dur.json'))
t0, end, F = T['scenes'][0]['start'], T['end'], T['frames']
first = max((i for i, t in enumerate(F) if t <= t0), default=0)
with open('list.txt', 'w') as f:
    for i in range(first, len(F)):
        a = t0 if i == first else F[i]
        b = F[i + 1] if i + 1 < len(F) else end
        f.write(f"file 'frames/{i}.jpg'\nduration {max(b - a, .001):.4f}\n")
    f.write(f"file 'frames/{len(F) - 1}.jpg'\n")
w = wave.open('wav/landing.wav')
sr, sw, ch = w.getframerate(), w.getsampwidth(), w.getnchannels()
pcm = bytearray(int((end - t0) * sr) * sw * ch)


def ts(s):
    return f"{int(s // 3600)}:{int(s % 3600 // 60):02d}:{s % 60:05.2f}"


SPELL = [('three D', '3D'), ('Argon two', 'Argon2'), ('H thirteen', 'H13'), ('R squared', 'R²'), ('M A E, M S E', 'MAE, MSE'), ('zero point nine three', '0.93'), ('zero point two five', '0.25')]
ev = []
for sc in T['scenes']:
    s = sc['start'] - t0 + .3
    x = wave.open(f"wav/{sc['id']}.wav")
    d = x.readframes(x.getnframes())
    o = int(s * sr) * sw * ch
    pcm[o:o + len(d)] = d
    text = N[sc['id']]
    for a, b in SPELL:
        text = text.replace(a, b)
    parts = re.split(r'(?<=[.!?])\s+', text)
    tot, c = sum(map(len, parts)), s
    for p in parts:
        e = c + D[sc['id']] * len(p) / tot
        ev.append(f"Dialogue: 0,{ts(c)},{ts(e)},S,,0,0,0,,{p}")
        c = e
with wave.open('voice.wav', 'wb') as o:
    o.setnchannels(ch); o.setsampwidth(sw); o.setframerate(sr); o.writeframes(bytes(pcm))
open('subs.ass', 'w', encoding='utf8').write(
    "[Script Info]\nScriptType: v4.00+\nPlayResX: 1920\nPlayResY: 1080\nWrapStyle: 0\n\n[V4+ Styles]\n"
    "Format: Name,Fontname,Fontsize,PrimaryColour,OutlineColour,BackColour,Bold,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV\n"
    "Style: S,Segoe UI,30,&H00E2EAEE,&H00141211,&H00141211,0,1,0,0,2,60,60,6\n\n[Events]\n"
    "Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n" + "\n".join(ev))
subprocess.run(['D:/Apoorv/var/video/ffmpeg.exe', '-y', '-hide_banner', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', 'list.txt', '-i', 'voice.wav',
                '-vf', "scale=1920:1000:flags=lanczos,pad=1920:1080:0:0:color=0x0b0c0d,subtitles=subs.ass,fps=30,format=yuv420p",
                '-c:v', 'libx264', '-preset', 'medium', '-crf', '21', '-c:a', 'aac', '-b:a', '128k', '-af', 'loudnorm=I=-17', '-ar', '44100', '-shortest', '-movflags', '+faststart', '../../Project-Walkthrough.mp4'], check=True)
print(round(end - t0), len(ev))
for s in T['scenes']:
    print(f"{s['start'] - t0:6.1f} {s['id']}")
