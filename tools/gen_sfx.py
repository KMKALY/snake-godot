# -*- coding: utf-8 -*-
"""Genera audio retro para Stop Motion Snake.

SFX chiptune (ondas cuadradas, estilo consola de los 80) y un loop musical
synthwave estilo Automan (1983): secuencia de bajo en semicorcheas, bateria
electronica con snare gated, arpegios con eco ping-pong y lead heroico.

Salida: assets/sfx/*.wav y assets/music/automan_loop.wav (loop perfecto).
"""
import numpy as np
import wave, os

SR = 44100
BASE = r"C:\Users\Kevin\Documents\Godot Games\Snake\assets"
SFX = os.path.join(BASE, 'sfx')
MUSIC = os.path.join(BASE, 'music')
os.makedirs(SFX, exist_ok=True)
os.makedirs(MUSIC, exist_ok=True)


def save_wav(x, path, gain=0.9, stereo=False):
    x = np.asarray(x, np.float64)
    peak = np.max(np.abs(x)) + 1e-9
    x = x / peak * gain
    data = (x * 32767).astype(np.int16)
    with wave.open(path, 'wb') as w:
        w.setnchannels(2 if stereo else 1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes() if not stereo else data.reshape(-1, 2).tobytes())
    print('wrote', path)


def midi_f(m):
    return 440.0 * 2.0 ** ((m - 69) / 12.0)


def square(freq, n, duty=0.5):
    t = np.arange(n) / SR
    return np.where((freq * t) % 1.0 < duty, 1.0, -1.0)


def saw(freq, n):
    t = np.arange(n) / SR
    return 2.0 * ((freq * t) % 1.0) - 1.0


def env_ad(n, attack, decay):
    t = np.arange(n) / SR
    return np.minimum(t / max(attack, 1e-4), 1.0) * np.exp(-np.maximum(t - attack, 0) / decay)


# ============================================================
# SFX chiptune
# ============================================================

# --- paso: blip corto de onda cuadrada ---
n = int(SR * 0.035)
step = square(660, n, duty=0.25) * env_ad(n, 0.001, 0.012)
save_wav(step, os.path.join(SFX, 'sfx_step.wav'), gain=0.5)

# --- comer: "ñam-ñam" retro — dos mordiscos con barrida descendente + crujido ---
def chomp(f0, f1, dur, seed):
    nn = int(SR * dur)
    tt = np.arange(nn) / SR
    f = f0 + (f1 - f0) * tt / dur
    ph = 2 * np.pi * np.cumsum(f) / SR
    sq = np.sign(np.sin(ph))
    rng = np.random.default_rng(seed)
    crunch = rng.normal(0, 1, nn)
    crunch = np.convolve(crunch, np.ones(8) / 8, mode='same')  # crujido grave
    return (sq * 0.65 + crunch * 0.5) * env_ad(nn, 0.002, dur * 0.5)

gap = np.zeros(int(SR * 0.03))
eat = np.concatenate([chomp(420, 140, 0.08, 7), gap, chomp(340, 100, 0.10, 8)])
save_wav(eat, os.path.join(SFX, 'sfx_eat.wav'), gain=0.8)

# --- game over: barrida descendente por escalones + zumbido final ---
notes = [69, 65, 62, 57, 53, 50]  # A4 F4 D4 A3 F3 D3
parts = []
for m in notes:
    nn = int(SR * 0.075)
    parts.append(square(midi_f(m), nn, duty=0.35) * env_ad(nn, 0.001, 0.06))
nn = int(SR * 0.25)
buzz = square(midi_f(45), nn, duty=0.5) * env_ad(nn, 0.002, 0.09)  # A2
parts.append(buzz)
save_wav(np.concatenate(parts), os.path.join(SFX, 'sfx_gameover.wav'), gain=0.85)

# ============================================================
# Musica: loop synthwave estilo Automan — 8 compases, La menor, 128 BPM
# ============================================================
BPM = 128.0
BEAT = 60.0 / BPM
BAR = 4 * BEAT
NBARS = 8
LOOP_N = int(round(SR * BAR * NBARS))
S16 = BEAT / 4.0  # semicorchea

