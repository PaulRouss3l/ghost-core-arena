"""Step 1 - Make every sound of the trailer from nothing: sine waves, noise, filters. No recording and no game file is read.

  $PY scripts/step1_sounds.py --outdir output/step1

Writes OUTDIR/sounds/..., under the file names that the sound.json of the scenes already use, so that OUTDIR can be given to the
mixing scripts in place of the game folder (--game). Same result on each run.
"""
import argparse
import os
import subprocess
import zlib

import numpy as np

p = argparse.ArgumentParser()
p.add_argument("--outdir", required=True)
a = p.parse_args()
SR = 48000
db = lambda v: 10 ** (v / 20)
T = lambda sec: np.arange(int(sec * SR)) / SR
rng = None                                               # one generator per sound, seeded by its name


# ---- tools
def band(x, lo, hi):
    """soft band-pass, no delay"""
    f = np.fft.rfftfreq(len(x), 1 / SR)
    g = 1 / np.sqrt(1 + (f / hi) ** 6)
    if lo:
        g = g / np.sqrt(1 + (lo / np.maximum(f, 1e-3)) ** 6)
    return np.fft.irfft(np.fft.rfft(x) * g, len(x))


def noise(sec, lo, hi):
    """band of noise, rms 1"""
    x = band(rng.normal(0, 1, int(sec * SR)), lo, hi)
    return x / x.std()


def drift(sec, hz, depth):
    """slow random level around 1"""
    k = rng.normal(0, 1, int(sec * hz) + 4)
    x = np.interp(T(sec) * hz, np.arange(len(k)), k)
    return np.clip(1 + depth * x, .05, None)


def sweep(sec, f0, f1, tau, phase=0.0):
    """sine that goes from f0 to f1"""
    return np.sin(2 * np.pi * np.cumsum(f1 + (f0 - f1) * np.exp(-T(sec) / tau)) / SR + phase)


def decay(sec, tau, attack=.001):
    t = T(sec)
    return np.exp(-t / tau) * np.clip(t / attack, 0, 1)


def blast(sec, *parts):
    """noise whose high bands die first. parts: (lo, hi, level, tau)"""
    return sum(noise(sec, lo, hi) * lv * decay(sec, tau) for lo, hi, lv, tau in parts)


def metal(sec, base, tau, n=9, bright=.75):
    """struck plate: inharmonic partials, each split in two so that it beats, the high ones die first"""
    t, x = T(sec), 0
    for k in range(n):
        f = base * (1 + .93 * k + .11 * k * k) * rng.uniform(.97, 1.03)
        for d in (0, rng.uniform(.6, 4)):
            x = x + bright ** k * np.sin(2 * np.pi * (f + d) * t + rng.uniform(0, 6.3)) * np.exp(-t / (tau / (1 + .45 * k)))
    return x / np.abs(x).max() * np.clip(t / .0006, 0, 1)


def thump(sec, f0, f1, tau):
    return sweep(sec, f0, f1, tau * .25) * decay(sec, tau, .002)


def put(sec, *layers):
    """layers: (sound, start in seconds, level)"""
    x = np.zeros(int(sec * SR))
    for s, at, lv in layers:
        i = int(at * SR)
        s = s[:len(x) - i]
        x[i:i + len(s)] += s * lv
    return x


def sat(x, k):
    return np.tanh(x / np.abs(x).max() * k) / np.tanh(k)


def hum(sec, f, partials, wobble=.15, beat=.35):
    """engine tone: harmonics that drift one by one, doubled slightly out of tune"""
    t, x = T(sec), 0
    for k, lv in partials:
        for d in (-beat, beat):
            x = x + lv * np.sin(2 * np.pi * (f * k + d * k ** .5) * t + rng.uniform(0, 6.3)) * drift(sec, 1.7, wobble)
    return x / x.std()


# ---- loops: rms level
def space():
    return noise(16, 28, 75) * drift(16, .5, .35) + .35 * noise(16, 90, 260) * drift(16, .8, .5) + .05 * noise(16, 600, 2200) * drift(16, 1.1, .6)


