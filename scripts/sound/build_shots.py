#!/usr/bin/env python3
"""Generate shots.yaml for the Marcus Hutchins Zelva reel from compact tables + words.json.
usage: python build_shots.py <project_dir>
"""
import json
import sys
from pathlib import Path

import yaml

proj = Path(sys.argv[1])
W = json.loads((proj / "words.json").read_text())["words"]
ws = lambda i: W[i]["start"]
we = lambda i: W[i]["end"]

CYAN, RED, GOLD, MAG, COURT, POLICE = "#2fb6d9", "#d93a3a", "#f2b24a", "#c13ad9", "#b9a77a", "#3a5ad9"

characters = {
    "marcus": "Marcus Hutchins at 22, a slim young British man of mixed Scottish and Jamaican heritage: a big voluminous mop of tight curly light-brown hair with bleached blond tips, light stubble on the jaw, calm half-lidded sleepy-genius eyes, slim build; a plain grey hoodie with no logo over a plain black T-shirt, black over-ear headphones resting around his neck, dark grey jeans, white sneakers.",
    "teen_marcus": "Marcus at 16: a thin teenage boy with a thinner, younger face and no stubble, the same tight curly light-brown hair but shorter and with no blond tips, intense focused eyes, an oversized plain black hoodie with no logo, dark jeans, black sneakers.",
    "agent": "An FBI agent of about 45: greying crew-cut hair, square jaw, stern unsmiling face, dark charcoal suit, white shirt and dark tie under an open navy-blue windbreaker jacket that has only a plain blank yellow stripe across the chest (no letters at all), dark sunglasses pushed up on his forehead, a small plain gold badge clipped to his belt.",
    "judge": "An older American federal judge in his 70s: thin neat white hair, bushy white eyebrows, a lined, stern but fair face, a black judicial robe over a white shirt collar, small rectangular reading glasses low on his nose.",
}

