#!/usr/bin/env python3
"""Draws every image on the profile as self-contained SVG (fonts embedded, no outside services).
Run:  PYTHONPATH=<fonttools> python3 tools/build.py   → writes assets/*.svg
"""
import base64, html, io, math, os, random

from fontTools.subset import Options, Subsetter
from fontTools.ttLib import TTCollection, TTFont

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")
os.makedirs(OUT, exist_ok=True)

# ── palette: graphite, warm white, one vermilion signal ──────────────────────
BG, CARD, LINE = "#0c0c0f", "#121216", "rgba(255,255,255,0.08)"
INK, INK2, INK3 = "#f3f3f4", "#a3a3ad", "#6b6b75"
ACC, ACC2, GOLD = "#ff5b3a", "#ff8a5c", "#f2c14e"

TTC = TTCollection("/usr/share/fonts/inter/Inter.ttc")
FACES = {"sans": TTC.fonts[0], "sans5": TTC.fonts[10], "sans6": TTC.fonts[12], "sans7": TTC.fonts[14],
         "disp": TTC.fonts[34], "mono": TTFont("/usr/share/fonts/TTF/JetBrainsMonoNerdFontMono-Regular.ttf"),
         "mono7": TTFont("/usr/share/fonts/TTF/JetBrainsMonoNerdFontMono-Bold.ttf")}
FAMILY = {"sans": ("I4", 400), "sans5": ("I5", 500), "sans6": ("I6", 600), "sans7": ("I7", 700), "disp": ("ID", 800),
          "mono": ("JM", 400), "mono7": ("JB", 700)}


def width(face, text, size):
    f = FACES[face]
    cmap, hmtx, upm = f.getBestCmap(), f["hmtx"], f["head"].unitsPerEm
    return sum(hmtx[cmap.get(ord(ch), cmap.get(32))][0] for ch in text) * size / upm


def wrap(face, text, size, maxw):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if width(face, t, size) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur); cur = w
    return lines + ([cur] if cur else [])


class SVG:
    def __init__(self, w, h):
        self.w, self.h, self.parts, self.used = w, h, [], {}

    def add(self, s):
        self.parts.append(s)

    def text(self, x, y, s, face="sans", size=16, fill=INK, anchor="start", extra=""):
        self.used.setdefault(face, set()).update(s)
        fam, wt = FAMILY[face]
        self.add(f'<text x="{x:.1f}" y="{y:.1f}" font-family="{fam}" font-weight="{wt}" font-size="{size}" fill="{fill}" '
                 f'text-anchor="{anchor}" {extra}>{html.escape(s)}</text>')

    def fonts(self):
        css = []
        for face, chars in self.used.items():
            sub = Subsetter(Options())
            sub.options.flavor = "woff2"
            sub.populate(text="".join(chars) + " ")
            buf = io.BytesIO()
            f = TTFont(reader=None) if False else None
            src = FACES[face]
            tmp = io.BytesIO(); src.save(tmp); tmp.seek(0)
            ft = TTFont(tmp)
            sub.subset(ft)
            ft.flavor = "woff2"
            ft.save(buf)
            fam, wt = FAMILY[face]
            css.append(f"@font-face{{font-family:{fam};font-weight:{wt};src:url(data:font/woff2;base64,"
                       f"{base64.b64encode(buf.getvalue()).decode()}) format('woff2')}}")
        return "".join(css)

    def save(self, name, defs="", style=""):
        body = "\n".join(self.parts)
        s = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" viewBox="0 0 {self.w} {self.h}" '
             f'role="img"><defs><style>{self.fonts()}{style}</style>{SHADOW}{defs}</defs>\n{body}\n</svg>\n')
        open(os.path.join(OUT, name), "w").write(s)
        print(f"{name:28s} {len(s) // 1024:4d} KB")


SHADOW = ('<filter id="sh" x="-10%" y="-20%" width="120%" height="150%"><feDropShadow dx="0" dy="10" stdDeviation="14" '
          'flood-color="#000" flood-opacity="0.35"/></filter>')
M = 22                                                   # transparent margin so the shadow shows: cards float