# Progresion: Am F C G | Am F Dm E
ROOTS = [45, 41, 48, 43, 45, 41, 50, 52]           # bajo (A2 F2 C3 G2 A2 F2 D3 E3)
CHORDS = [
    [57, 60, 64], [53, 57, 60], [55, 60, 64], [55, 59, 62],
    [57, 60, 64], [53, 57, 60], [53, 57, 62], [56, 59, 64],
]  # pads (Am F C/G G Am F Dm E)


def place(buf, start_s, sig):
    i = int(round(start_s * SR))
    j = min(i + len(sig), len(buf))
    if j > i:
        buf[i:j] += sig[:j - i]


# --- bajo: secuencia de semicorcheas con saltos de octava ---
bass = np.zeros(LOOP_N)
BASS_PAT = [0, 0, 12, 0, 0, 12, 0, 0, 0, 0, 12, 0, 0, 12, 0, 7]
for bar in range(NBARS):
    root = ROOTS[bar]
    for k, off in enumerate(BASS_PAT):
        nn = int(SR * S16 * 0.85)
        f = midi_f(root + off)
        sig = (saw(f, nn) * 0.7 + square(f, nn, 0.5) * 0.3) * env_ad(nn, 0.002, 0.09)
        place(bass, bar * BAR + k * S16, sig)
# suavizado leve (un toque de lowpass por convolucion)
kern = np.exp(-np.arange(40) / 12.0)
bass = np.convolve(bass, kern / kern.sum(), mode='same')

# --- bateria ---
drums = np.zeros(LOOP_N)
for bar in range(NBARS):
    for beat in range(4):
        t0 = bar * BAR + beat * BEAT
        # bombo en cada tiempo
        nn = int(SR * 0.10)
        tt = np.arange(nn) / SR
        fr = 100 * np.exp(-tt * 30) + 44
        kick = np.sin(2 * np.pi * np.cumsum(fr) / SR) * env_ad(nn, 0.001, 0.045) * 1.0
        place(drums, t0, kick)
        # snare gated en 2 y 4 (bien ochentoso: sostiene y corta en seco)
        if beat in (1, 3):
            nn = int(SR * 0.13)
            rng = np.random.default_rng(1000 + bar * 4 + beat)
            noi = rng.normal(0, 1, nn)
            noi = noi - np.convolve(noi, np.ones(24) / 24, mode='same')  # highpass
            genv = np.minimum(np.arange(nn) / (SR * 0.002), 1.0) * 0.55
            genv[int(nn * 0.9):] = 0.0  # corte seco (gate)
            sn = noi * genv + np.sin(2 * np.pi * 185 * np.arange(nn) / SR) * env_ad(nn, 0.001, 0.03) * 0.5
            place(drums, t0, sn * 0.6)
        # hats en semicorcheas, acento en corcheas
        for k in range(4):
            nn = int(SR * 0.025)
            rng = np.random.default_rng(2000 + bar * 16 + beat * 4 + k)
            noi = rng.normal(0, 1, nn)
            noi = noi - np.convolve(noi, np.ones(10) / 10, mode='same')
            amp = 0.16 if k % 2 == 0 else 0.09
            place(drums, t0 + k * S16, noi * env_ad(nn, 0.0005, 0.008) * amp)

# --- pad: acordes de sierras desafinadas, ataque lento (ancho estereo) ---
pad_l = np.zeros(LOOP_N)
pad_r = np.zeros(LOOP_N)
for bar in range(NBARS):
    nn = int(SR * BAR * 0.98)
    e = env_ad(nn, 0.35, 3.0)
    for m in CHORDS[bar]:
        f = midi_f(m)
        place(pad_l, bar * BAR, saw(f * 0.996, nn) * e)
        place(pad_r, bar * BAR, saw(f * 1.004, nn) * e)
kern2 = np.exp(-np.arange(80) / 26.0)
pad_l = np.convolve(pad_l, kern2 / kern2.sum(), mode='same')
pad_r = np.convolve(pad_r, kern2 / kern2.sum(), mode='same')