def old_engine():
    fire = noise(7.4, 45, 190) * drift(7.4, 14, .35)     # uneven combustion
    return hum(7.4, 41, [(1, .7), (2, 1), (3, .6), (4, .35), (6, .2)], .25) + .9 * fire + .12 * noise(7.4, 300, 1400) * drift(7.4, 11, .4)


def small_motor():
    t = T(4.7)
    return hum(4.7, 148, [(1, .4), (2, 1), (3, .7), (5, .25)], .35, 2.5) * (1 + .25 * np.sin(2 * np.pi * 23 * t)) * .45 + noise(4.7, 220, 620) * drift(4.7, 25, .25) + .25 * noise(4.7, 600, 1800)


def freighter():
    return hum(6, 73, [(1, .8), (2, 1), (3, .5), (4, .25)], .2) + 1.1 * noise(6, 70, 340) * drift(6, 9, .3)


def clean_engine():
    return hum(9.3, 55, [(1, 1), (1.5, .4), (2, .5), (3, .2), (8, .05)], .08, .22) + .35 * noise(9.3, 40, 150) + .05 * noise(9.3, 900, 3000)


def big_engine():
    return hum(9.7, 36, [(1, .8), (2, 1), (3, .35), (4, .15)], .12, .18) + .5 * noise(9.7, 30, 100) * drift(9.7, 2, .3)


def jets():
    hiss = noise(8.1, 130, 420) * drift(8.1, 20, .2)
    return hiss + .5 * hum(8.1, 117, [(1, .6), (2, 1), (3, .4)], .2, 1.1) + .2 * noise(8.1, 900, 4200) * drift(8.1, 15, .3)


def burner():
    return noise(4.2, 50, 230) * drift(4.2, 17, .4) + .4 * hum(4.2, 62, [(1, 1), (2, .6)], .3) + .12 * noise(4.2, 500, 2500) * drift(4.2, 20, .5)


def computers():
    x = hum(42, 58, [(1, 1), (2, .5), (5, .12)], .25) + .5 * noise(42, 30, 160) + .25 * noise(42, 250, 900) * drift(42, .7, .4)
    for f in (233, 349.6, 523.7):                        # faint crystal tones that come and go
        x += .09 * np.sin(2 * np.pi * f * T(42)) * np.clip(drift(42, .4, 1) - .7, 0, 2)
    return x


def hologram():
    t = T(7.5)
    return noise(7.5, 1400, 3800) * (.55 + .45 * np.sin(2 * np.pi * 6.1 * t)) + .35 * hum(7.5, 622, [(1, 1), (2, .5), (3, .2)], .5, 3) * (.7 + .3 * np.sin(2 * np.pi * 1.5 * t))


def machines():
    t = T(12)
    beat = np.exp(-((t * 1.15) % 1) * 5)
    return hum(12, 47, [(1, 1), (2, .5), (3, .25)], .15) + .6 * noise(12, 40, 130) * (.5 + beat) + .07 * noise(12, 400, 1500) * beat


def station():
    x = noise(14, 110, 800) * drift(14, 1, .3) + .5 * hum(14, 96, [(1, .6), (3, 1), (5, .3)], .3)
    for at in np.arange(.9, 13, 1.35) + rng.uniform(-.4, .4, 9):       # far work in the hangar
        x += put(14, (band(metal(.9, rng.uniform(300, 700), .25), 150, 1600), at, rng.uniform(.5, 1.3)))
    return x


def air():
    return noise(26, 30, 130) * drift(26, .6, .4) + .35 * noise(26, 300, 1100) * drift(26, .4, .6)


# ---- one-shots: peak level
def clunk(sec, base, tail, second=.0):
    """heavy lock: bolt, then the part that lands"""
    x = put(sec, (thump(sec, 170, 72, .10), second, 1), (metal(sec, base, tail), second, .30), (blast(.2, (900, 6000, .12, .012)), second, 1))
    return x if not second else x + put(sec, (metal(.3, base * 2.4, .05), .03, .25), (blast(.15, (1500, 7000, .1, .01)), .03, 1))