NOTEXT = " No readable text, letters or numbers anywhere: code is drawn only as glowing squiggle lines."
images = {
    "k01_ots": {"kind": "key", "blocks": "CHAR ENV ZELVA", "prompt": "Over-the-shoulder shot from just behind <marcus> sitting at a desk in a pitch-dark bedroom at night: the back of his big curly blond-tipped hair and the grey hood fill the lower left foreground, his hands on a glowing keyboard; in front of him three computer monitors glow bright cyan-blue, full of rows of glowing cyan squiggle lines. The only light is the monitor glow, cyan rim light on his curls." + NOTEXT},
    "k02_bedroom": {"kind": "key", "blocks": "CHAR ENV ZELVA", "prompt": "High wide shot of a messy small teenage-style bedroom in an English seaside house at night: an unmade bed, an open pizza box, crushed energy-drink cans, a surfboard leaning on the wall, clothes on the floor, a window showing a dark sea and a few harbour lights. In the corner <marcus> sits small at a desk with three glowing cyan monitors, seen from behind. The room is dark, lit only cyan-blue by the screens." + NOTEXT},
    "k03_police": {"kind": "key", "blocks": "ENV ZELVA", "prompt": "A dark bedroom wall and a window with the blinds half open at night; through the window, harsh red and blue police lights sweep across the ceiling and the wall in long bands of light, the rest of the room near-black. Empty, no people. No letters."},
    "k04_cuffs": {"kind": "key", "blocks": "CHAR ZELVA LENS", "prompt": "Extreme close-up of two wrists of <marcus> in grey hoodie sleeves, crossed behind his back, as a pair of steel handcuffs snap shut on them; a gloved hand of a police officer in a dark sleeve holds the cuffs. Cold neon blue and red light glints on the steel. Hands drawn correctly with five fingers each."},
    "k05_halfface": {"kind": "key", "blocks": "CHAR ZELVA LENS", "prompt": "Close-up portrait of <marcus>, his face split in half by light: the left half lit bright cyan by a monitor, the right half lost in black shadow; his big curly blond-tipped hair catching cyan rim light, calm unreadable half-lidded eyes looking just past the camera, grey hood around his neck. Face in the upper half of the frame. Dark background."},
    "k06_eyes": {"kind": "key", "blocks": "CHAR ZELVA LENS", "prompt": "Extreme close-up of the eyes of <marcus> filling the frame horizontally, a few curls of light-brown hair at the top; in his pupils a small reflection of a glowing computer screen with lines of code squiggles that are turning from cyan to blood red. Dark, ominous, red glow creeping in from below."},
    "k07_globe": {"kind": "key", "blocks": "ENV ZELVA", "prompt": "Top-down view looking straight down at a big dark planet Earth floating in black space, seen from above the North Pole region with Europe and Asia visible; thin glowing red lines like infection paths are lighting up and racing across the continents between cities, red glow, deep navy and black. No letters, no labels."},
    "k08_map": {"kind": "key", "blocks": "ENV ZELVA", "prompt": "A huge dark digital world map on a wall screen in a dark room, continents drawn as dark teal shapes with thin outlines; dozens of glowing red infection dots spread like wildfire from city to city, connected by red arcs, the red spreading across Europe and Asia. No letters, no numbers, no labels."},
    "k09_burst": {"kind": "key", "blocks": "ENV ZELVA", "prompt": "Low angle at a dark city skyline at night: a huge red digital shockwave of glowing red squiggle-code lines bursts outward across the sky from the center of the frame, office tower windows flipping from yellow to red one by one, red light everywhere, deep black shadows. No letters."},
    "p10_screens": {"kind": "wide_plate", "blocks": "ENV ZELVA", "prompt": "A huge dark open-plan office with a long wall of hundreds of computer monitors in rows stretching to the distance, every screen glowing red with only a simple white padlock shape in the middle, rows of empty office chairs, red light washing the room, deep black shadows. No letters, no numbers."},
    "k11a_train": {"kind": "key", "blocks": "ENV ZELVA", "prompt": "Inside a grand Russian railway station hall at night: a big departure board on the wall has turned completely red with only a white padlock shape in the middle (no letters), a few travellers in winter coats seen from behind looking up at it, steam and arches. Red light."},
    "k11b_factory": {"kind": "key", "blocks": "ENV ZELVA", "prompt": "An Asian car factory floor at night: robotic arms frozen mid-motion over a car body, a big control screen on a pillar glowing red with only a white padlock shape (no letters), a worker in a white helmet and blue overalls looking up at it from behind. Red light, dark shadows."},
    "k11c_office": {"kind": "key", "blocks": "ENV ZELVA", "prompt": "A German office at night: a woman office worker with a blonde bob in a grey blazer, seen from the side, leaning back in shock from her desk computer whose screen glows red with only a white padlock shape (no letters); papers, a coffee mug, rain on the window behind. Red light."},
    "k14_padlock": {"kind": "key", "blocks": "ENV ZELVA LENS", "prompt": "Extreme close-up of a computer screen filling the frame: a big glowing white-and-red padlock icon slamming shut in the middle, its shackle snapping down, red digital shards and sparks flying outwards, the screen background deep red with faint squiggle lines. No letters, no numbers."},
    "k15_hospital": {"kind": "key", "blocks": "ENV ZELVA", "prompt": "A long British hospital corridor at night with the lights dimmed: two nurses in blue scrubs seen from behind stand staring at computer screens on a nurses' station that all glow red with a white padlock shape; an empty waiting area with plastic chairs, an empty hospital bed on wheels against the wall, red light from the screens. No letters, no signs with text."},
    "p16_town": {"kind": "plate", "blocks": "ENV ZELVA", "prompt": "A tiny English seaside town at night seen from above on a cliff: rows of small terraced houses climbing the hill, a little harbour with fishing boats, warm harbour lights reflecting on the black sea, dark cliffs, a deep navy and cyan night sky with a few stars; one small attic window glows cyan. Empty, no people."},
    "k17_knuckles": {"kind": "key", "blocks": "CHAR ENV ZELVA LENS", "prompt": "Medium close-up of <marcus> leaning in toward his glowing monitors at night, a sly focused half-smile, cracking his knuckles with fingers interlaced and pushed outward in front of him, the cyan glow lighting his face and big curly blond-tipped hair, headphones around his neck. Face in the upper half of the frame. Hands correct, five fingers each." + NOTEXT},
    "k18_redcode": {"kind": "key", "blocks": "CHAR ENV ZELVA", "prompt": "Shot from behind the computer monitor looking back toward <marcus>: wait no - shot from behind <marcus> sitting close to one big monitor that is filled with cascading blood-red squiggle lines of virus code, the red light pouring over the silhouette of his curly hair and shoulders and grey hoodie, the dark bedroom around him." + NOTEXT},
    "k19_highlight": {"kind": "key", "blocks": "ENV ZELVA LENS", "prompt": "Extreme close-up of a dark computer screen filled with rows of dim red squiggle lines of code; one single line in the middle is highlighted with a bright yellow glowing selection box, its squiggles glowing yellow-white. A mouse cursor arrow points at it. Only squiggles, absolutely no letters or numbers."},
    "k20_frown": {"kind": "key", "blocks": "CHAR ZELVA LENS", "prompt": "Close-up of <marcus> frowning in puzzlement and tilting his head to one side, one eyebrow raised, lips pursed, staring at a screen just off camera, cyan monitor light on his face, big curly blond-tipped hair, grey hoodie. Face in the upper half of the frame. Dark background."},
    "k21_enter": {"kind": "key", "blocks": "CHAR ZELVA LENS", "prompt": "Extreme close-up at keyboard level: the index finger of <marcus> with the grey hoodie cuff pressing down hard on the big Enter key of a black mechanical keyboard, the key glowing cyan underneath, the rest of the keys dark and out of focus, cyan light. The keys have no letters or symbols printed on them. The hand drawn correctly."},
    "k23_grey": {"kind": "key", "blocks": "ENV ZELVA", "refs": ["images/k08_map.png"], "prompt": "The same huge dark digital world map as in the reference image, same layout and angle, but now every infection dot and arc has gone dead grey and dim, the red is draining away, only two or three dots still faintly red. Calm, cold, dark teal and grey. No letters, no numbers."},
    "k24_switch": {"kind": "key", "blocks": "ENV ZELVA", "prompt": "A giant old-fashioned industrial power lever switch on a steel panel floating in a black void, seen from a low angle, the heavy handle thrown down into the OFF position, blue-white electric sparks flying from it, a single cold spotlight from above. Symbolic, dramatic. No letters or numbers on it."},
    "k25_news": {"kind": "key", "blocks": "CHAR ENV ZELVA", "prompt": "A whirlwind of newspapers and small TV screens spinning toward the camera in warm golden light; on the front of each newspaper and on each TV screen a drawn portrait of <marcus> with his big curly blond-tipped hair, smiling shyly; the headlines are only thick black bars and grey squiggles, absolutely no letters." },
    "k26_sunrise": {"kind": "key", "blocks": "CHAR ENV ZELVA", "prompt": "Hero portrait: <marcus> standing at his bedroom window at sunrise, seen from a slightly low angle, in his grey hoodie with headphones around his neck, a small tired proud smile, warm golden morning sunlight pouring in through the window over his face and big curly blond-tipped hair, the sea and harbour glowing gold outside. Face in the upper half of the frame."},
    "p27_vegas": {"kind": "plate", "blocks": "ENV ZELVA", "prompt": "The Las Vegas strip at night seen from a low angle down the middle of the boulevard: towering casino hotels outlined in glowing neon pink, magenta and electric blue, a huge lit fountain, palm trees, blurred car light trails, a desert night sky. Signs are only neon shapes, stars and stripes of light with absolutely no letters or numbers. Empty, no people."},
    "p28_airport": {"kind": "plate", "blocks": "ENV ZELVA", "prompt": "A long modern airport terminal hall at night seen at eye level down the middle: polished floor reflections, slot machines along one side glowing pink and blue, big black windows with a parked jet outside, departure screens showing only coloured bars (no letters). Empty, no people. Neon magenta and cold blue light."},
    "c28_marcus_walk": {"kind": "cutout", "prompt": "<marcus> full figure with feet, walking straight toward the viewer mid-stride, a black backpack on both shoulders, hands on the straps, headphones around his neck, a relaxed happy smile."},
    "k29_agent": {"kind": "key", "blocks": "CHAR ENV ZELVA", "prompt": "Ground-level low angle in a neon-lit airport terminal: <agent> steps into the frame toward the viewer holding up an open badge wallet with a plain gold badge, his stern face looking down; two more agents in navy windbreakers and dark suits stand behind him, faces shadowed. Magenta and cold blue light. No letters on jackets or anywhere."},
    "k30_lips": {"kind": "key", "blocks": "CHAR ZELVA LENS", "prompt": "Extreme close-up of the stern mouth and square jaw of <agent>, lips mid-word, the lower edge of his nose at the top of the frame, cold blue light from one side and magenta neon on the other, deep shadow. Ominous."},
    "k31_shock": {"kind": "key", "blocks": "CHAR ZELVA LENS", "prompt": "Close-up of <marcus> frozen in shock, eyes wide, mouth slightly open, the colour draining from his face, his big curly blond-tipped hair, backpack straps on his grey hoodie, cold blue and magenta airport neon light on him. Face in the upper half of the frame. Blurred dark terminal behind."},
    "k32_teen": {"kind": "key", "blocks": "CHAR ENV ZELVA", "prompt": "<teen_marcus> years earlier, alone in a pitch-dark small bedroom at night, hunched close over an old chunky computer monitor and typing fast, the screen full of blood-red squiggle lines of code, the red glow lighting his thin intense face from the side. Ominous red and black. Face in the upper half of the frame." + NOTEXT},
    "k33_kronos": {"kind": "key", "blocks": "CHAR ENV ZELVA", "prompt": "Seen from behind <teen_marcus> at his desk in a dark bedroom: red glowing streams of code squiggles pour out of his computer monitor and rise up into the dark air above him, forming the giant menacing bearded face of an ancient Greek titan made entirely of red code lines, looming over the small boy. Red and black." + NOTEXT},
    "k34_login": {"kind": "key", "blocks": "ENV ZELVA LENS", "prompt": "Extreme close-up of a computer screen: a simple bank login box with two empty rounded fields and a button, drawn with no letters at all; a row of white password dots is being sucked out of the password field into a swirling red stream of code squiggles flowing off to the side, like a drain. Dark red and black." + NOTEXT},
    "k35_court": {"kind": "key", "blocks": "CHAR ENV ZELVA", "prompt": "A US federal courtroom, medium-wide shot: <marcus> standing at the defence table in a dark suit and tie instead of his hoodie, his big curly blond-tipped hair, head slightly bowed, hands clasped in front of him, wooden panelling, a flag-less wall, muted grey-gold light through tall windows. No letters."},
    "k36_judge": {"kind": "key", "blocks": "CHAR ENV ZELVA", "prompt": "Very low angle looking up at <judge> behind the high wooden bench in a courtroom, lowering his reading glasses with one hand and looking down with a stern but fair expression, his other hand holding a wooden gavel raised a little above its round block. Muted grey-gold light, dark wood panelling. Hands drawn correctly."},
    "k37_mirror": {"kind": "key", "blocks": "CHAR ENV ZELVA", "prompt": "A symbolic split shot through a tall pane of glass in the middle of the frame: on the left side <teen_marcus> in his black hoodie, lit red; on the right side <marcus> as a young man in his grey hoodie, lit warm gold; they face each other in profile through the glass, close, calm, both looking at each other. Dark background. Both faces in the upper half of the frame."},
    "k39_sunlight": {"kind": "key", "blocks": "CHAR ENV ZELVA", "prompt": "Wide low-angle shot: <marcus> seen from behind as a dark silhouette walking out of the big open doors of a stone courthouse into blazing bright golden daylight, the sun flaring around his big curly hair, long shadow stretching back toward the viewer over the stone steps. Peaceful, hopeful. No letters."},
    "fg_monitor": {"kind": "fg", "prompt": "the thin black plastic edge and corner of a computer monitor seen very close, vertical, with a faint cyan glow on its edge."},
    "fg_can": {"kind": "fg", "prompt": "a crushed aluminium energy-drink can standing upright, plain dark green and silver with no logo or letters, seen very close."},
    "fg_camera": {"kind": "fg", "prompt": "a big black press photographer's camera with a long lens and a flash unit on top, seen very close from the side, held up, no logos."},
    "fg_rail": {"kind": "fg", "prompt": "the top of a dark polished wooden courtroom railing with turned wooden balusters, seen very close, running horizontally across the lower part of the picture."},
}
images["k18_redcode"]["prompt"] = images["k18_redcode"]["prompt"].replace("Shot from behind the computer monitor looking back toward <marcus>: wait no - shot", "Shot")