def card(svg, x, y, w, h, r=26, fill=CARD):
    svg.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" filter="url(#sh)"/>')
    svg.add(f'<rect x="{x + .5}" y="{y + .5}" width="{w - 1}" height="{h - 1}" rx="{r}" fill="none" stroke="{LINE}"/>')


def chip(svg, x, y, label, face="mono", size=15, dot=None, ink=INK2, pad=14, h=32, fill="rgba(255,255,255,0.045)"):
    w = width(face, label, size) + pad * 2 + (16 if dot else 0)
    svg.add(f'<rect x="{x}" y="{y}" width="{w:.1f}" height="{h}" rx="{h / 2}" fill="{fill}" stroke="{LINE}"/>')
    tx = x + pad
    if dot:
        svg.add(f'<circle cx="{x + pad + 4}" cy="{y + h / 2}" r="4" fill="{dot}"/>')
        tx += 16
    svg.text(tx, y + h / 2 + size * 0.36, label, face, size, ink)
    return w


# ═════════════════════════════════════════════════════════════════════════════
# header: name, title, typing line, live voice waveform
# ═════════════════════════════════════════════════════════════════════════════
def header():
    W, H = 1600, 520
    s = SVG(W, H)
    x0, y0, w, h = M, M, W - 2 * M, H - 2 * M
    defs = (f'<clipPath id="cc"><rect x="{x0}" y="{y0}" width="{w}" height="{h}" rx="34"/></clipPath>'
            f'<radialGradient id="glow" cx="0.78" cy="0.42" r="0.5"><stop offset="0" stop-color="{ACC}" stop-opacity="0.30"/>'
            f'<stop offset="1" stop-color="{ACC}" stop-opacity="0"/></radialGradient>'
            f'<pattern id="dots" width="26" height="26" patternUnits="userSpaceOnUse"><circle cx="1.5" cy="1.5" r="1.3" '
            f'fill="rgba(255,255,255,0.07)"/></pattern>'
            f'<linearGradient id="bar" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{ACC2}"/>'
            f'<stop offset="1" stop-color="{ACC}" stop-opacity="0.55"/></linearGradient>'
            f'<linearGradient id="fade" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#fff" stop-opacity="0"/>'
            f'<stop offset="0.25" stop-color="#fff" stop-opacity="1"/><stop offset="0.85" stop-color="#fff" stop-opacity="1"/>'
            f'<stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
            f'<mask id="wm"><rect x="1000" y="0" width="600" height="520" fill="url(#fade)"/></mask>')
    s.add(f'<rect x="{x0}" y="{y0}" width="{w}" height="{h}" rx="34" fill="{BG}" filter="url(#sh)"/>')
    s.add(f'<g clip-path="url(#cc)"><rect x="{x0}" y="{y0}" width="{w}" height="{h}" fill="url(#dots)"/>'
          f'<rect x="{x0}" y="{y0}" width="{w}" height="{h}" fill="url(#glow)">'
          f'<animate attributeName="opacity" values="0.75;1;0.75" dur="6s" repeatCount="indefinite"/></rect>')
    # waveform (voice AI), right side
    random.seed(7)
    cx, cy, n, bw, gap = 1060, 262, 34, 9, 7
    s.add('<g mask="url(#wm)">')
    for i in range(n):
        x = cx + i * (bw + gap)
        env = math.sin(math.pi * (i + 0.5) / n) ** 1.3
        hs = [max(10, env * random.uniform(40, 230)) for _ in range(5)]
        hs.append(hs[0])
        vals_h = ";".join(f"{v:.0f}" for v in hs)
        vals_y = ";".join(f"{cy - v / 2:.0f}" for v in hs)
        dur = random.uniform(2.2, 3.4)
        s.add(f'<rect x="{x}" y="{cy - hs[0] / 2:.0f}" width="{bw}" height="{hs[0]:.0f}" rx="4.5" fill="url(#bar)" opacity="0.9">'
              f'<animate attributeName="height" values="{vals_h}" dur="{dur:.2f}s" repeatCount="indefinite" calcMode="spline" '
              f'keySplines="{";".join(["0.45 0 0.55 1"] * 5)}"/>'
              f'<animate attributeName="y" values="{vals_y}" dur="{dur:.2f}s" repeatCount="indefinite" calcMode="spline" '
              f'keySplines="{";".join(["0.45 0 0.55 1"] * 5)}"/></rect>')
    s.add('</g></g>')
    s.add(f'<rect x="{x0 + .5}" y="{y0 + .5}" width="{w - 1}" height="{h - 1}" rx="34" fill="none" stroke="{LINE}"/>')

    L = x0 + 72
    # status line
    s.add(f'<circle cx="{L + 6}" cy="{y0 + 78}" r="6" fill="{ACC}"><animate attributeName="opacity" values="1;0.35;1" '
          f'dur="2.4s" repeatCount="indefinite"/></circle>')
    s.text(L + 24, y0 + 84, "mzrox  ·  building AI systems", "mono", 19, INK3)
    s.text(L - 4, y0 + 176, "Muhammad Muzammil Tahir", "disp", 74, INK, extra='letter-spacing="-1.5"')
    s.text(L, y0 + 228, "AI Developer & Automation Engineer", "sans5", 30, INK2)

    # typing line
    lines = ["building RAG chatbots for real businesses", "shipping real-time voice AI agents",
             "wiring agentic AI workflows & MCP tools", "automating SEO & AI-search (GEO)", "running LLMs on-device"]
    size, ty = 24, y0 + 304
    cw = 0.6 * size
    px = L + width("mono", "$ ", size)
    s.text(L, ty, "$", "mono7", size, ACC)
    steps = []                                            # (time, which line, visible chars)
    t, per, hold, era = 0.0, 0.055, 1.9, 0.022
    for i, ln in enumerate(lines):
        for k in range(len(ln) + 1):
            steps.append((t, i, k)); t += per
        t += hold
        for k in range(len(ln), -1, -1):
            steps.append((t, i, k)); t += era
        t += 0.35
    T = t
    times = [st[0] / T for st in steps] + [1.0]
    kt = ";".join(f"{v:.5f}" for v in times)
    for i, ln in enumerate(lines):
        vals = ";".join(f"{(k * cw if li == i else 0):.1f}" for _, li, k in steps) + ";0"
        base = len(ln) * cw if i == 0 else 0
        defs += f'<clipPath id="t{i}"><rect x="{px}" y="{ty - 30}" height="44" width="{base:.1f}"><animate attributeName="width" ' \
                f'values="{vals}" keyTimes="{kt}" dur="{T:.2f}s" repeatCount="indefinite" calcMode="discrete"/></rect></clipPath>'
        s.add(f'<g clip-path="url(#t{i})">')
        s.text(px, ty, ln, "mono", size, INK)
        s.add('</g>')
    xs = ";".join(f"{px + k * cw:.1f}" for _, _, k in steps) + f";{px:.1f}"
    s.add(f'<rect x="{px}" y="{ty - 21}" width="12" height="27" rx="2" fill="{ACC}">'
          f'<animate attributeName="x" values="{xs}" keyTimes="{kt}" dur="{T:.2f}s" repeatCount="indefinite" calcMode="discrete"/>'
          f'<animate attributeName="opacity" values="1;1;0.15;0.15" keyTimes="0;0.5;0.55;1" dur="1s" repeatCount="indefinite"/></rect>')

    # chips
    cx2, cy2 = L, y0 + 360
    cx2 += chip(s, cx2, cy2, "Gold Medalist · BS Computer Science · 3.94", "sans5", 17, dot=GOLD, ink=INK, h=40, pad=18) + 12
    cx2 += chip(s, cx2, cy2, "RAG · Voice AI · Agents · MCP", "sans5", 17, ink=INK2, h=40, pad=18) + 12
    chip(s, cx2, cy2, "Lahore, PK", "sans5", 17, ink=INK2, h=40, pad=18)
    s.save("header.svg", defs)


# ═════════════════════════════════════════════════════════════════════════════
# about: a terminal session whose lines appear one by one
# ═════════════════════════════════════════════════════════════════════════════
def about():
    rows = [("Builds production AI for US-based clients:", " chatbots, voice agents, SEO & AI-search automation"),
            ("RAG, agentic workflows and MCP tools,", " with cloud LLM APIs and local models on-device"),
            ("Owns projects end to end:", " requirements → architecture → code → deploy → client"),
            ("Gold Medalist, BS Computer Science,", " Riphah International University · CGPA 3.94 / 4.00"),
            ("Guest speaker, Riphah AI Community:", " “AI Agents and Automation” · Aug 2026"),
            ("Graphic designer & video editor", " since 2017")]
    W, lh = 1600, 50
    H = 2 * M + 130 + (len(rows) + 1) * lh + 60
    s = SVG(W, H)
    x0, y0, w, h = M, M, W - 2 * M, H - 2 * M
    card(s, x0, y0, w, h, 30, BG)
    s.add(f'<line x1="{x0}" y1="{y0 + 64}" x2="{x0 + w}" y2="{y0 + 64}" stroke="{LINE}"/>')
    for i, c in enumerate(("rgba(255,255,255,0.16)",) * 3):
        s.add(f'<circle cx="{x0 + 36 + i * 22}" cy="{y0 + 32}" r="6" fill="{c}"/>')
    s.text(x0 + w / 2, y0 + 39, "about.md", "mono", 17, INK3, "middle")
    L, y = x0 + 48, y0 + 122
    s.text(L, y, "mzrox", "mono7", 22, ACC)
    s.text(L + width("mono7", "mzrox", 22) + 13, y, "~ $", "mono", 22, INK3)
    s.text(L + width("mono7", "mzrox", 22) + width("mono", " ~ $ ", 22), y, "cat about.md", "mono", 22, INK)
    y += 22
    for i, (a, b) in enumerate(rows):
        y += lh
        s.text(L, y, "▸", "mono", 22, ACC)
        s.text(L + 36, y, a, "sans6", 24, INK)
        s.text(L + 36 + width("sans6", a, 24) + 7, y, b.strip(), "sans", 24, INK2)
    y += lh
    s.text(L, y, "mzrox", "mono7", 22, ACC)
    s.text(L + width("mono7", "mzrox", 22) + 13, y, "~ $", "mono", 22, INK3)
    cx = L + width("mono7", "mzrox", 22) + width("mono", " ~ $ ", 22)
    s.add(f'<rect x="{cx:.1f}" y="{y - 20}" width="12" height="26" rx="2" fill="{ACC}"><animate attributeName="opacity" '
          f'values="1;1;0.1;0.1" keyTimes="0;0.5;0.55;1" dur="1.1s" repeatCount="indefinite"/></rect>')
    s.save("about.svg")


# ═════════════════════════════════════════════════════════════════════════════
# project cards (two per row, linked from the README)
# ═════════════════════════════════════════════════════════════════════════════
PROJECTS = [
    ("cobra-command", "COBRA Command", "Private on-device command centre for Linux: a local AI agent with a selectable head model and teams of agents, browser and desktop automation, voice, clients & payments, encrypted locker.", ["Python", "PySide6/QML", "Ollama"], "flagship"),
    ("covertor", "Covertor", "Self-hosted file converter for video, audio, images, documents, data, ebooks and fonts. Chains FFmpeg, ImageMagick and LibreOffice behind a web UI and HTTP API.", ["Node.js", "Docker", "FFmpeg"], ""),
    ("fyp-management-portal", "FYP Management Portal", "Final-year-project system with student, supervisor and manager dashboards. My BSCS final year project.", ["Next.js", "Django", "PostgreSQL"], "final year project"),
    ("agentic-ai-fyp", "Agentic AI Chatbot", "Supervisors and managers ask the portal's database questions in plain language; the agent picks tools and queries.", ["Python", "FastAPI", "LLM tools"], ""),
    ("Market_Annalysis", "Market Analysis", "Scores the market potential of project proposals with DistilBERT and live news signals.", ["Python", "DistilBERT", "React"], ""),
    ("project-suggesion-fyp", "Project Suggestion RAG", "Suggests final-year-project ideas from a student's interests and skills, grounded in past projects.", ["Python", "RAG", "Embeddings"], ""),
    ("audio-transcriber", "Audio Transcriber", "Records audio in the browser, transcribes it with AI and writes a clean summary.", ["Python", "Flask", "Docker"], ""),
    ("meeting-module", "Meeting Module", "Records, transcribes and summarises supervisor meetings inside the FYP portal.", ["Python", "Flask", "Docker"], ""),
    ("ai-availability-extractor-fyp", "Availability Extractor", "Pulls teacher availability out of timetable PDFs with Gemini and exports clean CSV / JSON.", ["Python", "Gemini", "Flask"], ""),
    ("task-management", "Task Manager", "Clients, credentials, tasks and subtasks, with a multi-provider AI assistant built in.", ["Next.js", "TypeScript", "Tailwind"], ""),
    ("emailwatch", "EmailWatch", "Bulk email over any SMTP provider, with open tracking and a simple dashboard.", ["Python", "SQLite", "Streamlit"], ""),
    ("QPOLL", "QPOLL", "Mobile voting app with public and private polls and candidate self-registration.", ["Flutter", "Firebase", "Supabase"], ""),
]


def project(slug, name, desc, tags, badge):
    W, H = 800, 320
    s = SVG(W, H)
    x0, y0, w, h = M, M, W - 2 * M, H - 2 * M
    card(s, x0, y0, w, h, 26)
    if badge:
        defs = f'<radialGradient id="g" cx="1" cy="0" r="0.9"><stop offset="0" stop-color="{ACC}" stop-opacity="0.22"/>' \
               f'<stop offset="1" stop-color="{ACC}" stop-opacity="0"/></radialGradient>'
        s.add(f'<rect x="{x0}" y="{y0}" width="{w}" height="{h}" rx="26" fill="url(#g)"/>')
    else:
        defs = ""
    L = x0 + 40
    s.text(L, y0 + 66, name, "sans7", 32, INK, extra='letter-spacing="-0.4"')
    if badge:
        bx = L + width("sans7", name, 32) + 16
        chip(s, bx, y0 + 40, badge, "mono", 14, dot=ACC, ink=INK, h=32, pad=12)
    s.text(x0 + w - 40, y0 + 66, "↗", "sans6", 28, INK3, "end")
    for i, ln in enumerate(wrap("sans", desc, 21, w - 80)[:3]):
        s.text(L, y0 + 112 + i * 32, ln, "sans", 21, INK2)
    tx = L
    for tg in tags:
        tx += chip(s, tx, y0 + h - 64, tg, "mono", 15, h=32, pad=13) + 10
    s.save(f"p-{slug.lower()}.svg", defs)


# ═════════════════════════════════════════════════════════════════════════════
# client work (private code): tiles
# ═════════════════════════════════════════════════════════════════════════════
WORK = [("RAG chatbot SaaS", "GPT-4 answers, lead-qualifying intents, HubSpot & Method CRM, on web, WhatsApp, Instagram, Facebook, Discord"),
        ("Multi-tenant voice AI", "Retell AI + ElevenLabs agents on FastAPI & React, live for US service businesses"),
        ("Real-time voice pipeline", "Streaming Deepgram speech-to-text, LLM and ElevenLabs voice over Twilio calls"),
        ("SEO & AI-search automation", "Quarterly audits, content and GEO tracking across 15 n8n workflows, client approval dashboard"),
        ("Agentic website pipeline", "Turns a sales intake into a working website draft in one session"),
        ("Elementor MCP connector", "WordPress plugin that lets an AI assistant build and edit Elementor pages"),
        ("Automation & business apps", "DM / comment replies with n8n, GHL & Zapier · Shopify inventory planner · reporting tool"),
        ("E-commerce", "Shopify, WooCommerce & WordPress builds, Liquid & ACF Pro themes, audits, PCI-DSS fixes")]


def work():
    W, cols, th, gap = 1600, 2, 176, 44
    rows = math.ceil(len(WORK) / cols)
    H = 2 * M + rows * th + (rows - 1) * gap
    s = SVG(W, H)
    tw = (W - 2 * M - gap) / cols
    for i, (t, d) in enumerate(WORK):
        x = M + (i % cols) * (tw + gap)
        y = M + (i // cols) * (th + gap)
        card(s, x, y, tw, th, 24)
        s.add(f'<rect x="{x + 34}" y="{y + 38}" width="6" height="26" rx="3" fill="{ACC}"/>')
        s.text(x + 56, y + 60, t, "sans7", 26, INK)
        for j, ln in enumerate(wrap("sans", d, 19, tw - 90)[:2]):
            s.text(x + 56, y + 100 + j * 28, ln, "sans", 19, INK2)
    s.save("work.svg")


# ═════════════════════════════════════════════════════════════════════════════
# experience + education timeline
# ═════════════════════════════════════════════════════════════════════════════
EXP = [("Sep 2025 – now", "AI Developer & Automation Engineer", "WESOLVD", True),
       ("2025", "Project Lead & Python Developer", "OSINTLEAK", False),
       ("2021 – 2024", "Google Apps Script Developer", "Freelance", False),
       ("2022 – 2023", "Call Reviewer", "Hired Support", False),
       ("2017 – now", "Graphic Designer & Video Editor", "Freelance", False)]


def experience():
    W, rh = 1600, 78
    H = 2 * M + 70 + len(EXP) * rh + 210
    s = SVG(W, H)
    x0, y0, w, h = M, M, W - 2 * M, H - 2 * M
    card(s, x0, y0, w, h, 30)
    L = x0 + 56
    s.text(L, y0 + 66, "Experience", "sans7", 28, INK)
    lx = L + 250
    top, bot = y0 + 112, y0 + 112 + (len(EXP) - 1) * rh
    s.add(f'<line x1="{lx}" y1="{top}" x2="{lx}" y2="{bot}" stroke="rgba(255,255,255,0.12)" stroke-width="2"/>')
    for i, (when, role, org, now) in enumerate(EXP):
        y = top + i * rh
        s.text(L, y + 8, when, "mono", 18, INK3)
        if now:
            s.add(f'<circle cx="{lx}" cy="{y}" r="13" fill="{ACC}" opacity="0.25"><animate attributeName="r" values="9;16;9" '
                  f'dur="2.4s" repeatCount="indefinite"/></circle>')
        s.add(f'<circle cx="{lx}" cy="{y}" r="7" fill="{ACC if now else BG}" stroke="{ACC if now else INK3}" stroke-width="2.5"/>')
        s.text(lx + 36, y + 9, role, "sans6", 25, INK)
        s.text(lx + 36 + width("sans6", role, 25) + 16, y + 9, org, "sans", 23, INK2)
    yb = bot + 66
    s.add(f'<line x1="{L}" y1="{yb}" x2="{x0 + w - 56}" y2="{yb}" stroke="{LINE}"/>')
    s.text(L, yb + 62, "Education", "sans7", 28, INK)
    s.text(lx + 36, yb + 52, "BS Computer Science · Riphah International University · 2022 – 2025", "sans6", 24, INK)
    cx = lx + 36
    cx += chip(s, cx, yb + 76, "Gold Medalist", "sans6", 18, dot=GOLD, ink=INK, h=38, pad=16) + 12
    cx += chip(s, cx, yb + 76, "CGPA 3.94 / 4.00", "sans5", 18, ink=INK2, h=38, pad=16) + 12
    chip(s, cx, yb + 76, "15 Coursera certificates", "sans5", 18, ink=INK2, h=38, pad=16)
    s.save("experience.svg")


# ═════════════════════════════════════════════════════════════════════════════
# stack: grouped chips
# ═════════════════════════════════════════════════════════════════════════════
STACK = [("AI & LLMs", ["GPT-4 / 4o", "Gemini", "RAG", "LangChain", "LangGraph", "CrewAI", "MCP", "Function calling", "Embeddings", "Pinecone", "Chroma", "pgvector"]),
         ("Local & ML", ["Ollama", "Qwen", "Hugging Face", "DistilBERT", "sentence-transformers", "PyTorch", "scikit-learn", "pandas"]),
         ("Voice & automation", ["Retell", "ElevenLabs", "Deepgram", "Whisper", "Kokoro", "Twilio", "n8n", "GoHighLevel", "Zapier", "Make"]),
         ("Languages", ["Python", "TypeScript", "JavaScript", "PHP", "SQL", "C++", "C#", "Java", "Dart", "QML"]),
         ("Frameworks", ["React", "Next.js", "Node.js", "FastAPI", "NestJS", "Flask", "Express", "Flutter", "PySide6 / Qt", "Tailwind", "Three.js"]),
         ("Data & DevOps", ["PostgreSQL", "MySQL", "MongoDB", "SQLite", "Firebase", "Supabase", "Prisma", "Docker", "Nginx", "Linux"]),
         ("Web & commerce", ["Shopify · Liquid", "WordPress", "WooCommerce", "Elementor", "ACF Pro", "SEO", "GEO"])]


def stack():
    W = 1600
    s = SVG(W, 10)
    x0 = M
    L, lab_w, maxx, ch, gapx, gapy = x0 + 56, 280, W - M - 56, 40, 10, 12
    y = M + 56
    rows = []
    for label, items in STACK:
        x, line = L + lab_w, 0
        pos = []
        for it in items:
            w = width("sans5", it, 18) + 32
            if x + w > maxx:
                x, line = L + lab_w, line + 1
            pos.append((x, line, it)); x += w + gapx
        rows.append((label, pos, line + 1))
    total = sum(n * (ch + gapy) for _, _, n in rows) + (len(rows) - 1) * 22 + 112
    s.h = total + 2 * M
    card(s, x0, M, W - 2 * M, total, 30)
    for k, (label, pos, n) in enumerate(rows):
        s.text(L, y + 26, label, "mono", 18, ACC if k == 0 else INK3)
        for x, line, it in pos:
            chip(s, x, y + line * (ch + gapy), it, "sans5", 18, ink=INK, h=ch, pad=16)
        y += n * (ch + gapy) + 22
    s.save("stack.svg")


# ═════════════════════════════════════════════════════════════════════════════
# small pieces: section titles, buttons, footer
# ═════════════════════════════════════════════════════════════════════════════
def title(name, label, sub):
    W, H = 1600, 120
    s = SVG(W, H)
    s.text(M + 8, 78, "#", "mono7", 34, ACC)
    s.text(M + 44, 78, label, "sans7", 40, "#8f8f99", extra='letter-spacing="-0.6"')
    if sub:
        s.text(M + 52 + width("sans7", label, 40) + 14, 78, sub, "mono", 22, "#8f8f99")
    s.save(f"t-{name}.svg")


def button(name, label, icon_text):
    h, size = 64, 22
    w = width("sans6", label, size) + 2 * 28 + 34
    s = SVG(int(w + 2 * 12), h + 24)
    s.add(f'<rect x="12" y="8" width="{w:.0f}" height="{h}" rx="{h / 2}" fill="{BG}" filter="url(#sh)"/>')
    s.add(f'<rect x="12.5" y="8.5" width="{w - 1:.0f}" height="{h - 1}" rx="{h / 2}" fill="none" stroke="{LINE}"/>')
    s.text(12 + 28, 8 + h / 2 + 8, icon_text, "mono7", 22, ACC)
    s.text(12 + 28 + 34, 8 + h / 2 + 8, label, "sans6", size, INK)
    s.save(f"b-{name}.svg")


def footer():
    W, H = 1600, 110
    s = SVG(W, H)
    s.add(f'<line x1="{M}" y1="30" x2="{W - M}" y2="30" stroke="rgba(127,127,140,0.35)"/>')
    s.text(W / 2, 80, "mzrox  ·  Muhammad Muzammil Tahir  ·  2026", "mono", 19, "#8f8f99", "middle")
    s.save("footer.svg")


if __name__ == "__main__":
    header(); about(); work(); experience(); stack(); footer()
    for p in PROJECTS:
        project(*p)
    for n, l, sub in [("about", "About", "~/mzrox"), ("projects", "Open-source projects", "~/projects"),
                      ("work", "Client work", "private code · described, not published"),
                      ("experience", "Experience & education", ""), ("stack", "Stack", "")]:
        title(n, l, sub)
    button("cv", "CV · cv-pi-olive.vercel.app", "↗")
    button("email", "mztahir1234@gmail.com", "@")
    button("github", "github.com/mzrox", "⌘")