def explosion():
    return sat(put(4.4, (thump(2.5, 95, 34, .55), .01, 1.5), (blast(4.4, (30, 130, .8, .75), (45, 320, .22, 2.2), (130, 700, .5, .28), (700, 6000, .35, .07)), .01, 1),
                   *[(blast(.3, (200, 3000, .25, .04)), at, 1) for at in (.19, .33, .41, .62, .88)]), 2.2)


def impact():
    return sat(put(1.2, (thump(1.2, 190, 48, .24), 0, 1.3), (blast(1.2, (60, 400, .5, .12), (400, 7000, .5, .02)), 0, 1), (metal(1.2, 210, .2), 0, .25)), 2)


def boost(seed_hz):
    """ignition: short breath in, thump, flame that settles"""
    t = T(2)
    flame = noise(2, 50, 320) * np.clip((t - .05) / .33, 0, 1) ** 2 * np.exp(-np.clip(t - .42, 0, None) / .28)
    top = noise(2, 500, 3000) * np.clip((t - .1) / .3, 0, 1) ** 3 * np.exp(-np.clip(t - .42, 0, None) / .10)
    return sat(flame * .6 + top * .14 + put(2, (thump(1.4, seed_hz * 2.4, seed_hz, .32), .40, 1.3)), 1.6)


def gun(sec, f0, f1, tau, crack, ring=0.0, pitch=300):
    x = put(sec, (thump(sec, f0, f1, tau), 0, 1.4), (blast(sec, (60, 500, .5, tau * .5), (500, 9000, crack, .016), (1500, 12000, crack, .004)), 0, 1))
    return sat(x + (ring * metal(sec, pitch, tau * .8) if ring else 0), 2.4)


def coil_gun():                                          # magnetic gun: the shot, then the coils that ring down
    return put(1.2, (gun(1.2, 260, 52, .22, .6), 0, 1), (sweep(.6, 2400, 240, .05) * decay(.6, .09), 0, .22))


def rail_gun():
    return put(.75, (gun(.75, 420, 58, .11, .9), 0, 1), (sweep(.4, 5200, 500, .025) * decay(.4, .05), 0, .3))


def arcs(sec, rate, tail):
    """electric arcs: many tiny cracks, closer together at the start, on a low hit"""
    x = put(sec, (thump(1, 320, 130, .11), .02, .8), (blast(.5, (400, 9000, .5, .02)), .02, 1))
    t = .03
    while t < sec * .6:
        t += rng.exponential(1 / rate) * (1 + t / tail * 1.5)
        x += put(sec, (blast(.05, (rng.uniform(600, 2500), rng.uniform(4000, 11000), 1, rng.uniform(.001, .006))), min(t, sec - .06), .30 * np.exp(-t / tail)))
    buzz = np.sign(np.sin(2 * np.pi * 118 * T(sec))) * noise(sec, 200, 2400) * decay(sec, tail * .6)
    return x + .10 * buzz


def rush(sec, top, body):
    """something fast comes closer: rises until `top` seconds, then leaves quickly"""
    t = T(sec)
    env = np.where(t < top, (np.clip(t / top, 0, 1)) ** 3, np.exp(-np.clip(t - top, 0, None) / .09))
    return env * (noise(sec, body * .6, body * 2.2) + .35 * noise(sec, body * 4, body * 14) * env + .5 * np.sin(2 * np.pi * np.cumsum(body * (.7 + .5 * np.clip(t / top, 0, 1))) / SR))


def shut_down():
    return put(1.46, (sweep(1.46, 150, 38, .35) * decay(1.46, .42), 0, 1), (thump(.5, 140, 55, .09), 0, .9), (noise(1.46, 120, 900) * decay(1.46, .2), 0, .18))


def jets_start():
    t = T(.45)
    return noise(.45, 130, 600) * np.clip(t / .2, 0, 1) ** 1.5 * .5 + sweep(.45, 90, 210, .15) * np.clip(t / .2, 0, 1) + .25 * noise(.45, 1500, 7000) * np.exp(-((t - .2) / .07) ** 2)


def tone(sec, f, tau, shape=((1, 1), (2, .25), (3, .1)), attack=.003):
    return sum(lv * np.sin(2 * np.pi * f * k * T(sec)) for k, lv in shape) * decay(sec, tau, attack)