def cam(move, d, s=0):
    """camera keys every ~0.6 s for a named move over d seconds."""
    import math
    n = max(2, int(round(d / 0.62)))
    ts = [round(d * i / n, 2) for i in range(n + 1)]
    out = []
    for i, t in enumerate(ts):
        u = i / n
        w = 0.004 * math.sin(2.3 * i + s)   # tiny handheld drift so every key differs
        if move == "push":
            k = {"z": 1.0 + 0.16 * u, "x": -0.015 + 0.03 * u + w, "y": w}
        elif move == "push_fast":
            k = {"z": 1.0 + 0.24 * u ** 0.8, "x": w, "y": 0.01 - 0.02 * u}
        elif move == "push_slow":
            k = {"z": 1.02 + 0.08 * u, "x": w, "y": w * 0.5}
        elif move == "pull":
            k = {"z": 1.18 - 0.15 * u, "x": 0.01 - 0.02 * u + w, "y": w}
        elif move == "orbit":
            k = {"z": 1.07 + 0.03 * u, "x": -0.035 + 0.07 * u, "r": 1.5 - 3 * u, "y": w}
        elif move == "orbit_r":
            k = {"z": 1.07 + 0.03 * u, "x": 0.035 - 0.07 * u, "r": -1.5 + 3 * u, "y": w}
        elif move == "crane_up":
            k = {"z": 1.05 + 0.06 * u, "y": 0.06 - 0.10 * u, "x": w}
        elif move == "crane_down":
            k = {"z": 1.10 - 0.06 * u, "y": -0.05 + 0.10 * u, "x": w}
        elif move == "spiral":
            k = {"z": 1.16 - 0.15 * u, "r": -5 + 5 * u, "x": w}
        elif move == "sweep":
            k = {"z": 1.05 + 0.03 * u, "x": -0.08 + 0.13 * u, "y": w}
        elif move == "sweep_l":
            k = {"z": 1.06 + 0.03 * u, "x": 0.06 - 0.12 * u, "y": w}
        elif move == "dolly_back":
            k = {"z": 1.14 - 0.12 * u, "x": w, "y": 0.01 * u}
        elif move == "snap":   # snap zoom in the first 0.2 s, then a slow creep
            zz = 1.0 if i == 0 else 1.22 + 0.06 * u
            k = {"z": zz, "x": w, "y": w}
        elif move == "spin":
            k = {"z": 1.02 + 0.16 * u, "r": 4 - 8 * u, "x": w}
        elif move == "slowest":
            k = {"z": 1.12 - 0.10 * u, "y": 0.03 - 0.07 * u, "x": w * 0.5}
        else:
            raise SystemExit(move)
        out.append([t, {a: round(b, 4) for a, b in k.items()}])
    if move == "snap":
        out.insert(1, [0.2, {"z": 1.21, "x": 0.0, "y": 0.0}])
        out = sorted(out, key=lambda k: k[0])
        out = [k for j, k in enumerate(out) if j == 0 or k[0] - out[j - 1][0] > 0.05]
    return {"path": out}


