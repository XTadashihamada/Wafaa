#!/usr/bin/env python3
"""Generate three original calm background-music tracks (24s) for Al-Wafa reels.
Royalty-free by construction: synthesized here, no samples.
Outputs: calm-music-1.m4a (soft piano), calm-music-2.m4a (oud-like pluck),
calm-music-3.m4a (warm pad + bells) in this folder."""
import subprocess, os
import numpy as np

SR = 44100
DUR = 24.0
HERE = os.path.dirname(os.path.abspath(__file__))

def freq(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)

def tone(midi, start, length, kind="piano", gain=0.2, pan=0.0):
    """Render one note into a stereo buffer segment; returns (offset, stereo array)."""
    n = int(length * SR)
    t = np.arange(n) / SR
    f = freq(midi)
    if kind == "piano":
        sig = (np.sin(2*np.pi*f*t) + 0.45*np.sin(2*np.pi*2*f*t)
               + 0.18*np.sin(2*np.pi*3*f*t) + 0.06*np.sin(2*np.pi*4*f*t))
        env = np.exp(-2.6*t) * (1 - np.exp(-90*t))
    elif kind == "oud":
        sig = (np.sin(2*np.pi*f*t) + 0.6*np.sin(2*np.pi*2*f*t)
               + 0.30*np.sin(2*np.pi*3*f*t) + 0.12*np.sin(2*np.pi*4.01*f*t))
        env = np.exp(-3.4*t) * (1 - np.exp(-140*t)) * (1 + 0.12*np.sin(2*np.pi*5.5*t))
    elif kind == "bell":
        sig = np.sin(2*np.pi*f*t) + 0.35*np.sin(2*np.pi*2.76*f*t) + 0.12*np.sin(2*np.pi*5.4*f*t)
        env = np.exp(-1.8*t) * (1 - np.exp(-120*t))
    else:  # pad
        sig = np.sin(2*np.pi*f*t) + 0.35*np.sin(2*np.pi*2*f*t) + 0.12*np.sin(2*np.pi*3*f*t)
        attack = np.minimum(1, t/1.4)
        release = np.minimum(1, np.maximum(0, (length-t)/1.6))
        env = attack * release
        sig = sig * (1 + 0.08*np.sin(2*np.pi*0.25*t))
    sig = sig * env * gain
    left = sig * np.sqrt((1-pan)/2*2) * 0.9
    right = sig * np.sqrt((1+pan)/2*2) * 0.9
    return int(start*SR), np.stack([left, right], axis=1)

def render(notes):
    buf = np.zeros((int(DUR*SR), 2))
    for midi, start, length, kind, gain, pan in notes:
        off, seg = tone(midi, start, length, kind, gain, pan)
        end = min(len(buf), off+len(seg))
        if end > off:
            buf[off:end] += seg[:end-off]
    # gentle master fade in/out
    fade_in = int(0.8*SR); fade_out = int(2.2*SR)
    buf[:fade_in] *= np.linspace(0, 1, fade_in)[:, None]
    buf[-fade_out:] *= np.linspace(1, 0, fade_out)[:, None]
    peak = np.max(np.abs(buf)) or 1
    buf = buf / peak * 0.55
    return buf

def save(buf, name):
    raw = (buf * 32767).astype(np.int16).tobytes()
    out = os.path.join(HERE, name)
    subprocess.run(["ffmpeg","-y","-f","s16le","-ar",str(SR),"-ac","2","-i","-",
                    "-c:a","aac","-b:a","160k",out],
                   input=raw, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    print(out)

# --- Track 1: soft piano, Am - F - C - G, slow arpeggio (6s per chord) ---
chords1 = [[57,60,64],[53,57,60],[48,55,60],[55,59,62]]  # Am F C G (voicings)
notes = []
for i, chord in enumerate(chords1 * 1):
    base = i * 6.0
    notes.append((chord[0]-12, base, 6.0, "pad", 0.10, 0))
    pattern = [chord[0], chord[1], chord[2], chord[1]+12, chord[2], chord[1],
               chord[0]+12, chord[2]]
    for j, m in enumerate(pattern):
        notes.append((m+12, base + j*0.75, 2.2, "piano", 0.16, (-0.3 if j % 2 else 0.3)))
save(render(notes), "calm-music-1.m4a")

# --- Track 2: oud-like pluck, D hijaz colour, drone + slow phrases ---
notes = [(50, 0, 24, "pad", 0.07, -0.2), (57, 0, 24, "pad", 0.05, 0.2)]
phrase = [62, 63, 66, 67, 69, 67, 66, 63, 62, 0, 66, 69, 70, 69, 67, 66,
          63, 62, 0, 0, 69, 67, 66, 63, 62, 0, 0, 0, 62, 66, 69, 74]
for j, m in enumerate(phrase):
    if m:
        notes.append((m, j*0.75, 1.8, "oud", 0.17, (-0.25 if j % 2 else 0.25)))
    if j % 8 == 0:
        notes.append((50, j*0.75, 3.0, "oud", 0.12, 0))
save(render(notes), "calm-music-2.m4a")

# --- Track 3: warm pad C - Am - F - G with sparse bells ---
chords3 = [[48,52,55],[45,52,57],[41,48,53],[43,50,55]]
melody = [72, 0, 76, 0, 74, 0, 72, 0, 69, 0, 72, 0, 76, 0, 0, 0,
          77, 0, 76, 0, 72, 0, 74, 0, 79, 0, 76, 0, 74, 0, 72, 0]
notes = []
for i, chord in enumerate(chords3):
    base = i * 6.0
    for k, m in enumerate(chord):
        notes.append((m+12, base, 6.4, "pad", 0.075, (-0.4, 0, 0.4)[k]))
    notes.append((chord[0], base, 6.4, "pad", 0.09, 0))
for j, m in enumerate(melody):
    if m:
        notes.append((m, j*0.75, 2.6, "bell", 0.11, (-0.3 if j % 2 else 0.3)))
save(render(notes), "calm-music-3.m4a")