def klaxon():
    """old cruiser: hoarse horn that bends up"""
    t = T(1.5)
    f = 233 * (1 - .22 * np.exp(-t / .07)) * (1 + .004 * np.sin(2 * np.pi * 27 * t))
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = sum(np.sin(ph * k) * lv for k, lv in ((1, .7), (2, 1), (3, .7), (4, .5), (5, .35), (7, .2)))
    return sat(x, 1.6) * np.clip(t / .04, 0, 1) * np.clip((1.12 - t) / .12, 0, 1)


def alert():
    """modern ship: two clean notes"""
    return put(1.25, (tone(.5, 698.5, .09, ((1, 1), (2, .3), (4, .08))), 0, .9), (tone(1, 1046.5, .13, ((1, 1), (2, .25), (3, .08))), .11, 1))


def scan():
    t = T(2.4)
    return put(2.4, *[(tone(.3, f, .03), at, lv) for f, at, lv in ((1865, 0, .9), (2093, .07, .9), (2489, .14, 1), (2794, .21, 1), (3136, .28, .8))]) \
        + .12 * noise(2.4, 3000, 9000) * np.exp(-t / .15)


def power_on():
    return sweep(.31, 110, 330, .06) * decay(.31, .1, .03) + .25 * tone(.31, 1318, .06) + .1 * noise(.31, 2000, 6000) * decay(.31, .03)


def static(sec):
    x = noise(sec, 900, 5200) * drift(sec, 90, .45) + .4 * noise(sec, 2500, 9000) * (rng.random(int(sec * SR)) > .5)
    return x + .25 * np.sign(np.sin(2 * np.pi * 100 * T(sec))) * noise(sec, 600, 3000)


def key(f, sec, tau=.008):
    return put(sec, (tone(.08, f, tau, ((1, 1), (2.7, .3))), 0, .7), (blast(.03, (1500, 8000, .22, .003)), 0, 1), (thump(.06, 400, 210, .01), 0, .3))


def sole():
    """boot on a steel floor: heel, then toe, and the grille that answers"""
    w = rng.uniform(.9, 1.1)
    return put(.5, (thump(.2, 260 * w, 125 * w, .022), .004, 1), (blast(.1, (700, 5500, .30, .006)), .004, 1),
               (blast(.1, (1200, 6500, .16, .009)), .045 * w, 1), (metal(.3, 430 * w, .035), .004, .16))


def cloth(sec, top):
    t = T(sec)
    return noise(sec, 350, 3600) * np.exp(-((t - top) / (sec * .2)) ** 2) * drift(sec, 60, .6)


def gear():
    return put(.3, (metal(.2, 1900, .02), .003, .5), (metal(.2, 2600, .015), .05, .35), (blast(.05, (1500, 8000, .25, .005)), .003, 1))


def plates():
    hits = [(0.02, 1, 190), (.17, .6, 260), (.29, .45, 230), (.46, .3, 310), (.55, .22, 280), (.71, .13, 330)]
    return sum(put(3.5, (metal(2.5, f, .45), at, lv * .55), (thump(.4, 150, 62, .09), at, lv), (blast(.1, (800, 7000, .2, .01)), at, lv)) for at, lv, f in hits)


def loader():
    return put(1.74, (metal(.3, 620, .05), .03, .4), (noise(.36, 180, 1500) * np.sin(np.linspace(0, np.pi, int(.36 * SR))) ** .5, .06, .16),
               (hum(.36, 190, [(1, 1), (2, .6)]), .06, .14), (clunk(1.2, 260, .16), .42, 1))


def tool():
    motor = hum(.28, 340, [(1, 1), (2, .7), (3, .4)], .1, 2) * np.clip(T(.28) / .05, 0, 1)
    return put(1.5, (motor[:int(.28 * SR)], .02, .14), (clunk(1.1, 380, .2), .32, 1), (blast(.25, (2000, 9000, .18, .05)), .34, 1))


def air_latch():
    return put(.63, (clunk(.6, 330, .1), .03, 1), (blast(.45, (2500, 10000, .25, .09)), .09, 1))


# ---- bridge of the Aurora: low, dull and short. Nothing that rings above 1 kHz: a warship, not a phone
def dull(x, hz):
    return band(x, 0, hz)