# id, start(word idx or ("t", sec)), bg, move, angle, wash, extra
S = [
    ("s01", 0, "k01_ots", "push_fast", "ots", (CYAN, .12), {"layers": [{"image": "images/fg_can.png", "x": 1.02, "y": 1.18, "h": 0.75, "depth": 1.5, "blur": 16, "dim": 0.45, "idle": []}]}, "bedroom"),
    ("s02", 5, "k02_bedroom", "crane_down", "high_wide", (CYAN, .12), {"layers": [{"image": "images/fg_can.png", "x": 0.12, "y": 1.22, "h": 0.9, "depth": 1.5, "blur": 14, "dim": 0.45, "idle": []}]}, "bedroom"),
    ("s03", 8, "k03_police", "sweep", "wide_dark", (POLICE, .14), {"transition_in": "whip", "whip_dir": 1}, "police"),
    ("s04", 11, "k04_cuffs", "snap", "ecu_hands", (POLICE, .10), {"shake": [{"amp": 0.012, "at": 0.62, "decay": 0.25}]}, "police"),
    ("s05", 15, "k05_halfface", "orbit", "cu_orbit", (CYAN, .10), {"bg_focus": [0.5, 0.42], "layers": [{"image": "images/fg_monitor.png", "x": -0.32, "y": 1.05, "h": 1.0, "depth": 1.5, "blur": 18, "dim": 0.4, "idle": []}]}, "bedroom"),
    ("s06", 18, "k06_eyes", "push_slow", "ecu_eyes", (RED, .06), {}, "bedroom"),
    ("s07", 21, "k07_globe", "spiral", "overhead", (RED, .14), {"transition_in": "whip", "whip_dir": -1}, "attack"),
    ("s08", 22, "k08_map", "push_fast", "wall_map", (RED, .12), {}, "attack"),
    ("s09", 26, "k09_burst", "crane_up", "low_city", (RED, .14), {"shake": [{"amp": 0.008, "at": 0.25, "decay": 0.5}]}, "attack"),
    ("s10", 30, "p10_screens", "sweep", "wide_sweep", (RED, .12), {"bg_focus": [0.45, 0.5]}, "attack"),
    ("s11", 34, "k11a_train", "push_fast", "insert_a", (RED, .12), {}, "attack"),
    ("s12", ("t", 16.24), "k11b_factory", "sweep_l", "insert_b", (RED, .12), {}, "attack"),
    ("s13", ("t", 16.78), "k11c_office", "push_fast", "insert_c", (RED, .12), {}, "attack"),
    ("s14", 39, "k14_padlock", "snap", "ecu_screen", (RED, .10), {"shake": [{"amp": 0.016, "at": 0.2, "decay": 0.3}]}, "attack"),
    ("s15", 43, "k15_hospital", "dolly_back", "corridor", (RED, .14), {}, "hospital"),
    ("s16", 47, "p16_town", "crane_down", "aerial", (CYAN, .14), {"transition_in": "whip", "whip_dir": 1, "bg_focus": [0.5, 0.5]}, "town"),
    ("s17", 52, "k17_knuckles", "push", "mcu", (CYAN, .10), {"layers": [{"image": "images/fg_can.png", "x": 0.9, "y": 1.2, "h": 0.9, "depth": 1.5, "blur": 16, "dim": 0.45, "idle": []}]}, "bedroom"),
    ("s18", 55, "k18_redcode", "push_slow", "back_screen", (RED, .08), {}, "bedroom"),
    ("s19", 58, "k19_highlight", "push", "ecu_screen2", (RED, .06), {}, "bedroom"),
    ("s20", 65, "k20_frown", "orbit_r", "cu_orbit2", (CYAN, .10), {"bg_focus": [0.5, 0.42], "layers": [{"image": "images/fg_monitor.png", "x": 1.45, "y": 1.05, "h": 1.0, "depth": 1.5, "blur": 18, "dim": 0.4, "idle": []}]}, "bedroom"),
    ("s21", 68, "k21_enter", "push_slow", "ecu_key", (CYAN, .10), {}, "bedroom"),
    ("s22", 72, "k08_map", "pull", "wall_map2", (RED, .10), {"bg_focus": [0.55, 0.45]}, "none"),
    ("s23", ("t", 32.20), "k23_grey", "push_slow", "wall_map3", ("#7a8a90", .10), {}, "none"),
    ("s24", 76, "k24_switch", "snap", "low_void", ("#7fb0d9", .08), {"shake": [{"amp": 0.016, "at": round(ws(80) - ws(76) + 0.08, 2), "decay": 0.3}]}, "none"),
    ("s25", 82, "k25_news", "spin", "spin_push", (GOLD, .14), {"transition_in": "whip", "whip_dir": -1, "layers": [{"image": "images/fg_camera.png", "x": 0.1, "y": 1.15, "h": 0.9, "depth": 1.5, "blur": 16, "dim": 0.45, "idle": []}]}, "press"),
    ("s26", 88, "k26_sunrise", "crane_up", "low_portrait", (GOLD, .16), {}, "dawn"),
    ("s27", 93, "p27_vegas", "crane_down", "low_strip", (MAG, .12), {"transition_in": "whip", "whip_dir": 1, "bg_focus": [0.5, 0.45]}, "vegas"),
    ("s28", 96, "p28_airport", "dolly_back", "dolly", (MAG, .12), {"bg_blur": 4, "bg_focus": [0.5, 0.45], "layers": [{"image": "images/c28_marcus_walk.png", "x": 0.5, "y": 1.02, "h": 0.74, "depth": 0.75, "idle": ["breathe"], "move": {"dx": 0, "dy": 0.01, "walk": True}}]}, "airport"),
    ("s29", 100, "k29_agent", "push", "low_agent", (MAG, .10), {}, "airport"),
    ("s30", 107, "k30_lips", "snap", "ecu_lips", ("#3a5ad9", .10), {}, "airport"),
    ("s31", 109, "k31_shock", "orbit", "cu_shock", (MAG, .10), {"bg_focus": [0.5, 0.42]}, "airport"),
    ("s32", 113, "k32_teen", "push", "teen_side", (RED, .10), {"transition_in": "glitch"}, "none"),
    ("s33", 115, "k33_kronos", "crane_up", "back_titan", (RED, .12), {}, "teen"),
    ("s34", 122, "k34_login", "push_fast", "ecu_login", (RED, .08), {}, "teen"),
    ("s35", 127, "k35_court", "push_slow", "court_wide", (COURT, .16), {"transition_in": "whip", "whip_dir": -1, "layers": [{"image": "images/fg_rail.png", "x": 0.5, "y": 1.25, "h": 0.8, "depth": 1.5, "blur": 14, "dim": 0.5, "idle": []}]}, "court"),
    ("s36", 130, "k36_judge", "crane_up", "low_judge", (COURT, .16), {"layers": [{"image": "images/fg_rail.png", "x": 0.5, "y": 1.3, "h": 0.7, "depth": 1.5, "blur": 18, "dim": 0.5, "idle": []}]}, "court"),
    ("s37", 138, "k37_mirror", "orbit", "mirror_teen", (COURT, .10), {"bg_focus": [0.3, 0.42], "bg_zoom": 1.25}, "court"),
    ("s38", 142, "k37_mirror", "orbit_r", "mirror_adult", (COURT, .10), {"bg_focus": [0.7, 0.42], "bg_zoom": 1.3}, "court"),
    ("s39", 146, "k39_sunlight", "slowest", "low_exit", (GOLD, .10), {"transition_in": "whip", "whip_dir": 1}, "none"),
]