# --- arpegio: semicorcheas brillantes una octava arriba ---
arp = np.zeros(LOOP_N)
ARP_IDX = [0, 1, 2, 1]
for bar in range(NBARS):
    tones = CHORDS[bar]
    for k in range(16):
        m = tones[ARP_IDX[k % 4]] + 12
        nn = int(SR * S16 * 0.7)
        sig = square(midi_f(m), nn, duty=0.3) * env_ad(nn, 0.001, 0.05)
        place(arp, bar * BAR + k * S16, sig)

# --- lead heroico con vibrato ---
lead = np.zeros(LOOP_N)
MELODY = [  # (midi, tiempos) por compas
    [(76, 1), (72, .5), (69, .5), (76, 2)],
    [(77, 1), (81, 1), (79, 1), (76, 1)],
    [(79, 1.5), (76, .5), (72, 1), (67, 1)],
    [(71, 1), (74, 1), (79, 2)],
    [(81, 1.5), (79, .5), (76, 1), (72, 1)],
    [(77, 1), (79, 1), (81, 1), (84, 1)],
    [(74, 1.5), (77, .5), (81, 2)],
    [(80, 1), (83, 1), (76, 2)],
]
for bar, notes_bar in enumerate(MELODY):
    t_cur = bar * BAR
    for m, beats in notes_bar:
        dur = beats * BEAT
        nn = int(SR * dur * 0.94)
        tt = np.arange(nn) / SR
        vib = 1.0 + 0.004 * np.sin(2 * np.pi * 5.5 * tt) * np.minimum(tt / 0.15, 1.0)
        f_inst = midi_f(m) * vib
        ph = 2 * np.pi * np.cumsum(f_inst) / SR
        sig = (2.0 * ((ph / (2 * np.pi)) % 1.0) - 1.0) * 0.6 + np.sign(np.sin(ph)) * 0.4
        e = env_ad(nn, 0.012, dur * 1.5)
        e[-int(SR * 0.02):] *= np.linspace(1, 0, int(SR * 0.02))
        place(lead, t_cur, sig * e)
        t_cur += dur


def pingpong(x, delay_s, fb, taps=6):
    """Eco ping-pong estereo. Devuelve (L, R) solo con las repeticiones."""
    d = int(delay_s * SR)
    L = np.zeros(len(x))
    R = np.zeros(len(x))
    for k in range(1, taps + 1):
        g = fb ** k
        tap = np.zeros(len(x))
        if d * k < len(x):
            tap[d * k:] = x[:len(x) - d * k] * g
        if k % 2 == 1:
            R += tap
        else:
            L += tap
    return L, R


# Mezcla. Truco de loop perfecto: duplicar todo, aplicar ecos, quedarse con la 2da mitad
def tile2(x):
    return np.tile(x, 2)

bass2, drums2, arp2, lead2 = map(tile2, (bass, drums, arp, lead))
pad_l2, pad_r2 = tile2(pad_l), tile2(pad_r)

arp_el, arp_er = pingpong(arp2, S16 * 3, 0.45)
lead_el, lead_er = pingpong(lead2, BEAT * 0.75, 0.35)

mix_l = drums2 * 0.9 + bass2 * 0.5 + pad_l2 * 0.14 + (arp2 * 0.5 + arp_el) * 0.16 + (lead2 + lead_el * 0.8) * 0.30
mix_r = drums2 * 0.9 + bass2 * 0.5 + pad_r2 * 0.14 + (arp2 * 0.5 + arp_er) * 0.16 + (lead2 + lead_er * 0.8) * 0.30

# segunda mitad = loop perfecto (las colas de eco quedan "envueltas" al inicio)
mix = np.stack([mix_l[LOOP_N:], mix_r[LOOP_N:]], axis=-1)
mix = np.tanh(mix * 1.2)
save_wav(mix, os.path.join(MUSIC, 'automan_loop.wav'), gain=0.88, stereo=True)
print('done')