def ab_room():
    return hum(20, 52, [(1, 1), (2, .5), (3, .2)], .2) + .6 * noise(20, 60, 300) * drift(20, .8, .25) + .14 * noise(20, 300, 1000)


def ab_hologram():
    t = T(7.5)
    return noise(7.5, 130, 480) * (.7 + .3 * np.sin(2 * np.pi * 1.4 * t)) + .6 * hum(7.5, 98, [(1, 1), (2, .6), (3, .3)], .3, .8) * (.75 + .25 * np.sin(2 * np.pi * 2.8 * t))


def ab_scan():
    """deep sonar pulse"""
    return put(1.2, (sweep(1.2, 290, 205, .12) * decay(1.2, .16, .012), 0, 1), (thump(.3, 130, 70, .05), 0, .6), (noise(1.2, 150, 700) * decay(1.2, .12, .01), 0, .12))


def ab_brackets():
    """four heavy relays, closer and closer, over a tone that climbs"""
    t = T(.9)
    climb = np.sin(2 * np.pi * np.cumsum(95 + 90 * np.clip(t / .25, 0, 1) ** 2) / SR) * np.clip(t / .22, 0, 1) ** 2 * np.exp(-np.clip(t - .25, 0, None) / .05)
    tick = lambda: thump(.15, 330, 150, .018) + dull(blast(.15, (300, 2200, .35, .006)), 2200)
    return .6 * climb + sum(put(.9, (tick(), at, lv)) for at, lv in ((0, .6), (.10, .7), (.18, .85), (.25, 1)))


def ab_lock():
    return put(.8, (thump(.8, 165, 58, .14), 0, 1.2), (dull(metal(.5, 240, .07), 1500), 0, .25), (dull(blast(.2, (200, 2500, .3, .012)), 2500), 0, 1))


def ab_confirm():
    """short low buzz"""
    x = sum(np.sin(2 * np.pi * 311 * k * T(.12)) / k for k in (1, 3))
    return dull(x * np.clip(T(.12) / .004, 0, 1) * np.clip((.075 - T(.12)) / .012, 0, 1), 1300)


def ab_alert():
    """battle stations: one deep, rough pulse"""
    t = T(.95)
    x = sum(np.sin(2 * np.pi * f * k * t + k) * lv for f in (146.8, 148.9, 220.4) for k, lv in ((1, 1), (2, .6), (3, .4), (4, .2)))
    env = np.clip(t / .025, 0, 1) * np.where(t < .34, 1, np.exp(-np.clip(t - .34, 0, None) / .09))
    return dull(sat(x, 1.8) * env, 1100) + put(.95, (thump(.4, 120, 60, .07), 0, .35))


def ab_key():
    w = rng.uniform(.85, 1.15)
    return dull(thump(.12, 420 * w, 230 * w, .010) + blast(.12, (250, 2200, .22, .004)), 2400)


E, I, Y, W, O = "sfx_engines/", "sfx_interface/", "sfx_systems/", "sfx_wpn_guns/", "soe/"
B = "aurora_bridge/"
LOOPS = {                                                # file: (sound, rms in dB)
    "sfx_terrain/terrain_nebula_default": (space, -12), E + "engine_01_lotek_03_cruiser": (old_engine, -13), E + "engine_01_lotek_00_fighter": (small_motor, -23),
    E + "engine_02_midtek_02_destroyer": (freighter, -12), E + "engine_03_hitek_03_cruiser": (clean_engine, -12), E + "engine_03_hitek_04_capital": (big_engine, -12),
    Y + "maneuvering_jets_loop": (jets, -15), "sfx_abilities/ability-emergency_burn_02_loop": (burner, -12), Y + "mote_attractor_ambience": (computers, -24),
    Y + "targeting_feed_loop": (hologram, -24), "sfx_terrain/campaign_location-gate_loop_standby": (machines, -19),
    "sfx_terrain/campaign_location-station_03_market_02": (station, -24), O + "eventide_ambience_wind": (air, -24), B + "room": (ab_room, -20), B + "hologram": (ab_hologram, -20),
    **{I + f"ui_static0{n}": (lambda s=s: static(s), -22) for n, s in ((1, 1.65), (2, 1.2), (3, 1.67))}}