shots = []
for k, (sid, st, bg, mv, ang, wash, extra, amb) in enumerate(S):
    sh = {"id": sid}
    if isinstance(st, tuple):
        sh["start"] = st[1]
    else:
        sh["word"] = st
    sh["angle"] = ang
    sh["ambience"] = amb
    sh["bg"] = f"images/{bg}.png"
    sh.setdefault("bg_depth", 0.9)
    sh["wash"] = {"color": wash[0], "amount": wash[1]}
    sh.update(extra)
    shots.append(sh)

# durations for camera paths
lead = 0.08
starts = []
for i, (sid, st, *_r) in enumerate(S):
    starts.append(st[1] if isinstance(st, tuple) else (0.0 if i == 0 else ws(st) - lead))
total = 63.88
for i, sh in enumerate(shots):
    d = (starts[i + 1] if i + 1 < len(shots) else total) - starts[i]
    sh["camera"] = cam(S[i][3], round(d, 2), s=i)
    sh["_d"] = round(d, 2)

T = lambda i: round(ws(i), 2)
# ---------------- SFX (absolute seconds, keyed to word times) ----------------
X = "sfx/cyber/"
sfx = [
    # bedroom: typing + hum
    {"file": X + "keyboard.wav", "at": 0.05, "gain_db": -16},
    {"file": X + "keyboard.wav", "at": 1.5, "gain_db": -19, "start": 0.6, "len": 1.2},
    {"file": X + "riser.wav", "at": 1.6, "gain_db": -20, "len": 1.1},
    {"name": "siren", "at": 2.8, "gain_db": -26, "dur": 2.4, "pan": -0.4},
    {"file": X + "handcuff.wav", "at": T(12) + 0.45, "gain_db": -9},
    {"file": X + "sub_impact.wav", "at": T(11) - 0.08 + 0.1, "gain_db": -12},
    {"file": X + "sub_impact.wav", "at": T(18) - 0.05, "gain_db": -18},
    {"file": X + "glitch_small.wav", "at": T(20) + 0.1, "gain_db": -16},
    # attack
    {"file": X + "sub_impact.wav", "at": T(21) - 0.05, "gain_db": -9},
    {"file": X + "red_spread.wav", "at": T(25) - 0.1, "gain_db": -12},
    {"file": X + "alarm.wav", "at": T(26), "gain_db": -18},
    {"file": X + "sub_impact.wav", "at": T(26) + 0.1, "gain_db": -13},
    {"file": X + "red_spread.wav", "at": T(30) - 0.15, "gain_db": -16},
    {"file": X + "screen_flicks.wav", "at": T(30) + 0.1, "gain_db": -15},
    {"file": X + "alarm.wav", "at": T(33) + 0.2, "gain_db": -20},
    {"file": X + "glitch_small.wav", "at": T(34) - 0.08, "gain_db": -15},
    {"file": X + "glitch_small.wav", "at": 16.24, "gain_db": -15},
    {"file": X + "glitch_small.wav", "at": 16.78, "gain_db": -15},
    {"file": X + "riser.wav", "at": 16.2, "gain_db": -18, "len": 1.15},
    {"file": X + "red_spread.wav", "at": T(39) - 0.3, "gain_db": -14},
    {"file": X + "padlock.wav", "at": T(39) + 0.08, "gain_db": -6},
    {"file": X + "alarm.wav", "at": T(40) + 0.3, "gain_db": -19},
    {"file": X + "power_down.wav", "at": T(46) - 0.05, "gain_db": -16},
    # save
    {"file": X + "keyboard.wav", "at": T(54), "gain_db": -19},
    {"file": X + "knuckles.wav", "at": T(52) + 0.1, "gain_db": -14},
    {"file": X + "keyboard.wav", "at": T(58) + 0.1, "gain_db": -19, "start": 0.4, "len": 1.4},
    {"file": X + "highlight_blip.wav", "at": T(63), "gain_db": -15},
    {"file": X + "enter_key.wav", "at": T(71) - 0.05, "gain_db": -6},
    {"file": X + "riser.wav", "at": T(68) - 0.3, "gain_db": -18},
    {"file": X + "power_down.wav", "at": T(75) - 0.05, "gain_db": -9},
    {"file": X + "switch_clunk.wav", "at": T(80) - 0.02, "gain_db": -7},
    {"file": X + "sub_impact.wav", "at": T(80), "gain_db": -11},
    # hero
    {"file": X + "camera_flashes.wav", "at": T(84) - 0.1, "gain_db": -15},
    {"name": "crowd_murmur", "at": T(82) - 0.1, "gain_db": -27, "dur": 2.0},
    {"file": X + "shimmer.wav", "at": T(87) - 0.1, "gain_db": -18},
    # vegas / FBI
    {"file": X + "neon_on.wav", "at": T(93) - 0.05, "gain_db": -14},
    {"name": "footsteps", "at": T(96) - 0.05, "gain_db": -24, "dur": 1.4},
    {"file": X + "sub_impact.wav", "at": T(100) - 0.05, "gain_db": -14},
    {"file": X + "badge_flip.wav", "at": T(101) + 0.05, "gain_db": -14},
    {"file": X + "sub_impact.wav", "at": T(107) - 0.08, "gain_db": -12},
    {"file": X + "riser.wav", "at": T(109) - 0.08, "gain_db": -17},
    {"file": X + "glitch_hit.wav", "at": 47.80, "gain_db": -6},
    {"file": X + "keyboard.wav", "at": T(115), "gain_db": -20, "len": 2.0},
    {"file": X + "red_spread.wav", "at": T(122) - 0.15, "gain_db": -15},
    {"file": X + "glitch_small.wav", "at": T(126), "gain_db": -17},
    # court
    {"name": "gavel", "at": T(137) - 0.05, "gain_db": -15},
    {"file": X + "sub_impact.wav", "at": T(127) - 0.1, "gain_db": -17},
    {"file": X + "shimmer.wav", "at": T(146) - 0.2, "gain_db": -20},
]

amb_beds = {
    "bedroom": [{"file": X + "monitor_hum.wav", "gain_db": -27}, {"noise": "pink", "band": [300, 3000], "am_hz": 0.13, "am_depth": 0.3, "gain_db": -42}],
    "police": [{"noise": "brown", "band": [40, 300], "am_hz": 0.2, "am_depth": 0.4, "gain_db": -30}],
    "attack": [{"file": X + "data_drone.wav", "gain_db": -27}],
    "hospital": [{"file": X + "hospital.wav", "gain_db": -24}],
    "town": [{"noise": "pink", "band": [150, 2000], "am_hz": 0.12, "am_depth": 0.6, "gain_db": -28}, {"noise": "pink", "band": [1500, 6000], "am_hz": 0.09, "am_depth": 0.5, "gain_db": -40}],
    "press": [{"noise": "pink", "band": [300, 3500], "am_hz": 0.3, "am_depth": 0.3, "gain_db": -36}],
    "dawn": [{"noise": "pink", "band": [150, 1800], "am_hz": 0.1, "am_depth": 0.6, "gain_db": -34}],
    "vegas": [{"file": X + "neon_buzz.wav", "gain_db": -29}, {"noise": "pink", "band": [200, 2500], "am_hz": 0.2, "am_depth": 0.3, "gain_db": -34}],
    "airport": [{"file": X + "airport.wav", "gain_db": -25}, {"file": X + "neon_buzz.wav", "gain_db": -38}],
    "teen": [{"file": X + "monitor_hum.wav", "gain_db": -29}],
    "court": [{"noise": "brown", "band": [40, 500], "am_hz": 0.07, "am_depth": 0.3, "gain_db": -32}, {"noise": "pink", "band": [400, 2500], "gain_db": -42}],
}