SHOTS = {                                                # file: (sound, peak in dB)
    B + "scan": (ab_scan, -3), B + "brackets": (ab_brackets, -3), B + "lock": (ab_lock, -3), B + "confirm": (ab_confirm, -3), B + "alert": (ab_alert, -3),
    **{B + f"key{n}": (ab_key, -3) for n in range(1, 5)},
    "sfx_impacts/explosion_02": (explosion, 0), "sfx_impacts/gun_hit_heavy_01": (impact, 0),
    E + "engine_boost_01": (lambda: boost(52), -1), E + "engine_boost_02": (lambda: boost(44), -1),
    W + "mauler_fire_01_loud": (lambda: gun(1, 230, 44, .26, .4, .15), 0), W + "hypervel_driver_fire_01_loud": (coil_gun, 0), W + "rail_gun_fire_01": (rail_gun, 0),
    Y + "emp_emitter_impact_01": (lambda: arcs(3.4, 60, .5), 0), Y + "emp_emitter_impact_02": (lambda: arcs(3.4, 45, .25), 0), Y + "emp_emitter_impact_03": (lambda: arcs(3.4, 40, .4), 0),
    I + "campaign_warp_ship_out_02": (lambda: rush(2.4, .78, 80), 1), I + "campaign_warp_ship_out_03": (lambda: rush(2.4, .96, 120), -6),
    Y + "burn_drive_deactivate": (shut_down, -3), Y + "maneuvering_jets_activate": (jets_start, -3),
    I + "combat_readiness_malfunctions_alarm_flagship_01": (klaxon, -1), I + "combat_readiness_malfunctions_alarm_allied_02": (alert, -1),
    Y + "lidar_array_targeting": (scan, -1), Y + "targeting_feed_activate": (power_on, -6),
    I + "ui_radar_detect_vessel": (lambda: tone(1.25, 880, .12) + put(1.25, (tone(1, 880, .1), .16, .3)), -6), I + "ui_radar_detect_missile": (lambda: tone(.25, 1568, .018), -6),
    I + "ui_type": (lambda: key(1850, .09, .006), -6), I + "ui_command_create_waypoint": (lambda: key(740, .48, .03), -6),
    I + "ui_command_select_command_ui_icon": (lambda: key(587, .5, .022), -6), I + "ui_button_pressed": (lambda: key(2500, .3, .005), -6),
    "sfx_refit/refit_ballistic_01": (lambda: clunk(1.25, 205, .22, .17), 0), "sfx_refit/refit_missile_01": (tool, 0), "sfx_refit/refit_fighter_02_install": (air_latch, -2),
    Y + "ammo_feeder_oneshot": (loader, -2), "sfx_cargo/cargo_metals_drop": (plates, 0),
    "sfx_cargo/cargo_marines_pickup": (lambda: put(.5, (thump(.3, 120, 68, .035), .02, 1), (blast(.2, (300, 2500, .12, .012)), .02, 1)), -1), "sfx_cargo/cargo_small_arms_pickup": (gear, -1),
    **{O + f"eventide_footstep{n}": (sole, -12) for n in range(1, 6)},
    **{O + f"eventide_cloth_movement{n}": (lambda s=s, t=t: cloth(s, t), -12) for n, s, t in ((1, .43, .18), (2, .32, .09), (3, .33, .19), (4, .48, .27))}}

for name, (make, level) in {**LOOPS, **SHOTS}.items():
    rng = np.random.default_rng(zlib.crc32(name.encode()))
    x = make()
    x = x - x.mean()
    if name in SHOTS:
        x[-960:] *= np.linspace(1, 0, 960)
    x = x / (x.std() if name in LOOPS else np.abs(x).max()) * db(level)
    assert np.isfinite(x).all(), name
    out = f"{a.outdir}/sounds/{name}.ogg"
    os.makedirs(os.path.dirname(out), exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-c:a", "libvorbis", "-q:a", "9", out],
                   input=x.astype(np.float32).tobytes(), check=True)
print(f"QA {len(LOOPS) + len(SHOTS)} sounds")