cfg = {
    "characters": characters,
    "images": images,
    "fps": 30, "size": [1080, 1920], "voice": "audio/voice.wav", "audio": "audio/mix.wav", "words": "words.json",
    "cut_lead": 0.08, "fade_out": 0.6, "whip_time": 0.18, "end_silence": True,
    "room_tone": {"kind": "interior", "level_db": -52},
    "sfx_duck_db": 9,
    "captions": {"font": "assets/fonts/Anton-Regular.ttf", "size": 118, "color": "#FFD400", "y": 0.76, "max_words": 3, "mode": "build"},
    "style": {"grain": 0.03, "vignette": 0.38, "warmth": 0.0, "contrast": 1.05, "on_twos": True},
    "music": {"file": "audio/score.wav", "level_db": -15.5, "duck_db": 5, "fade_before_end": 0.0},
    "ambience": {"level_db": 4, "crossfade": 0.3, "duck_db": 6, "by_bg": {}, "beds": amb_beds},
    "sfx": sfx,
    "shots": [{k: v for k, v in s.items() if k != "_d"} for s in shots],
}
(proj / "shots.yaml").write_text("# Marcus Hutchins - Zelva-style reel (generated by build_shots.py)\n" + yaml.safe_dump(cfg, sort_keys=False, width=200, allow_unicode=True))
for s in shots:
    print(s["id"], s["bg"], s["_d"])
print(len(shots), "shots,", len(images) + len(characters), "pictures incl. sheets")
