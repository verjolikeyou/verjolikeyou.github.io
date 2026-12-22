

import io
import os
import sys
import math
import wave
import time
import struct
import shutil
import base64
import threading
import subprocess
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import quote
from flask import Flask, Response, render_template_string, request, redirect, url_for, send_from_directory, send_file, abort

app = Flask(__name__)

@app.route('/favicon.ico')
def favicon():
    return send_from_directory(app.root_path, 'favicon.ico', mimetype='image/vnd.microsoft.icon')
    
@app.route("/google6de0069661b79218.html")
def verification_google():
    return "google-site-verification: google6de0069661b79218.html"

def dossier_application():
    """Dossier de l'application."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent

def trouver_fichier_pdf(nom_pdf):
    """Recherche un fichier PDF à côté du script ou dans pdfs/, pdf/ et static/ (insensible à la casse)."""
    base = dossier_application()
    propre = nom_pdf.replace("\u2019", "'").replace("\u2018", "'")
    variantes = [propre, propre.replace(" ", "_"), propre.replace("_", " ")]
    dossiers = [base, base / "pdfs", base / "pdf", base / "static", base / "assets" / "aistudio"]
    for d in dossiers:
        if not d.is_dir():
            continue
        for v in variantes:
            c = d / v
            if c.is_file():
                return c
        cible_low = " ".join(propre.lower().replace("'", " ").replace("_", " ").split())
        for item in d.iterdir():
            if item.is_file() and item.suffix.lower() == ".pdf":
                item_norm = " ".join(item.name.replace("\u2019", " ").replace("\u2018", " ").replace("'", " ").lower().replace("_", " ").split())
                if item_norm == cible_low:
                    return item
    return None

def charger_pdf_en_base64_images(nom_pdf, max_pages=20):
    """Convertit un PDF en images base64 si PyMuPDF (fitz) est disponible."""
    chemin = trouver_fichier_pdf(nom_pdf)
    images = []
    if not chemin or not chemin.is_file():
        return images
    try:
        import fitz
        with fitz.open(str(chemin)) as doc:
            for i, page in enumerate(doc):
                if i >= max_pages:
                    break
                pix = page.get_pixmap(dpi=150)
                img_data = pix.tobytes("png")
                b64 = base64.b64encode(img_data).decode("utf-8")
                images.append(b64)
    except Exception as e:
        print(f"Erreur lors de la lecture du PDF {nom_pdf}: {e}")
    return images

@app.route("/pdf/<path:nom_pdf>")
def servir_pdf(nom_pdf):
    chemin = trouver_fichier_pdf(Path(nom_pdf).name)
    if not chemin or not chemin.is_file():
        abort(404)
    return send_file(str(chemin), mimetype="application/pdf")

def _servir_fichier_local(nom_fichier, mimetype):
    base = dossier_application()
    for d in [base, base / "static", base / "pdfs", base / "pdf"]:
        if (d / nom_fichier).is_file():
            return send_from_directory(str(d), nom_fichier, mimetype=mimetype)
    abort(404)

@app.route("/pdf.min.js")
def servir_pdfjs():
    return _servir_fichier_local("pdf.min.js", "application/javascript")

@app.route("/pdf.worker.min.js")
def servir_pdfjs_worker():
    return _servir_fichier_local("pdf.worker.min.js", "application/javascript")

@app.route("/sw.js")
def servir_sw():
    return _servir_fichier_local("sw.js", "application/javascript")

@app.route("/manifest.json")
def servir_manifest():
    return _servir_fichier_local("manifest.json", "application/manifest+json")

@app.route("/lea-knowledge.json")
def servir_lea_knowledge():
    return _servir_fichier_local("lea-knowledge.json", "application/json")

@app.route("/icon.svg")
def servir_icon_svg():
    return _servir_fichier_local("icon.svg", "image/svg+xml")

@app.route("/pwa-192x192.png")
def servir_pwa_192():
    return _servir_fichier_local("pwa-192x192.png", "image/png")

@app.route("/pwa-512x512.png")
def servir_pwa_512():
    return _servir_fichier_local("pwa-512x512.png", "image/png")

@app.route("/pwa-maskable-512x512.png")
def servir_pwa_maskable():
    return _servir_fichier_local("pwa-maskable-512x512.png", "image/png")

@app.route("/apple-touch-icon.png")
def servir_apple_icon():
    return _servir_fichier_local("apple-touch-icon.png", "image/png")

_PA_WAV_CACHE = None

def generer_pa_alert_wav_bytes():
    """Génère 100% hors-ligne le signal sonore d'alerte PA militaire/vaisseau en WAV 16-bit PCM."""
    global _PA_WAV_CACHE
    if _PA_WAV_CACHE is not None:
        return _PA_WAV_CACHE
    sr = 22050
    dur = 2.35
    n_samples = int(sr * dur)
    buf = [0.0] * n_samples

    def add_tone(start_s, length_s, freq, amp, harmonic2=0.35, harmonic3=0.14):
        i0 = int(start_s * sr)
        n = int(length_s * sr)
        for k in range(n):
            idx = i0 + k
            if idx >= n_samples:
                break
            t = k / sr
            attack = min(1.0, t / 0.015)
            decay = math.exp(-t * 4.2)
            env = attack * decay
            mod = 0.004 * math.sin(2.0 * math.pi * 6.5 * t)
            val = (
                math.sin(2.0 * math.pi * freq * (1.0 + mod) * t)
                + harmonic2 * math.sin(2.0 * math.pi * (freq * 2.0) * t)
                + harmonic3 * math.sin(2.0 * math.pi * (freq * 1.5) * t)
            ) * amp * env
            buf[idx] += val

    for k in range(int(0.07 * sr)):
        t = k / sr
        buf[k] += math.sin(2.0 * math.pi * 1760.0 * t) * 0.07 * math.exp(-t * 42.0)

    add_tone(0.06, 0.42, 554.37, 0.34)
    add_tone(0.28, 0.48, 739.99, 0.38)
    add_tone(0.52, 0.95, 987.77, 0.42, harmonic2=0.28, harmonic3=0.18)

    delay1 = int(0.14 * sr)
    delay2 = int(0.28 * sr)
    echoed = list(buf)
    for i in range(n_samples):
        if i >= delay1:
            echoed[i] += buf[i - delay1] * 0.24
        if i >= delay2:
            echoed[i] += buf[i - delay2] * 0.11

    bio = io.BytesIO()
    with wave.open(bio, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        frames = bytearray()
        for s in echoed:
            clipped = math.tanh(s * 0.92)
            sample = max(-32767, min(32767, int(clipped * 30000)))
            frames.extend(struct.pack("<h", sample))
        wf.writeframes(bytes(frames))
    _PA_WAV_CACHE = bio.getvalue()
    return _PA_WAV_CACHE

@app.route("/pa-alert.wav")
def servir_pa_alert_wav():
    base = dossier_application()
    for d in [base, base / "static", base / "pdfs", base / "pdf"]:
        if (d / "pa-alert.wav").is_file():
            return send_from_directory(str(d), "pa-alert.wav", mimetype="audio/wav")
    return Response(generer_pa_alert_wav_bytes(), mimetype="audio/wav", headers={"Cache-Control": "public, max-age=31536000"})

_PA_DAEMON_LOCK = threading.Lock()
_PA_DAEMON_STARTED = False
_PA_MESSAGES_OFFLINE = [
    ("ALERTE PA - VerjoOnlyElevenProgram", "Attention. Alerte systeme Verjo Only Eleven Program. Rappel prioritaire : l'examen commence lundi sept decembre deux mille vingt-six. Preparez vos revisions immediatement."),
    ("SYSTEME PA - VerjoOnlyElevenProgram", "Transmission haute priorite Verjo Only Eleven Program. Verifiez le verbe avoir au temps present et les pronoms personnels. Examen lundi sept decembre deux mille vingt-six."),
    ("COMMANDEMENT PA - VerjoOnlyElevenProgram", "Alerte du module geometrie Verjo Only Eleven Program. Controlez les lignes perpendiculaires et les lignes paralleles pour l'examen du lundi sept decembre deux mille vingt-six."),
    ("PROTOCOLE OFFLINE - VerjoOnlyElevenProgram", "Ici le systeme central Verjo Only Eleven Program. Chaque cycle de quinze minutes est decisif. Objectif examen : lundi sept decembre deux mille vingt-six.")
]

def _diffuser_alerte_pa_systeme(slot_idx):
    """Rappel PA silencieux côté voix : conserve uniquement le signal sonore et les notifications."""
    titre, msg = _PA_MESSAGES_OFFLINE[slot_idx % len(_PA_MESSAGES_OFFLINE)]
    wav_bytes = generer_pa_alert_wav_bytes()
    tmp_wav = dossier_application() / ".verjo_pa_alert_cache.wav"
    try:
        if not tmp_wav.is_file():
            tmp_wav.write_bytes(wav_bytes)
    except Exception:
        tmp_wav = None

    try:
        if sys.platform.startswith("win"):
            if tmp_wav and tmp_wav.is_file():
                subprocess.Popen(
                    ["powershell", "-NoProfile", "-Command",
                     f"(New-Object Media.SoundPlayer '{tmp_wav}').PlaySync()"],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
                )
        elif sys.platform == "darwin":
            if tmp_wav and tmp_wav.is_file():
                subprocess.Popen(["afplay", str(tmp_wav)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            subprocess.Popen(
                ["osascript", "-e", f'display notification "{msg}" with title "{titre}"'],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            )
        else:
            if shutil.which("notify-send"):
                subprocess.Popen(["notify-send", "-u", "critical", titre, msg],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if tmp_wav and tmp_wav.is_file():
                for player in ("aplay", "paplay", "pw-play"):
                    if shutil.which(player):
                        subprocess.Popen([player, str(tmp_wav)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                        break
    except Exception:
        pass

def _boucle_gardien_pa_madagascar():
    tz_mada = timezone(timedelta(hours=3))
    anchor_dt = datetime(2026, 12, 5, 19, 0, 0, tzinfo=tz_mada)
    anchor_ts = anchor_dt.timestamp()
    interval_sec = 15 * 60
    last_slot = -1
    while True:
        try:
            now_ts = time.time()
            if now_ts >= anchor_ts:
                slot = int((now_ts - anchor_ts) // interval_sec)
                if slot > last_slot and (now_ts - (anchor_ts + slot * interval_sec)) <= 90:
                    last_slot = slot
                    _diffuser_alerte_pa_systeme(slot)
                elif slot > last_slot:
                    last_slot = slot
        except Exception:
            pass
        time.sleep(10)

def demarrer_gardien_pa_madagascar():
    global _PA_DAEMON_STARTED
    with _PA_DAEMON_LOCK:
        if _PA_DAEMON_STARTED:
            return
        _PA_DAEMON_STARTED = True
        t = threading.Thread(target=_boucle_gardien_pa_madagascar, daemon=True, name="VerjoPA15MinMadagascar")
        t.start()

def rendre_bloc_pdf(nom_pdf, titre_bloc, couleur, candidats):
    """Retourne le rendu base64 si PyMuPDF est disponible, sinon le lecteur PDF.js navigateur/APK 100% hors-ligne."""
    imgs = []
    for cand in candidats:
        imgs = charger_pdf_en_base64_images(cand)
        if imgs:
            break
    url_pdf = f"/pdf/{quote(nom_pdf)}"
    if imgs:
        cards = "".join([
            f'<div style="text-align:center; margin-bottom:15px; border:2px dashed {couleur}; border-radius:12px; padding:8px;"><img src="data:image/png;base64,{img}" style="max-width:100%; border-radius:8px;"></div>'
            for img in imgs
        ])
        return f'{cards}<div style="text-align:center; margin-bottom:14px;"><a href="{url_pdf}" download="{nom_pdf}" class="pdf-btn" style="border-color:{couleur}; color:{couleur};">📄 Ouvrir / Télécharger {nom_pdf}</a></div>'
    import json, html as _html
    cand_urls = []
    for c in candidats:
        for p in (f"./{c}", f"./pdfs/{c}", f"./pdf/{c}", f"./assets/aistudio/{c}", f"/pdf/{c}"):
            if p not in cand_urls:
                cand_urls.append(p)
    cand_json = _html.escape(json.dumps(cand_urls), quote=True)
    safe_label = _html.escape(titre_bloc, quote=True)
    return f'<div class="pdf-viewer-box" data-pdf-label="{safe_label}" data-accent="{couleur}" data-pdf-candidates="{cand_json}"></div>'

# =============================================================================
# TEMPLATE DE BASE (DESIGN EXACT, BOUTONS 3D, FOND PASTEL & CAHIER SÉYÈS)
# =============================================================================
BASE_TEMPLATE = r"""
<!DOCTYPE html>
<html lang="fr">
<head>
    <meta charset="UTF-8">
    <link rel="shortcut icon" href="/favicon.ico" type="image/x-icon">
    <meta name="google-site-verification" content="uyEStLcFVZvMf9">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
    <title>{{ titre_page|default("Programme en 11 eme") }}</title>
    <meta name="theme-color" content="#4CC9F0">
    <link rel="manifest" href="/manifest.json">
    <style>
        * {
            box-sizing: border-box;
            margin: 0;
            padding: 0;
        }
        body {
            font-family: Arial, Helvetica, sans-serif;
            background: linear-gradient(180deg, #E0F7FA 0%, #FFF9C4 60%, #FFE0B2 100%);
            min-height: 100vh;
            color: #2D3748;
            display: flex;
            justify-content: center;
            align-items: flex-start;
            padding: 15px;
        }
        .container {
            width: 100%;
            max-width: 760px;
            background: rgba(255, 255, 255, 0.96);
            border: 3px solid #80DEEA;
            border-radius: 24px;
            box-shadow: 0 12px 30px rgba(0, 0, 0, 0.12);
            padding: 22px;
            position: relative;
            overflow: hidden;
        }
        h1.titre-principal {
            color: #D90429;
            font-size: 24px;
            font-weight: 800;
            text-align: center;
            margin-bottom: 16px;
            line-height: 1.35;
        }
        .sous-titre-selection {
            display: block;
            font-size: 17px;
            color: #475569;
            font-weight: bold;
            margin-top: 4px;
        }
        .badge-date {
            display: inline-block;
            background: #4361EE;
            color: #ffffff;
            font-size: 14px;
            font-weight: bold;
            padding: 6px 18px;
            border-radius: 12px;
            margin-bottom: 12px;
            text-align: center;
        }
        .titre-lecon {
            color: #FF2E93;
            font-size: 19px;
            font-weight: 800;
            text-align: center;
            margin-bottom: 16px;
        }

        /* Cadre interne avec coins arrondis et bordure turquoise */
        .cadre-menu {
            border: 3px solid #80DEEA;
            border-radius: 20px;
            padding: 16px;
            background: rgba(255, 255, 255, 0.5);
            margin-bottom: 10px;
        }
        
        /* Boutons 3D Bleus */
        .btn-bleu {
            display: block;
            width: 100%;
            background-color: #4CC9F0;
            color: #ffffff;
            font-family: inherit;
            font-size: 16px;
            font-weight: bold;
            text-align: center;
            text-decoration: none;
            border-radius: 14px;
            border: 3px solid #4361EE;
            border-bottom: 5px solid #3A0CA3;
            padding: 10px 14px;
            margin-bottom: 10px;
            cursor: pointer;
            transition: all 0.12s ease-in-out;
            user-select: none;
        }
        .btn-bleu:hover {
            background-color: #38B6FF;
            border-color: #3A0CA3;
        }
        .btn-bleu.selected, .btn-bleu:checked {
            background-color: #7209B7 !important;
            border-color: #560FA0 !important;
            border-bottom: 5px solid #3A0CA3 !important;
            color: #ffffff !important;
        }
        .btn-bleu:active {
            border-bottom-width: 2px;
            transform: translateY(3px);
        }

        /* Boutons 3D Rouges / Corail */
        .btn-corail {
            display: block;
            width: 100%;
            background-color: #FF6B6B;
            color: #ffffff;
            font-family: inherit;
            font-size: 17px;
            font-weight: bold;
            text-align: center;
            text-decoration: none;
            border-radius: 14px;
            border: 3px solid #E63946;
            border-bottom: 5px solid #B71C1C;
            padding: 12px 14px;
            margin-bottom: 12px;
            cursor: pointer;
            transition: all 0.12s ease-in-out;
        }
        .btn-corail:hover {
            background-color: #FA5252;
            border-color: #B71C1C;
        }
        .btn-corail:active {
            border-bottom-width: 2px;
            transform: translateY(3px);
        }

        /* Boutons 3D Roses */
        .btn-rose {
            display: block;
            width: 100%;
            background-color: #F0F2F5;
            color: #FF2E93;
            font-family: inherit;
            font-size: 15px;
            font-weight: 800;
            text-align: center;
            text-decoration: none;
            border: 3px solid #FF2E93;
            border-bottom: 5px solid #C40058;
            border-radius: 14px;
            padding: 10px 12px;
            margin-bottom: 10px;
            cursor: pointer;
            transition: all 0.12s ease-in-out;
            user-select: none;
        }
        .btn-rose:hover {
            background-color: #E5E9F0;
            color: #FF0040;
            border-color: #FF0040;
            border-bottom-color: #B3002D;
        }
        .btn-rose.selected {
            background-color: #FF2E93 !important;
            color: #ffffff !important;
            border-color: #C40058 !important;
            border-bottom: 5px solid #85003A !important;
        }
        .btn-rose:active {
            border-bottom-width: 2px;
            transform: translateY(3px);
        }
/* Repère du premier trimestre : uniquement sur les boutons internes Français/Mathématiques */
.btn-trimestre-interieur::after {
  content: attr(data-trimestre-label);
  display: block;
  margin-top: 6px;
  padding-top: 5px;
  border-top: 1px solid rgba(255, 46, 147, 0.25);
  font-size: 11px;
  line-height: 1.35;
  font-weight: 800;
  letter-spacing: .15px;
  color: #8A174F;
  white-space: normal;
}
.btn-rose.selected.btn-trimestre-interieur::after { color: #FFFFFF; border-top-color: rgba(255,255,255,.45); }


        /* Bouton 3D Jaune-Vert "Choose" */
        .btn-choose {
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 10px;
            width: 100%;
            background-color: #FFF3BF;
            border: 3px solid #FFD43B;
            border-bottom: 6px solid #FAB005;
            border-radius: 16px;
            padding: 10px 16px;
            color: #2B8A3E;
            font-family: Arial, Helvetica, sans-serif;
            font-size: 19px;
            font-weight: bold;
            text-decoration: none;
            cursor: pointer;
            transition: all 0.15s ease-in-out;
            margin-top: 6px;
            margin-bottom: 8px;
        }
        .btn-choose:hover {
            background-color: #FFE066;
            border-color: #FCC419;
            border-bottom: 6px solid #F59F00;
        }
        .btn-choose:active {
            background-color: #FFD43B;
            border-bottom-width: 2px;
            transform: translateY(4px);
        }

        /* Bouton Retour Gris */
        .btn-retour {
            display: block;
            width: 100%;
            background-color: #6C757D;
            color: #ffffff;
            font-size: 15px;
            font-weight: bold;
            text-decoration: none;
            border-radius: 12px;
            border: none;
            padding: 9px 18px;
            margin-top: 8px;
            text-align: center;
            cursor: pointer;
            transition: background 0.2s;
        }
        .btn-retour:hover {
            background-color: #5A6268;
        }

        .cadre-contenu {
            background: linear-gradient(135deg, #FFF6F6 0%, #F0F4FF 100%);
            border: 2px solid #80DEEA;
            border-radius: 18px;
            padding: 16px;
            margin-bottom: 16px;
            line-height: 1.8;
            font-size: 15px;
        }

        /* Rendu Feuille de Cahier Séyès */
        .cahier-seyes {
            background-color: #FFFFFF;
            background-image: 
                linear-gradient(to right, transparent 65px, #EF4444 65px, #EF4444 67px, transparent 67px),
                linear-gradient(#E2E8F0 1px, transparent 1px),
                linear-gradient(90deg, #E2E8F0 1px, transparent 1px);
            background-size: 100% 100%, 22px 22px, 22px 22px;
            border: 3px solid #80DEEA;
            border-radius: 16px;
            padding: 20px 20px 20px 80px;
            margin-bottom: 16px;
            overflow-x: auto;
        }
        .cahier-ligne-texte {
            color: #1E3A8A;
            font-weight: bold;
            font-size: 16px;
            margin-bottom: 12px;
        }

        .dessin-wrapper {
            display: flex;
            align-items: stretch;
            gap: 10px;
        }
        .ruban-cote {
            width: 45px;
            background: #FFF0F5;
            border-radius: 12px;
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: space-around;
            font-size: 18px;
            padding: 10px 0;
            user-select: none;
        }
        .dessin-contenu {
            flex: 1;
            background: #ffffff;
            border: 3px solid #F97316;
            border-radius: 16px;
            padding: 16px;
        }
        table.table-calc {
            width: 100%;
            border-collapse: separate;
            border-spacing: 10px;
            font-family: Arial, Helvetica, sans-serif;
            font-size: 16px;
            font-weight: bold;
        }
        table.table-calc td {
            background: #ffffff;
            border: 2px solid #80DEEA;
            border-radius: 12px;
            padding: 12px;
            text-align: center;
            vertical-align: top;
        }

        .loader-ring {
            display: inline-block;
            position: relative;
            width: 100px;
            height: 100px;
            margin: 16px auto;
        }
        .loader-ring div {
            box-sizing: border-box;
            display: block;
            position: absolute;
            width: 80px;
            height: 80px;
            margin: 10px;
            border: 8px solid #4361EE;
            border-radius: 50%;
            animation: ring 1.2s cubic-bezier(0.5, 0, 0.5, 1) infinite;
            border-color: #4361EE transparent transparent transparent;
        }
        .loader-ring div:nth-child(1) { animation-delay: -0.45s; }
        .loader-ring div:nth-child(2) { animation-delay: -0.3s; }
        .loader-ring div:nth-child(3) { animation-delay: -0.15s; }
        @keyframes ring {
            0% { transform: rotate(0deg); }
            100% { transform: rotate(360deg); }
        }

        .scroll-vertical {
            max-height: 440px;
            overflow-y: auto;
            padding-right: 6px;
            margin-bottom: 12px;
        }
        .scroll-vertical::-webkit-scrollbar {
            width: 8px;
        }
        .scroll-vertical::-webkit-scrollbar-thumb {
            background-color: #80DEEA;
            border-radius: 8px;
        }

        .pdf-viewer-box { margin-bottom: 16px; border: 2px dashed #4361EE; border-radius: 14px; background: #F8FAFC; padding: 12px; }
        .pdf-header { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 10px; }
        .pdf-title { font-size: 15px; font-weight: 800; color: #1E293B; }
        .pdf-toolbar { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
        .pdf-btn { background: #FFFFFF; border: 2px solid #CBD5E1; border-radius: 8px; padding: 6px 10px; font-size: 13px; font-weight: 800; color: #1E293B; cursor: pointer; text-decoration: none; display: inline-flex; align-items: center; gap: 4px; min-height: 36px; }
        .pdf-btn:hover { background: #F1F5F9; border-color: #64748B; }
        .pdf-zoom-label { font-size: 13px; font-weight: 800; color: #475569; min-width: 44px; text-align: center; }
        .pdf-status { font-size: 13px; font-weight: bold; color: #475569; padding: 8px 4px; text-align: center; }
        .pdf-pages { display: flex; flex-direction: column; gap: 12px; align-items: center; }
        .pdf-page-wrap { width: 100%; background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 10px; padding: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.05); text-align: center; overflow-x: auto; }
        .pdf-page-wrap canvas { max-width: 100%; height: auto !important; display: block; margin: 0 auto; border-radius: 6px; }
        .pdf-modal-overlay { position: fixed; inset: 0; background: rgba(15, 23, 42, 0.92); z-index: 9999; display: flex; flex-direction: column; padding: 10px; }
        .pdf-modal-head { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; background: #FFFFFF; border-radius: 12px; padding: 8px 12px; margin-bottom: 10px; }
        .pdf-modal-body { flex: 1; overflow-y: auto; display: flex; flex-direction: column; gap: 12px; align-items: center; padding-bottom: 20px; }
        .pdf-modal-body .pdf-page-wrap { max-width: 900px; }
        .pdf-page-num { font-size: 12px; font-weight: bold; color: #64748B; margin-top: 6px; }
        .pdf-error-box { background: #FFFBEB; border: 2px dashed #F59E0B; border-radius: 10px; padding: 10px 12px; font-size: 13px; color: #92400E; line-height: 1.5; }
        .revision-countdown-reserved {
            margin: 0 0 16px 0;
        }
        .revision-countdown-card {
            background: linear-gradient(135deg, #EEF2FF 0%, #E0F7FA 55%, #FFF9DB 100%);
            border: 3px solid #4361EE;
            border-radius: 18px;
            padding: 14px;
            box-shadow: 0 4px 14px rgba(67, 97, 238, 0.14);
            text-align: center;
            overflow-wrap: break-word;
        }
        .revision-countdown-badge {
            display: inline-block;
            background: #3A0CA3;
            color: #FFFFFF;
            font-size: 12px;
            font-weight: 800;
            letter-spacing: 0.3px;
            padding: 5px 14px;
            border-radius: 999px;
            margin-bottom: 10px;
        }
        .revision-countdown-phrase {
            font-size: 14px;
            line-height: 1.6;
            color: #1E293B;
            font-weight: 600;
            margin-bottom: 10px;
        }
        .revision-countdown-clock {
            font-size: 13px;
            font-weight: 800;
            color: #0F766E;
            background: rgba(255, 255, 255, 0.9);
            border: 1.5px solid #99F6E4;
            border-radius: 10px;
            padding: 5px 12px;
            display: inline-block;
            margin-bottom: 12px;
            font-variant-numeric: tabular-nums;
        }
        .revision-countdown-grid {
            display: grid;
            grid-template-columns: repeat(4, minmax(0, 1fr));
            gap: 8px;
            max-width: 420px;
            margin: 0 auto;
        }
        .revision-countdown-unit {
            background: #FFFFFF;
            border: 2px solid #80DEEA;
            border-bottom: 4px solid #4CC9F0;
            border-radius: 12px;
            padding: 8px 4px;
        }
        .revision-countdown-unit--sec {
            border-color: #FF2E93;
            border-bottom-color: #C40058;
            background: #FFF0F6;
        }
        .revision-countdown-val {
            display: block;
            font-size: 20px;
            font-weight: 800;
            color: #1E3A8A;
            line-height: 1.15;
            font-variant-numeric: tabular-nums;
        }
        .revision-countdown-unit--sec .revision-countdown-val {
            color: #D90429;
            transition: transform 0.14s ease;
        }
        .revision-countdown-unit--sec .revision-countdown-val.tick-pulse {
            transform: scale(1.1);
        }
        .revision-countdown-lbl {
            display: block;
            font-size: 10.5px;
            font-weight: 800;
            color: #475569;
            text-transform: uppercase;
            margin-top: 3px;
        }
        @media (max-width: 420px) {
            .revision-countdown-card { padding: 11px 10px; }
            .revision-countdown-phrase { font-size: 13px; }
            .revision-countdown-grid { gap: 6px; }
            .revision-countdown-val { font-size: 18px; }
            .revision-countdown-lbl { font-size: 9.5px; }
        }
        .pa-command-card {
            background: linear-gradient(135deg, #0F172A 0%, #1E293B 60%, #1E1B4B 100%);
            border: 3px solid #38BDF8;
            border-radius: 18px;
            padding: 14px;
            margin: 0 0 16px 0;
            color: #F8FAFC;
            box-shadow: 0 10px 24px rgba(15, 23, 42, 0.25);
        }
        .pa-command-top {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            justify-content: space-between;
            gap: 8px;
            margin-bottom: 10px;
        }
        .pa-command-title {
            font-size: 14px;
            font-weight: 800;
            color: #38BDF8;
            letter-spacing: 0.3px;
        }
        .pa-command-exam {
            font-size: 12px;
            font-weight: 800;
            background: #D90429;
            color: #FFFFFF;
            padding: 4px 10px;
            border-radius: 999px;
        }
        .pa-command-info {
            font-size: 13px;
            line-height: 1.55;
            color: #E2E8F0;
            margin-bottom: 10px;
        }
        .pa-command-grid {
            display: grid;
            grid-template-columns: repeat(2, minmax(0, 1fr));
            gap: 8px;
            margin-bottom: 10px;
        }
        .pa-command-stat {
            background: rgba(15, 23, 42, 0.72);
            border: 1.5px solid #334155;
            border-radius: 12px;
            padding: 8px 10px;
            font-size: 12px;
            font-variant-numeric: tabular-nums;
        }
        .pa-command-stat strong {
            display: block;
            color: #7DD3FC;
            font-size: 14px;
            margin-top: 2px;
        }
        .pa-command-actions {
            display: flex;
            flex-wrap: wrap;
            gap: 8px;
        }
        .pa-btn-test {
            flex: 1 1 180px;
            background: linear-gradient(135deg, #0284C7 0%, #4361EE 100%);
            color: #FFFFFF;
            border: 2px solid #7DD3FC;
            border-bottom: 4px solid #1E3A8A;
            border-radius: 12px;
            padding: 9px 12px;
            font-family: inherit;
            font-size: 13px;
            font-weight: 800;
            cursor: pointer;
        }
        .pa-btn-test:active {
            transform: translateY(2px);
            border-bottom-width: 2px;
        }
        .pa-btn-notif {
            flex: 1 1 180px;
            background: linear-gradient(135deg, #DB2777 0%, #9333EA 100%);
            color: #FFFFFF;
            border: 2px solid #F9A8D4;
            border-bottom: 4px solid #701A75;
            border-radius: 12px;
            padding: 9px 12px;
            font-family: inherit;
            font-size: 13px;
            font-weight: 800;
            cursor: pointer;
        }
        .pa-btn-notif:active {
            transform: translateY(2px);
            border-bottom-width: 2px;
        }
        .pa-transcript-box {
            margin-top: 10px;
            background: rgba(2, 6, 23, 0.78);
            border: 1px solid #38BDF8;
            border-radius: 10px;
            padding: 8px 10px;
            font-size: 12px;
            color: #BAE6FD;
            line-height: 1.5;
        }

        /* Police d'ecriture normale et uniforme sur PC et Android */
        html, body, body * {
            font-family: Arial, Helvetica, sans-serif !important;
            font-kerning: normal;
            font-variant-ligatures: normal;
        }
        button, input, select, textarea {
            font-family: Arial, Helvetica, sans-serif !important;
        }

        /* =========================================================================
           NARRATEUR GENERAL + PROFESSEURE LEA (IA HORS-LIGNE MULTI-LANGUES)
           ========================================================================= */
        .verjo-narratrice-bar {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            justify-content: space-between;
            gap: 8px;
            background: linear-gradient(90deg, #F0F9FF 0%, #FDF2F8 100%);
            border: 2px solid #67E8F9;
            border-radius: 16px;
            padding: 10px 12px;
            margin-bottom: 14px;
        }
        .verjo-narratrice-title {
            font-size: 13px;
            font-weight: 800;
            color: #1E1B4B;
        }
        .verjo-narratrice-actions {
            display: flex;
            gap: 8px;
            flex-wrap: wrap;
        }
        .verjo-narr-btn {
            border: none;
            border-radius: 11px;
            padding: 8px 13px;
            font-size: 12px;
            font-weight: 800;
            cursor: pointer;
            color: #FFFFFF;
            background: #2563EB;
        }
        .verjo-narr-btn:hover { background: #1D4ED8; }
        .verjo-narr-stop { background: #E11D48; display: none; }
        .verjo-narr-stop.visible { display: inline-block; }

        .lea-ia-card {
            background: linear-gradient(180deg, #F8FAFC 0%, #FFFFFF 100%);
            border: 3px solid #38BDF8;
            border-radius: 20px;
            padding: 14px;
            margin: 0 0 18px 0;
            box-shadow: 0 8px 22px rgba(2, 132, 199, 0.14);
        }
        .lea-ia-header {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            justify-content: space-between;
            gap: 10px;
            border-bottom: 2px solid #E0F2FE;
            padding-bottom: 10px;
            margin-bottom: 12px;
        }
        .lea-ia-title {
            font-size: 16px;
            font-weight: 800;
            color: #1E1B4B;
        }
        .lea-ia-subtitle {
            font-size: 12px;
            font-weight: 700;
            color: #0369A1;
        }
        .lea-ia-top-grid {
            display: grid;
            grid-template-columns: 150px 1fr;
            gap: 14px;
            align-items: center;
            margin-bottom: 12px;
        }
        @media (max-width: 560px) {
            .lea-ia-top-grid {
                grid-template-columns: 1fr;
                justify-items: center;
                text-align: center;
            }
        }
    .lea-face-column { display:flex; flex-direction:column; align-items:center; min-width:0; }
    .lea-live-subtitle { display:block; width:min(100%, 300px); margin:7px auto 10px; padding:7px 11px; border-radius:12px; background:linear-gradient(135deg,#eef2ff,#fce7f3); border:1px solid #c7d2fe; color:#4338ca; font-size:11.5px; font-weight:800; line-height:1.45; text-align:center; overflow-wrap:anywhere; box-shadow:0 2px 8px rgba(79,70,229,.08); }
    .lea-memory-tools { margin: 10px 0 4px; padding: 10px 12px; border: 1px solid #dbeafe; border-radius: 13px; background: linear-gradient(135deg,#f8fbff,#fff7fb); color: #334155; }
    .lea-memory-tools-title { font-size: 12px; font-weight: 800; margin-bottom: 7px; color: #4338ca; }
    .lea-memory-search-row { display: flex; gap: 6px; }
    .lea-memory-search-row input { min-width: 0; flex: 1; border: 1px solid #cbd5e1; border-radius: 9px; padding: 8px 9px; font: inherit; font-size: 12px; background: white; color: #1e293b; }
    .lea-memory-search-row button, .lea-memory-actions button { border: 0; border-radius: 9px; padding: 8px 10px; background: #4f46e5; color: white; font-size: 11px; font-weight: 700; cursor: pointer; }
    .lea-memory-actions { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 7px; }
    .lea-memory-actions button { background: #e0e7ff; color: #3730a3; }
    .lea-memory-actions button:last-child { background: #fee2e2; color: #991b1b; }
    #lea-memory-result { display: none; max-height: 150px; overflow: auto; white-space: pre-wrap; margin-top: 8px; padding: 8px; border-radius: 8px; background: #fff; border: 1px solid #e2e8f0; font-size: 11.5px; line-height: 1.5; }
    @media (max-width: 480px) { .lea-memory-search-row { flex-direction: column; } .lea-memory-search-row button { width: 100%; } }
        .lea-face-wrap {
            width: 142px;
            height: 142px;
            border-radius: 50%;
            border: 3px solid #38BDF8;
            background: linear-gradient(180deg, #E0F2FE 0%, #FCE7F3 100%);
            overflow: hidden;
            box-shadow: 0 6px 18px rgba(56, 189, 248, 0.25);
            transition: box-shadow 0.2s ease, border-color 0.2s ease;
        }
        .lea-face-wrap.is-speaking {
            border-color: #0284C7;
            box-shadow: 0 0 22px rgba(56, 189, 248, 0.5);
        }
        .lea-face-wrap.is-listening {
            border-color: #10B981;
            box-shadow: 0 0 22px rgba(16, 185, 129, 0.45);
        }
        .lea-controls-row {
            display: flex;
            flex-wrap: wrap;
            gap: 8px;
            margin-bottom: 8px;
        }
        .lea-btn-primary {
            background: #4F46E5;
            color: #FFFFFF;
            border: none;
            border-radius: 12px;
            padding: 9px 14px;
            font-size: 12.5px;
            font-weight: 800;
            cursor: pointer;
        }
        .lea-btn-pause {
            background: #F59E0B;
            color: #FFFFFF;
            border: none;
            border-radius: 12px;
            padding: 9px 12px;
            font-size: 12.5px;
            font-weight: 800;
            cursor: pointer;
            display: none;
        }
        .lea-btn-stop {
            background: #E11D48;
            color: #FFFFFF;
            border: none;
            border-radius: 12px;
            padding: 9px 12px;
            font-size: 12.5px;
            font-weight: 800;
            cursor: pointer;
            display: none;
        }
        .lea-spoken-status {
            font-size: 12px;
            font-weight: 800;
            color: #334155;
            margin-bottom: 6px;
        }
        .lea-msg-form {
            display: flex;
            gap: 6px;
            margin-bottom: 10px;
        }

.lea-msg-input {
            flex: 1;
            min-width: 0;
            border: 2px solid #67E8F9;
            border-radius: 12px;
            padding: 10px 12px;
            font-size: 13.5px;
            font-weight: 700;
            color: #0F172A;
            background: #FFFFFF;
        }
        .lea-mic-btn, .lea-send-btn {
            min-width: 44px;
            min-height: 44px;
            border-radius: 12px;
            font-size: 15px;
            font-weight: 800;
            cursor: pointer;
            border: 2px solid;
        }
        .lea-mic-btn.is-listening {
            background: #059669;
            border-color: #047857;
            color: #FFFFFF;
        }
        .lea-send-btn {
            background: #0284C7;
            border-color: #0369A1;
            color: #FFFFFF;
            padding: 0 14px;
        }
        .lea-selector-label {
            font-size: 12px;
            font-weight: 800;
            color: #334155;
            margin: 6px 0 4px 0;
        }
        .lea-lang-grid {
            display: grid;
            grid-template-columns: repeat(5, minmax(0, 1fr));
            gap: 6px;
            margin-bottom: 8px;
        }
        .lea-dur-grid {
            display: grid;
            grid-template-columns: repeat(4, minmax(0, 1fr));
            gap: 6px;
            margin-bottom: 10px;
        }
        .lea-chip-btn {
            border: 2px solid #CBD5E1;
            background: #FFFFFF;
            color: #1E293B;
            border-radius: 11px;
            padding: 7px 4px;
            font-size: 11.5px;
            font-weight: 800;
            cursor: pointer;
            text-align: center;
        }
        .lea-chip-btn.active-lang {
            background: #4F46E5;
            border-color: #4338CA;
            color: #FFFFFF;
        }
        .lea-chip-btn.active-dur {
            background: #E11D48;
            border-color: #BE123C;
            color: #FFFFFF;
        }
        .lea-output-box {
            background: #FFFFFF;
            border: 2px solid #BAE6FD;
            border-radius: 14px;
            padding: 12px;
            font-size: 13.5px;
            line-height: 1.6;
            color: #1E293B;
        }
        .lea-output-box.out-of-scope {
            background: #FFF1F2;
            border-color: #FDA4AF;
            color: #881337;
            font-weight: 800;
        }
        .lea-active-word {
            background: #FDE68A;
            color: #1E1B4B;
            font-weight: 900;
            padding: 1px 4px;
            border-radius: 4px;
        }
        .lea-kw-links {
            display: flex;
            flex-direction: column;
            gap: 5px;
            margin-bottom: 10px;
        }
        .lea-kw-link {
            display: block;
            text-decoration: none;
            background: #EFF6FF;
            border: 1.5px solid #93C5FD;
            border-radius: 10px;
            padding: 6px 10px;
            font-size: 12px;
            font-weight: 700;
            color: #1E3A8A;
        }
        .lea-kw-link:hover { background: #DBEAFE; }

        body.bonne-vacance-mode {
            background: linear-gradient(135deg, #FEF08A 0%, #FDBA74 30%, #F9A8D4 65%, #7DD3FC 100%) !important;
            background-attachment: fixed !important;
        }
        .container.bonne-vacance-mode,
        .app-container.bonne-vacance-mode {
            border: 4px solid #F59E0B !important;
            background: linear-gradient(180deg, rgba(255, 251, 235, 0.97) 0%, rgba(255, 255, 255, 0.97) 55%, rgba(240, 249, 255, 0.97) 100%) !important;
            box-shadow: 0 18px 46px rgba(217, 119, 6, 0.30) !important;
        }
        .bonne-vacance-global-banner {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            justify-content: space-between;
            gap: 8px;
            background: linear-gradient(90deg, #F59E0B 0%, #EC4899 52%, #0EA5E9 100%);
            color: #FFFFFF;
            border-radius: 16px;
            padding: 10px 16px;
            margin-bottom: 14px;
            font-size: 14px;
            font-weight: 800;
            box-shadow: 0 6px 18px rgba(236, 72, 153, 0.25);
        }
        .bonne-vacance-card {
            background: linear-gradient(135deg, #FEF3C7 0%, #FCE7F3 50%, #E0F2FE 100%);
            border: 4px solid #F59E0B;
            border-radius: 22px;
            padding: 20px 16px;
            text-align: center;
            box-shadow: 0 10px 28px rgba(245, 158, 11, 0.24);
        }
        .bonne-vacance-pill {
            display: inline-block;
            background: linear-gradient(90deg, #E11D48, #D97706);
            color: #FFFFFF;
            font-size: 12px;
            font-weight: 800;
            letter-spacing: 0.5px;
            padding: 5px 14px;
            border-radius: 999px;
            margin-bottom: 10px;
        }
        .bonne-vacance-title {
            font-size: clamp(28px, 6vw, 44px);
            font-weight: 900;
            line-height: 1.15;
            margin: 4px 0 8px 0;
            background: linear-gradient(90deg, #E11D48 0%, #D97706 48%, #0284C7 100%);
            -webkit-background-clip: text;
            background-clip: text;
            color: transparent;
        }
        .bonne-vacance-subtitle {
            font-size: 14.5px;
            font-weight: 700;
            color: #334155;
            margin-bottom: 12px;
            line-height: 1.5;
        }
        .bonne-vacance-chips {
            display: flex;
            flex-wrap: wrap;
            justify-content: center;
            gap: 8px;
        }
        .bonne-vacance-chip {
            background: rgba(255, 255, 255, 0.9);
            border: 2px solid #FBBF24;
            border-radius: 12px;
            padding: 6px 12px;
            font-size: 12px;
            font-weight: 800;
            color: #92400E;
        }
        .lea-chat-thread {
            max-height: 240px;
            overflow-y: auto;
            display: flex;
            flex-direction: column;
            gap: 8px;
            margin-bottom: 10px;
            padding: 10px;
            background: #F8FAFC;
            border: 2px solid #BAE6FD;
            border-radius: 14px;
        }
        .lea-chat-msg {
            border-radius: 12px;
            padding: 8px 11px;
            font-size: 13px;
            line-height: 1.5;
            white-space: pre-line;
        }
        .lea-chat-msg.is-user {
            align-self: flex-end;
            max-width: 86%;
            background: #E0E7FF;
            border: 1.5px solid #A5B4FC;
            color: #1E1B4B;
            font-weight: 700;
        }
        .lea-chat-msg.is-lea {
            align-self: flex-start;
            max-width: 94%;
            background: #FFFFFF;
            border: 1.5px solid #BAE6FD;
            color: #1E293B;
        }
        .lea-chat-role {
            display: block;
            font-size: 10.5px;
            font-weight: 800;
            text-transform: uppercase;
            color: #64748B;
            margin-bottom: 2px;
        }
    
/* Les leçons Addition sont accessibles comme les autres leçons. */
.btn-addition-verrouillee { opacity:1 !important; cursor:pointer !important; filter:none !important; pointer-events:auto !important; }

      /* === V59 : Indicateur ChatGPT (point bleu pulsant + petit texte + écriture progressive) === */
      @keyframes leaBlueDotPulse {
        0%, 100% {
          transform: scale(0.86);
          box-shadow: 0 0 0 0 rgba(59, 130, 246, 0.55);
          opacity: 0.85;
        }
        50% {
          transform: scale(1.16);
          box-shadow: 0 0 0 7px rgba(59, 130, 246, 0);
          opacity: 1;
        }
      }
      .lea-stream-status {
        display: block;
        font-size: 11.5px;
        font-weight: 600;
        color: #2563eb;
        letter-spacing: 0.2px;
        margin-bottom: 5px;
        opacity: 0.92;
      }
      .lea-blue-dot {
        display: inline-block;
        width: 12px;
        height: 12px;
        border-radius: 50%;
        background: #2563eb;
        animation: leaBlueDotPulse 1.25s ease-in-out infinite;
        vertical-align: middle;
      }
      .lea-blue-dot.is-inline {
        width: 9px;
        height: 9px;
        margin-left: 5px;
        vertical-align: -1px;
      }
      .lea-stream-wrap {
        white-space: pre-line;
      }
      /* === V60 : Indicateur ChatGPT directement visible dans l'index === */
      .lea-live-indicator {
        display: flex;
        flex-direction: column;
        align-items: flex-start;
        justify-content: center;
        gap: 2px;
        margin: 8px 0 10px 0;
        padding: 8px 12px;
        border-radius: 12px;
        background: rgba(37, 99, 235, 0.08);
        border: 1px solid rgba(37, 99, 235, 0.22);
      }
      .lea-live-indicator .lea-stream-status {
        margin-bottom: 3px;
      }
      .lea-live-indicator.is-active {
        background: rgba(37, 99, 235, 0.14);
        border-color: rgba(37, 99, 235, 0.45);
      }
    </style>

<style id="verjo-android-framing">
/* === V62 : Encadrement Android toutes résolutions (320px → tablettes, portrait & paysage, 100% hors-ligne) === */
html {
  width: 100%;
  max-width: 100%;
  overflow-x: hidden;
  overflow-x: clip;
  -webkit-text-size-adjust: 100%;
  text-size-adjust: 100%;
}
body {
  width: 100%;
  max-width: 100%;
  min-height: 100vh;
  min-height: 100dvh;
  overflow-x: hidden;
  overflow-x: clip;
  padding:
    max(12px, env(safe-area-inset-top))
    max(12px, env(safe-area-inset-right))
    max(18px, env(safe-area-inset-bottom))
    max(12px, env(safe-area-inset-left));
}
.container,
.app-container {
  width: 100% !important;
  max-width: min(760px, 100%) !important;
  min-width: 0;
  margin-left: auto;
  margin-right: auto;
  box-sizing: border-box;
  overflow-x: hidden;
  overflow-x: clip;
  overflow-wrap: anywhere;
  word-wrap: break-word;
}
.cadre-menu,
.boscher-reader-panel,
.lea-chat-box,
.lea-chat-card,
.lea-chat-panel,
.lea-chat-thread,
.lea-memory-box,
.lea-memory-panel,
.lea-live-indicator,
.lea-msg-form,
.pdf-page-wrap,
.revision-countdown-grid,
.modal-content,
.pdf-modal-body {
  max-width: 100%;
  min-width: 0;
  box-sizing: border-box;
}
img,
svg,
video,
canvas,
iframe {
  max-width: 100%;
  height: auto;
}
table {
  max-width: 100%;
}
.pdf-page-wrap,
.table-calc-wrap {
  max-width: 100%;
  overflow-x: auto;
  -webkit-overflow-scrolling: touch;
}
h1, h2, h3, h4, p, label, span, a, button,
.btn-bleu, .btn-corail, .btn-rose, .btn-choose, .btn-retour,
.lea-chat-msg, .lea-live-status, .lea-stream-status {
  overflow-wrap: anywhere;
  word-break: break-word;
}
.lea-msg-form {
  width: 100%;
  flex-wrap: nowrap;
}
.lea-msg-input {
  flex: 1 1 auto;
  min-width: 0 !important;
  max-width: 100%;
}
.lea-mic-btn,
.lea-send-btn {
  flex: 0 0 auto;
}
.lea-chat-msg.is-lea,
.lea-chat-msg.is-user {
  max-width: 96% !important;
  overflow-wrap: anywhere;
}
/* Téléphones Android standards & compacts (<= 480px) */
@media (max-width: 480px) {
  body {
    padding:
      max(8px, env(safe-area-inset-top))
      max(8px, env(safe-area-inset-right))
      max(14px, env(safe-area-inset-bottom))
      max(8px, env(safe-area-inset-left));
  }
  .container,
  .app-container {
    padding: 14px !important;
    border-width: 2px !important;
    border-radius: 18px !important;
  }
  .cadre-menu {
    padding: 11px !important;
    border-width: 2px !important;
    border-radius: 15px !important;
  }
  h1.titre-principal {
    font-size: clamp(18px, 5.2vw, 22px) !important;
  }
  .titre-lecon {
    font-size: clamp(15px, 4.4vw, 18px) !important;
  }
  .btn-bleu, .btn-corail, .btn-rose, .btn-choose, .btn-retour {
    padding: 10px 10px !important;
    font-size: clamp(13.5px, 3.8vw, 15.5px) !important;
  }
  .lea-live-indicator {
    padding: 8px 10px;
  }
  .lea-send-btn {
    padding: 0 11px !important;
    font-size: 13.5px !important;
  }
}
/* Petits écrans Android (<= 360px, ex. 320px / 340px / 360px) */
@media (max-width: 360px) {
  body {
    padding:
      max(5px, env(safe-area-inset-top))
      max(5px, env(safe-area-inset-right))
      max(10px, env(safe-area-inset-bottom))
      max(5px, env(safe-area-inset-left));
  }
  .container,
  .app-container {
    padding: 10px !important;
    border-radius: 14px !important;
  }
  .cadre-menu {
    padding: 8px !important;
    border-radius: 12px !important;
  }
  .lea-msg-form {
    flex-wrap: wrap;
    gap: 6px;
  }
  .lea-msg-input {
    flex: 1 1 100%;
    width: 100%;
  }
  .lea-mic-btn {
    flex: 0 0 46px;
  }
  .lea-send-btn {
    flex: 1 1 auto;
    min-height: 42px;
  }
  .revision-countdown-grid {
    gap: 4px !important;
  }
  .boscher-reader-actions {
    flex-direction: column;
  }
}
/* Mode paysage Android (faible hauteur) */
@media (max-height: 520px) and (orientation: landscape) {
  body {
    padding:
      max(6px, env(safe-area-inset-top))
      max(12px, env(safe-area-inset-right))
      max(10px, env(safe-area-inset-bottom))
      max(12px, env(safe-area-inset-left));
  }
  .container,
  .app-container {
    max-width: min(860px, 100%) !important;
    padding: 12px !important;
  }
}
/* Tablettes & grands écrans (>= 768px) */
@media (min-width: 768px) {
  .container,
  .app-container {
    max-width: 760px !important;
    padding: 24px;
  }
}
</style>

<style id="verjo-lea-chat-layout-dark">
:root {
  color-scheme: light dark;
}

/* ===== v63 : Encadrement des messages (en haut) et du champ de texte (en bas) ===== */
.lea-messages-box {
  background: #F8FAFC;
  border: 2px solid #7DD3FC;
  border-radius: 14px;
  padding: 10px;
  margin: 8px 0 6px 0;
  box-shadow: 0 2px 8px rgba(2, 132, 199, 0.10);
  max-width: 100%;
  min-width: 0;
  box-sizing: border-box;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.lea-messages-box .lea-live-indicator {
  margin: 0;
}

.lea-messages-box .lea-chat-thread {
  margin-bottom: 0;
  min-height: 92px;
  max-height: 280px;
  overflow-y: auto;
  padding: 4px 2px;
  scroll-behavior: smooth;
}

.lea-messages-box .lea-output-box {
  margin: 0;
}

.lea-messages-box .lea-output-box:empty {
  display: none;
}

.lea-composer-box {
  background: #FFFFFF;
  border: 2px solid #38BDF8;
  border-radius: 14px;
  padding: 8px;
  margin-top: 10px;
  box-shadow: 0 3px 12px rgba(15, 23, 42, 0.10);
  max-width: 100%;
  min-width: 0;
  box-sizing: border-box;
}

.lea-composer-box .lea-msg-form {
  margin-bottom: 0;
}

.lea-composer-box .lea-msg-input {
  background: #F8FAFC;
  border: 1.5px solid #67E8F9;
  color: #0F172A;
  transition: border-color 0.2s ease, box-shadow 0.2s ease;
}

.lea-composer-box .lea-msg-input:focus {
  outline: none;
  border-color: #0284C7;
  box-shadow: 0 0 0 3px rgba(2, 132, 199, 0.20);
}

.lea-composer-box #lea-mic-note {
  margin: 6px 0 0 0 !important;
}

/* ===== v63 : Support complet du mode sombre (Android / système / classe manuelle) ===== */
@media (prefers-color-scheme: dark) {
  body {
    background-color: #0B1120 !important;
    background-image: none !important;
    color: #F1F5F9 !important;
  }

  .container,
  .app-container {
    background: #0F172A !important;
    color: #F1F5F9 !important;
    border-color: #334155 !important;
    box-shadow: 0 8px 28px rgba(0, 0, 0, 0.50) !important;
  }

  .cadre-menu,
  .lea-panel,
  .lea-assistant-card,
  #lea-assistant-card,
  .lea-card {
    background: #111827 !important;
    color: #F1F5F9 !important;
    border-color: #334155 !important;
  }

  .lea-spoken-status,
  .lea-selector-label,
  .lea-live-subtitle {
    color: #CBD5E1 !important;
  }

  .lea-messages-box {
    background: #0F172A !important;
    border-color: #38BDF8 !important;
    box-shadow: 0 4px 16px rgba(0, 0, 0, 0.45) !important;
  }

  .lea-live-indicator {
    background: rgba(37, 99, 235, 0.20) !important;
    border-color: rgba(96, 165, 250, 0.55) !important;
  }

  .lea-live-indicator.is-active {
    background: rgba(37, 99, 235, 0.32) !important;
    border-color: #60A5FA !important;
  }

  .lea-stream-status,
  #lea-live-status {
    color: #93C5FD !important;
  }

  .lea-blue-dot {
    background: #3B82F6 !important;
    box-shadow: 0 0 8px rgba(59, 130, 246, 0.75) !important;
  }

  .lea-chat-thread {
    background: transparent !important;
    color: #F1F5F9 !important;
  }

  .lea-chat-msg.is-lea {
    background: #1E293B !important;
    border-color: #334155 !important;
    color: #F1F5F9 !important;
  }

  .lea-chat-msg.is-lea .lea-chat-role {
    color: #38BDF8 !important;
  }

  .lea-chat-msg.is-user {
    background: #1E3A8A !important;
    border-color: #3B82F6 !important;
    color: #EFF6FF !important;
  }

  .lea-chat-msg.is-user .lea-chat-role {
    color: #BFDBFE !important;
  }

  .lea-output-box {
    background: #1E293B !important;
    border-color: #38BDF8 !important;
    color: #F1F5F9 !important;
  }

  .lea-output-box.out-of-scope {
    background: #4C0519 !important;
    border-color: #FB7185 !important;
    color: #FFE4E6 !important;
  }

  .lea-composer-box {
    background: #1E293B !important;
    border-color: #38BDF8 !important;
    box-shadow: 0 4px 16px rgba(0, 0, 0, 0.48) !important;
  }

  .lea-composer-box .lea-msg-input,
  #lea-msg-input {
    background: #0F172A !important;
    border-color: #475569 !important;
    color: #F8FAFC !important;
  }

  .lea-composer-box .lea-msg-input::placeholder,
  #lea-msg-input::placeholder {
    color: #94A3B8 !important;
  }

  .lea-composer-box .lea-msg-input:focus,
  #lea-msg-input:focus {
    border-color: #38BDF8 !important;
    box-shadow: 0 0 0 3px rgba(56, 189, 248, 0.25) !important;
  }

  .lea-mic-btn,
  #lea-mic-btn {
    background: #334155 !important;
    border-color: #64748B !important;
    color: #F8FAFC !important;
  }

  .lea-mic-btn.is-listening,
  #lea-mic-btn.is-listening {
    background: #059669 !important;
    border-color: #34D399 !important;
    color: #FFFFFF !important;
  }

  .lea-send-btn,
  #lea-send-btn {
    background: #2563EB !important;
    border-color: #60A5FA !important;
    color: #FFFFFF !important;
  }

  #lea-mic-note {
    color: #FCD34D !important;
  }

  .lea-chip-btn {
    background: #1E293B !important;
    border-color: #475569 !important;
    color: #E2E8F0 !important;
  }

  .lea-chip-btn.active-lang {
    background: #0284C7 !important;
    border-color: #38BDF8 !important;
    color: #FFFFFF !important;
  }

  .lea-kw-link {
    background: #1E293B !important;
    border-color: #38BDF8 !important;
    color: #BAE6FD !important;
  }
}

html.dark-mode .lea-messages-box,
body.dark-mode .lea-messages-box,
[data-theme="dark"] .lea-messages-box {
  background: #0F172A !important;
  border-color: #38BDF8 !important;
}

html.dark-mode .lea-composer-box,
body.dark-mode .lea-composer-box,
[data-theme="dark"] .lea-composer-box {
  background: #1E293B !important;
  border-color: #38BDF8 !important;
}

html.dark-mode .lea-composer-box .lea-msg-input,
body.dark-mode .lea-composer-box .lea-msg-input,
[data-theme="dark"] .lea-composer-box .lea-msg-input {
  background: #0F172A !important;
  border-color: #475569 !important;
  color: #F8FAFC !important;
}
</style>

</head>
<body>
    <div class="container">
        <div id="revision-countdown-slot" class="revision-countdown-reserved"></div>

        <!-- NARRATEUR GENERAL CONSERVE & INDEPENDANT -->
        <div class="verjo-narratrice-bar" role="region" aria-label="Narratrice générale de la page">
            <span class="verjo-narratrice-title">🎙️ Narratrice générale de VerjoOnlyElevenProgram · Voix hors-ligne</span>
            <div class="verjo-narratrice-actions">
                <button type="button" id="btn-narratrice-lire" class="verjo-narr-btn">🔊 Écouter la narratrice</button>
                <button type="button" id="btn-narratrice-stop" class="verjo-narr-btn verjo-narr-stop">⏹️ Arrêter</button>
            </div>
        </div>

        <!-- ASSISTANT IA FILLE : PROFESSEURE LEA (100% HORS-LIGNE, BOUCHE SYNCHRONISEE PAR MOT) -->
        <section class="lea-ia-card" id="lea-teacher-panel" role="region" aria-label="Professeure Léa IA VerjoOnlyElevenProgram">
            <div class="lea-ia-header">
                <div>
                    <div class="lea-ia-title">👩🏻‍🏫 Professeure Léa · Conversation &amp; Programme 11ème</div>
                    <div class="lea-ia-subtitle" id="lea-route-label">Vie quotidienne (bonjour, repas, météo…) · Fenêtre de contexte active · 5 langues</div>
                </div>
                <button type="button" id="lea-btn-explain-page" class="lea-chip-btn" style="padding:7px 12px; border-color:#38BDF8; color:#0369A1;">📖 Expliquer cette page</button>
            </div>

            <div class="lea-ia-top-grid">
                <div class="lea-face-column">
                <div class="lea-face-wrap" id="lea-face-wrap" data-mouth-state="rest" data-spoken-word="">
                    <svg viewBox="0 0 220 220" width="100%" height="100%" aria-label="Visage animé de Professeure Léa">
                        <defs>
                            <linearGradient id="leaHair" x1="0%" y1="0%" x2="100%" y2="100%">
                                <stop offset="0%" stop-color="#5C3A28"/>
                                <stop offset="50%" stop-color="#3F2417"/>
                                <stop offset="100%" stop-color="#26140C"/>
                            </linearGradient>
                            <linearGradient id="leaSkin" x1="0%" y1="0%" x2="0%" y2="100%">
                                <stop offset="0%" stop-color="#FFE6D5"/>
                                <stop offset="65%" stop-color="#FAD0B8"/>
                                <stop offset="100%" stop-color="#F2B89B"/>
                            </linearGradient>
                            <linearGradient id="leaJacket" x1="0%" y1="0%" x2="100%" y2="100%">
                                <stop offset="0%" stop-color="#2563EB"/>
                                <stop offset="100%" stop-color="#4F46E5"/>
                            </linearGradient>
                        </defs>
                        <circle cx="110" cy="110" r="110" fill="#EFF6FF"/>
                        <path d="M44 92 C36 142, 34 188, 52 214 L168 214 C186 188, 184 142, 176 92 C166 42, 54 42, 44 92 Z" fill="url(#leaHair)"/>
                        <path d="M46 220 C52 182, 76 172, 110 172 C144 172, 168 182, 174 220 Z" fill="url(#leaJacket)"/>
                        <path d="M84 173 L110 198 L136 173 L126 168 L110 183 L94 168 Z" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="1.2"/>
                        <path d="M97 154 L97 177 Q110 186 123 177 L123 154 Z" fill="#F5C0A3"/>
                        <rect x="54" y="98" width="12" height="26" rx="6" fill="#818CF8" stroke="#FFFFFF" stroke-width="2"/>
                        <rect x="154" y="98" width="12" height="26" rx="6" fill="#818CF8" stroke="#FFFFFF" stroke-width="2"/>
                        <path id="lea-face-oval" d="M67 96 C67 60, 153 60, 153 96 C153 132, 134 159, 110 159 C86 159, 67 132, 67 96 Z" fill="url(#leaSkin)"/>
                        <ellipse cx="83" cy="122" rx="9" ry="5" fill="#FB7185" opacity="0.28"/>
                        <ellipse cx="137" cy="122" rx="9" ry="5" fill="#FB7185" opacity="0.28"/>
                        <path d="M79 92 Q89 86.5 99 90.5" fill="none" stroke="#4A2C1D" stroke-width="2.4" stroke-linecap="round"/>
                        <path d="M121 90.5 Q131 86.5 141 92" fill="none" stroke="#4A2C1D" stroke-width="2.4" stroke-linecap="round"/>
                        <g id="lea-eyes-open">
                            <ellipse cx="89" cy="105" rx="10" ry="9" fill="#FFFFFF"/>
                            <circle cx="89.5" cy="105.5" r="6.3" fill="#1D4ED8"/>
                            <circle cx="89.5" cy="106" r="3" fill="#0F172A"/>
                            <circle cx="87" cy="102.5" r="2.2" fill="#FFFFFF"/>
                            <path d="M78 102 Q89 94.5 100 102" fill="none" stroke="#2D1910" stroke-width="2.6" stroke-linecap="round"/>
                            <ellipse cx="131" cy="105" rx="10" ry="9" fill="#FFFFFF"/>
                            <circle cx="130.5" cy="105.5" r="6.3" fill="#1D4ED8"/>
                            <circle cx="130.5" cy="106" r="3" fill="#0F172A"/>
                            <circle cx="128" cy="102.5" r="2.2" fill="#FFFFFF"/>
                            <path d="M120 102 Q131 94.5 142 102" fill="none" stroke="#2D1910" stroke-width="2.6" stroke-linecap="round"/>
                        </g>
                        <path d="M109 116 Q107 123 111.5 124.5" fill="none" stroke="#DC987A" stroke-width="1.9" stroke-linecap="round"/>
                        <g id="lea-mouth-group">
                            <path d="M97 139.5 Q110 145.5 123 139.5" fill="none" stroke="#D9466E" stroke-width="2.6" stroke-linecap="round"/>
                        </g>
                        <path d="M57 98 C56 54, 85 36, 110 36 C135 36, 164 54, 163 98 C156 76, 141 64, 127 62 C119 72, 108 77, 94 79 C82 81, 69 80, 57 98 Z" fill="url(#leaHair)"/>
                        <g transform="translate(136, 67) rotate(16)">
                            <rect x="-10" y="-3" width="20" height="6" rx="3" fill="#FF2E93" stroke="#FFF1F2" stroke-width="1"/>
                            <circle cx="-6" cy="0" r="2.2" fill="#FDE047"/>
                        </g>
                    </svg>
                </div>
                <div id="lea-live-subtitle" class="lea-live-subtitle" lang="fr" aria-live="polite">Léa vous répond en français · Sous-titre en direct</div>
                </div>

                <div>
                    <div class="lea-controls-row">
                        <button type="button" id="lea-btn-speak" class="lea-btn-primary">🔊 Écouter Léa</button>
                        <button type="button" id="lea-btn-pause" class="lea-btn-pause">⏸️ Pause</button>
                        <button type="button" id="lea-btn-stop" class="lea-btn-stop">⏹️ Stop</button>
                    </div>
                    <div class="lea-spoken-status" id="lea-spoken-status">🇫🇷 Français · Conversation prête (100% hors-ligne)</div>

                    <div class="lea-messages-box" id="lea-messages-box">
                        <div id="lea-live-indicator" class="lea-live-indicator" aria-live="polite">
                            <span id="lea-live-status" class="lea-stream-status">Léa est prête à répondre…</span>
                            <span id="lea-live-dot" class="lea-blue-dot" aria-hidden="true"></span>
                        </div>
                        <div class="lea-chat-thread" id="lea-chat-thread" aria-live="polite"></div>
                        <div class="lea-output-box" id="lea-output-box"></div>
                    </div>
                </div>
            </div>

            <div class="lea-selector-label">🌐 Choisir la langue de réponse et de traduction :</div>
            <div class="lea-lang-grid" id="lea-lang-grid">
                <button type="button" class="lea-chip-btn active-lang" data-lang="fr">🇫🇷 Français</button>
                <button type="button" class="lea-chip-btn" data-lang="en">🇬🇧 Anglais</button>
                <button type="button" class="lea-chip-btn" data-lang="es">🇪🇸 Espagnol</button>
                <button type="button" class="lea-chip-btn" data-lang="zh">🇨🇳 Chinois</button>
                <button type="button" class="lea-chip-btn" data-lang="mg">🇲🇬 Malagasy</button>
            </div>


            <div class="lea-kw-links" id="lea-kw-links" style="display:none;"></div>
            <div class="lea-composer-box" id="lea-composer-box">
                <form class="lea-msg-form" id="lea-msg-form">
                    <textarea id="lea-msg-input" class="lea-msg-input" rows="1" aria-label="Message à Léa" placeholder="Parle de tout (Entrée pour une nouvelle ligne, Ctrl + Entrée pour envoyer)"></textarea>
                    <button type="button" id="lea-mic-btn" class="lea-mic-btn" title="Parler au micro">🎤</button>
                    <button type="submit" id="lea-send-btn" class="lea-send-btn">Envoyer</button>
                </form>
                <div id="lea-mic-note" style="display:none; font-size:11.5px; font-weight:700; color:#92400E; margin-bottom:6px;"></div>
            </div>
        </section>

        <main id="verjo-curriculum-main">
            {{ contenu|safe }}
        </main>
    </div>

    <script>
    (function() {
      const PDF_IDB_NAME = "verjo-offline-pdf-db";
      const PDF_IDB_PDF_STORE = "pdfs";
      const PDF_IDB_SCRIPT_STORE = "scripts";
      const ALL_PROGRAM_PDF_GROUPS = [
        ["./carot.pdf", "/pdf/carot.pdf", "./pdfs/carot.pdf"],
        ["./school bag.pdf", "./school_bag.pdf", "/pdf/school bag.pdf", "./pdfs/school bag.pdf"],
        ["./Etape d'une fille.pdf", "./Etape_d_une_fille.pdf", "/pdf/Etape d'une fille.pdf", "./pdfs/Etape d'une fille.pdf"],
        ["./Fille.pdf", "./fille.pdf", "/pdf/Fille.pdf", "./pdfs/Fille.pdf"],
        ["./crayon.pdf", "./Crayon.pdf", "/pdf/crayon.pdf", "./pdfs/crayon.pdf"],
        ["./crayon1.pdf", "./Crayon1.pdf", "/pdf/crayon1.pdf", "./pdfs/crayon1.pdf"],
        ["./princesse.pdf", "./Princesse.pdf", "/pdf/princesse.pdf", "./pdfs/princesse.pdf"],
        ["./princesse1.pdf", "./Princesse1.pdf", "/pdf/princesse1.pdf", "./pdfs/princesse1.pdf"],
        ["./fraise1.pdf", "./Fraise1.pdf", "/pdf/fraise1.pdf", "./pdfs/fraise1.pdf", "./fraise1_ce37244b.pdf", "./assets/aistudio/fraise1_ce37244b.pdf"],
        ["./fraise.pdf", "./Fraise.pdf", "/pdf/fraise.pdf", "./pdfs/fraise.pdf", "./fraise_8a13cc81.pdf", "./assets/aistudio/fraise_8a13cc81.pdf"],
        ["./panda1.pdf", "./Panda1.pdf", "/pdf/panda1.pdf", "./pdfs/panda1.pdf", "./panda1_78633843.pdf", "./assets/aistudio/panda1_78633843.pdf"],
        ["./panda.pdf", "./Panda.pdf", "/pdf/panda.pdf", "./pdfs/panda.pdf", "./panda_fb09720f.pdf", "./assets/aistudio/panda_fb09720f.pdf"],
        ["./Gomme1.pdf", "./gomme1.pdf", "/pdf/Gomme1.pdf", "./pdfs/Gomme1.pdf", "./Gomme1_82122170.pdf", "./assets/aistudio/Gomme1_82122170.pdf"],
        ["./Gomme.pdf", "./gomme.pdf", "/pdf/Gomme.pdf", "./pdfs/Gomme.pdf", "./Gomme_af0824dc.pdf", "./assets/aistudio/Gomme_af0824dc.pdf"]
      ];

      function openPdfDb() {
        return new Promise(function(resolve, reject) {
          if (!window.indexedDB) return reject(new Error("IndexedDB unavailable"));
          const req = indexedDB.open(PDF_IDB_NAME, 1);
          req.onupgradeneeded = function() {
            const db = req.result;
            if (!db.objectStoreNames.contains(PDF_IDB_PDF_STORE)) db.createObjectStore(PDF_IDB_PDF_STORE);
            if (!db.objectStoreNames.contains(PDF_IDB_SCRIPT_STORE)) db.createObjectStore(PDF_IDB_SCRIPT_STORE);
          };
          req.onsuccess = function() { resolve(req.result); };
          req.onerror = function() { reject(req.error); };
        });
      }
      async function idbRead(storeName, key) {
        try {
          const db = await openPdfDb();
          return await new Promise(function(resolve) {
            const tx = db.transaction(storeName, "readonly");
            const req = tx.objectStore(storeName).get(key);
            req.onsuccess = function() { resolve(req.result || null); };
            req.onerror = function() { resolve(null); };
          });
        } catch (e) { return null; }
      }
      async function idbWrite(storeName, key, val) {
        try {
          const db = await openPdfDb();
          await new Promise(function(resolve) {
            const tx = db.transaction(storeName, "readwrite");
            tx.objectStore(storeName).put(val, key);
            tx.oncomplete = function() { resolve(); };
            tx.onerror = function() { resolve(); };
          });
        } catch (e) {}
      }

      function encodeCandidateUrl(rawPath) {
        let base = rawPath;
        try { base = decodeURIComponent(rawPath); } catch (e) {
          try { base = decodeURI(rawPath); } catch (e2) { base = rawPath; }
        }
        return encodeURI(base).replace(/'/g, "%27");
      }
      function extractFileName(rawPath) {
        const clean = (rawPath || "").split("?")[0].split("#")[0];
        const base = clean.substring(clean.lastIndexOf("/") + 1) || "document.pdf";
        try { return decodeURIComponent(base); } catch (e) { return base; }
      }
      function normalizePdfKey(rawPath) {
        return extractFileName(rawPath)
          .toLowerCase()
          .replace(/['\u2019\u2018_\\s]+/g, " ")
          .trim();
      }
      function isPdf(buf) {
        if (!buf || buf.byteLength < 5) return false;
        const b = new Uint8Array(buf, 0, Math.min(buf.byteLength, 32));
        for (let i = 0; i <= b.length - 5; i++) {
          if (b[i] === 0x25 && b[i + 1] === 0x50 && b[i + 2] === 0x44 && b[i + 3] === 0x46 && b[i + 4] === 0x2D) return true;
        }
        return false;
      }
      function isValidJsText(text) {
        if (!text || text.trim().length < 20) return false;
        const head = text.trim().slice(0, 64).toLowerCase();
        return !head.startsWith("<!doctype") && !head.startsWith("<html");
      }
      async function fetchArrayBufferSafe(url) {
        try {
          const r = await fetch(url);
          if (!r || !r.ok) return null;
          return await r.arrayBuffer();
        } catch (e) {}
        return await new Promise(function(resolve) {
          try {
            const xhr = new XMLHttpRequest();
            xhr.open("GET", url, true);
            xhr.responseType = "arraybuffer";
            xhr.onload = function() { resolve((xhr.status === 200 || xhr.status === 0) && xhr.response ? xhr.response : null); };
            xhr.onerror = function() { resolve(null); };
            xhr.send();
          } catch (e) { resolve(null); }
        });
      }
      async function fetchTextSafe(url) {
        try {
          const r = await fetch(url);
          if (!r || !r.ok) return null;
          return await r.text();
        } catch (e) {}
        return await new Promise(function(resolve) {
          try {
            const xhr = new XMLHttpRequest();
            xhr.open("GET", url, true);
            xhr.onload = function() { resolve((xhr.status === 200 || xhr.status === 0) && xhr.responseText ? xhr.responseText : null); };
            xhr.onerror = function() { resolve(null); };
            xhr.send();
          } catch (e) { resolve(null); }
        });
      }
      function loadScriptTag(s) {
        return new Promise(function(res, rej) {
          const el = document.createElement("script");
          el.src = s; el.async = true; el.onload = res; el.onerror = function() { el.remove(); rej(); };
          document.head.appendChild(el);
        });
      }
      async function loadScriptFromCode(code) {
        const blobUrl = URL.createObjectURL(new Blob([code], { type: "application/javascript" }));
        try { await loadScriptTag(blobUrl); } finally { URL.revokeObjectURL(blobUrl); }
      }

      let pPromise = null;
      let workerBlobUrl = null;
      async function ensureWorkerCode() {
        const saved = await idbRead(PDF_IDB_SCRIPT_STORE, "pdf.worker.min.js");
        if (isValidJsText(saved)) return saved;
        const workerSrcs = [
          "./pdf.worker.min.js",
          "/pdf.worker.min.js",
          "./pdfs/pdf.worker.min.js",
          "https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.worker.min.js",
          "https://cdn.jsdelivr.net/npm/pdfjs-dist@3.11.174/build/pdf.worker.min.js"
        ];
        for (const w of workerSrcs) {
          const txt = await fetchTextSafe(w);
          if (isValidJsText(txt)) {
            await idbWrite(PDF_IDB_SCRIPT_STORE, "pdf.worker.min.js", txt);
            return txt;
          }
        }
        return null;
      }
      function ensurePdfJs() {
        if (window.pdfjsLib && (workerBlobUrl || window.pdfjsWorker)) return Promise.resolve(window.pdfjsLib);
        if (pPromise) return pPromise;
        pPromise = (async function() {
          if (!window.pdfjsLib) {
            const cachedCode = await idbRead(PDF_IDB_SCRIPT_STORE, "pdf.min.js");
            if (isValidJsText(cachedCode)) {
              try { await loadScriptFromCode(cachedCode); } catch (e) {}
            }
          }
          if (!window.pdfjsLib) {
            const srcs = [
              "./pdf.min.js",
              "/pdf.min.js",
              "./pdfs/pdf.min.js",
              "https://cdnjs.cloudflare.com/ajax/libs/pdf.js/3.11.174/pdf.min.js",
              "https://cdn.jsdelivr.net/npm/pdfjs-dist@3.11.174/build/pdf.min.js"
            ];
            for (const x of srcs) {
              const txt = await fetchTextSafe(x);
              if (isValidJsText(txt)) {
                await idbWrite(PDF_IDB_SCRIPT_STORE, "pdf.min.js", txt);
                try { await loadScriptFromCode(txt); } catch (e) {}
                if (window.pdfjsLib) break;
              }
              try { await loadScriptTag(x); if (window.pdfjsLib) break; } catch (e) {}
            }
          }
          if (!window.pdfjsLib) {
            pPromise = null;
            throw new Error("PDF.js indisponible");
          }
          const wCode = await ensureWorkerCode();
          if (wCode) {
            if (!workerBlobUrl) workerBlobUrl = URL.createObjectURL(new Blob([wCode], { type: "application/javascript" }));
            window.pdfjsLib.GlobalWorkerOptions.workerSrc = workerBlobUrl;
            if (!window.pdfjsWorker) {
              try { await loadScriptFromCode(wCode); } catch (e) {}
            }
          } else {
            window.pdfjsLib.GlobalWorkerOptions.workerSrc = "/pdf.worker.min.js";
          }
          return window.pdfjsLib;
        })();
        return pPromise;
      }

      async function loadPdfData(cands) {
        const seen = new Set();
        for (const c of cands) {
          const key = normalizePdfKey(c);
          if (key && !seen.has(key)) {
            seen.add(key);
            const cached = await idbRead(PDF_IDB_PDF_STORE, key);
            if (cached && cached.buf && isPdf(cached.buf)) {
              return { url: cached.url || encodeCandidateUrl(c), fileName: cached.fileName || extractFileName(c), buf: cached.buf };
            }
          }
        }
        for (const c of cands) {
          const safeUrl = encodeCandidateUrl(c);
          const buf = await fetchArrayBufferSafe(safeUrl);
          if (isPdf(buf)) {
            const key = normalizePdfKey(c);
            const fileName = extractFileName(c);
            if (key) await idbWrite(PDF_IDB_PDF_STORE, key, { url: safeUrl, fileName: fileName, buf: buf, savedAt: Date.now() });
            return { url: safeUrl, fileName: fileName, buf: buf };
          }
        }
        return null;
      }

      async function openPdfSafe(lib, buf) {
        const bytes = new Uint8Array(buf.slice(0));
        if (!workerBlobUrl && !window.pdfjsWorker) {
          return await lib.getDocument({ data: bytes, disableWorker: true, isEvalSupported: false }).promise;
        }
        const tryOpen = function(opts) {
          const task = lib.getDocument(opts);
          return Promise.race([
            task.promise,
            new Promise(function(_, rej) {
              setTimeout(function() { try { task.destroy(); } catch (e) {} rej(new Error("timeout")); }, 2000);
            })
          ]);
        };
        try {
          return await tryOpen({ data: bytes, isEvalSupported: false });
        } catch (e) {
          return await lib.getDocument({ data: new Uint8Array(buf.slice(0)), disableWorker: true, isEvalSupported: false }).promise;
        }
      }

      async function renderPages(doc, el, z, maxTargetW) {
        el.innerHTML = "";
        const rect = el.getBoundingClientRect();
        const parentRect = el.parentElement ? el.parentElement.getBoundingClientRect() : null;
        const baseW = rect.width || (parentRect && parentRect.width) || Math.max(240, (window.innerWidth || 360) - 56);
        const w = Math.max(220, Math.min(maxTargetW || 660, baseW - 16));
        const dpr = Math.min(window.devicePixelRatio || 1, 2.5);
        for (let i = 1; i <= doc.numPages; i++) {
          const pg = await doc.getPage(i);
          const vp0 = pg.getViewport({ scale: 1 });
          const vp = pg.getViewport({ scale: (w / vp0.width) * z });
          const wrap = document.createElement("div"); wrap.className = "pdf-page-wrap";
          const cv = document.createElement("canvas");
          cv.width = Math.floor(vp.width * dpr); cv.height = Math.floor(vp.height * dpr);
          cv.style.width = Math.floor(vp.width) + "px"; cv.style.height = Math.floor(vp.height) + "px";
          const ctx = cv.getContext("2d");
          if (ctx) { ctx.setTransform(dpr, 0, 0, dpr, 0, 0); await pg.render({ canvasContext: ctx, viewport: vp }).promise; }
          const num = document.createElement("div"); num.className = "pdf-page-num"; num.textContent = "Page " + i + " / " + doc.numPages;
          wrap.appendChild(cv); wrap.appendChild(num); el.appendChild(wrap);
        }
      }

      function openFullscreenModal(doc, label, blobUrl, fileName) {
        const prev = document.querySelector(".pdf-modal-overlay");
        if (prev) prev.remove();
        const ov = document.createElement("div");
        ov.className = "pdf-modal-overlay";
        let mz = 1.0;
        ov.innerHTML = "<div class=\"pdf-modal-head\"><div class=\"pdf-title\">" + label + "</div><div class=\"pdf-toolbar\"><button type=\"button\" class=\"pdf-btn pdf-mzout\">−</button><span class=\"pdf-zoom-label pdf-mzlab\">100%</span><button type=\"button\" class=\"pdf-btn pdf-mzin\">+</button><a class=\"pdf-btn\" href=\"" + blobUrl + "\" download=\"" + fileName.replace(/"/g, "") + "\">💾 Télécharger</a><button type=\"button\" class=\"pdf-btn pdf-mclose\" style=\"background:#FEE2E2;border-color:#EF4444;color:#B91C1C;\">✕ Fermer</button></div></div><div class=\"pdf-modal-body\"></div>";
        document.body.appendChild(ov);
        const bodyEl = ov.querySelector(".pdf-modal-body"), zLab = ov.querySelector(".pdf-mzlab");
        const maxW = Math.max(280, Math.min(860, (window.innerWidth || 420) - 40));
        renderPages(doc, bodyEl, mz, maxW);
        ov.querySelector(".pdf-mclose").addEventListener("click", function() { ov.remove(); });
        ov.querySelector(".pdf-mzout").addEventListener("click", async function() { if (mz <= 0.6) return; mz = Math.round((mz - 0.2) * 10) / 10; zLab.textContent = Math.round(mz * 100) + "%"; await renderPages(doc, bodyEl, mz, maxW); });
        ov.querySelector(".pdf-mzin").addEventListener("click", async function() { if (mz >= 2.4) return; mz = Math.round((mz + 0.2) * 10) / 10; zLab.textContent = Math.round(mz * 100) + "%"; await renderPages(doc, bodyEl, mz, maxW); });
      }

      const boxes = document.querySelectorAll(".pdf-viewer-box");
      if (boxes.length) {
        boxes.forEach(async function(box) {
          const label = box.getAttribute("data-pdf-label") || "PDF";
          const accent = box.getAttribute("data-accent") || "#4361EE";
          let cands = []; try { cands = JSON.parse(box.getAttribute("data-pdf-candidates") || "[]"); } catch(e) {}
          box.style.borderColor = accent;
          box.innerHTML = "<div class=\"pdf-header\"><div class=\"pdf-title\" style=\"color:" + accent + ";\">" + label + "</div><div class=\"pdf-toolbar\"><button type=\"button\" class=\"pdf-btn pdf-zout\">−</button><span class=\"pdf-zoom-label\">100%</span><button type=\"button\" class=\"pdf-btn pdf-zin\">+</button><button type=\"button\" class=\"pdf-btn pdf-full\" style=\"display:none;\">🔍 Agrandir</button><a class=\"pdf-btn pdf-open\" style=\"display:none;\">📄 Ouvrir</a></div></div><div class=\"pdf-status\">⏳ Chargement du PDF en cours...</div><div class=\"pdf-pages\"></div>";
          const st = box.querySelector(".pdf-status"), pgEl = box.querySelector(".pdf-pages"), openL = box.querySelector(".pdf-open"), fullB = box.querySelector(".pdf-full"), zLab = box.querySelector(".pdf-zoom-label");
          const found = await loadPdfData(cands);
          if (!found) {
            st.innerHTML = "<div class=\"pdf-error-box\">Document PDF non trouvé à côté du script (Les étapes ci-dessous restent actives).</div>";
            return;
          }
          const pdfBlobUrl = URL.createObjectURL(new Blob([found.buf], { type: "application/pdf" }));
          openL.href = pdfBlobUrl;
          openL.setAttribute("download", found.fileName);
          openL.style.display = "inline-flex";
          let z = 1.0, doc = null;
          try {
            const lib = await ensurePdfJs();
            doc = await openPdfSafe(lib, found.buf);
            await renderPages(doc, pgEl, z);
            st.style.display = "none";
            fullB.style.display = "inline-flex";
            fullB.addEventListener("click", function() { openFullscreenModal(doc, label, pdfBlobUrl, found.fileName); });
            openL.addEventListener("click", function(ev) {
              if (doc && /Android/i.test(navigator.userAgent || "")) {
                ev.preventDefault();
                openFullscreenModal(doc, label, pdfBlobUrl, found.fileName);
              }
            });
            box.querySelector(".pdf-zout").addEventListener("click", async function() { if (!doc || z <= 0.6) return; z = Math.round((z - 0.2) * 10) / 10; zLab.textContent = Math.round(z * 100) + "%"; await renderPages(doc, pgEl, z); });
            box.querySelector(".pdf-zin").addEventListener("click", async function() { if (!doc || z >= 2.2) return; z = Math.round((z + 0.2) * 10) / 10; zLab.textContent = Math.round(z * 100) + "%"; await renderPages(doc, pgEl, z); });
          } catch (e) {
            st.innerHTML = "<div class=\"pdf-error-box\">Rendu canvas indisponible : utilisez le bouton <b>📄 Ouvrir</b> ci-dessus.</div>";
          }
        });
      }

      window.addEventListener("load", function() {
        setTimeout(async function() {
          try { await ensurePdfJs(); } catch (e) {}
          for (const g of ALL_PROGRAM_PDF_GROUPS) {
            try { await loadPdfData(g); } catch (e) {}
          }
        }, 500);
        if ("serviceWorker" in navigator) {
          navigator.serviceWorker.register("/sw.js").catch(function() {});
        }
      });

      // =========================================================================
      // COMPTE À REBOURS 100% HORS-LIGNE (LUNDI 07H30 -> VENDREDI 16H00 MADAGASCAR UTC+3)
      // =========================================================================
      const REV_STORAGE_KEY = "verjo_madagascar_revision_v2";
      const REV_IDB_NAME = "verjo-eleven-notif-db";
      const REV_IDB_STORE = "state";
      const REV_IDB_KEY = "revisionCountdownV2";
      const MADA_OFFSET_MS = 3 * 3600 * 1000;
      const JOURS_FR = ["dimanche", "lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi"];
      const MOIS_FR = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"];
      let revIntervalId = null;
      let revLastShownSecond = -1;

      function pad2(n) {
        return String(n).padStart(2, "0");
      }

      function getMadagascarParts(utcMs) {
        const d = new Date(utcMs + MADA_OFFSET_MS);
        return {
          year: d.getUTCFullYear(),
          month: d.getUTCMonth(),
          date: d.getUTCDate(),
          day: d.getUTCDay(),
          hours: d.getUTCHours(),
          minutes: d.getUTCMinutes(),
          seconds: d.getUTCSeconds()
        };
      }

      function formatMadaDate(p) {
        return JOURS_FR[p.day] + " " + p.date + " " + MOIS_FR[p.month] + " " + p.year;
      }

      function formatMadaTime(p) {
        return pad2(p.hours) + " h " + pad2(p.minutes) + " min " + pad2(p.seconds) + " s";
      }

      function computeRevisionSessionMs(refUtcMs) {
        // Dates fixes de l'examen : Madagascar UTC+3.
        // Lundi 07/12/2026 à 08:00 = 05:00 UTC.
        // Vendredi 11/12/2026 à 16:00 = 13:00 UTC.
        return {
          startMs: Date.UTC(2026, 11, 7, 5, 0, 0, 0),
          endMs: Date.UTC(2026, 11, 11, 13, 0, 0, 0)
        };
      }

      function readRevLocal() {
        try {
          const raw = localStorage.getItem(REV_STORAGE_KEY);
          if (!raw) return null;
          const parsed = JSON.parse(raw);
          if (parsed && Number.isFinite(parsed.startMs) && Number.isFinite(parsed.endMs)) {
            return parsed;
          }
        } catch (e) {}
        return null;
      }

      function writeRevLocal(state) {
        try {
          localStorage.setItem(REV_STORAGE_KEY, JSON.stringify(state));
        } catch (e) {}
      }

      function openRevIdb() {
        return new Promise(function(resolve, reject) {
          if (!window.indexedDB) return reject(new Error("IndexedDB unavailable"));
          const req = indexedDB.open(REV_IDB_NAME, 1);
          req.onupgradeneeded = function() {
            const db = req.result;
            if (!db.objectStoreNames.contains(REV_IDB_STORE)) {
              db.createObjectStore(REV_IDB_STORE);
            }
          };
          req.onsuccess = function() { resolve(req.result); };
          req.onerror = function() { reject(req.error); };
        });
      }

      async function readRevIdb() {
        try {
          const db = await openRevIdb();
          return await new Promise(function(resolve) {
            const tx = db.transaction(REV_IDB_STORE, "readonly");
            const req = tx.objectStore(REV_IDB_STORE).get(REV_IDB_KEY);
            req.onsuccess = function() {
              const res = req.result;
              if (res && Number.isFinite(res.startMs) && Number.isFinite(res.endMs)) {
                resolve(res);
              } else {
                resolve(null);
              }
            };
            req.onerror = function() { resolve(null); };
          });
        } catch (e) {
          return null;
        }
      }

      async function writeRevIdb(state) {
        try {
          const db = await openRevIdb();
          await new Promise(function(resolve) {
            const tx = db.transaction(REV_IDB_STORE, "readwrite");
            tx.objectStore(REV_IDB_STORE).put(state, REV_IDB_KEY);
            tx.oncomplete = function() { resolve(); };
            tx.onerror = function() { resolve(); };
          });
        } catch (e) {}
      }

      function notifySwRevisionState(state) {
        try {
          if ("serviceWorker" in navigator && navigator.serviceWorker.controller) {
            navigator.serviceWorker.controller.postMessage({
              type: "SYNC_REVISION_COUNTDOWN",
              startMs: state.startMs,
              endMs: state.endMs,
              completed: Boolean(state.completed)
            });
          }
        } catch (e) {}
      }

      function getOrCreateRevStateSync() {
        // On force les dates exactes demandées, même si un ancien compte à rebours
        // est encore enregistré dans localStorage ou IndexedDB.
        const win = computeRevisionSessionMs(Date.now());
        const state = {
          startMs: win.startMs,
          endMs: win.endMs,
          completed: Date.now() >= win.endMs
        };
        writeRevLocal(state);
        writeRevIdb(state);
        notifySwRevisionState(state);
        return state;
      }

      function removeRevisionCountdownDom() {
        if (revIntervalId) {
          clearInterval(revIntervalId);
          revIntervalId = null;
        }
        document.querySelectorAll("#revision-countdown-slot").forEach(function(slot) {
          slot.remove();
        });
      }

      // =========================================================================
      // VOIX MILITAIRE FÉMININE SILENCIEUSE TOUTES LES 1 HEURE + FIN D'EXAMEN
      // - Aucun bouton de test ni texte dans l'interface pour l'annonce horaire.
      // - À la fin : "cinq, quatre, trois, deux, un, Bonne vacance !" + affichage stylé.
      // =========================================================================
      const MIL_HOURLY_SLOT_KEY = "verjo_mil_hourly_slot_v1";
      const MIL_HOURLY_AT_KEY = "verjo_mil_hourly_at_v1";
      const MIL_END_SPOKEN_KEY = "verjo_mil_end_spoken_v1";
      const MIL_ONE_HOUR_MS = 3600 * 1000;
      const MIL_END_SPEECH = "cinq, quatre, trois, deux, un, Bonne vacance !";
      let milLastHourSlot = null;
      let milLastSpokenAt = null;
      let milEndSpoken = false;
      let milPendingSpeech = null;

      function isForceEndExamUrl() {
        try {
          const p = new URLSearchParams(window.location.search || "");
          return p.get("end_exam") === "1";
        } catch (e) {
          return false;
        }
      }

      function pickMilitaryFemaleVoice() {
        if (!("speechSynthesis" in window)) return null;
        const voices = window.speechSynthesis.getVoices() || [];
        const frVoices = voices.filter(function(v) { return /^fr\b/i.test(v.lang || ""); });
        const pool = frVoices.length ? frVoices : voices;
        const femaleRe = /female|femme|hortense|denise|julie|amelie|marie|claire|celine|lea|eloise|brigitte|sylvie|virginie|nathalie|samantha|victoria/i;
        return pool.find(function(v) { return femaleRe.test(v.name || ""); }) || frVoices[0] || voices[0] || null;
      }

      function speakMilitaryFemale(text) {
        if (!text || !("speechSynthesis" in window) || typeof SpeechSynthesisUtterance === "undefined") return;
        try {
          const synth = window.speechSynthesis;
          synth.cancel();
          const utt = new SpeechSynthesisUtterance(text);
          utt.lang = "fr-FR";
          utt.rate = 0.96;
          utt.pitch = 1.05;
          utt.volume = 1;
          const v = pickMilitaryFemaleVoice();
          if (v) utt.voice = v;
          utt.onerror = function() { milPendingSpeech = text; };
          synth.speak(utt);
        } catch (e) {
          milPendingSpeech = text;
        }
      }

      function formatRemainingExamSpeech(diffMs) {
        const safeMs = Math.max(0, diffMs);
        const totalMins = Math.floor(safeMs / 60000);
        const d = Math.floor(totalMins / 1440);
        const h = Math.floor((totalMins % 1440) / 60);
        const m = totalMins % 60;
        const parts = [];
        if (d > 0) parts.push(d + " " + (d > 1 ? "jours" : "jour"));
        if (h > 0) parts.push(h + " " + (h > 1 ? "heures" : "heure"));
        if (m > 0) parts.push(m + " " + (m > 1 ? "minutes" : "minute"));
        if (!parts.length) return "Il reste moins d'une minute";
        return "Il reste " + parts.join(" ");
      }

      function applyHolidayUiStyle(active) {
        const container = document.querySelector(".container, .app-container");
        if (active) {
          document.body.classList.add("bonne-vacance-mode");
          if (container) {
            container.classList.add("bonne-vacance-mode");
            if (!container.querySelector(".bonne-vacance-global-banner")) {
              const bar = document.createElement("div");
              bar.className = "bonne-vacance-global-banner";
              bar.innerHTML = "<span>🌴☀️ BONNE VACANCE !</span><span>🎉 Programme en 11 eme · Mission accomplie</span>";
              container.insertBefore(bar, container.firstChild);
            }
          }
        } else {
          document.body.classList.remove("bonne-vacance-mode");
          if (container) container.classList.remove("bonne-vacance-mode");
        }
      }

      function initMilitaryAudioRefs(state) {
        try {
          const sSlot = localStorage.getItem(MIL_HOURLY_SLOT_KEY);
          const sAt = localStorage.getItem(MIL_HOURLY_AT_KEY);
          const now = Date.now();
          if (sSlot !== null && Number.isFinite(parseInt(sSlot, 10))) {
            milLastHourSlot = parseInt(sSlot, 10);
          } else if (now >= state.startMs && now < state.endMs) {
            milLastHourSlot = Math.floor((now - state.startMs) / MIL_ONE_HOUR_MS);
            milLastSpokenAt = now;
            localStorage.setItem(MIL_HOURLY_SLOT_KEY, String(milLastHourSlot));
            localStorage.setItem(MIL_HOURLY_AT_KEY, String(now));
          }
          if (sAt !== null && Number.isFinite(parseInt(sAt, 10))) {
            milLastSpokenAt = parseInt(sAt, 10);
          }
          if (localStorage.getItem(MIL_END_SPOKEN_KEY) === String(state.endMs) && !isForceEndExamUrl()) {
            milEndSpoken = true;
          }
        } catch (e) {}
      }

      function replayPendingMilitarySpeech() {
        if (milPendingSpeech) {
          const t = milPendingSpeech;
          milPendingSpeech = null;
          speakMilitaryFemale(t);
        }
      }
      document.addEventListener("pointerdown", replayPendingMilitarySpeech, { passive: true });
      document.addEventListener("keydown", replayPendingMilitarySpeech, { passive: true });

      function checkMilitarySchedule(state) {
        const now = Date.now();
        const forced = isForceEndExamUrl();
        const isFinished = forced || now >= state.endMs;
        if (isFinished) {
          applyHolidayUiStyle(true);
          if (!milEndSpoken) {
            milEndSpoken = true;
            try { if (!forced) localStorage.setItem(MIL_END_SPOKEN_KEY, String(state.endMs)); } catch (e) {}
            speakMilitaryFemale(MIL_END_SPEECH);
          }
          return;
        }
        if (now >= state.startMs && now < state.endMs) {
          const diffMs = Math.max(0, state.endMs - now);
          const hourSlot = Math.floor((now - state.startMs) / MIL_ONE_HOUR_MS);
          const cooldownOk = milLastSpokenAt === null || (now - milLastSpokenAt) >= (MIL_ONE_HOUR_MS - 5000);
          const slotAdv = milLastHourSlot !== null && hourSlot > milLastHourSlot && cooldownOk;
          const oneHourElapsed = milLastSpokenAt !== null && (now - milLastSpokenAt) >= MIL_ONE_HOUR_MS;
          if (slotAdv || oneHourElapsed) {
            milLastHourSlot = hourSlot;
            milLastSpokenAt = now;
            try {
              localStorage.setItem(MIL_HOURLY_SLOT_KEY, String(hourSlot));
              localStorage.setItem(MIL_HOURLY_AT_KEY, String(now));
            } catch (e) {}
            speakMilitaryFemale(formatRemainingExamSpeech(diffMs));
          }
        }
      }

      function renderCountdownIntoSlot(slot, state) {
        const nowMs = Date.now();
        const forced = isForceEndExamUrl();
        const isBeforeStart = !forced && nowMs < state.startMs;
        const isFinished = forced || nowMs >= state.endMs;
        const targetMs = isBeforeStart ? state.startMs : state.endMs;
        const diffMs = isFinished ? 0 : Math.max(0, targetMs - nowMs);
        const totalSecs = Math.floor(diffMs / 1000);
        const days = Math.floor(totalSecs / 86400);
        const hours = Math.floor((totalSecs % 86400) / 3600);
        const mins = Math.floor((totalSecs % 3600) / 60);
        const secs = totalSecs % 60;
        const nowParts = getMadagascarParts(nowMs);
        const nowTimeStr = formatMadaTime(nowParts);

        const phase = isBeforeStart ? "before" : (isFinished ? "finished" : "active");
        if (isFinished) {
          applyHolidayUiStyle(true);
          if (slot.getAttribute("data-exam-phase") !== "finished") {
            slot.setAttribute("data-exam-phase", "finished");
            slot.innerHTML =
              '<div class="bonne-vacance-card" role="region" aria-label="Bonne vacance">' +
                '<div class="bonne-vacance-pill">✨ FIN DES EXAMENS · MADAGASCAR ✨</div>' +
                '<h2 class="bonne-vacance-title">Bonne vacance !</h2>' +
                '<p class="bonne-vacance-subtitle">Félicitations pour tous tes efforts en 11ème ! Profite pleinement de tes vacances bien méritées.</p>' +
                '<div class="bonne-vacance-chips">' +
                  '<span class="bonne-vacance-chip">☀️ Repos &amp; Soleil</span>' +
                  '<span class="bonne-vacance-chip">🎨 Dessin &amp; Jeux</span>' +
                  '<span class="bonne-vacance-chip">🌴 Joyeuses Vacances</span>' +
                '</div>' +
              '</div>';
          }
          return;
        }

        let dEl = slot.querySelector("#rev-cd-days");
        if (!dEl || slot.getAttribute("data-exam-phase") !== phase) {
          slot.setAttribute("data-exam-phase", phase);
          const startParts = getMadagascarParts(state.startMs);
          const endParts = getMadagascarParts(state.endMs);
          let phraseHtml;
          let badge;
          if (isBeforeStart) {
            badge = "⏳ COMPTE À REBOURS AVANT L’EXAMEN";
            phraseHtml = "L’examen commence le <b>" + formatMadaDate(startParts) + "</b> à <b>08 h 00</b> et se termine le <b>" + formatMadaDate(endParts) + "</b> à <b>16 h 00</b> (heure de Madagascar).";
          } else {
            badge = "📝 EXAMEN EN COURS";
            phraseHtml = "L’examen a commencé le <b>" + formatMadaDate(startParts) + "</b> à <b>08 h 00</b>. Il se termine le <b>" + formatMadaDate(endParts) + "</b> à <b>16 h 00</b> (heure de Madagascar).";
          }
          slot.innerHTML =
            '<div class="revision-countdown-card" role="region" aria-label="Compte à rebours de l’examen">' +
              '<div class="revision-countdown-badge">' + badge + '</div>' +
              '<p class="revision-countdown-phrase">' + phraseHtml + '</p>' +
              '<div class="revision-countdown-clock">🕒 Heure actuelle à Madagascar : <span id="rev-mada-now">' + nowTimeStr + '</span></div>' +
              '<div class="revision-countdown-grid">' +
                '<div class="revision-countdown-unit"><span class="revision-countdown-val" id="rev-cd-days">' + pad2(days) + '</span><span class="revision-countdown-lbl">Jours</span></div>' +
                '<div class="revision-countdown-unit"><span class="revision-countdown-val" id="rev-cd-hours">' + pad2(hours) + '</span><span class="revision-countdown-lbl">Heures</span></div>' +
                '<div class="revision-countdown-unit"><span class="revision-countdown-val" id="rev-cd-mins">' + pad2(mins) + '</span><span class="revision-countdown-lbl">Minutes</span></div>' +
                '<div class="revision-countdown-unit revision-countdown-unit--sec"><span class="revision-countdown-val" id="rev-cd-secs">' + pad2(secs) + '</span><span class="revision-countdown-lbl">Secondes</span></div>' +
              '</div>' +
            '</div>';
          revLastShownSecond = secs;
          return;
        }

        const hEl = slot.querySelector("#rev-cd-hours");
        const mEl = slot.querySelector("#rev-cd-mins");
        const sEl = slot.querySelector("#rev-cd-secs");
        const clkEl = slot.querySelector("#rev-mada-now");
        dEl.textContent = pad2(days);
        if (hEl) hEl.textContent = pad2(hours);
        if (mEl) mEl.textContent = pad2(mins);
        if (clkEl) clkEl.textContent = nowTimeStr;
        if (sEl) {
          sEl.textContent = pad2(secs);
          if (revLastShownSecond !== secs) {
            revLastShownSecond = secs;
            sEl.classList.add("tick-pulse");
            setTimeout(function() { sEl.classList.remove("tick-pulse"); }, 140);
          }
        }
      }

      function initRevisionCountdown() {
        if (revIntervalId) clearInterval(revIntervalId);
        revIntervalId = null;
        const slot = document.getElementById("revision-countdown-slot");
        if (!slot) return;
        const activeState = getOrCreateRevStateSync();
        initMilitaryAudioRefs(activeState);
        renderCountdownIntoSlot(slot, activeState);
        checkMilitarySchedule(activeState);
        revIntervalId = setInterval(function() {
          const currentSlot = document.getElementById("revision-countdown-slot");
          if (!currentSlot) {
            clearInterval(revIntervalId);
            revIntervalId = null;
            return;
          }
          renderCountdownIntoSlot(currentSlot, activeState);
          checkMilitarySchedule(activeState);
          const now = Date.now();
          const completed = now >= activeState.endMs;
          if (activeState.completed !== completed) {
            activeState.completed = completed;
            writeRevLocal(activeState);
            writeRevIdb(activeState);
            notifySwRevisionState(activeState);
          }
        }, 1000);
      }

      if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", initRevisionCountdown);
      } else {
        initRevisionCountdown();
      }
    })();
    </script>

    <!-- INDEX COMPLET DES PAGES DE VERJOONLYELEVENPROGRAM (INJECTE COTE SERVEUR FLASK) -->
    <script id="verjo-program-index-data" type="application/json">{{ verjo_index_json|safe }}</script>
    <script>
    (function() {
      // =========================================================================
      // 1. NARRATEUR GENERAL DE L'APPLICATION (CONSERVE & INDEPENDANT)
      // =========================================================================
      const narrPlayBtn = document.getElementById("btn-narratrice-lire");
      const narrStopBtn = document.getElementById("btn-narratrice-stop");
      const mainZone = document.getElementById("verjo-curriculum-main");

      function stopNarratriceOnly() {
        if ("speechSynthesis" in window) {
          try { window.speechSynthesis.cancel(); } catch (e) {}
        }
        if (narrStopBtn) narrStopBtn.classList.remove("visible");
      }

      if (narrPlayBtn && mainZone) {
        narrPlayBtn.addEventListener("click", function() {
          if (!("speechSynthesis" in window)) return;
          stopLeaSpeech();
          window.speechSynthesis.cancel();
          const txt = (mainZone.innerText || "").replace(/← Revenir[\s\S]*/, "").trim() || "VerjoOnlyElevenProgram";
          const utt = new SpeechSynthesisUtterance(txt);
          const isAnglais = window.location.pathname.indexOf("/anglais") === 0;
          utt.lang = isAnglais ? "en-GB" : "fr-FR";
          utt.rate = window.location.pathname.indexOf("/methode-boscher/") === 0 ? 0.72 : 0.84;
          utt.pitch = 1.08;
          if (narrStopBtn) narrStopBtn.classList.add("visible");
          utt.onend = function() { if (narrStopBtn) narrStopBtn.classList.remove("visible"); };
          utt.onerror = function() { if (narrStopBtn) narrStopBtn.classList.remove("visible"); };
          window.speechSynthesis.speak(utt);
        });
      }
      if (narrStopBtn) {
        narrStopBtn.addEventListener("click", stopNarratriceOnly);
      }

      // =========================================================================
      // 2. PROFESSEURE LEA : CONVERSATION QUOTIDIENNE + MEMOIRE + PINYIN 100% HORS-LIGNE
      // =========================================================================
      var LeaBrainEngine = (() => {
        var __defProp = Object.defineProperty;
        var __getOwnPropDesc = Object.getOwnPropertyDescriptor;
        var __getOwnPropNames = Object.getOwnPropertyNames;
        var __hasOwnProp = Object.prototype.hasOwnProperty;
        var __export = (target, all) => {
          for (var name in all)
            __defProp(target, name, { get: all[name], enumerable: true });
        };
        var __copyProps = (to, from, except, desc) => {
          if (from && typeof from === "object" || typeof from === "function") {
            for (let key of __getOwnPropNames(from))
              if (!__hasOwnProp.call(to, key) && key !== except)
                __defProp(to, key, { get: () => from[key], enumerable: !(desc = __getOwnPropDesc(from, key)) || desc.enumerable });
          }
          return to;
        };
        var __toCommonJS = (mod) => __copyProps(__defProp({}, "__esModule", { value: true }), mod);

        // src/utils/leaBrain.ts
        var leaBrain_exports = {};
        __export(leaBrain_exports, {
          DAILY_DISHES: () => DAILY_DISHES,
          GREETING_QUIZ_BANK: () => GREETING_QUIZ_BANK,
          LANG_CFG: () => LANG_CFG,
          LEA_DAILY_BANK: () => LEA_DAILY_BANK,
          LEA_SEMANTIC: () => LEA_SEMANTIC,
          LEXICON: () => LEXICON,
          MAX_CONTEXT_TOKENS: () => MAX_CONTEXT_TOKENS,
          buildDailyOrCurriculumReply: () => buildDailyOrCurriculumReply,
          buildWordTimeline: () => buildWordTimeline,
          containsChinese: () => containsChinese,
          correctLeaWords: () => correctLeaWords,
          createInitialMemoryFacts: () => createInitialMemoryFacts,
          detectGreetingAndWellbeing: () => detectGreetingAndWellbeing,
          detectLeaIntents: () => detectLeaIntents,
          estimateTokens: () => estimateTokens,
          formatChineseReplyForDisplay: () => formatChineseReplyForDisplay,
          formatLeaSubtitle: () => formatLeaSubtitle,
          hanziToPinyin: () => hanziToPinyin,
          leaBuildHistorySummary: () => leaBuildHistorySummary,
          leaDescribeMemory: () => leaDescribeMemory,
          leaEditDistance: () => leaEditDistance,
          leaPick: () => leaPick,
          leaSearchHistory: () => leaSearchHistory,
          normalizeStr: () => normalizeStr,
          parseTeachingCommand: () => parseTeachingCommand,
          segmentChineseRun: () => segmentChineseRun,
          selectOfflineVoice: () => selectOfflineVoice,
          stripPinyinForSpeech: () => stripPinyinForSpeech,
          updateMemoryFacts: () => updateMemoryFacts,
          wordToPhoneticSteps: () => wordToPhoneticSteps
        });

        // src/utils/leaPinyinBase.ts
        var BASE_PINYIN_PHRASES = [
          // Salutations & Ça va bien (leçons apprises + variations conversationnelles)
          ["\u6700\u8FD1\u600E\u4E48\u6837", "zu\xECj\xECn z\u011Bnmey\xE0ng"],
          ["\u4F60\u6700\u8FD1\u600E\u4E48\u6837", "n\u01D0 zu\xECj\xECn z\u011Bnmey\xE0ng"],
          ["\u5F88\u9AD8\u5174\u7EE7\u7EED\u548C\u4F60\u804A\u5929", "h\u011Bn g\u0101ox\xECng j\xECx\xF9 h\xE9 n\u01D0 li\xE1oti\u0101n"],
          ["\u5F88\u9AD8\u5174\u8BA4\u8BC6\u4F60", "h\u011Bn g\u0101ox\xECng r\xE8nshi n\u01D0"],
          ["\u5F88\u9AD8\u5174\u542C\u5230\u4F60\u4E00\u5207\u90FD\u597D", "h\u011Bn g\u0101ox\xECng t\u012Bngd\xE0o n\u01D0 y\u012Bqi\xE8 d\u014Du h\u01CEo"],
          ["\u5F88\u9AD8\u5174\u542C\u5230\u4F60\u8FC7\u5F97\u4E0D\u9519", "h\u011Bn g\u0101ox\xECng t\u012Bngd\xE0o n\u01D0 gu\xF2 de b\xF9cu\xF2"],
          ["\u597D\u4E45\u4E0D\u89C1", "h\u01CEoji\u01D4 b\xF9ji\xE0n"],
          ["\u660E\u5929\u89C1", "m\xEDngti\u0101n ji\xE0n"],
          ["\u5F85\u4F1A\u513F\u89C1", "d\u0101ihu\xECr ji\xE0n"],
          ["\u4E00\u5207\u90FD\u597D", "y\u012Bqi\xE8 d\u014Du h\u01CEo"],
          ["\u6211\u5F88\u597D", "w\u01D2 h\u011Bn h\u01CEo"],
          ["\u633A\u597D\u7684", "t\u01D0ng h\u01CEo de"],
          ["\u86EE\u597D\u7684", "m\xE1n h\u01CEo de"],
          ["\u597D\u6781\u4E86", "h\u01CEoj\xEDle"],
          ["\u5403\u4E86\u5417", "ch\u012B le ma"],
          ["\u4F60\u4EEC\u597D", "n\u01D0men h\u01CEo"],
          ["\u65E9\u4E0A\u597D", "z\u01CEoshang h\u01CEo"],
          ["\u4E0B\u5348\u597D", "xi\xE0w\u01D4 h\u01CEo"],
          ["\u665A\u4E0A\u597D", "w\u01CEnshang h\u01CEo"],
          ["\u665A\u5B89", "w\u01CEn\u2019\u0101n"],
          ["\u65E9\u5B89", "z\u01CEo\u2019\u0101n"],
          ["\u4F60\u597D", "n\u01D0 h\u01CEo"],
          ["\u60A8\u597D", "n\xEDn h\u01CEo"],
          ["\u54C8\u55BD", "h\u0101l\xF3u"],
          ["\u8C22\u8C22", "xi\xE8xie"],
          ["\u4E0D\u5BA2\u6C14", "b\xF9 k\xE8qi"],
          ["\u6CA1\u5173\u7CFB", "m\xE9i gu\u0101nxi"],
          ["\u5F88\u4E50\u610F", "h\u011Bn l\xE8y\xEC"],
          ["\u4E0D\u9519", "b\xF9cu\xF2"],
          ["\u5F88\u597D", "h\u011Bn h\u01CEo"],
          ["\u592A\u597D\u4E86", "t\xE0i h\u01CEo le"],
          ["\u518D\u89C1", "z\xE0iji\xE0n"],
          // Conversation & Programme 11ème
          ["\u600E\u4E48\u8BF4", "z\u011Bnme shu\u014D"],
          ["\u4EC0\u4E48\u610F\u601D", "sh\xE9nme y\xECsi"],
          ["\u4E3A\u4EC0\u4E48", "w\xE8ish\xE9nme"],
          ["\u600E\u4E48\u6837", "z\u011Bnmey\xE0ng"],
          ["\u4EC0\u4E48\u65F6\u5019", "sh\xE9nme sh\xEDhou"],
          ["\u53CD\u4E49\u8BCD", "f\u01CEny\xECc\xED"],
          ["\u8FD1\u4E49\u8BCD", "j\xECny\xECc\xED"],
          ["\u5C0F\u6D4B\u9A8C", "xi\u01CEo c\xE8y\xE0n"],
          ["\u4ECA\u65E5\u8BCD\u8BED", "j\u012Bnr\xEC c\xEDy\u01D4"],
          ["\u5BF9\u8BDD\u6458\u8981", "du\xEChu\xE0 zh\u0101iy\xE0o"],
          ["\u76F8\u5173\u8BFE\u7A0B", "xi\u0101nggu\u0101n k\xE8ch\xE9ng"],
          ["\u7B14\u8BB0\u672C", "b\u01D0j\xECb\u011Bn"],
          ["\u56FE\u4E66\u9986", "t\xFAsh\u016Bgu\u01CEn"],
          ["\u80E1\u841D\u535C", "h\xFAlu\xF3bo"],
          ["\u6A61\u76AE\u64E6", "xi\xE0ngp\xEDc\u0101"],
          ["\u535A\u820D\u62FC\u8BFB\u6CD5", "b\xF3sh\u011B p\u012Bnd\xFAf\u01CE"],
          ["\u897F\u73ED\u7259\u8BED", "X\u012Bb\u0101ny\xE1y\u01D4"],
          ["\u9A6C\u8FBE\u52A0\u65AF\u52A0\u8BED", "M\u01CEd\xE1ji\u0101s\u012Bji\u0101y\u01D4"],
          ["\u666E\u901A\u8BDD", "P\u01D4t\u014Dnghu\xE0"],
          ["\u5747\u8861\u996E\u98DF", "j\u016Bnh\xE9ng y\u01D0nsh\xED"],
          ["\u4E1A\u4F59\u6D3B\u52A8", "y\xE8y\xFA hu\xF3d\xF2ng"],
          ["\u521B\u9020\u6027", "chu\xE0ngz\xE0ox\xECng"],
          ["\u5386\u53F2\u8BB0\u5F55", "l\xECsh\u01D0 j\xECl\xF9"],
          ["\u76F8\u4E92\u5E2E\u52A9", "xi\u0101ngh\xF9 b\u0101ngzh\xF9"],
          ["\u4E92\u76F8\u5E2E\u52A9", "h\xF9xi\u0101ng b\u0101ngzh\xF9"],
          ["\u8FC7\u5F97\u600E\u4E48\u6837", "gu\xF2 de z\u011Bnmey\xE0ng"],
          ["\u8FC7\u5F97\u4E0D\u9519", "gu\xF2 de b\xF9cu\xF2"],
          ["\u600E\u4E48\u6837", "z\u011Bnmey\xE0ng"],
          ["\u4E3A\u4EC0\u4E48", "w\xE8ish\xE9nme"],
          ["\u6211\u4EEC", "w\u01D2men"],
          ["\u4F60\u4EEC", "n\u01D0men"],
          ["\u4ED6\u4EEC", "t\u0101men"],
          ["\u5979\u4EEC", "t\u0101men"],
          ["\u4ECA\u5929", "j\u012Bnti\u0101n"],
          ["\u660E\u5929", "m\xEDngti\u0101n"],
          ["\u6628\u5929", "zu\xF3ti\u0101n"],
          ["\u73B0\u5728", "xi\xE0nz\xE0i"],
          ["\u521A\u624D", "g\u0101ngc\xE1i"],
          ["\u4EE5\u524D", "y\u01D0qi\xE1n"],
          ["\u4EE5\u540E", "y\u01D0h\xF2u"],
          ["\u521A\u624D", "g\u0101ngc\xE1i"],
          ["\u6BCF\u5929", "m\u011Biti\u0101n"],
          ["\u6700\u8FD1", "zu\xECj\xECn"],
          ["\u5DF2\u7ECF", "y\u01D0j\u012Bng"],
          ["\u6B63\u5728", "zh\xE8ngz\xE0i"],
          ["\u51C6\u5907", "zh\u01D4nb\xE8i"],
          ["\u4E00\u8D77", "y\u012Bq\u01D0"],
          ["\u63A2\u7D22", "t\xE0nsu\u01D2"],
          ["\u8BDD\u9898", "hu\xE0t\xED"],
          ["\u7F8E\u98DF", "m\u011Bish\xED"],
          ["\u559C\u6B22", "x\u01D0huan"],
          ["\u6700\u559C\u6B22", "zu\xEC x\u01D0huan"],
          ["\u4E00\u987F\u996D", "y\u012B d\xF9n f\xE0n"],
          ["\u5305\u542B", "b\u0101oh\xE1n"],
          ["\u989C\u8272", "y\xE1ns\xE8"],
          ["\u5473\u9053", "w\xE8id\xE0o"],
          ["\u6587\u5316", "w\xE9nhu\xE0"],
          ["\u53A8\u623F", "ch\xFAf\xE1ng"],
          ["\u5F88\u591A", "h\u011Bndu\u014D"],
          ["\u5B9E\u7528", "sh\xEDy\xF2ng"],
          ["\u8BCD\u6C47", "c\xEDhu\xEC"],
          ["\u98DF\u6750", "sh\xEDc\xE1i"],
          ["\u53A8\u5177", "ch\xFAj\xF9"],
          ["\u4EC0\u4E48", "sh\xE9nme"],
          ["\u83DC", "c\xE0i"],
          ["\u5403\u996D", "ch\u012Bf\xE0n"],
          ["\u8C37\u7269", "g\u01D4w\xF9"],
          ["\u852C\u83DC", "sh\u016Bc\xE0i"],
          ["\u86CB\u767D\u8D28", "d\xE0nb\xE1izh\xEC"],
          ["\u9009\u62E9", "xu\u01CEnz\xE9"],
          ["\u5929\u6C14", "ti\u0101nq\xEC"],
          ["\u5F71\u54CD", "y\u01D0ngxi\u01CEng"],
          ["\u8BA1\u5212", "j\xEChu\xE0"],
          ["\u6674\u5929", "q\xEDngti\u0101n"],
          ["\u9002\u5408", "sh\xECh\xE9"],
          ["\u5916\u51FA", "w\xE0ich\u016B"],
          ["\u4E0B\u96E8", "xi\xE0y\u01D4"],
          ["\u9605\u8BFB", "yu\xE8d\xFA"],
          ["\u753B\u753B", "hu\xE0hu\xE0"],
          ["\u90A3\u91CC", "n\xE0l\u01D0"],
          ["\u89C2\u5BDF", "gu\u0101nch\xE1"],
          ["\u5929\u7A7A", "ti\u0101nk\u014Dng"],
          ["\u5B66\u4E60", "xu\xE9x\xED"],
          ["\u9633\u5149", "y\xE1nggu\u0101ng"],
          ["\u770B\u5230", "k\xE0nd\xE0o"],
          ["\u8BB0\u5F97", "j\xECde"],
          ["\u559D\u6C34", "h\u0113shu\u01D0"],
          ["\u51C9\u723D", "li\xE1ngshu\u01CEng"],
          ["\u5730\u65B9", "d\xECfang"],
          ["\u5982\u4F55", "r\xFAh\xE9"],
          ["\u5BB6\u4EBA", "ji\u0101r\xE9n"],
          ["\u670B\u53CB", "p\xE9ngyou"],
          ["\u5206\u4EAB", "f\u0113nxi\u01CEng"],
          ["\u5E2E\u52A9", "b\u0101ngzh\xF9"],
          ["\u5FEB\u4E50", "ku\xE0il\xE8"],
          ["\u6E38\u620F", "y\xF3ux\xEC"],
          ["\u5EA6\u8FC7", "d\xF9gu\xF2"],
          ["\u65F6\u95F4", "sh\xEDji\u0101n"],
          ["\u8C08\u8BBA", "t\xE1nl\xF9n"],
          ["\u5BB6\u5EAD", "ji\u0101t\xEDng"],
          ["\u4EB2\u5C5E", "q\u012Bnsh\u01D4"],
          ["\u5173\u7CFB", "gu\u0101nx\xEC"],
          ["\u6D3B\u52A8", "hu\xF3d\xF2ng"],
          ["\u8BCD\u8BED", "c\xEDy\u01D4"],
          ["\u5E26\u6765", "d\xE0il\xE1i"],
          ["\u53D1\u73B0", "f\u0101xi\xE0n"],
          ["\u7ED8\u753B", "hu\xEChu\xE0"],
          ["\u97F3\u4E50", "y\u012Bnyu\xE8"],
          ["\u8FD0\u52A8", "y\xF9nd\xF2ng"],
          ["\u4ECB\u7ECD", "ji\xE8sh\xE0o"],
          ["\u7231\u597D", "\xE0ih\xE0o"],
          ["\u673A\u4F1A", "j\u012Bhu\xEC"],
          ["\u7A7A\u95F2", "k\xF2ngxi\xE1n"],
          ["\u6709\u8DA3", "y\u01D2uq\xF9"],
          ["\u544A\u8BC9", "g\xE0osu"],
          ["\u4EE5\u53CA", "y\u01D0j\xED"],
          ["\u539F\u56E0", "yu\xE1ny\u012Bn"],
          ["\u611F\u53D7", "g\u01CEnsh\xF2u"],
          ["\u6162\u6162", "m\xE0nm\xE0n"],
          ["\u8BF4\u8BF4", "shu\u014Dshuo"],
          ["\u4E8B\u60C5", "sh\xECqing"],
          ["\u5F00\u5FC3", "k\u0101ix\u012Bn"],
          ["\u4E3A\u96BE", "w\xE9in\xE1n"],
          ["\u60C5\u7EEA", "q\xEDngx\xF9"],
          ["\u5C42\u6B21", "c\xE9ngc\xEC"],
          ["\u5E73\u9759", "p\xEDngj\xECng"],
          ["\u597D\u5947", "h\xE0oq\xED"],
          ["\u81EA\u8C6A", "z\xECh\xE1o"],
          ["\u62C5\u5FC3", "d\u0101nx\u012Bn"],
          ["\u653E\u5FC3", "f\xE0ngx\u012Bn"],
          ["\u54EA\u4E2A", "n\u01CEge"],
          ["\u7B26\u5408", "f\xFAh\xE9"],
          ["\u5FC3\u60C5", "x\u012Bnq\xEDng"],
          ["\u5BF9\u8BDD", "du\xEChu\xE0"],
          ["\u8FDB\u5C55", "j\xECnzh\u01CEn"],
          ["\u4E86\u89E3", "li\u01CEoji\u011B"],
          ["\u6BCF\u6B21", "m\u011Bic\xEC"],
          ["\u4EA4\u6D41", "ji\u0101oli\xFA"],
          ["\u5B66\u5230", "xu\xE9 d\xE0o"],
          ["\u77E5\u8BC6", "zh\u012Bshi"],
          ["\u7EE7\u7EED", "j\xECx\xF9"],
          ["\u8BA4\u771F", "r\xE8nzh\u0113n"],
          ["\u95EE\u9898", "w\xE8nt\xED"],
          ["\u7EC6\u8282", "x\xECji\xE9"],
          ["\u56DE\u7B54", "hu\xEDd\xE1"],
          ["\u51C6\u786E", "zh\u01D4nqu\xE8"],
          ["\u60F3\u8C61", "xi\u01CEngxi\xE0ng"],
          ["\u5B66\u751F", "xu\xE9sheng"],
          ["\u5B66\u6821", "xu\xE9xi\xE0o"],
          ["\u53D1\u73B0", "f\u0101xi\xE0n"],
          ["\u8C1C\u9898", "m\xEDt\xED"],
          ["\u6280\u80FD", "j\xECn\xE9ng"],
          ["\u89C9\u5F97", "ju\xE9de"],
          ["\u6177\u6168", "k\u0101ngk\u01CEi"],
          ["\u7B49\u4E8E", "d\u011Bngy\xFA"],
          ["\u52A8\u8BCD", "d\xF2ngc\xED"],
          ["\u53E5\u5B50", "j\xF9zi"],
          ["\u4F5C\u7528", "zu\xF2y\xF2ng"],
          ["\u575A\u6301", "ji\u0101nch\xED"],
          ["\u610F\u601D", "y\xECsi"],
          ["\u9047\u5230", "y\xF9d\xE0o"],
          ["\u56F0\u96BE", "k\xF9nnan"],
          ["\u4ECD\u7136", "r\xE9ngr\xE1n"],
          ["\u52AA\u529B", "n\u01D4l\xEC"],
          ["\u4E0A\u4E00\u4E2A", "sh\xE0ng y\u012B g\xE8"],
          ["\u6B65\u9AA4", "b\xF9zh\xF2u"],
          ["\u89E3\u91CA", "ji\u011Bsh\xEC"],
          ["\u4E3E\u4F8B", "j\u01D4l\xEC"],
          ["\u8BBE\u5907", "sh\xE8b\xE8i"],
          ["\u672C\u5730", "b\u011Bnd\xEC"],
          ["\u4FDD\u5B58", "b\u01CEoc\xFAn"],
          ["\u90E8\u5206", "b\xF9fen"],
          ["\u504F\u597D", "pi\u0101nh\xE0o"],
          ["\u76EE\u524D", "m\xF9qi\xE1n"],
          ["\u6D88\u606F", "xi\u0101oxi"],
          ["\u540D\u5B57", "m\xEDngzi"],
          ["\u63D0\u8FC7", "t\xEDgu\xF2"],
          ["\u4E4B\u524D", "zh\u012Bqi\xE1n"],
          ["\u63D0\u5230", "t\xEDd\xE0o"],
          ["\u8FD9\u91CC", "zh\xE8l\u01D0"],
          ["\u8FD9\u4E9B", "zh\xE8xi\u0113"],
          ["\u90A3\u4E9B", "n\xE0xi\u0113"],
          ["\u8FD9\u4E2A", "zh\xE8ge"],
          ["\u90A3\u4E2A", "n\xE0ge"],
          ["\u5143\u97F3", "yu\xE1ny\u012Bn"],
          ["\u5B9A\u51A0\u8BCD", "d\xECnggu\xE0nc\xED"],
          ["\u4E66\u5305", "sh\u016Bb\u0101o"],
          ["\u8349\u8393", "c\u01CEom\xE9i"],
          ["\u718A\u732B", "xi\xF3ngm\u0101o"],
          ["\u94C5\u7B14", "qi\u0101nb\u01D0"],
          ["\u516C\u4E3B", "g\u014Dngzh\u01D4"],
          ["\u5973\u5B69", "n\u01DAh\xE1i"],
          ["\u9E2D\u5B50", "y\u0101zi"],
          ["\u51CF\u6CD5", "ji\u01CEnf\u01CE"],
          ["\u52A0\u6CD5", "ji\u0101f\u01CE"],
          ["\u51E0\u4F55", "j\u01D0h\xE9"],
          ["\u82F9\u679C", "p\xEDnggu\u01D2"],
          ["\u9999\u8549", "xi\u0101ngji\u0101o"],
          ["\u9762\u5305", "mi\xE0nb\u0101o"],
          ["\u7C73\u996D", "m\u01D0f\xE0n"],
          ["\u725B\u5976", "ni\xFAn\u01CEi"],
          ["\u592A\u9633", "t\xE0iy\xE1ng"],
          ["\u6708\u4EAE", "yu\xE8liang"],
          ["\u661F\u661F", "x\u012Bngx\u012Bng"],
          ["\u8001\u5E08", "l\u01CEosh\u012B"],
          ["\u540C\u5B66", "t\xF3ngxu\xE9"],
          ["\u6CD5\u8BED", "F\u01CEy\u01D4"],
          ["\u82F1\u8BED", "Y\u012Bngy\u01D4"],
          ["\u4E2D\u6587", "Zh\u014Dngw\xE9n"],
          ["\u6C49\u8BED", "H\xE0ny\u01D4"],
          ["\u6570\u5B66", "sh\xF9xu\xE9"],
          ["\u51E0\u4F55", "j\u01D0h\xE9"],
          ["\u753B\u753B", "hu\xE0hu\xE0"],
          ["\u6C34", "shu\u01D0"],
          ["\u8BF7", "q\u01D0ng"],
          ["\u8BB0\u4F4F\u4E86", "j\xECzh\xF9 le"],
          ["\u8BB0\u4F4F", "j\xECzh\xF9"],
          ["\u660E\u767D\u4E86", "m\xEDngbai le"],
          ["\u660E\u767D", "m\xEDngbai"],
          ["\u5F53\u7136", "d\u0101ngr\xE1n"],
          ["\u53EF\u4EE5", "k\u011By\u01D0"],
          ["\u6CA1\u95EE\u9898", "m\xE9i w\xE8nt\xED"],
          ["\u804A\u5929", "li\xE1oti\u0101n"],
          ["\u53D1\u751F", "f\u0101sh\u0113ng"],
          ["\u4E00\u4EF6", "y\u012B ji\xE0n"],
          ["\u65E5\u5E38", "r\xECch\xE1ng"],
          ["\u5730\u70B9", "d\xECdi\u01CEn"],
          ["\u5177\u4F53", "j\xF9t\u01D0"],
          ["\u76F8\u5173", "xi\u0101nggu\u0101n"],
          ["\u8BFE\u7A0B", "k\xE8ch\xE9ng"],
          ["\u65F6\u957F", "sh\xEDch\xE1ng"],
          ["\u5206\u949F", "f\u0113nzh\u014Dng"],
          ["\u8BF4\u660E", "shu\u014Dm\xEDng"],
          ["\u5982\u679C", "r\xFAgu\u01D2"],
          ["\u4E0D\u8FC7", "b\xF9gu\xF2"],
          ["\u8FD8\u662F", "h\xE1ishi"],
          ["\u6216\u8005", "hu\xF2zh\u011B"],
          ["\u56E0\u4E3A", "y\u012Bnw\xE8i"],
          ["\u6240\u4EE5", "su\u01D2y\u01D0"],
          ["\u867D\u7136", "su\u012Br\xE1n"],
          ["\u4F46\u662F", "d\xE0nsh\xEC"],
          ["\u800C\u4E14", "\xE9rqi\u011B"],
          ["\u5DF2\u7ECF", "y\u01D0j\u012Bng"],
          ["\u9AD8\u5174", "g\u0101ox\xECng"],
          ["\u5FEB\u4E50", "ku\xE0il\xE8"],
          ["\u9EC4\u8272", "hu\xE1ngs\xE8"],
          ["\u6E29\u6696", "w\u0113nnu\u01CEn"],
          ["\u5730\u7403", "d\xECqi\xFA"],
          ["\u731C\u8C1C", "c\u0101im\xED"],
          ["\u9020\u53E5", "z\xE0oj\xF9"],
          ["\u9010\u9898", "zh\xFAt\xED"],
          ["\u9700\u8981", "x\u016By\xE0o"],
          ["\u60F3\u8981", "xi\u01CEngy\xE0o"],
          ["\u51C6\u5907\u597D\u4E86", "zh\u01D4nb\xE8i h\u01CEo le"],
          ["\u5403\u8FC7\u4E86", "ch\u012B gu\xF2 le"],
          ["\u5403\u4E86", "ch\u012B le"],
          ["\u997F\u4E86", "\xE8 le"]
        ];
        var BASE_PINYIN_CHARS = {
          "\u4F60": "n\u01D0",
          "\u60A8": "n\xEDn",
          "\u6211": "w\u01D2",
          "\u4ED6": "t\u0101",
          "\u5979": "t\u0101",
          "\u5B83": "t\u0101",
          "\u4EEC": "men",
          "\u597D": "h\u01CEo",
          "\u5F88": "h\u011Bn",
          "\u633A": "t\u01D0ng",
          "\u86EE": "m\xE1n",
          "\u592A": "t\xE0i",
          "\u6700": "zu\xEC",
          "\u66F4": "g\xE8ng",
          "\u771F": "zh\u0113n",
          "\u65E9": "z\u01CEo",
          "\u4E0A": "sh\xE0ng",
          "\u4E0B": "xi\xE0",
          "\u5348": "w\u01D4",
          "\u665A": "w\u01CEn",
          "\u5B89": "\u0101n",
          "\u55E8": "h\u0101i",
          "\u54C8": "h\u0101",
          "\u55BD": "l\xF3u",
          "\u5403": "ch\u012B",
          "\u4E86": "le",
          "\u5417": "ma",
          "\u5462": "ne",
          "\u5427": "ba",
          "\u554A": "a",
          "\u7684": "de",
          "\u5730": "de",
          "\u5F97": "de",
          "\u4E00": "y\u012B",
          "\u4E8C": "\xE8r",
          "\u4E09": "s\u0101n",
          "\u56DB": "s\xEC",
          "\u4E94": "w\u01D4",
          "\u516D": "li\xF9",
          "\u4E03": "q\u012B",
          "\u516B": "b\u0101",
          "\u4E5D": "ji\u01D4",
          "\u5341": "sh\xED",
          "\u767E": "b\u01CEi",
          "\u5343": "qi\u0101n",
          "\u4E07": "w\xE0n",
          "\u96F6": "l\xEDng",
          "\u4E24": "li\u01CEng",
          "\u7B2C": "d\xEC",
          "\u4E2A": "g\xE8",
          "\u4F4D": "w\xE8i",
          "\u4EF6": "ji\xE0n",
          "\u987F": "d\xF9n",
          "\u6761": "ti\xE1o",
          "\u5F20": "zh\u0101ng",
          "\u672C": "b\u011Bn",
          "\u6B21": "c\xEC",
          "\u9875": "y\xE8",
          "\u9898": "t\xED",
          "\u5206": "f\u0113n",
          "\u949F": "zh\u014Dng",
          "\u5E74": "ni\xE1n",
          "\u6708": "yu\xE8",
          "\u65E5": "r\xEC",
          "\u5929": "ti\u0101n",
          "\u4ECA": "j\u012Bn",
          "\u660E": "m\xEDng",
          "\u6628": "zu\xF3",
          "\u6BCF": "m\u011Bi",
          "\u8FC7": "gu\xF2",
          "\u8FD1": "j\xECn",
          "\u600E": "z\u011Bn",
          "\u4E48": "me",
          "\u6837": "y\xE0ng",
          "\u662F": "sh\xEC",
          "\u4E0D": "b\xF9",
          "\u6CA1": "m\xE9i",
          "\u6709": "y\u01D2u",
          "\u5728": "z\xE0i",
          "\u548C": "h\xE9",
          "\u4E0E": "y\u01D4",
          "\u8DDF": "g\u0113n",
          "\u6216": "hu\xF2",
          "\u5E76": "b\xECng",
          "\u4E14": "qi\u011B",
          "\u4F46": "d\xE0n",
          "\u5982": "r\xFA",
          "\u679C": "gu\u01D2",
          "\u56E0": "y\u012Bn",
          "\u4E3A": "w\xE8i",
          "\u6240": "su\u01D2",
          "\u4EE5": "y\u01D0",
          "\u8FD9": "zh\xE8",
          "\u90A3": "n\xE0",
          "\u54EA": "n\u01CE",
          "\u8C01": "sh\xE9i",
          "\u4EC0": "sh\xE9n",
          "\u51E0": "j\u01D0",
          "\u591A": "du\u014D",
          "\u5C11": "sh\u01CEo",
          "\u5927": "d\xE0",
          "\u5C0F": "xi\u01CEo",
          "\u957F": "ch\xE1ng",
          "\u77ED": "du\u01CEn",
          "\u9AD8": "g\u0101o",
          "\u5174": "x\xECng",
          "\u65B0": "x\u012Bn",
          "\u65E7": "ji\xF9",
          "\u8001": "l\u01CEo",
          "\u5E08": "sh\u012B",
          "\u5B66": "xu\xE9",
          "\u751F": "sh\u0113ng",
          "\u6821": "xi\xE0o",
          "\u8BFE": "k\xE8",
          "\u7A0B": "ch\xE9ng",
          "\u4E66": "sh\u016B",
          "\u5305": "b\u0101o",
          "\u7B14": "b\u01D0",
          "\u56FE": "t\xFA",
          "\u9986": "gu\u01CEn",
          "\u8BB0": "j\xEC",
          "\u8BED": "y\u01D4",
          "\u6587": "w\xE9n",
          "\u5B57": "z\xEC",
          "\u8BCD": "c\xED",
          "\u53E5": "j\xF9",
          "\u8BDD": "hu\xE0",
          "\u8BF4": "shu\u014D",
          "\u8BB2": "ji\u01CEng",
          "\u804A": "li\xE1o",
          "\u95EE": "w\xE8n",
          "\u7B54": "d\xE1",
          "\u542C": "t\u012Bng",
          "\u770B": "k\xE0n",
          "\u8BFB": "d\xFA",
          "\u5199": "xi\u011B",
          "\u753B": "hu\xE0",
          "\u505A": "zu\xF2",
          "\u60F3": "xi\u01CEng",
          "\u8981": "y\xE0o",
          "\u4F1A": "hu\xEC",
          "\u80FD": "n\xE9ng",
          "\u53EF": "k\u011B",
          "\u53BB": "q\xF9",
          "\u6765": "l\xE1i",
          "\u56DE": "hu\xED",
          "\u5230": "d\xE0o",
          "\u51FA": "ch\u016B",
          "\u8FDB": "j\xECn",
          "\u5750": "zu\xF2",
          "\u8D70": "z\u01D2u",
          "\u8DD1": "p\u01CEo",
          "\u8C22": "xi\xE8",
          "\u5BA2": "k\xE8",
          "\u6C14": "q\xEC",
          "\u5BF9": "du\xEC",
          "\u8D77": "q\u01D0",
          "\u5173": "gu\u0101n",
          "\u7CFB": "x\xEC",
          "\u6B22": "hu\u0101n",
          "\u8FCE": "y\xEDng",
          "\u4E50": "l\xE8",
          "\u610F": "y\xEC",
          "\u7231": "\xE0i",
          "\u559C": "x\u01D0",
          "\u9519": "cu\xF2",
          "\u5207": "qi\xE8",
          "\u90FD": "d\u014Du",
          "\u4E5F": "y\u011B",
          "\u8FD8": "h\xE1i",
          "\u5C31": "ji\xF9",
          "\u518D": "z\xE0i",
          "\u89C1": "ji\xE0n",
          "\u4E2D": "zh\u014Dng",
          "\u56FD": "gu\xF3",
          "\u6CD5": "f\u01CE",
          "\u82F1": "y\u012Bng",
          "\u897F": "x\u012B",
          "\u73ED": "b\u0101n",
          "\u7259": "y\xE1",
          "\u9A6C": "m\u01CE",
          "\u8FBE": "d\xE1",
          "\u52A0": "ji\u0101",
          "\u65AF": "s\u012B",
          "\u6C49": "h\xE0n",
          "\u62FC": "p\u012Bn",
          "\u97F3": "y\u012Bn",
          "\u996D": "f\xE0n",
          "\u83DC": "c\xE0i",
          "\u8089": "r\xF2u",
          "\u9C7C": "y\xFA",
          "\u9E21": "j\u012B",
          "\u86CB": "d\xE0n",
          "\u5976": "n\u01CEi",
          "\u8336": "ch\xE1",
          "\u6C34": "shu\u01D0",
          "\u6C64": "t\u0101ng",
          "\u9762": "mi\xE0n",
          "\u7C73": "m\u01D0",
          "\u8349": "c\u01CEo",
          "\u8393": "m\xE9i",
          "\u8292": "m\xE1ng",
          "\u82F9": "p\xEDng",
          "\u9999": "xi\u0101ng",
          "\u8549": "ji\u0101o",
          "\u80E1": "h\xFA",
          "\u841D": "lu\xF3",
          "\u535C": "bo",
          "\u997F": "\xE8",
          "\u6E34": "k\u011B",
          "\u559D": "h\u0113",
          "\u9971": "b\u01CEo",
          "\u751C": "ti\xE1n",
          "\u9178": "su\u0101n",
          "\u8FA3": "l\xE0",
          "\u54B8": "xi\xE1n",
          "\u6DE1": "d\xE0n",
          "\u53A8": "ch\xFA",
          "\u623F": "f\xE1ng",
          "\u98DF": "sh\xED",
          "\u5473": "w\xE8i",
          "\u9053": "d\xE0o",
          "\u8272": "s\xE8",
          "\u989C": "y\xE1n",
          "\u7EA2": "h\xF3ng",
          "\u9EC4": "hu\xE1ng",
          "\u84DD": "l\xE1n",
          "\u7EFF": "l\u01DC",
          "\u767D": "b\xE1i",
          "\u9ED1": "h\u0113i",
          "\u98CE": "f\u0113ng",
          "\u4E91": "y\xFAn",
          "\u96E8": "y\u01D4",
          "\u96EA": "xu\u011B",
          "\u6674": "q\xEDng",
          "\u9634": "y\u012Bn",
          "\u51B7": "l\u011Bng",
          "\u70ED": "r\xE8",
          "\u6696": "nu\u01CEn",
          "\u51C9": "li\xE1ng",
          "\u723D": "shu\u01CEng",
          "\u9633": "y\xE1ng",
          "\u5149": "gu\u0101ng",
          "\u7A7A": "k\u014Dng",
          "\u5BB6": "ji\u0101",
          "\u4EBA": "r\xE9n",
          "\u7238": "b\xE0",
          "\u5988": "m\u0101",
          "\u54E5": "g\u0113",
          "\u59D0": "ji\u011B",
          "\u5F1F": "d\xEC",
          "\u59B9": "m\xE8i",
          "\u670B": "p\xE9ng",
          "\u53CB": "y\u01D2u",
          "\u60C5": "q\xEDng",
          "\u5FC3": "x\u012Bn",
          "\u611F": "g\u01CEn",
          "\u53D7": "sh\xF2u",
          "\u5F00": "k\u0101i",
          "\u96BE": "n\xE1n",
          "\u60B2": "b\u0113i",
          "\u4F24": "sh\u0101ng",
          "\u5E73": "p\xEDng",
          "\u9759": "j\xECng",
          "\u7D2F": "l\xE8i",
          "\u6B4C": "g\u0113",
          "\u5531": "ch\xE0ng",
          "\u821E": "w\u01D4",
          "\u8DF3": "ti\xE0o",
          "\u73A9": "w\xE1n",
          "\u6E38": "y\xF3u",
          "\u620F": "x\xEC",
          "\u52A8": "d\xF2ng",
          "\u8FD0": "y\xF9n",
          "\u7403": "qi\xFA",
          "\u732B": "m\u0101o",
          "\u72D7": "g\u01D2u",
          "\u718A": "xi\xF3ng",
          "\u9E2D": "y\u0101",
          "\u9E1F": "ni\u01CEo",
          "\u7EE7": "j\xEC",
          "\u7EED": "x\xF9",
          "\u63A2": "t\xE0n",
          "\u7D22": "su\u01D2",
          "\u51C6": "zh\u01D4n",
          "\u5907": "b\xE8i",
          "\u53D1": "f\u0101",
          "\u4E8B": "sh\xEC",
          "\u6545": "g\xF9",
          "\u731C": "c\u0101i",
          "\u8C1C": "m\xED",
          "\u6D4B": "c\xE8",
          "\u9A8C": "y\xE0n",
          "\u9009": "xu\u01CEn",
          "\u62E9": "z\xE9",
          "\u7B80": "ji\u01CEn",
          "\u5355": "d\u0101n",
          "\u6613": "y\xEC",
          "\u5E2E": "b\u0101ng",
          "\u52A9": "zh\xF9",
          "\u8BA4": "r\xE8n",
          "\u8BC6": "shi",
          "\u77E5": "zh\u012B",
          "\u61C2": "d\u01D2ng",
          "\u4F4F": "zh\xF9",
          "\u5FD8": "w\xE0ng",
          "\u7ED9": "g\u011Bi",
          "\u8BA9": "r\xE0ng",
          "\u628A": "b\u01CE",
          "\u88AB": "b\xE8i",
          "\u4ECE": "c\xF3ng",
          "\u5411": "xi\xE0ng",
          "\u5F80": "w\u01CEng",
          "\u81EA": "z\xEC",
          "\u5DF1": "j\u01D0",
          "\u50CF": "xi\xE0ng",
          "\u8C61": "xi\xE0ng",
          "\u540D": "m\xEDng",
          "\u53EB": "ji\xE0o",
          "\u516C": "g\u014Dng",
          "\u4E3B": "zh\u01D4",
          "\u5973": "n\u01DA",
          "\u5B69": "h\xE1i",
          "\u7537": "n\xE1n",
          "\u6A61": "xi\xE0ng",
          "\u76AE": "p\xED",
          "\u64E6": "c\u0101",
          "\u94C5": "qi\u0101n",
          "\u6570": "sh\xF9",
          "\u51CF": "ji\u01CEn",
          "\u4E58": "ch\xE9ng",
          "\u9664": "ch\xFA",
          "\u7B49": "d\u011Bng",
          "\u4E8E": "y\xFA",
          "\u4F55": "h\xE9",
          "\u7EBF": "xi\xE0n",
          "\u70B9": "di\u01CEn",
          "\u5168": "qu\xE1n",
          "\u90E8": "b\xF9",
          "\u603B": "z\u01D2ng",
          "\u7ED3": "ji\xE9",
          "\u6458": "zh\u0101i",
          "\u5E38": "ch\xE1ng",
          "\u7528": "y\xF2ng",
          "\u5B9E": "sh\xED",
          "\u5177": "j\xF9",
          "\u4F53": "t\u01D0",
          "\u65B9": "f\u0101ng",
          "\u65F6": "sh\xED",
          "\u95F4": "ji\u0101n",
          "\u5019": "hou",
          "\u542B": "h\xE1n",
          "\u5747": "j\u016Bn",
          "\u8861": "h\xE9ng",
          "\u996E": "y\u01D0n",
          "\u8C37": "g\u01D4",
          "\u7269": "w\xF9",
          "\u852C": "sh\u016B",
          "\u8D28": "zh\xEC",
          "\u5F71": "y\u01D0ng",
          "\u54CD": "xi\u01CEng",
          "\u8BA1": "j\xEC",
          "\u5212": "hu\xE0",
          "\u5916": "w\xE0i",
          "\u89C2": "gu\u0101n",
          "\u5BDF": "ch\xE1",
          "\u4EAB": "xi\u01CEng",
          "\u5EA6": "d\xF9",
          "\u8C08": "t\xE1n",
          "\u8BBA": "l\xF9n",
          "\u5EAD": "t\xEDng",
          "\u4EB2": "q\u012Bn",
          "\u5C5E": "sh\u01D4",
          "\u6D3B": "hu\xF3",
          "\u4E1A": "y\xE8",
          "\u4F59": "y\xFA",
          "\u5E26": "d\xE0i",
          "\u73B0": "xi\xE0n",
          "\u7ED8": "hu\xEC",
          "\u4ECB": "ji\xE8",
          "\u7ECD": "sh\xE0o",
          "\u673A": "j\u012B",
          "\u95F2": "xi\xE1n",
          "\u521B": "chu\xE0ng",
          "\u9020": "z\xE0o",
          "\u6027": "x\xECng",
          "\u8DA3": "q\xF9",
          "\u544A": "g\xE0o",
          "\u8BC9": "s\xF9",
          "\u539F": "yu\xE1n",
          "\u6162": "m\xE0n",
          "\u7EEA": "x\xF9",
          "\u5C42": "c\xE9ng",
          "\u5947": "q\xED",
          "\u8C6A": "h\xE1o",
          "\u62C5": "d\u0101n",
          "\u653E": "f\xE0ng",
          "\u7B26": "f\xFA",
          "\u5408": "h\xE9",
          "\u5C55": "zh\u01CEn",
          "\u89E3": "ji\u011B",
          "\u4EA4": "ji\u0101o",
          "\u6D41": "li\xFA",
          "\u63D0": "t\xED",
          "\u7EC6": "x\xEC",
          "\u8282": "ji\xE9",
          "\u786E": "qu\xE8",
          "\u53F0": "t\xE1i",
          "\u8BBE": "sh\xE8",
          "\u4FDD": "b\u01CEo",
          "\u5B58": "c\xFAn",
          "\u504F": "pi\u0101n",
          "\u76EE": "m\xF9",
          "\u524D": "qi\xE1n",
          "\u5386": "l\xEC",
          "\u53F2": "sh\u01D0",
          "\u5F55": "l\xF9",
          "\u6D88": "xi\u0101o",
          "\u606F": "x\u012B",
          "\u53EA": "zh\u01D0",
          "\u4E9B": "xi\u0113",
          "\u53CD": "f\u01CEn",
          "\u4E49": "y\xEC",
          "\u5143": "yu\xE1n",
          "\u5B9A": "d\xECng",
          "\u51A0": "gu\u0101n",
          "\u535A": "b\xF3",
          "\u820D": "sh\u011B",
          "\u6280": "j\xEC",
          "\u89C9": "ju\xE9",
          "\u6177": "k\u0101ng",
          "\u6168": "k\u01CEi",
          "\u9010": "zh\xFA",
          "\u575A": "ji\u0101n",
          "\u6301": "ch\xED",
          "\u56F0": "k\xF9n",
          "\u4ECD": "r\xE9ng",
          "\u7136": "r\xE1n",
          "\u52AA": "n\u01D4",
          "\u529B": "l\xEC",
          "\u6B65": "b\xF9",
          "\u9AA4": "zh\xF2u",
          "\u91CA": "sh\xEC",
          "\u4E3E": "j\u01D4",
          "\u4F8B": "l\xEC",
          "\u6E29": "w\u0113n",
          "\u6302": "gu\xE0",
          "\u5448": "ch\xE9ng",
          "\u521A": "g\u0101ng",
          "\u624D": "c\xE1i",
          "\u5DF2": "y\u01D0",
          "\u7ECF": "j\u012Bng",
          "\u4E4B": "zh\u012B",
          "\u4E92": "h\xF9",
          "\u76F8": "xi\u0101ng",
          "\u5F53": "d\u0101ng",
          "\u5F85": "d\xE0i",
          "\u513F": "r",
          "\u7740": "zhe",
          "\u6B63": "zh\xE8ng",
          "\u522B": "bi\xE9",
          "\u8BF7": "q\u01D0ng",
          "\u8BD5": "sh\xEC",
          "\u79CD": "zh\u01D2ng",
          "\u6781": "j\xED",
          "\u591F": "g\xF2u",
          "\u975E": "f\u0113i",
          "\u6574": "zh\u011Bng",
          "\u53CC": "shu\u0101ng",
          "\u5757": "ku\xE0i",
          "\u7247": "pi\xE0n",
          "\u676F": "b\u0113i",
          "\u7897": "w\u01CEn",
          "\u76D8": "p\xE1n",
          "\u95E8": "m\xE9n",
          "\u91CC": "l\u01D0",
          "\u8FB9": "bi\u0101n",
          "\u65C1": "p\xE1ng",
          "\u540E": "h\xF2u",
          "\u5DE6": "zu\u01D2",
          "\u53F3": "y\xF2u",
          "\u4E1C": "d\u014Dng",
          "\u5357": "n\xE1n",
          "\u5317": "b\u011Bi",
          "\u5C71": "sh\u0101n",
          "\u6CB3": "h\xE9",
          "\u6D77": "h\u01CEi",
          "\u82B1": "hu\u0101",
          "\u6811": "sh\xF9",
          "\u6728": "m\xF9",
          "\u661F": "x\u012Bng",
          "\u4EAE": "li\xE0ng",
          "\u706F": "d\u0113ng",
          "\u8DEF": "l\xF9",
          "\u8F66": "ch\u0113",
          "\u8239": "chu\xE1n",
          "\u98DE": "f\u0113i",
          "\u624B": "sh\u01D2u",
          "\u811A": "ji\u01CEo",
          "\u5934": "t\xF3u",
          "\u773C": "y\u01CEn",
          "\u8033": "\u011Br",
          "\u53E3": "k\u01D2u",
          "\u9F3B": "b\xED",
          "\u5634": "zu\u01D0",
          "\u8138": "li\u01CEn",
          "\u8EAB": "sh\u0113n",
          "\u8863": "y\u012B",
          "\u670D": "fu",
          "\u978B": "xi\xE9",
          "\u5E3D": "m\xE0o",
          "\u684C": "zhu\u014D",
          "\u6905": "y\u01D0",
          "\u5E8A": "chu\xE1ng",
          "\u7A97": "chu\u0101ng",
          "\u7EB8": "zh\u01D0",
          "\u58F0": "sh\u0113ng",
          "\u7535": "di\xE0n",
          "\u8111": "n\u01CEo",
          "\u7F51": "w\u01CEng",
          "\u5361": "k\u01CE",
          "\u53F7": "h\xE0o",
          "\u7801": "m\u01CE",
          "\u5C81": "su\xEC",
          "\u523B": "k\xE8",
          "\u79D2": "mi\u01CEo",
          "\u5468": "zh\u014Du",
          "\u671F": "q\u012B",
          "\u6625": "ch\u016Bn",
          "\u590F": "xi\xE0",
          "\u79CB": "qi\u016B",
          "\u51AC": "d\u014Dng",
          "\u5047": "ji\xE0",
          "\u7B11": "xi\xE0o",
          "\u54ED": "k\u016B",
          "\u7761": "shu\xEC",
          "\u9192": "x\u01D0ng",
          "\u7AD9": "zh\xE0n",
          "\u6CF3": "y\u01D2ng",
          "\u62FF": "n\xE1",
          "\u9001": "s\xF2ng",
          "\u4E70": "m\u01CEi",
          "\u5356": "m\xE0i",
          "\u627E": "zh\u01CEo",
          "\u671B": "w\xE0ng",
          "\u95FB": "w\xE9n",
          "\u5C1D": "ch\xE1ng",
          "\u6478": "m\u014D",
          "\u6D17": "x\u01D0",
          "\u7A7F": "chu\u0101n",
          "\u6234": "d\xE0i",
          "\u6559": "ji\u0101o",
          "\u4E60": "x\xED",
          "\u7EC3": "li\xE0n",
          "\u590D": "f\xF9",
          "\u8003": "k\u01CEo",
          "\u6210": "ch\xE9ng",
          "\u529F": "g\u014Dng",
          "\u68D2": "b\xE0ng",
          "\u8D5E": "z\xE0n",
          "\u5F3A": "qi\xE1ng",
          "\u7F8E": "m\u011Bi",
          "\u6F02": "pi\xE0o",
          "\u4E7E": "g\u0101n",
          "\u51C0": "j\xECng",
          "\u5E72": "g\u0101n",
          "\u5FEB": "ku\xE0i",
          "\u5FD9": "m\xE1ng",
          "\u8F7B": "q\u012Bng",
          "\u677E": "s\u014Dng",
          "\u5BB9": "r\xF3ng",
          "\u91CD": "zh\xF2ng",
          "\u4E45": "ji\u01D4",
          "\u601D": "s\u012B",
          "\u666E": "p\u01D4",
          "\u901A": "t\u014Dng",
          "\u5316": "hu\xE0",
          "\u6C47": "hu\xEC",
          "\u6750": "c\xE1i",
          "\u9002": "sh\xEC",
          "\u9605": "yu\xE8",
          "\u53CA": "j\xED",
          "\u5B50": "z\u01D0",
          "\u4F5C": "zu\xF2",
          "\u9047": "y\xF9",
          "\u725B": "ni\xFA",
          "\u540C": "t\xF3ng",
          "\u8005": "zh\u011B",
          "\u867D": "su\u012B",
          "\u800C": "\xE9r",
          "\u9700": "x\u016B",
          "\u65E2": "j\xEC",
          "\u62EC": "ku\xF2",
          "\u53C8": "y\xF2u",
          "\u62DC": "b\xE0i",
          "\u5566": "la",
          "\u968F": "su\xED",
          "\u9879": "xi\xE0ng",
          "\u7FFB": "f\u0101n",
          "\u8BD1": "y\xEC",
          "\u5185": "n\xE8i",
          "\u8BE6": "xi\xE1ng",
          "\u6D89": "sh\xE8",
          "\u6839": "g\u0113n",
          "\u636E": "j\xF9"
        };

        // src/utils/leaPinyinData.ts
        var EXTRA_PINYIN_PHRASES = [
          ["\u6CA1\u4EC0\u4E48\u7279\u522B\u7684", "m\xE9ish\xE9nme t\xE8bi\xE9 de"],
          ["\u6CA1\u4EC0\u4E48\u65B0\u9C9C\u4E8B", "m\xE9ish\xE9nme x\u012Bnxi\u0101n sh\xEC"],
          ["\u6CA1\u4EC0\u4E48", "m\xE9ish\xE9nme"],
          ["\u8001\u6837\u5B50", "l\u01CEo y\xE0ngzi"],
          ["\u8FD8\u662F\u90A3\u6837", "h\xE1ish\xEC n\xE0y\xE0ng"],
          ["\u5C31\u90A3\u6837\u5427", "ji\xF9 n\xE0y\xE0ng ba"],
          ["\u4E00\u4F1A\u513F\u89C1", "y\u012Bhu\u01D0r ji\xE0n"],
          ["\u56DE\u5934\u89C1", "hu\xEDt\xF3u ji\xE0n"],
          ["\u6162\u8D70", "m\xE0n z\u01D2u"],
          ["\u62DC\u62DC", "b\xE1ib\xE1i"],
          ["\u4FDD\u91CD", "b\u01CEozh\xF2ng"],
          ["\u4E00\u8DEF\u987A\u98CE", "y\u012Bl\xF9 sh\xF9nf\u0113ng"],
          ["\u987A\u98CE", "sh\xF9nf\u0113ng"],
          ["\u8C22\u8C22\u4F60", "xi\xE8xie n\u01D0"],
          ["\u8C22\u8C22\u60A8", "xi\xE8xie n\xEDn"],
          ["\u975E\u5E38\u611F\u8C22", "f\u0113ich\xE1ng g\u01CEnxi\xE8"],
          ["\u591A\u8C22", "du\u014Dxi\xE8"],
          ["\u9EBB\u70E6\u4F60\u4E86", "m\xE1fan n\u01D0 le"],
          ["\u8C22\u4E86", "xi\xE8 le"],
          ["\u4E0D\u7528\u8C22", "b\xF9 y\xF2ng xi\xE8"],
          ["\u522B\u5BA2\u6C14", "bi\xE9 k\xE8qi"],
          ["\u5BF9\u4E0D\u8D77", "du\xECbuq\u01D0"],
          ["\u4E0D\u597D\u610F\u601D", "b\xF9 h\u01CEoy\xECsi"],
          ["\u62B1\u6B49", "b\xE0oqi\xE0n"],
          ["\u8BF7\u539F\u8C05", "q\u01D0ng yu\xE1nli\xE0ng"],
          ["\u6211\u7684\u9519", "w\u01D2 de cu\xF2"],
          ["\u95EE\u5019\u8BED", "w\xE8nh\xF2uy\u01D4"],
          ["\u95EE\u5019", "w\xE8nh\xF2u"],
          ["\u793C\u8C8C\u7528\u8BED", "l\u01D0m\xE0o y\xF2ngy\u01D4"],
          ["\u793C\u8C8C", "l\u01D0m\xE0o"],
          ["\u8868\u8FBE\u65B9\u5F0F", "bi\u01CEod\xE1 f\u0101ngsh\xEC"],
          ["\u8868\u8FBE", "bi\u01CEod\xE1"],
          ["\u592A\u68D2\u4E86", "t\xE0i b\xE0ng le"],
          ["\u975E\u5E38\u68D2", "f\u0113ich\xE1ng b\xE0ng"],
          ["\u606D\u559C", "g\u014Dngx\u01D0"],
          ["\u52A0\u6CB9", "ji\u0101y\xF3u"],
          ["\u7EC3\u4E60", "li\xE0nx\xED"],
          ["\u6BD4\u5982", "b\u01D0r\xFA"],
          ["\u5B81\u9759", "n\xEDngj\xECng"],
          ["\u5B89\u9759", "\u0101nj\xECng"],
          ["\u6109\u5FEB", "y\xFAku\xE0i"],
          ["\u7167\u987E", "zh\xE0og\xF9"],
          ["\u5173\u5FC3", "gu\u0101nx\u012Bn"],
          ["\u6253\u6270", "d\u01CEr\u01CEo"],
          ["\u7B54\u6848", "d\xE1'\xE0n"],
          ["\u63D0\u793A", "t\xEDsh\xEC"],
          ["\u6D4B\u8BD5", "c\xE8sh\xEC"],
          ["\u6B63\u786E", "zh\xE8ngqu\xE8"],
          ["\u4E0B\u6B21", "xi\xE0c\xEC"],
          ["\u65E5\u5E38", "r\xECch\xE1ng"],
          ["\u9A6C\u8FBE\u52A0\u65AF\u52A0", "M\u01CEd\xE1ji\u0101s\u012Bji\u0101"],
          ["\u897F\u73ED\u7259", "X\u012Bb\u0101ny\xE1"],
          ["\u6CD5\u8BED", "F\u01CEy\u01D4"],
          ["\u82F1\u8BED", "Y\u012Bngy\u01D4"],
          ["\u4E2D\u6587", "Zh\u014Dngw\xE9n"],
          ["\u4E3A\u4EC0\u4E48", "w\xE8ish\xE9nme"],
          ["\u54EA\u91CC", "n\u01CEl\u01D0"],
          ["\u600E\u4E48\u6837", "z\u011Bnmey\xE0ng"],
          ["\u6CA1\u5173\u7CFB", "m\xE9i gu\u0101nxi"],
          ["\u4E0D\u5BA2\u6C14", "b\xF9 k\xE8qi"],
          ["\u5148\u8C22\u8C22\u4F60", "xi\u0101n xi\xE8xie n\u01D0"],
          ["\u6807\u51C6", "bi\u0101ozh\u01D4n"],
          ["\u5E94\u8BE5", "y\u012Bngg\u0101i"],
          ["\u79BB\u5F00", "l\xEDk\u0101i"],
          ["\u6838\u5FC3", "h\xE9x\u012Bn"],
          ["\u771F\u8BDA", "zh\u0113nch\xE9ng"],
          ["\u627F\u8BA4", "ch\xE9ngr\xE8n"],
          ["\u987A\u5229", "sh\xF9nl\xEC"],
          ["\u80AF\u5B9A", "k\u011Bnd\xECng"],
          ["\u63A5\u4E0B\u6765", "ji\u0113xi\xE0l\xE1i"],
          ["\u8BED\u8A00", "y\u01D4y\xE1n"],
          ["\u9519\u8BEF", "cu\xF2w\xF9"],
          ["\u5F00\u59CB", "k\u0101ish\u01D0"],
          ["\u5C0F\u9519", "xi\u01CEocu\xF2"],
          ["\u544A\u522B", "g\xE0obi\xE9"],
          ["\u795D\u4F60", "zh\xF9 n\u01D0"],
          ["\u8BF7\u4FBF", "q\u01D0ngbi\xE0n"],
          ["\u522B\u5728\u610F", "bi\xE9 z\xE0iy\xEC"],
          ["\u653E\u5728\u5FC3\u4E0A", "f\xE0ng z\xE0i x\u012Bnshang"],
          ["\u7ACB\u523B", "l\xECk\xE8"],
          ["\u4E00\u76F4", "y\u012Bzh\xED"]
        ];
        var EXTRA_PINYIN_CHARS = {
          "\u7279": "t\xE8",
          "\u9C9C": "xi\u0101n",
          "\u9EBB": "m\xE1",
          "\u70E6": "fan",
          "\u62B1": "b\xE0o",
          "\u6B49": "qi\xE0n",
          "\u8C05": "li\xE0ng",
          "\u62DC": "b\xE0i",
          "\u5019": "h\xF2u",
          "\u793C": "l\u01D0",
          "\u8C8C": "m\xE0o",
          "\u8868": "bi\u01CEo",
          "\u8FBE": "d\xE1",
          "\u5F0F": "sh\xEC",
          "\u6BD4": "b\u01D0",
          "\u5B81": "n\xEDng",
          "\u5B89": "\u0101n",
          "\u6109": "y\xFA",
          "\u987A": "sh\xF9n",
          "\u7167": "zh\xE0o",
          "\u987E": "g\xF9",
          "\u6253": "d\u01CE",
          "\u6270": "r\u01CEo",
          "\u6848": "\xE0n",
          "\u793A": "sh\xEC",
          "\u6B63": "zh\xE8ng",
          "\u606D": "g\u014Dng",
          "\u6CB9": "y\xF3u",
          "\u53E5": "j\xF9",
          "\u5417": "ma",
          "\u5462": "ne",
          "\u554A": "a",
          "\u5440": "ya",
          "\u54E6": "\xF2",
          "\u5427": "ba",
          "\u54EA": "n\u01CE",
          "\u600E": "z\u011Bn",
          "\u8FD9": "zh\xE8",
          "\u90A3": "n\xE0",
          "\u4FDD": "b\u01CEo",
          "\u8DEF": "l\xF9",
          "\u60A8": "n\xEDn",
          "\u611F": "g\u01CEn",
          "\u539F": "yu\xE1n",
          "\u9519": "cu\xF2",
          "\u8001": "l\u01CEo",
          "\u6837": "y\xE0ng",
          "\u56DE": "hu\xED",
          "\u5934": "t\xF3u",
          "\u6162": "m\xE0n",
          "\u8D70": "z\u01D2u",
          "\u5F85": "d\u0101i",
          "\u6B21": "c\xEC",
          "\u8BD5": "sh\xEC",
          "\u9009": "xu\u01CEn",
          "\u6216": "hu\xF2",
          "\u60F3": "xi\u01CEng",
          "\u795D": "zh\xF9",
          "\u5148": "xi\u0101n",
          "\u8BE5": "g\u0101i",
          "\u6807": "bi\u0101o",
          "\u79BB": "l\xED",
          "\u52B3": "l\xE1o",
          "\u9A7E": "ji\xE0",
          "\u6838": "h\xE9",
          "\u501F": "ji\xE8",
          "\u8BDA": "ch\xE9ng",
          "\u627F": "ch\xE9ng",
          "\u5229": "l\xEC",
          "\u80AF": "k\u011Bn",
          "\u63A5": "ji\u0113",
          "\u8A00": "y\xE1n",
          "\u8BEF": "w\xF9",
          "\u59CB": "sh\u01D0",
          "\u6DE1": "d\xE0n",
          "\u7A33": "w\u011Bn",
          "\u95F9": "n\xE0o",
          "\u53C2": "c\u0101n",
          "\u8DF3": "ti\xE0o",
          "\u6682": "z\xE0n",
          "\u505C": "t\xEDng",
          "\u7B97": "su\xE0n",
          "\u4EB2": "q\u012Bn",
          "\u70ED": "r\xE8",
          "\u6DF1": "sh\u0113n",
          "\u6D45": "qi\u01CEn",
          "\u5C3D": "j\u01D0n",
          "\u7BA1": "gu\u01CEn",
          "\u9879": "xi\xE0ng",
          "\u822C": "b\u0101n",
          "\u7ACB": "l\xEC",
          "\u76F4": "zh\xED",
          "\u6392": "p\xE1i",
          "\u68A6": "m\xE8ng",
          "\u8C01": "sh\xE9i",
          "\u72AF": "f\xE0n",
          "\u4F11": "xi\u016B",
          "\u606F": "x\u012B",
          "\u9898": "t\xED",
          "\u5E2E": "b\u0101ng",
          "\u52A9": "zh\xF9",
          "\u6BCF": "m\u011Bi",
          "\u5929": "ti\u0101n",
          "\u597D": "h\u01CEo",
          "\u5F88": "h\u011Bn",
          "\u68D2": "b\xE0ng",
          "\u5FC3": "x\u012Bn",
          "\u5F00": "k\u0101i",
          "\u5174": "x\xECng",
          "\u6B22": "hu\u0101n",
          "\u8FCE": "y\xEDng",
          "\u5BA2": "k\xE8",
          "\u6C14": "qi",
          "\u522B": "bi\xE9",
          "\u7528": "y\xF2ng",
          "\u7740": "zhe",
          "\u6025": "j\xED",
          "\u653E": "f\xE0ng",
          "\u8F7B": "q\u012Bng",
          "\u677E": "s\u014Dng",
          "\u804A": "li\xE1o",
          "\u518D": "z\xE0i",
          "\u89C1": "ji\xE0n",
          "\u65E9": "z\u01CEo",
          "\u665A": "w\u01CEn",
          "\u5348": "w\u01D4",
          "\u4ECA": "j\u012Bn",
          "\u660E": "m\xEDng",
          "\u6628": "zu\xF3",
          "\u65B0": "x\u012Bn",
          "\u5E73": "p\xEDng",
          "\u9759": "j\xECng",
          "\u5FD9": "m\xE1ng",
          "\u7D2F": "l\xE8i",
          "\u95EE": "w\xE8n",
          "\u7B54": "d\xE1",
          "\u8BF4": "shu\u014D",
          "\u542C": "t\u012Bng",
          "\u8BFB": "d\xFA",
          "\u5199": "xi\u011B",
          "\u5B66": "xu\xE9",
          "\u4E60": "x\xED",
          "\u6559": "ji\u0101o",
          "\u7EC3": "li\xE0n",
          "\u8BB0": "j\xEC",
          "\u4F4F": "zh\xF9",
          "\u77E5": "zh\u012B",
          "\u9053": "d\xE0o",
          "\u61C2": "d\u01D2ng",
          "\u4F1A": "hu\xEC",
          "\u80FD": "n\xE9ng",
          "\u53EF": "k\u011B",
          "\u4EE5": "y\u01D0",
          "\u8981": "y\xE0o",
          "\u8BF7": "q\u01D0ng",
          "\u8BA9": "r\xE0ng",
          "\u7ED9": "g\u011Bi",
          "\u8DDF": "g\u0113n",
          "\u548C": "h\xE9",
          "\u4E0E": "y\u01D4",
          "\u5728": "z\xE0i",
          "\u5230": "d\xE0o",
          "\u4ECE": "c\xF3ng",
          "\u5411": "xi\xE0ng",
          "\u5BF9": "du\xEC",
          "\u4E3A": "w\xE8i",
          "\u56E0": "y\u012Bn",
          "\u6240": "su\u01D2",
          "\u5982": "r\xFA",
          "\u679C": "gu\u01D2",
          "\u4F46": "d\xE0n",
          "\u800C": "\xE9r",
          "\u4E14": "qi\u011B",
          "\u8FD8": "h\xE1i",
          "\u5C31": "ji\xF9",
          "\u90FD": "d\u014Du",
          "\u4E5F": "y\u011B",
          "\u53EA": "zh\u01D0",
          "\u5E38": "ch\xE1ng",
          "\u771F": "zh\u0113n",
          "\u592A": "t\xE0i",
          "\u66F4": "g\xE8ng",
          "\u6700": "zu\xEC",
          "\u591A": "du\u014D",
          "\u5C11": "sh\u01CEo",
          "\u5927": "d\xE0",
          "\u5C0F": "xi\u01CEo",
          "\u4E00": "y\u012B",
          "\u4E8C": "\xE8r",
          "\u4E09": "s\u0101n",
          "\u56DB": "s\xEC",
          "\u4E94": "w\u01D4",
          "\u516D": "li\xF9",
          "\u4E03": "q\u012B",
          "\u516B": "b\u0101",
          "\u4E5D": "ji\u01D4",
          "\u5341": "sh\xED",
          "\u4E24": "li\u01CEng",
          "\u4E2A": "g\xE8",
          "\u4E9B": "xi\u0113",
          "\u70B9": "di\u01CEn",
          "\u4EF6": "ji\xE0n",
          "\u79CD": "zh\u01D2ng",
          "\u9875": "y\xE8",
          "\u8BFE": "k\xE8",
          "\u8BCD": "c\xED",
          "\u8BED": "y\u01D4",
          "\u6587": "w\xE9n",
          "\u5B57": "z\xEC",
          "\u97F3": "y\u012Bn",
          "\u8BDD": "hu\xE0",
          "\u4E8B": "sh\xEC",
          "\u60C5": "q\xEDng",
          "\u610F": "y\xEC",
          "\u601D": "s\u012B",
          "\u540D": "m\xEDng",
          "\u53EB": "ji\xE0o",
          "\u505A": "zu\xF2",
          "\u5403": "ch\u012B",
          "\u559D": "h\u0113",
          "\u7761": "shu\xEC",
          "\u753B": "hu\xE0",
          "\u73A9": "w\xE1n",
          "\u4E50": "l\xE8",
          "\u5FEB": "ku\xE0i",
          "\u5BB6": "ji\u0101",
          "\u670B": "p\xE9ng",
          "\u53CB": "y\u01D2u",
          "\u5E08": "sh\u012B",
          "\u751F": "sh\u0113ng",
          "\u6821": "xi\xE0o",
          "\u4E66": "sh\u016B",
          "\u83DC": "c\xE0i",
          "\u996D": "f\xE0n",
          "\u6C34": "shu\u01D0",
          "\u8336": "ch\xE1",
          "\u98CE": "f\u0113ng",
          "\u96E8": "y\u01D4",
          "\u4E91": "y\xFAn",
          "\u9633": "y\xE1ng",
          "\u5149": "gu\u0101ng",
          "\u51B7": "l\u011Bng",
          "\u6696": "nu\u01CEn",
          "\u8FC7": "gu\xF2",
          "\u5F97": "de",
          "\u7684": "de",
          "\u5730": "de",
          "\u4E86": "le",
          "\u4E0D": "b\xF9",
          "\u6CA1": "m\xE9i",
          "\u6709": "y\u01D2u",
          "\u662F": "sh\xEC",
          "\u6211": "w\u01D2",
          "\u4F60": "n\u01D0",
          "\u4ED6": "t\u0101",
          "\u5979": "t\u0101",
          "\u4EEC": "men",
          "\u4EC0": "sh\xE9n",
          "\u4E48": "me",
          "\u51E0": "j\u01D0"
        };
        var PINYIN_PHRASES = [
          ...EXTRA_PINYIN_PHRASES,
          ...BASE_PINYIN_PHRASES
        ];
        var PINYIN_CHARS = {
          ...BASE_PINYIN_CHARS,
          ...EXTRA_PINYIN_CHARS
        };
        var SORTED_PINYIN_PHRASES = PINYIN_PHRASES.slice().sort((a, b) => b[0].length - a[0].length);
        var PHRASE_MAP = new Map(PINYIN_PHRASES);

        // src/utils/leaGreetingLessons.ts
        function norm(s) {
          return String(s || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/['’`\-¿¡?？!！.,，。、:;：；()（）"“”«»]/g, " ").replace(/[^\p{L}\p{N}\s\u4e00-\u9fff]/gu, " ").replace(/\s+/g, " ").trim();
        }
        function hasCjk(s) {
          return /[\u4e00-\u9fff]/.test(s);
        }
        function phraseInNorm(textNorm, phrase) {
          const np = norm(phrase);
          if (!np) return false;
          if (hasCjk(np)) return textNorm.includes(np);
          return ` ${textNorm} `.includes(` ${np} `);
        }
        var LESSON_PATTERN_SPECS = [
          // Shared Chinese expression in both Merci (#12) and Pardon (#11)
          {
            category: "thanks",
            subType: "bother_shared",
            phrases: ["\u9EBB\u70E6\u4F60\u4E86", "mafan ni le", "ma fan ni le"]
          },
          // 1. RIEN DE SPÉCIAL (30 expressions)
          {
            category: "nothing_special",
            subType: "nothing_special",
            phrases: [
              "rien de special",
              "pas grand chose",
              "rien de neuf",
              "comme d habitude",
              "la routine",
              "rien a signaler",
              "r a s",
              "ras",
              "pas de nouveaute",
              "\u6CA1\u4EC0\u4E48\u7279\u522B\u7684",
              "meishenme tebie de",
              "mei shenme tebie de",
              "\u6CA1\u4EC0\u4E48\u65B0\u9C9C\u4E8B",
              "meishenme xinxian shi",
              "mei shenme xinxian shi",
              "\u6CA1\u4EC0\u4E48",
              "meishenme",
              "mei shenme",
              "\u8001\u6837\u5B50",
              "lao yangzi",
              "\u8FD8\u662F\u90A3\u6837",
              "haishi nayang",
              "\u5C31\u90A3\u6837\u5427",
              "jiu nayang ba",
              "nada especial",
              "nada en especial",
              "nada nuevo",
              "lo de siempre",
              "nada del otro mundo",
              "sin novedad",
              "todo igual",
              "nothing special",
              "not much",
              "nothing much",
              "same old",
              "same as usual",
              "nothing new",
              "business as usual",
              "nothing to write home about",
              "tsy misy zavatra manokana",
              "tsy misy vaovao",
              "tsy misy na inona na inona",
              "toy ny mahazatra ihany",
              "milamina ihany",
              "tsy misy fiovana"
            ]
          },
          // 2. AU REVOIR (specific subtypes before general)
          {
            category: "farewell",
            subType: "farewell_night",
            phrases: ["tafandriamandry", "bonne nuit", "good night", "buenas noches"]
          },
          {
            category: "farewell",
            subType: "farewell_travel",
            phrases: ["\u6162\u8D70", "man zou", "soava dia", "bon voyage", "bonne route"]
          },
          {
            category: "farewell",
            subType: "farewell_tomorrow",
            phrases: ["\u660E\u5929\u89C1", "mingtian jian", "hasta manana", "a demain", "see you tomorrow"]
          },
          {
            category: "farewell",
            subType: "farewell_soon",
            phrases: [
              "a bientot",
              "a tout a l heure",
              "a plus tard",
              "a plus",
              "\u56DE\u5934\u89C1",
              "huitou jian",
              "\u4E00\u4F1A\u513F\u89C1",
              "yihuir jian",
              "\u5F85\u4F1A\u513F\u89C1",
              "daihuir jian",
              "hasta luego",
              "nos vemos",
              "hasta pronto",
              "see you later",
              "see you soon",
              "see ya",
              "catch you later",
              "mandra pihaona indray",
              "mandra pihaona"
            ]
          },
          {
            category: "farewell",
            subType: "farewell_day",
            phrases: [
              "bonne journee",
              "bonne soiree",
              "que te vaya bien",
              "take care",
              "have a good one",
              "have a nice day",
              "samia tahian andriamanitra"
            ]
          },
          {
            category: "farewell",
            subType: "farewell_general",
            phrases: [
              "au revoir",
              "adieu",
              "ciao",
              "tchao",
              "\u518D\u89C1",
              "zaijian",
              "zai jian",
              "\u62DC\u62DC",
              "baibai",
              "adios",
              "chao",
              "chau",
              "goodbye",
              "good bye",
              "bye bye",
              "bye",
              "veloma tompoko",
              "veloma"
            ]
          },
          // 3. MERCI (advance & deep before general)
          {
            category: "thanks",
            subType: "thanks_advance",
            phrases: [
              "merci d avance",
              "gracias de antemano",
              "thanks in advance",
              "thank you in advance",
              "misaotra mialoha"
            ]
          },
          {
            category: "thanks",
            subType: "thanks_deep",
            phrases: [
              "merci beaucoup",
              "merci infiniment",
              "mille mercis",
              "c est gentil",
              "c est tres aimable a vous",
              "je vous remercie",
              "\u975E\u5E38\u611F\u8C22",
              "feichang ganxie",
              "\u591A\u8C22",
              "duoxie",
              "\u8C22\u8C22\u60A8",
              "xiexie nin",
              "muchas gracias",
              "muchisimas gracias",
              "mil gracias",
              "se lo agradezco",
              "te lo agradezco",
              "muy amable",
              "thank you very much",
              "thanks a lot",
              "thank you so much",
              "i appreciate it",
              "misaotra tompoko",
              "misaotra betsaka",
              "misaotra indrindra",
              "mankasitraka",
              "mankatelina"
            ]
          },
          {
            category: "thanks",
            subType: "thanks_general",
            phrases: [
              "merci bien",
              "merci",
              "\u8C22\u8C22\u4F60",
              "xiexie ni",
              "\u8C22\u4E86",
              "xie le",
              "\u8C22\u8C22",
              "xiexie",
              "xie xie",
              "gracias",
              "thank you",
              "thanks",
              "cheers",
              "misaotra"
            ]
          },
          // 4. PARDON (fault & excuse before general)
          {
            category: "apology",
            subType: "apology_fault",
            phrases: [
              "c est ma faute",
              "autant pour moi",
              "au temps pour moi",
              "\u6211\u7684\u9519",
              "wo de cuo",
              "fue mi culpa",
              "my bad",
              "diso aho"
            ]
          },
          {
            category: "apology",
            subType: "apology_excuse",
            phrases: [
              "excusez moi",
              "excuse moi",
              "veuillez m excuser",
              "je vous prie de m excuser",
              "desole pour le derangement",
              "desolee pour le derangement",
              "\u4E0D\u597D\u610F\u601D",
              "bu haoyisi",
              "buhaoyisi",
              "disculpa",
              "disculpe",
              "con permiso",
              "perdona las molestias",
              "excuse me",
              "pardon me",
              "sorry to bother you",
              "azafady tompoko",
              "azafady",
              "miala tsiny amin ny fanelingelenana"
            ]
          },
          {
            category: "apology",
            subType: "apology_general",
            phrases: [
              "je suis vraiment desolee",
              "je suis vraiment desole",
              "desolee",
              "desole",
              "pardon",
              "\u5BF9\u4E0D\u8D77",
              "duibuqi",
              "dui bu qi",
              "\u62B1\u6B49",
              "baoqian",
              "\u8BF7\u539F\u8C05",
              "qing yuanliang",
              "perdon",
              "lo siento mucho",
              "lo siento",
              "i m so sorry",
              "im so sorry",
              "i m sorry",
              "im sorry",
              "i am sorry",
              "sorry",
              "i apologize",
              "miala tsiny indrindra",
              "miala tsiny",
              "mamela ahy"
            ]
          }
        ];
        function detectGreetingLessonExpression(rawQuery, normQuery) {
          const raw = String(rawQuery || "").trim();
          const textNorm = normQuery ?? norm(raw);
          if (!raw || !textNorm) return null;
          if (/(?:^|\s)[aà]\+(?:\s|[!?.]|$)/i.test(raw)) {
            return {
              category: "farewell",
              subType: "farewell_soon",
              matchedTerm: "A+"
            };
          }
          if (phraseInNorm(textNorm, "salut")) {
            const hasDepartureCue = /(je pars|je dois partir|bonne journee|bonne soiree|bonne nuit|a plus|a bientot|ciao|bye|veloma|au revoir|再见)/.test(
              textNorm
            ) || /^salut\s*!+$/.test(raw.toLowerCase()) && textNorm === "salut" && false;
            if (hasDepartureCue) {
              return {
                category: "farewell",
                subType: "farewell_general",
                matchedTerm: "salut"
              };
            }
          }
          if (/(comment dit on|como se dice|how do you say|que veut dire|que significa|tradui|translate|什么意思|怎么说|翻译|adika)/.test(
            textNorm
          )) {
            return null;
          }
          for (const spec of LESSON_PATTERN_SPECS) {
            const sorted = spec.phrases.slice().sort((a, b) => b.length - a.length);
            for (const p of sorted) {
              if (phraseInNorm(textNorm, p)) {
                return {
                  category: spec.category,
                  subType: spec.subType,
                  matchedTerm: p
                };
              }
            }
          }
          return null;
        }
        var LESSON_REPLY_BANK = {
          nothing_special: {
            fr: [
              "C'est calme et paisible alors ! Parfois, une journ\xE9e tranquille fait du bien. Quelle petite activit\xE9 te ferait plaisir maintenant ?",
              "D'accord, la routine tranquille ! Et si on en profitait pour apprendre ou r\xE9viser une expression ensemble ? Quel th\xE8me choisis-tu ?",
              "Rien \xE0 signaler, tout va bien alors ! Tu veux qu'on discute du quotidien ou que je te pose une petite question sur les salutations ?"
            ],
            en: [
              "Quiet and peaceful then! Sometimes an easygoing day feels great. What little activity would you enjoy right now?",
              "Nothing unusual\u2014all calm! Would you like to chat about daily life or try a quick greeting question together?",
              "Got it, business as usual! Tell me, what is one small thing you are looking forward to today?"
            ],
            es: [
              "\xA1Todo tranquilo y en calma entonces! A veces un d\xEDa sin novedades sienta muy bien. \xBFQu\xE9 te gustar\xEDa hacer o aprender ahora?",
              "Entendido, lo de siempre. \xBFQuieres que charlemos de tu d\xEDa o prefieres que te haga una pregunta sobre los saludos?",
              "Sin novedad, todo en orden. \xBFHay alg\xFAn tema curioso del que te apetezca hablar hoy?"
            ],
            zh: [
              "\u539F\u6765\u4E00\u5207\u90FD\u5F88\u5E73\u9759\u5440\uFF01\u6709\u65F6\u5019\u5E73\u5E73\u6DE1\u6DE1\u7684\u4E00\u5929\u4E5F\u5F88\u4E0D\u9519\u3002\u4F60\u73B0\u5728\u60F3\u804A\u70B9\u4EC0\u4E48\uFF0C\u8FD8\u662F\u60F3\u505A\u4E2A\u95EE\u5019\u8BED\u5C0F\u6D4B\u9A8C\uFF1F",
              "\u660E\u767D\uFF0C\u8FD8\u662F\u8001\u6837\u5B50\uFF0C\u8BF4\u660E\u4E00\u5207\u90FD\u5F88\u987A\u5229\uFF01\u4F60\u4ECA\u5929\u8FD8\u6709\u4EC0\u4E48\u60F3\u4E86\u89E3\u7684\u8868\u8FBE\u5417\uFF1F",
              "\u6CA1\u4EC0\u4E48\u7279\u522B\u7684\u4E8B\u4E5F\u633A\u597D\u7684\uFF0C\u8BF4\u660E\u751F\u6D3B\u5F88\u5B89\u7A33\u3002\u4F60\u60F3\u4E00\u8D77\u7EC3\u4E60\u51E0\u53E5\u65E5\u5E38\u4E2D\u6587\u5417\uFF1F"
            ],
            mg: [
              "Milamina tsara izany! Indraindray mahafinaritra ny andro tony tsy misy fiovana. Inona no tianao hatao na horesahina izao?",
              "Azoko tsara, toy ny mahazatra ihany izany! Te hiresaka zavatra hafa ve ianao sa hanao fanontaniana kely momba ny fiarahabana?",
              "Tsy misy olana izany, milamina ny tontolo! Inona no zavatra kely mahafinaritra tianao hojerena androany?"
            ]
          },
          farewell_general: {
            fr: [
              "Au revoir ! Merci pour ce bel \xE9change. Quand tu reviendras, de quel sujet aimeras-tu parler ?",
              "\xC0 tr\xE8s bient\xF4t ! Passe une excellente suite de journ\xE9e. On se retrouve quand tu veux pour une nouvelle question, d'accord ?"
            ],
            en: [
              "Goodbye! Thank you for chatting with me today. What topic shall we explore next time you come back?",
              "Bye-bye! Take care and have a wonderful rest of your day. Will you come back soon for another practice session?"
            ],
            es: [
              "\xA1Adi\xF3s! Gracias por conversar conmigo hoy. \xBFDe qu\xE9 tema te gustar\xEDa hablar la pr\xF3xima vez que nos veamos?",
              "\xA1Hasta luego! Que tengas un excelente d\xEDa. \xBFVolvemos a practicar juntos muy pronto?"
            ],
            zh: [
              "\u518D\u89C1\uFF01\u4ECA\u5929\u548C\u4F60\u804A\u5929\u5F88\u5F00\u5FC3\u3002\u4E0B\u6B21\u56DE\u6765\u65F6\uFF0C\u4F60\u60F3\u804A\u4EC0\u4E48\u65B0\u8BDD\u9898\u5462\uFF1F",
              "\u62DC\u62DC\uFF01\u795D\u4F60\u4ECA\u5929\u8FC7\u5F97\u6109\u5FEB\u3002\u4F60\u4EC0\u4E48\u65F6\u5019\u518D\u6765\u4E00\u8D77\u7EC3\u4E60\u5462\uFF1F"
            ],
            mg: [
              "Veloma ! Misaotra betsaka niresaka tamiko androany. Inona indray no tianao horesahina rehefa miverina ianao?",
              "Veloma tompoko ! Mirary andro mahafinaritra ho anao. Hihaona indray ve isika rahampitso?"
            ]
          },
          farewell_soon: {
            fr: [
              "\xC0 bient\xF4t ! Je reste l\xE0 si tu veux continuer. Quel mot ou th\xE8me voudras-tu r\xE9viser \xE0 ton retour ?",
              "\xC0 tout \xE0 l'heure ! Prends bien soin de toi. On reprendra avec un petit quiz si tu veux ?"
            ],
            en: [
              "See you soon! I will be right here whenever you return. What would you like to practice next time?",
              "See you later! Take good care. Shall we continue with a quick greeting quiz when you are back?"
            ],
            es: [
              "\xA1Hasta pronto! Aqu\xED estar\xE9 cuando regreses. \xBFQu\xE9 expresi\xF3n te gustar\xEDa repasar la pr\xF3xima vez?",
              "\xA1Nos vemos luego! Cu\xEDdate mucho. \xBFHacemos otro peque\xF1o repaso cuando vuelvas?"
            ],
            zh: [
              "\u4E00\u4F1A\u513F\u89C1\uFF01\u6211\u968F\u65F6\u5728\u8FD9\u91CC\u7B49\u4F60\u56DE\u6765\u3002\u5F85\u4F1A\u513F\u56DE\u6765\u4F60\u60F3\u7EE7\u7EED\u5B66\u54EA\u4E00\u8BFE\u5462\uFF1F",
              "\u56DE\u5934\u89C1\uFF01\u4F60\u5148\u5FD9\uFF0C\u56DE\u6765\u540E\u6211\u4EEC\u7EE7\u7EED\u95EE\u7B54\u7EC3\u4E60\u597D\u5417\uFF1F"
            ],
            mg: [
              "Mandra-pihaona indray ! Eto foana aho miandry anao. Inona no tianao haverina rehefa tafaverina ianao?",
              "Mandra-pihaona ! Mirary soa ho anao. Hanohy amin'ny fanontaniana kely ve isika rehefa mihaona indray?"
            ]
          },
          farewell_tomorrow: {
            fr: [
              "\xC0 demain ! Repose-toi bien ce soir. Tu veux qu'on pr\xE9pare quel sujet pour demain ?",
              "\xC0 demain ! Passe une tr\xE8s belle soir\xE9e. On se fera une petite r\xE9vision d\xE8s ton retour ?"
            ],
            en: [
              "See you tomorrow! Rest well tonight. Which lesson would you like to try tomorrow?",
              "See you tomorrow! Have a peaceful evening. What topic should we start with tomorrow?"
            ],
            es: [
              "\xA1Hasta ma\xF1ana! Descansa muy bien esta noche. \xBFQu\xE9 tema quieres que preparemos para ma\xF1ana?",
              "\xA1Hasta ma\xF1ana! Que pases una linda tarde. \xBFEmpezamos ma\xF1ana con un repaso r\xE1pido?"
            ],
            zh: [
              "\u660E\u5929\u89C1\uFF01\u4ECA\u665A\u597D\u597D\u4F11\u606F\u3002\u660E\u5929\u4F60\u60F3\u5148\u7EC3\u4E60\u54EA\u4E00\u4E2A\u8BDD\u9898\u5462\uFF1F",
              "\u660E\u5929\u89C1\uFF01\u795D\u4F60\u665A\u4E0A\u6109\u5FEB\u3002\u660E\u5929\u6211\u4EEC\u518D\u505A\u51E0\u4E2A\u5C0F\u6D4B\u9A8C\u597D\u5417\uFF1F"
            ],
            mg: [
              "Mandra-pihaona rahampitso ! Mial\xE0 sasatra tsara anio alina. Inona no lesona tianao hatao rahampitso?",
              "Rahampitso indray ! Mirary hariva mahafinaritra. Hanomboka amin'ny fiarahabana ve isika rahampitso?"
            ]
          },
          farewell_day: {
            fr: [
              "Merci, tr\xE8s belle journ\xE9e \xE0 toi aussi ! Prends soin de toi. On se retrouve tout \xE0 l'heure pour une autre discussion ?",
              "Bonne continuation et belle journ\xE9e \xE0 toi ! Qu'as-tu pr\xE9vu de beau aujourd'hui ?"
            ],
            en: [
              "Thank you, have a wonderful day too! Take care of yourself. What nice plans do you have for today?",
              "You too, take care! Wishing you a bright day ahead\u2014will you drop by again later?"
            ],
            es: [
              "\xA1Muchas gracias, que te vaya muy bien a ti tambi\xE9n! \xBFQu\xE9 planes tienes para el resto del d\xEDa?",
              "\xA1Igualmente, cu\xEDdate mucho! \xBFNos vemos m\xE1s tarde para seguir practicando?"
            ],
            zh: [
              "\u8C22\u8C22\u4F60\uFF0C\u795D\u4F60\u4ECA\u5929\u4E5F\u4E00\u5207\u987A\u5229\uFF01\u4F60\u4ECA\u5929\u6709\u4EC0\u4E48\u6109\u5FEB\u7684\u5B89\u6392\u5417\uFF1F",
              "\u4FDD\u91CD\uFF01\u795D\u4F60\u6BCF\u5929\u90FD\u5F00\u5F00\u5FC3\u5FC3\u3002\u5F85\u4F1A\u513F\u6709\u7A7A\u518D\u6765\u804A\u5929\u597D\u5417\uFF1F"
            ],
            mg: [
              "Misaotra, mirary soa sy tontolo andro mahafinaritra ho anao koa ! Inona no fandaharam-potoananao anio?",
              "Samia tahian'Andriamanitra ! Mitandrema tsara ary miverena rehefa malalaka ianao, sa ahoana?"
            ]
          },
          farewell_night: {
            fr: [
              "Bonne nuit et fais de beaux r\xEAves ! Demain, veux-tu qu'on r\xE9vise de nouvelles expressions ?",
              "Douce nuit \xE0 toi ! Repose-toi bien. \xC0 demain pour une nouvelle discussion ?"
            ],
            en: [
              "Good night and sleep well! Would you like to practice a new lesson tomorrow morning?",
              "Sweet dreams! Rest well tonight\u2014shall we chat again tomorrow?"
            ],
            es: [
              "\xA1Buenas noches y que descanses! \xBFTe gustar\xEDa repasar nuevas expresiones ma\xF1ana?",
              "\xA1Que duermas bien! \xBFHablamos ma\xF1ana sobre otro tema?"
            ],
            zh: [
              "\u665A\u5B89\uFF01\u795D\u4F60\u505A\u4E2A\u597D\u68A6\u3002\u660E\u5929\u65E9\u4E0A\u6211\u4EEC\u518D\u4E00\u8D77\u5B66\u4E60\u65B0\u8BCD\u597D\u5417\uFF1F",
              "\u665A\u5B89\uFF0C\u597D\u597D\u4F11\u606F\uFF01\u660E\u5929\u4F60\u60F3\u804A\u4EC0\u4E48\u5462\uFF1F"
            ],
            mg: [
              "Tafandriamandry ! Matoria tsara sy manaova nofy mamy. Hianatra teny vaovao indray ve isika rahampitso?",
              "Alina mahafinaritra tompoko ! Mial\xE0 sasatra tsara, rahampitso indray isika miresaka e?"
            ]
          },
          farewell_travel: {
            fr: [
              "Bon voyage et fais bonne route ! O\xF9 vas-tu aujourd'hui ?",
              "Bonne route et prudence en chemin ! Tu me raconteras ton trajet \xE0 ton retour ?"
            ],
            en: [
              "Have a safe and pleasant trip! Where are you heading today?",
              "Safe travels! Will you tell me all about your journey when you get back?"
            ],
            es: [
              "\xA1Buen viaje y cu\xEDdate mucho en el camino! \xBFA d\xF3nde vas hoy?",
              "\xA1Que tengas un excelente viaje! \xBFMe contar\xE1s c\xF3mo te fue cuando vuelvas?"
            ],
            zh: [
              "\u6162\u8D70\uFF0C\u4E00\u8DEF\u987A\u98CE\uFF01\u4F60\u4ECA\u5929\u8981\u53BB\u54EA\u91CC\u5440\uFF1F",
              "\u4E00\u8DEF\u5E73\u5B89\uFF0C\u8DEF\u4E0A\u5C0F\u5FC3\uFF01\u56DE\u6765\u540E\u53EF\u4EE5\u544A\u8BC9\u6211\u4F60\u770B\u5230\u4E86\u4EC0\u4E48\u597D\u5417\uFF1F"
            ],
            mg: [
              "Soava dia tompoko ! Mitandrema tsara eny an-dalana. Ho aiza ianao androany?",
              "Tsara dia ary tongava soa ! Hotantarainao amiko ve ny dianao rehefa tafaverina ianao?"
            ]
          },
          thanks_general: {
            fr: [
              "Avec grand plaisir ! C'est toujours un bonheur de t'aider. De quoi aimerais-tu parler maintenant ?",
              "De rien ! Chaque \xE9change nous fait progresser. Veux-tu une petite question ou un autre sujet ?"
            ],
            en: [
              "You're very welcome! I'm always happy to help. What would you like to explore next?",
              "My pleasure! Shall we try a quick greeting question or pick another topic?"
            ],
            es: [
              "\xA1De nada, con mucho gusto! \xBFSobre qu\xE9 otro tema te gustar\xEDa charlar ahora?",
              "\xA1Un placer ayudarte! \xBFQuieres hacer una pregunta r\xE1pida de repaso o cambiar de tema?"
            ],
            zh: [
              "\u4E0D\u5BA2\u6C14\uFF01\u80FD\u5E2E\u5230\u4F60\u6211\u4E5F\u5F88\u5F00\u5FC3\u3002\u63A5\u4E0B\u6765\u4F60\u60F3\u804A\u4EC0\u4E48\uFF0C\u6216\u8005\u60F3\u8BD5\u8BD5\u5C0F\u63D0\u95EE\u5417\uFF1F",
              "\u4E0D\u7528\u8C22\uFF01\u4F60\u8868\u73B0\u5F97\u771F\u68D2\u3002\u6211\u4EEC\u7EE7\u7EED\u5B66\u65B0\u8868\u8FBE\u8FD8\u662F\u804A\u804A\u5929\uFF1F"
            ],
            mg: [
              "Tsy misy fisaorana ! Faly mandrakariva aho manampy anao. Inona indray no tianao horesahina izao?",
              "Faly manampy aho ! Te hanao fanontaniana kely momba ny fahalalam-pomba ve ianao izao?"
            ]
          },
          thanks_deep: {
            fr: [
              "Je t'en prie infiniment, c'est vraiment gentil \xE0 toi ! Quel autre th\xE8me ou quelle autre langue veux-tu pratiquer maintenant ?",
              "Tout le plaisir est pour moi ! Ta politesse fait plaisir \xE0 entendre. On continue avec une petite question ?"
            ],
            en: [
              "You are so welcome, that's very kind of you to say! Which language or topic would you like to practice next?",
              "I really appreciate your kind words\u2014anytime! Shall I ask you a fun greeting question next?"
            ],
            es: [
              "\xA1Much\xEDsimas gracias por tus amables palabras, es un verdadero gusto! \xBFQu\xE9 idioma o tema quieres practicar ahora?",
              "\xA1No hay de qu\xE9, eres muy amable! \xBFTe hago una pregunta de pr\xE1ctica o seguimos conversando?"
            ],
            zh: [
              "\u975E\u5E38\u611F\u8C22\u4F60\u7684\u80AF\u5B9A\uFF0C\u4F60\u771F\u6709\u793C\u8C8C\uFF01\u63A5\u4E0B\u6765\u4F60\u60F3\u7EC3\u4E60\u54EA\u79CD\u8BED\u8A00\u7684\u95EE\u5019\u8BED\u5462\uFF1F",
              "\u522B\u5BA2\u6C14\uFF0C\u8FD9\u90FD\u662F\u6211\u5E94\u8BE5\u505A\u7684\uFF01\u6211\u4EEC\u8981\u4E0D\u8981\u7EE7\u7EED\u505A\u51E0\u9053\u95EE\u7B54\u7EC3\u4E60\uFF1F"
            ],
            mg: [
              "Tsy misy fisaorana tompoko, tena mahafinaritra ny fahalalam-ponao ! Fitiavana lehibe ny manampy anao. Inona indray no teny tianao hianarana izao?",
              "Tsy misy fisaorana tompoko ! Mahafinaritra ny miresaka aminao. Hanohy amin'ny fanontaniana kely ve isika?"
            ]
          },
          thanks_advance: {
            fr: [
              "Avec plaisir d'avance ! Dis-moi simplement de quoi tu as besoin et je t'aide tout de suite. Que veux-tu faire ?",
              "Je t'en prie d'avance ! Quelle est ta demande ou ta question ?"
            ],
            en: [
              "You're welcome in advance! Just let me know what you need\u2014how can I help you today?",
              "Gladly! Tell me what you would like to work on next?"
            ],
            es: [
              "\xA1De nada de antemano! Cu\xE9ntame qu\xE9 necesitas y lo vemos juntos. \xBFEn qu\xE9 te ayudo?",
              "\xA1Con gusto! \xBFCu\xE1l es tu pregunta o petici\xF3n de hoy?"
            ],
            zh: [
              "\u522B\u5BA2\u6C14\uFF01\u5C3D\u7BA1\u544A\u8BC9\u6211\u4F60\u9700\u8981\u4EC0\u4E48\u5E2E\u52A9\uFF0C\u6211\u4EEC\u73B0\u5728\u5F00\u59CB\u54EA\u4E00\u9879\u5462\uFF1F",
              "\u6CA1\u95EE\u9898\uFF01\u8BF7\u8BF4\u51FA\u4F60\u7684\u95EE\u9898\u6216\u60F3\u6CD5\u597D\u5417\uFF1F"
            ],
            mg: [
              "Tsy misy fisaorana mialoha ! Lazao amiko izay ilainao fa vonona hanampy aho. Inona no azoko atao ho anao?",
              "Vonona hatrany aho ! Inona no fanontanianao?"
            ]
          },
          bother_shared: {
            fr: [
              "Pas de d\xE9rangement du tout, c'est avec grand plaisir ! (\xAB \u9EBB\u70E6\u4F60\u4E86 \xBB s'utilise autant pour remercier d'un service que pour s'excuser gentiment.) En quoi puis-je encore t'aider ?",
              "Tu ne me d\xE9ranges jamais ! Cette expression chinoise montre beaucoup de politesse. On continue notre conversation ou un petit quiz ?"
            ],
            en: [
              "Not a bother at all, my pleasure! (In Mandarin, 'm\xE1fan n\u01D0 le' politely says both 'sorry to trouble you' and 'thank you'.) How else can I help you?",
              "You never bother me! Shall we keep chatting or practice more polite phrases?"
            ],
            es: [
              "\xA1No es ninguna molestia, al contrario, con mucho gusto! (\xABM\xE1fan n\u01D0 le\xBB sirve tanto para agradecer un favor como para disculparse con cortes\xEDa.) \xBFEn qu\xE9 m\xE1s te ayudo?",
              "\xA1Para nada molestas! \xBFSeguimos conversando o practicamos otra expresi\xF3n de cortes\xEDa?"
            ],
            zh: [
              "\u6CA1\u5173\u7CFB\uFF0C\u4E0D\u5BA2\u6C14\uFF01\u4E00\u70B9\u4E5F\u4E0D\u9EBB\u70E6\uFF0C\u6211\u5F88\u4E50\u610F\u5E2E\u4F60\u3002\u4F60\u8FD8\u6709\u4EC0\u4E48\u95EE\u9898\u5417\uFF1F",
              "\u522B\u5BA2\u6C14\uFF0C\u8FD9\u4E0D\u7B97\u6253\u6270\uFF01\u63A5\u4E0B\u6765\u4F60\u60F3\u7EE7\u7EED\u804A\u5929\u8FD8\u662F\u7EC3\u4E60\u793C\u8C8C\u7528\u8BED\uFF1F"
            ],
            mg: [
              "Tsy manelingelina velively izany, faly aho manampy ! (Amin'ny teny sinoa dia midika hoe 'misaotra sy miala tsiny nanahirana' io.) Inona indray no tianao horesahina?",
              "Tsy misy olana mihitsy ! Hanohy ny resaka sa hanao fanontaniana kely isika?"
            ]
          },
          apology_general: {
            fr: [
              "Ce n'est rien du tout, ne t'inqui\xE8te pas ! Tout va bien entre nous. De quoi aimerais-tu parler maintenant ?",
              "Il n'y a vraiment pas de mal ! On continue sereinement. Quel sujet te ferait plaisir ?"
            ],
            en: [
              "No problem at all, don't worry! Everything is completely fine. What would you like to talk about next?",
              "It's totally okay\u2014no need to apologize! Shall we move on to a fun topic or question?"
            ],
            es: [
              "\xA1No pasa nada, no te preocupes! Todo est\xE1 bien. \xBFDe qu\xE9 te gustar\xEDa hablar ahora?",
              "\xA1Descuida, no hay ning\xFAn problema! \xBFSeguimos con otra pregunta o tema?"
            ],
            zh: [
              "\u6CA1\u5173\u7CFB\uFF0C\u4E0D\u7528\u653E\u5728\u5FC3\u4E0A\uFF01\u4E00\u5207\u90FD\u597D\u3002\u4F60\u73B0\u5728\u60F3\u804A\u4EC0\u4E48\u65B0\u8BDD\u9898\u5462\uFF1F",
              "\u6CA1\u5173\u7CFB\u7684\uFF0C\u522B\u62C5\u5FC3\uFF01\u6211\u4EEC\u7EE7\u7EED\u8F7B\u677E\u804A\u5929\u6216\u8005\u5B66\u70B9\u65B0\u8868\u8FBE\u597D\u5417\uFF1F"
            ],
            mg: [
              "Tsy maninona mihitsy, aza manahy ! Milamina ny zava-drehetra. Inona indray no tianao horesahina izao?",
              "Aza miala tsiny fa tsy misy olana izany ! Hanohy ny resaka sa hanao fanontaniana kely isika?"
            ]
          },
          apology_excuse: {
            fr: [
              "Je t'en prie, tu ne me d\xE9ranges pas du tout ! Je t'\xE9coute avec attention : que voulais-tu me demander ?",
              "Bien s\xFBr, je t'en prie ! Prends ton temps. Quelle est ta question ?"
            ],
            en: [
              "Of course, go right ahead\u2014you're not bothering me at all! What would you like to ask?",
              "Please, no trouble at all! Take your time\u2014how can I help you?"
            ],
            es: [
              "\xA1Claro, adelante, no molestas en absoluto! \xBFQu\xE9 quer\xEDas preguntarme?",
              "\xA1Con mucho gusto, pasa o habla tranquilo! \xBFEn qu\xE9 te puedo ayudar hoy?"
            ],
            zh: [
              "\u6CA1\u5173\u7CFB\uFF0C\u4F60\u4E00\u70B9\u4E5F\u6CA1\u6709\u6253\u6270\u6211\uFF01\u8BF7\u8BB2\u5427\uFF0C\u4F60\u60F3\u95EE\u4EC0\u4E48\u5462\uFF1F",
              "\u8BF7\u4FBF\uFF0C\u6CA1\u5173\u7CFB\u7684\uFF01\u6162\u6162\u8BF4\uFF0C\u6211\u80FD\u5E2E\u4F60\u4EC0\u4E48\u5FD9\uFF1F"
            ],
            mg: [
              "Eny tompoko, tsy manelingelina mihitsy ianao ! Mihaino tsara aho: inona no tianao hanontaniana?",
              "Tsy maninona velively, mandrosoa am-pilaminana ! Inona no azoko anampiana anao?"
            ]
          },
          apology_fault: {
            fr: [
              "Ce n'est pas grave du tout, tout le monde peut se tromper ! Le plus important est d'apprendre avec le sourire. On r\xE9essaie ensemble ?",
              "Ne t'en fais pas pour cette petite erreur ! Veux-tu que je t'explique ou qu'on passe \xE0 la suite ?"
            ],
            en: [
              "No worries at all\u2014everyone makes mistakes, and that's how we learn! Shall we try again together?",
              "That's completely fine! Would you like a quick explanation or a new question?"
            ],
            es: [
              "\xA1No pasa nada, todos nos equivocamos al aprender! \xBFLo intentamos de nuevo juntos?",
              "\xA1No te preocupes por eso! \xBFQuieres que lo repasemos o seguimos con otra pregunta?"
            ],
            zh: [
              "\u6CA1\u5173\u7CFB\uFF0C\u8C01\u90FD\u4F1A\u72AF\u70B9\u5C0F\u9519\uFF0C\u8FD9\u6B63\u662F\u5B66\u4E60\u7684\u597D\u673A\u4F1A\uFF01\u6211\u4EEC\u4E00\u8D77\u518D\u8BD5\u4E00\u6B21\u597D\u5417\uFF1F",
              "\u522B\u5728\u610F\uFF0C\u5C0F\u9519\u8BEF\u5F88\u6B63\u5E38\uFF01\u4F60\u60F3\u542C\u6211\u89E3\u91CA\u4E00\u4E0B\uFF0C\u8FD8\u662F\u7EE7\u7EED\u4E0B\u4E00\u9898\uFF1F"
            ],
            mg: [
              "Tsy maninona izany, samy mety diso daholo rehefa mianatra ! Andao haverina miaraka indray, sa ahoana?",
              "Aza malahelo fa lesona izany ! Te hanohy fanontaniana vaovao ve ianao?"
            ]
          }
        };
        function buildGreetingLessonReply(selectedLang, match, seed, userName, memoryFacts) {
          const bank = LESSON_REPLY_BANK[match.subType][selectedLang];
          const chosen = bank[Math.abs(seed) % bank.length];
          const prefix = userName ? `${userName}, ` : "";
          const cap = prefix ? prefix + chosen.charAt(0).toLowerCase() + chosen.slice(1) : chosen;
          if (memoryFacts) {
            memoryFacts.lastOpenQuestion = cap;
            memoryFacts.lastQuestionCategory = match.category;
          }
          return cap;
        }
        var GREETING_QUIZ_BANK = [
          {
            id: "q_ns_fr_1",
            category: "nothing_special",
            targetLang: "fr",
            accepted: ["rien de special", "pas grand chose", "rien de neuf", "comme d habitude", "la routine", "rien a signaler", "ras", "r a s", "pas de nouveaute"],
            displayAnswer: "Rien de sp\xE9cial / Pas grand-chose / Rien de neuf",
            question: {
              fr: "Si on te demande \xAB Quoi de neuf ? \xBB et que tout est calme, cite une fa\xE7on de dire \xAB Rien de sp\xE9cial \xBB en fran\xE7ais.",
              en: "If someone asks 'What's new?' and life is calm, how do you say 'Nothing special' in French?",
              es: "Si alguien pregunta \xAB\xBFQu\xE9 hay de nuevo?\xBB y todo est\xE1 tranquilo, \xBFc\xF3mo dices \xABNada especial\xBB en franc\xE9s?",
              zh: "\u522B\u4EBA\u95EE\u4F60\u201C\u6700\u8FD1\u6709\u4EC0\u4E48\u65B0\u9C9C\u4E8B\u5417\uFF1F\u201D\uFF0C\u4F60\u60F3\u7528\u6CD5\u8BED\u56DE\u7B54\u201C\u6CA1\u4EC0\u4E48\u7279\u522B\u7684\u201D\uFF0C\u8BE5\u600E\u4E48\u8BF4\uFF1F",
              mg: "Raha misy manontany hoe \xAB Inona no vaovao? \xBB, ahoana ny filazana hoe \xAB Tsy misy zavatra manokana \xBB amin'ny teny frantsay?"
            },
            hint: {
              fr: "Indice : \xAB Rien de sp... \xBB ou \xAB Pas grand-ch... \xBB ou \xAB R.A.S. \xBB.",
              en: "Hint: 'Rien de sp...' or 'Pas grand-ch...' or 'Rien de neuf'.",
              es: "Pista: \xABRien de sp...\xBB o \xABPas grand-ch...\xBB o \xABRien de neuf\xBB.",
              zh: "\u63D0\u793A\uFF1ARien de sp... \u6216 Pas grand-ch...\u3002",
              mg: "Fanampiana: \xAB Rien de sp... \xBB na \xAB Pas grand-ch... \xBB."
            },
            note: {
              fr: "En fran\xE7ais, on dit aussi \xAB Pas grand-chose \xBB, \xAB Rien de neuf \xBB ou \xAB R.A.S. \xBB (rien \xE0 signaler).",
              en: "In French, you can say 'Rien de sp\xE9cial', 'Pas grand-chose', or 'Rien de neuf'.",
              es: "En franc\xE9s se dice \xABRien de sp\xE9cial\xBB, \xABPas grand-chose\xBB o \xABRien de neuf\xBB.",
              zh: "\u6CD5\u8BED\u5E38\u8BF4 Rien de sp\xE9cial\uFF08\u6CA1\u4EC0\u4E48\u7279\u522B\u7684\uFF09\u6216 Pas grand-chose\uFF08\u6CA1\u4EC0\u4E48\uFF09\u3002",
              mg: "Amin'ny teny frantsay dia atao hoe \xAB Rien de sp\xE9cial \xBB, \xAB Pas grand-chose \xBB na \xAB Rien de neuf \xBB."
            }
          },
          {
            id: "q_ns_zh_1",
            category: "nothing_special",
            targetLang: "zh",
            accepted: ["\u6CA1\u4EC0\u4E48\u7279\u522B\u7684", "meishenme tebie de", "\u6CA1\u4EC0\u4E48", "meishenme", "\u8001\u6837\u5B50", "lao yangzi", "\u8FD8\u662F\u90A3\u6837", "haishi nayang", "\u6CA1\u4EC0\u4E48\u65B0\u9C9C\u4E8B", "meishenme xinxian shi", "\u5C31\u90A3\u6837\u5427", "jiu nayang ba"],
            displayAnswer: "\u6CA1\u4EC0\u4E48\u7279\u522B\u7684 (M\xE9ish\xE9nme t\xE8bi\xE9 de) / \u8001\u6837\u5B50 (L\u01CEo y\xE0ngzi)",
            question: {
              fr: "Comment dit-on \xAB Rien de sp\xE9cial \xBB ou \xAB Comme d'habitude \xBB en chinois mandarin (hanzi ou pinyin) ?",
              en: "How do you say 'Nothing special' or 'Same as usual' in Mandarin Chinese (hanzi or pinyin)?",
              es: "\xBFC\xF3mo se dice \xABNada especial\xBB o \xABLo de siempre\xBB en chino mandar\xEDn (hanzi o pinyin)?",
              zh: "\u7528\u4E2D\u6587\u600E\u4E48\u81EA\u7136\u5730\u56DE\u7B54\u201C\u6CA1\u4EC0\u4E48\u7279\u522B\u7684\u201D\u6216\u201C\u8001\u6837\u5B50\u201D\uFF1F",
              mg: "Ahoana ny filazana hoe \xAB Tsy misy zavatra manokana \xBB na \xAB Toy ny mahazatra \xBB amin'ny teny sinoa (hanzi na pinyin)?"
            },
            hint: {
              fr: "Indice : \xAB M\xE9ish\xE9nme t\xE8bi\xE9 de \xBB (\u6CA1\u4EC0\u4E48\u7279\u522B\u7684) ou \xAB L\u01CEo y\xE0ngzi \xBB (\u8001\u6837\u5B50).",
              en: "Hint: 'M\xE9ish\xE9nme t\xE8bi\xE9 de' (\u6CA1\u4EC0\u4E48\u7279\u522B\u7684) or 'L\u01CEo y\xE0ngzi' (\u8001\u6837\u5B50).",
              es: "Pista: \xABM\xE9ish\xE9nme t\xE8bi\xE9 de\xBB o \xABL\u01CEo y\xE0ngzi\xBB.",
              zh: "\u63D0\u793A\uFF1A\u53EF\u4EE5\u7528\u201C\u6CA1\u4EC0\u4E48\u7279\u522B\u7684\u201D\u6216\u201C\u8001\u6837\u5B50\u201D\u3002",
              mg: "Fanampiana: \xAB M\xE9ish\xE9nme t\xE8bi\xE9 de \xBB na \xAB L\u01CEo y\xE0ngzi \xBB."
            },
            note: {
              fr: "En mandarin : \u6CA1\u4EC0\u4E48\u7279\u522B\u7684 (M\xE9ish\xE9nme t\xE8bi\xE9 de) signifie \xAB rien de sp\xE9cial \xBB, et \u8001\u6837\u5B50 (L\u01CEo y\xE0ngzi) signifie \xAB comme d'habitude \xBB.",
              en: "In Mandarin: \u6CA1\u4EC0\u4E48\u7279\u522B\u7684 (M\xE9ish\xE9nme t\xE8bi\xE9 de) means 'nothing special', and \u8001\u6837\u5B50 (L\u01CEo y\xE0ngzi) means 'same old'.",
              es: "En mandar\xEDn: \u6CA1\u4EC0\u4E48\u7279\u522B\u7684 (M\xE9ish\xE9nme t\xE8bi\xE9 de) es \xABnada especial\xBB y \u8001\u6837\u5B50 (L\u01CEo y\xE0ngzi) es \xABlo de siempre\xBB.",
              zh: "\u5E38\u7528\u56DE\u7B54\u6709\uFF1A\u6CA1\u4EC0\u4E48\u7279\u522B\u7684\uFF08M\xE9ish\xE9nme t\xE8bi\xE9 de\uFF09\u548C\u8001\u6837\u5B50\uFF08L\u01CEo y\xE0ngzi\uFF09\u3002",
              mg: "Amin'ny teny sinoa: \u6CA1\u4EC0\u4E48\u7279\u522B\u7684 (M\xE9ish\xE9nme t\xE8bi\xE9 de) na \u8001\u6837\u5B50 (L\u01CEo y\xE0ngzi)."
            }
          },
          {
            id: "q_ns_mg_1",
            category: "nothing_special",
            targetLang: "mg",
            accepted: ["tsy misy zavatra manokana", "tsy misy vaovao", "tsy misy na inona na inona", "toy ny mahazatra ihany", "milamina ihany", "tsy misy fiovana"],
            displayAnswer: "Tsy misy vaovao / Tsy misy zavatra manokana / Milamina ihany",
            question: {
              fr: "En malagasy, comment r\xE9pond-on naturellement \xE0 \xAB Inona no vaovao ? \xBB pour dire \xAB Rien de neuf \xBB ou \xAB Rien de sp\xE9cial \xBB ?",
              en: "In Malagasy, how do you naturally answer 'Inona no vaovao?' to say 'Nothing new' or 'Nothing special'?",
              es: "En malgache, \xBFc\xF3mo se responde naturalmente a \xABInona no vaovao?\xBB para decir \xABNada nuevo\xBB o \xABNada especial\xBB?",
              zh: "\u5728\u9A6C\u8FBE\u52A0\u65AF\u52A0\u8BED\u4E2D\uFF0C\u600E\u4E48\u56DE\u7B54\u201CInona no vaovao?\u201D\u6765\u8868\u793A\u201C\u6CA1\u4EC0\u4E48\u65B0\u4E8B\u201D\u6216\u201C\u8001\u6837\u5B50\u201D\uFF1F",
              mg: "Raha misy manontany hoe \xAB Inona no vaovao? \xBB, inona no valiny mahazatra amin'ny teny malagasy?"
            },
            hint: {
              fr: "Indice : \xAB Tsy misy v... \xBB ou \xAB Milamina i... \xBB ou \xAB Toy ny m... \xBB.",
              en: "Hint: 'Tsy misy v...' or 'Milamina i...'.",
              es: "Pista: \xABTsy misy v...\xBB o \xABMilamina i...\xBB.",
              zh: "\u63D0\u793A\uFF1ATsy misy vaovao \u6216 Milamina ihany\u3002",
              mg: "Fanampiana: \xAB Tsy misy v... \xBB na \xAB Milamina i... \xBB."
            },
            note: {
              fr: "En malagasy : \xAB Tsy misy vaovao \xBB (Rien de neuf), \xAB Tsy misy zavatra manokana \xBB (Rien de sp\xE9cial) ou \xAB Milamina ihany \xBB (Toujours calme).",
              en: "In Malagasy: 'Tsy misy vaovao' (nothing new), 'Tsy misy zavatra manokana' (nothing special), or 'Milamina ihany'.",
              es: "En malgache: \xABTsy misy vaovao\xBB, \xABTsy misy zavatra manokana\xBB o \xABMilamina ihany\xBB.",
              zh: "\u5728\u9A6C\u8FBE\u52A0\u65AF\u52A0\u8BED\u4E2D\u53EF\u4EE5\u8BF4\uFF1ATsy misy vaovao \u6216 Tsy misy zavatra manokana\u3002",
              mg: "Azo valiana hoe \xAB Tsy misy vaovao \xBB, \xAB Tsy misy zavatra manokana \xBB na \xAB Milamina ihany \xBB."
            }
          },
          {
            id: "q_ns_es_1",
            category: "nothing_special",
            targetLang: "es",
            accepted: ["nada especial", "nada en especial", "nada nuevo", "lo de siempre", "nada del otro mundo", "sin novedad", "todo igual"],
            displayAnswer: "Nada especial / Lo de siempre / Nada nuevo",
            question: {
              fr: "Comment dit-on \xAB Rien de sp\xE9cial \xBB ou \xAB Comme d'habitude \xBB en espagnol ?",
              en: "How do you say 'Nothing special' or 'Same as usual' in Spanish?",
              es: "\xBFC\xF3mo se dice \xABRien de sp\xE9cial\xBB o \xABLo de siempre\xBB en espa\xF1ol?",
              zh: "\u7528\u897F\u73ED\u7259\u8BED\u600E\u4E48\u8BF4\u201C\u6CA1\u4EC0\u4E48\u7279\u522B\u7684\u201D\u6216\u201C\u8001\u6837\u5B50\u201D\uFF1F",
              mg: "Ahoana ny filazana hoe \xAB Tsy misy zavatra manokana \xBB amin'ny teny espaniola?"
            },
            hint: {
              fr: "Indice : \xAB Nada esp... \xBB ou \xAB Lo de si... \xBB.",
              en: "Hint: 'Nada esp...' or 'Lo de si...'.",
              es: "Pista: \xABNada esp...\xBB o \xABLo de si...\xBB.",
              zh: "\u63D0\u793A\uFF1ANada especial \u6216 Lo de siempre\u3002",
              mg: "Fanampiana: \xAB Nada esp... \xBB na \xAB Lo de si... \xBB."
            },
            note: {
              fr: "En espagnol : \xAB Nada especial \xBB, \xAB Nada nuevo \xBB ou \xAB Lo de siempre \xBB.",
              en: "In Spanish: 'Nada especial', 'Nada nuevo', or 'Lo de siempre'.",
              es: "En espa\xF1ol decimos \xABNada especial\xBB, \xABNada nuevo\xBB o \xABLo de siempre\xBB.",
              zh: "\u897F\u73ED\u7259\u8BED\u53EF\u4EE5\u8BF4 Nada especial \u6216 Lo de siempre\u3002",
              mg: "Amin'ny teny espaniola dia \xAB Nada especial \xBB na \xAB Lo de siempre \xBB."
            }
          },
          {
            id: "q_ns_en_1",
            category: "nothing_special",
            targetLang: "en",
            accepted: ["nothing special", "not much", "nothing much", "same old", "same as usual", "nothing new", "business as usual", "nothing to write home about"],
            displayAnswer: "Nothing special / Not much / Same as usual",
            question: {
              fr: "En anglais, comment r\xE9pond-on \xE0 \xAB What's up? \xBB pour dire \xAB Pas grand-chose \xBB ou \xAB Rien de sp\xE9cial \xBB ?",
              en: "In English, how do you reply to 'What's up?' when nothing special is happening?",
              es: "En ingl\xE9s, \xBFc\xF3mo respondes a \xABWhat's up?\xBB para decir \xABNo mucho\xBB o \xABNada especial\xBB?",
              zh: "\u7528\u82F1\u8BED\u56DE\u7B54\u201CWhat's up?\u201D\u8868\u793A\u201C\u6CA1\u4EC0\u4E48\u7279\u522B\u7684\u201D\uFF0C\u901A\u5E38\u600E\u4E48\u8BF4\uFF1F",
              mg: "Amin'ny teny anglisy, ahoana ny famaliana ny hoe \xAB What's up? \xBB rehefa tsy misy zavatra manokana?"
            },
            hint: {
              fr: "Indice : \xAB Not m... \xBB ou \xAB Nothing sp... \xBB.",
              en: "Hint: 'Not m...' or 'Nothing sp...'.",
              es: "Pista: \xABNot m...\xBB o \xABNothing sp...\xBB.",
              zh: "\u63D0\u793A\uFF1ANot much \u6216 Nothing special\u3002",
              mg: "Fanampiana: \xAB Not m... \xBB na \xAB Nothing sp... \xBB."
            },
            note: {
              fr: "En anglais : \xAB Not much \xBB, \xAB Nothing much \xBB, \xAB Nothing special \xBB ou \xAB Same as usual \xBB.",
              en: "Common English answers are 'Not much', 'Nothing much', 'Nothing special', or 'Same as usual'.",
              es: "En ingl\xE9s se dice \xABNot much\xBB, \xABNothing much\xBB o \xABNothing special\xBB.",
              zh: "\u82F1\u8BED\u6700\u5E38\u7528\u7684\u662F Not much \u6216 Nothing special\u3002",
              mg: "Amin'ny teny anglisy dia \xAB Not much \xBB, \xAB Nothing special \xBB na \xAB Same as usual \xBB."
            }
          },
          // AU REVOIR
          {
            id: "q_bye_zh_1",
            category: "farewell",
            targetLang: "zh",
            accepted: ["\u518D\u89C1", "zaijian", "zai jian", "\u62DC\u62DC", "baibai", "\u56DE\u5934\u89C1", "huitou jian", "\u660E\u5929\u89C1", "mingtian jian", "\u4E00\u4F1A\u513F\u89C1", "yihuir jian", "\u6162\u8D70", "man zou"],
            displayAnswer: "\u518D\u89C1 (Z\xE0iji\xE0n)",
            question: {
              fr: "Quelle est la formule standard pour dire \xAB Au revoir \xBB en chinois mandarin (hanzi ou pinyin) ?",
              en: "What is the standard way to say 'Goodbye' in Mandarin Chinese (hanzi or pinyin)?",
              es: "\xBFCu\xE1l es la forma est\xE1ndar de decir \xABAdi\xF3s\xBB en chino mandar\xEDn (hanzi o pinyin)?",
              zh: "\u7528\u4E2D\u6587\u8BF4\u201CAu revoir / Goodbye\u201D\u6700\u6807\u51C6\u7684\u8868\u8FBE\u662F\u4EC0\u4E48\uFF1F",
              mg: "Inona no teny sinoa mahazatra hilazana hoe \xAB Veloma \xBB (hanzi na pinyin)?"
            },
            hint: {
              fr: "Indice : \xAB Z\xE0iji\xE0n \xBB (\u518D\u89C1) ou \xAB B\xE1ib\xE1i \xBB (\u62DC\u62DC).",
              en: "Hint: 'Z\xE0iji\xE0n' (\u518D\u89C1) or 'B\xE1ib\xE1i' (\u62DC\u62DC).",
              es: "Pista: \xABZ\xE0iji\xE0n\xBB (\u518D\u89C1) o \xABB\xE1ib\xE1i\xBB (\u62DC\u62DC).",
              zh: "\u63D0\u793A\uFF1A\u518D\u89C1 (Z\xE0iji\xE0n)\u3002",
              mg: "Fanampiana: \xAB Z\xE0iji\xE0n \xBB (\u518D\u89C1)."
            },
            note: {
              fr: "\u518D\u89C1 (Z\xE0iji\xE0n) signifie litt\xE9ralement \xAB se revoir \xBB, et \u6162\u8D70 (M\xE0n z\u01D2u) veut dire \xAB fais attention sur la route \xBB en raccompagnant un invit\xE9.",
              en: "\u518D\u89C1 (Z\xE0iji\xE0n) literally means 'see again', and \u6162\u8D70 (M\xE0n z\u01D2u) is used politely when seeing a guest off.",
              es: "\u518D\u89C1 (Z\xE0iji\xE0n) significa literalmente \xABverse de nuevo\xBB.",
              zh: "\u6700\u6807\u51C6\u7684\u662F\u201C\u518D\u89C1\u201D\uFF08Z\xE0iji\xE0n\uFF09\uFF0C\u5BF9\u79BB\u5F00\u7684\u5BA2\u4EBA\u8FD8\u53EF\u4EE5\u5BA2\u6C14\u5730\u8BF4\u201C\u6162\u8D70\u201D\uFF08M\xE0n z\u01D2u\uFF09\u3002",
              mg: "\u518D\u89C1 (Z\xE0iji\xE0n) no fomba mahazatra hilazana hoe \xAB Veloma \xBB."
            }
          },
          {
            id: "q_bye_mg_1",
            category: "farewell",
            targetLang: "mg",
            accepted: ["veloma", "veloma tompoko", "mandra pihaona", "mandra pihaona indray", "soava dia", "tafandriamandry"],
            displayAnswer: "Veloma / Veloma tompoko / Mandra-pihaona",
            question: {
              fr: "Comment dit-on \xAB Au revoir \xBB ou \xAB \xC0 bient\xF4t \xBB en malagasy ?",
              en: "How do you say 'Goodbye' or 'See you soon' in Malagasy?",
              es: "\xBFC\xF3mo se dice \xABAdi\xF3s\xBB o \xABHasta pronto\xBB en malgache?",
              zh: "\u5728\u9A6C\u8FBE\u52A0\u65AF\u52A0\u8BED\u4E2D\u600E\u4E48\u8BF4\u201C\u518D\u89C1\u201D\u6216\u201C\u56DE\u5934\u89C1\u201D\uFF1F",
              mg: "Inona no fomba filazana hoe \xAB Au revoir \xBB na \xAB \xC0 bient\xF4t \xBB amin'ny teny malagasy?"
            },
            hint: {
              fr: "Indice : \xAB Vel... \xBB ou \xAB Mandra-... \xBB.",
              en: "Hint: 'Vel...' or 'Mandra-...'.",
              es: "Pista: \xABVel...\xBB o \xABMandra-...\xBB.",
              zh: "\u63D0\u793A\uFF1AVeloma \u6216 Mandra-pihaona\u3002",
              mg: "Fanampiana: \xAB Vel... \xBB na \xAB Mandra-... \xBB."
            },
            note: {
              fr: "En malagasy : \xAB Veloma \xBB (standard), \xAB Veloma tompoko \xBB (poli), \xAB Mandra-pihaona \xBB (\xE0 bient\xF4t) et \xAB Soava dia \xBB (bon voyage).",
              en: "In Malagasy: 'Veloma' (standard), 'Veloma tompoko' (polite), 'Mandra-pihaona' (see you soon).",
              es: "En malgache: \xABVeloma\xBB, \xABVeloma tompoko\xBB o \xABMandra-pihaona\xBB.",
              zh: "\u9A6C\u8FBE\u52A0\u65AF\u52A0\u8BED\u8BF4 Veloma\uFF08\u518D\u89C1\uFF09\u6216 Mandra-pihaona\uFF08\u56DE\u5934\u89C1\uFF09\u3002",
              mg: "\xAB Veloma \xBB, \xAB Veloma tompoko \xBB ary \xAB Mandra-pihaona \xBB no teny fampiasa."
            }
          },
          {
            id: "q_bye_es_1",
            category: "farewell",
            targetLang: "es",
            accepted: ["adios", "hasta luego", "nos vemos", "chao", "chau", "hasta pronto", "hasta manana", "que te vaya bien"],
            displayAnswer: "Adi\xF3s / Hasta luego / Nos vemos",
            question: {
              fr: "Cite une formule courante pour dire \xAB Au revoir \xBB ou \xAB \xC0 plus tard \xBB en espagnol.",
              en: "Give a common way to say 'Goodbye' or 'See you later' in Spanish.",
              es: "Di una forma muy com\xFAn de despedirse en espa\xF1ol (\xABAu revoir\xBB / \xAB\xC0 plus tard\xBB).",
              zh: "\u7528\u897F\u73ED\u7259\u8BED\u8BF4\u51FA\u4E00\u79CD\u5E38\u89C1\u7684\u201C\u518D\u89C1\u201D\u6216\u201C\u5F85\u4F1A\u513F\u89C1\u201D\u7684\u8BF4\u6CD5\u3002",
              mg: "Manomeza teny espaniola iray fampiasa rehefa manao veloma."
            },
            hint: {
              fr: "Indice : \xAB Adi\xF3s \xBB, \xAB Hasta l... \xBB ou \xAB Nos v... \xBB.",
              en: "Hint: 'Adi\xF3s', 'Hasta l...', or 'Nos v...'.",
              es: "Pista: \xABAdi\xF3s\xBB, \xABHasta l...\xBB o \xABNos v...\xBB.",
              zh: "\u63D0\u793A\uFF1AAdi\xF3s \u6216 Hasta luego\u3002",
              mg: "Fanampiana: \xAB Adi\xF3s \xBB na \xAB Hasta l... \xBB."
            },
            note: {
              fr: "En espagnol : \xAB Adi\xF3s \xBB, \xAB Hasta luego \xBB (tr\xE8s fr\xE9quent au quotidien) ou \xAB Nos vemos \xBB.",
              en: "In Spanish: 'Adi\xF3s', 'Hasta luego', or 'Nos vemos'.",
              es: "En espa\xF1ol son muy habituales \xABAdi\xF3s\xBB, \xABHasta luego\xBB y \xABNos vemos\xBB.",
              zh: "\u897F\u73ED\u7259\u8BED\u5E38\u7528 Adi\xF3s\u3001Hasta luego \u548C Nos vemos\u3002",
              mg: "Amin'ny teny espaniola dia \xAB Adi\xF3s \xBB, \xAB Hasta luego \xBB na \xAB Nos vemos \xBB."
            }
          },
          {
            id: "q_bye_en_1",
            category: "farewell",
            targetLang: "en",
            accepted: ["goodbye", "good bye", "bye", "bye bye", "see you later", "see you soon", "see ya", "take care", "have a good one", "have a nice day", "catch you later"],
            displayAnswer: "Goodbye / Bye / See you later / Take care",
            question: {
              fr: "Comment dit-on \xAB Au revoir \xBB ou \xAB Prends soin de toi \xBB en anglais ?",
              en: "Give a friendly way to say 'Au revoir' or 'Prends soin de toi' in English.",
              es: "\xBFC\xF3mo se dice \xABAdi\xF3s\xBB o \xABCu\xEDdate\xBB en ingl\xE9s?",
              zh: "\u7528\u82F1\u8BED\u600E\u4E48\u8BF4\u201C\u518D\u89C1\u201D\u6216\u201C\u4FDD\u91CD\u201D\uFF1F",
              mg: "Ahoana ny filazana hoe \xAB Veloma \xBB na \xAB Mitandrema tsara \xBB amin'ny teny anglisy?"
            },
            hint: {
              fr: "Indice : \xAB Goodb... \xBB, \xAB See you l... \xBB ou \xAB Take c... \xBB.",
              en: "Hint: 'Goodb...', 'See you l...', or 'Take c...'.",
              es: "Pista: \xABGoodb...\xBB o \xABTake c...\xBB.",
              zh: "\u63D0\u793A\uFF1AGoodbye\u3001See you later \u6216 Take care\u3002",
              mg: "Fanampiana: \xAB Goodb... \xBB na \xAB Take c... \xBB."
            },
            note: {
              fr: "En anglais, on utilise \xAB Goodbye \xBB, \xAB Bye \xBB, \xAB See you later \xBB ou \xAB Take care \xBB.",
              en: "In English, 'Goodbye', 'Bye', 'See you later', and 'Take care' are all great choices.",
              es: "En ingl\xE9s se dice \xABGoodbye\xBB, \xABBye\xBB, \xABSee you later\xBB o \xABTake care\xBB.",
              zh: "\u82F1\u8BED\u91CC\u53EF\u4EE5\u8BF4 Goodbye\u3001Bye\u3001See you later \u6216 Take care\u3002",
              mg: "Amin'ny teny anglisy dia \xAB Goodbye \xBB, \xAB Bye \xBB, \xAB See you later \xBB na \xAB Take care \xBB."
            }
          },
          {
            id: "q_bye_fr_1",
            category: "farewell",
            targetLang: "fr",
            accepted: ["au revoir", "a bientot", "a tout a l heure", "a plus", "a plus tard", "bonne journee", "bonne soiree", "ciao", "tchao", "adieu"],
            displayAnswer: "Au revoir / \xC0 bient\xF4t / \xC0 plus tard / Bonne journ\xE9e",
            question: {
              fr: "Cite une formule polie ou amicale pour prendre cong\xE9 en fran\xE7ais.",
              en: "How do you politely or casually say goodbye in French?",
              es: "\xBFC\xF3mo te despides de forma educada o amigable en franc\xE9s?",
              zh: "\u7528\u6CD5\u8BED\u600E\u4E48\u793C\u8C8C\u6216\u4EB2\u5207\u5730\u544A\u522B\uFF1F",
              mg: "Manomeza fomba iray fanao rehefa manao veloma amin'ny teny frantsay."
            },
            hint: {
              fr: "Indice : \xAB Au r... \xBB, \xAB \xC0 bi... \xBB ou \xAB Bonne j... \xBB.",
              en: "Hint: 'Au r...', '\xC0 bi...', or 'Bonne j...'.",
              es: "Pista: \xABAu r...\xBB o \xAB\xC0 bi...\xBB.",
              zh: "\u63D0\u793A\uFF1AAu revoir \u6216 \xC0 bient\xF4t\u3002",
              mg: "Fanampiana: \xAB Au r... \xBB na \xAB \xC0 bi... \xBB."
            },
            note: {
              fr: "En fran\xE7ais : \xAB Au revoir \xBB, \xAB \xC0 bient\xF4t \xBB, \xAB \xC0 tout \xE0 l'heure \xBB ou \xAB Bonne journ\xE9e \xBB.",
              en: "In French: 'Au revoir', '\xC0 bient\xF4t', '\xC0 plus tard', or 'Bonne journ\xE9e'.",
              es: "En franc\xE9s: \xABAu revoir\xBB, \xAB\xC0 bient\xF4t\xBB o \xABBonne journ\xE9e\xBB.",
              zh: "\u6CD5\u8BED\u5E38\u7528 Au revoir\u3001\xC0 bient\xF4t \u6216 Bonne journ\xE9e\u3002",
              mg: "Amin'ny teny frantsay: \xAB Au revoir \xBB, \xAB \xC0 bient\xF4t \xBB na \xAB Bonne journ\xE9e \xBB."
            }
          },
          // MERCI
          {
            id: "q_ty_fr_1",
            category: "thanks",
            targetLang: "fr",
            accepted: ["merci", "merci beaucoup", "merci infiniment", "mille mercis", "merci bien", "c est gentil", "je vous remercie", "merci d avance"],
            displayAnswer: "Merci / Merci beaucoup / Mille mercis",
            question: {
              fr: "Cite une expression fran\xE7aise pour remercier quelqu'un chaleureusement.",
              en: "How do you thank someone warmly in French?",
              es: "\xBFC\xF3mo agradeces a alguien con cari\xF1o en franc\xE9s?",
              zh: "\u7528\u6CD5\u8BED\u600E\u4E48\u70ED\u60C5\u5730\u5411\u522B\u4EBA\u9053\u8C22\uFF1F",
              mg: "Ahoana ny fomba fisaorana amin'ny teny frantsay?"
            },
            hint: {
              fr: "Indice : \xAB M... beaucoup \xBB ou \xAB Mille m... \xBB.",
              en: "Hint: 'M... beaucoup' or 'Mille m...'.",
              es: "Pista: \xABM... beaucoup\xBB o \xABMille m...\xBB.",
              zh: "\u63D0\u793A\uFF1AMerci beaucoup \u6216 Mille mercis\u3002",
              mg: "Fanampiana: \xAB M... beaucoup \xBB."
            },
            note: {
              fr: "On peut dire \xAB Merci \xBB, \xAB Merci beaucoup \xBB, \xAB Mille mercis \xBB ou \xAB Merci d'avance \xBB.",
              en: "You can say 'Merci', 'Merci beaucoup', 'Mille mercis', or 'Je vous remercie'.",
              es: "Se dice \xABMerci\xBB, \xABMerci beaucoup\xBB o \xABMille mercis\xBB.",
              zh: "\u53EF\u4EE5\u8BF4 Merci\u3001Merci beaucoup \u6216 Mille mercis\u3002",
              mg: "Azo atao hoe \xAB Merci \xBB, \xAB Merci beaucoup \xBB na \xAB Mille mercis \xBB."
            }
          },
          {
            id: "q_ty_zh_1",
            category: "thanks",
            targetLang: "zh",
            accepted: ["\u8C22\u8C22", "xiexie", "xie xie", "\u8C22\u8C22\u4F60", "xiexie ni", "\u8C22\u8C22\u60A8", "xiexie nin", "\u975E\u5E38\u611F\u8C22", "feichang ganxie", "\u591A\u8C22", "duoxie", "\u9EBB\u70E6\u4F60\u4E86", "mafan ni le", "\u8C22\u4E86", "xie le"],
            displayAnswer: "\u8C22\u8C22 (Xi\xE8xie) / \u975E\u5E38\u611F\u8C22 (F\u0113ich\xE1ng g\u01CEnxi\xE8)",
            question: {
              fr: "Comment dit-on \xAB Merci \xBB ou \xAB Merci beaucoup \xBB en chinois mandarin (hanzi ou pinyin) ?",
              en: "How do you say 'Thank you' or 'Thank you very much' in Mandarin Chinese (hanzi or pinyin)?",
              es: "\xBFC\xF3mo se dice \xABGracias\xBB o \xABMuchas gracias\xBB en chino mandar\xEDn?",
              zh: "\u7528\u4E2D\u6587\u600E\u4E48\u5411\u522B\u4EBA\u8BF4\u201C\u8C22\u8C22\u201D\u6216\u201C\u975E\u5E38\u611F\u8C22\u201D\uFF1F",
              mg: "Ahoana ny filazana hoe \xAB Misaotra \xBB amin'ny teny sinoa (hanzi na pinyin)?"
            },
            hint: {
              fr: "Indice : \xAB Xi\xE8xie \xBB (\u8C22\u8C22) ou \xAB F\u0113ich\xE1ng g\u01CEnxi\xE8 \xBB (\u975E\u5E38\u611F\u8C22).",
              en: "Hint: 'Xi\xE8xie' (\u8C22\u8C22) or 'F\u0113ich\xE1ng g\u01CEnxi\xE8' (\u975E\u5E38\u611F\u8C22).",
              es: "Pista: \xABXi\xE8xie\xBB (\u8C22\u8C22) o \xABF\u0113ich\xE1ng g\u01CEnxi\xE8\xBB.",
              zh: "\u63D0\u793A\uFF1A\u8C22\u8C22 (Xi\xE8xie) \u6216 \u975E\u5E38\u611F\u8C22 (F\u0113ich\xE1ng g\u01CEnxi\xE8)\u3002",
              mg: "Fanampiana: \xAB Xi\xE8xie \xBB (\u8C22\u8C22)."
            },
            note: {
              fr: "En chinois : \u8C22\u8C22 (Xi\xE8xie), \u975E\u5E38\u611F\u8C22 (F\u0113ich\xE1ng g\u01CEnxi\xE8) pour appuyer la gratitude, et \u9EBB\u70E6\u4F60\u4E86 (M\xE1fan n\u01D0 le) quand quelqu'un rend service.",
              en: "In Mandarin: \u8C22\u8C22 (Xi\xE8xie) or \u975E\u5E38\u611F\u8C22 (F\u0113ich\xE1ng g\u01CEnxi\xE8) for 'thank you very much'.",
              es: "En chino: \u8C22\u8C22 (Xi\xE8xie) o \u975E\u5E38\u611F\u8C22 (F\u0113ich\xE1ng g\u01CEnxi\xE8).",
              zh: "\u8C22\u8C22\uFF08Xi\xE8xie\uFF09\u3001\u975E\u5E38\u611F\u8C22\uFF08F\u0113ich\xE1ng g\u01CEnxi\xE8\uFF09\u548C\u9EBB\u70E6\u4F60\u4E86\uFF08M\xE1fan n\u01D0 le\uFF09\u90FD\u5F88\u5E38\u89C1\u3002",
              mg: "Amin'ny teny sinoa dia \u8C22\u8C22 (Xi\xE8xie) na \u975E\u5E38\u611F\u8C22 (F\u0113ich\xE1ng g\u01CEnxi\xE8)."
            }
          },
          {
            id: "q_ty_es_1",
            category: "thanks",
            targetLang: "es",
            accepted: ["gracias", "muchas gracias", "muchisimas gracias", "mil gracias", "se lo agradezco", "te lo agradezco", "muy amable", "gracias de antemano"],
            displayAnswer: "Gracias / Muchas gracias / Mil gracias",
            question: {
              fr: "Comment dit-on \xAB Merci beaucoup \xBB ou \xAB Merci d'avance \xBB en espagnol ?",
              en: "How do you say 'Thank you very much' in Spanish?",
              es: "\xBFC\xF3mo agradeces a alguien con entusiasmo en espa\xF1ol?",
              zh: "\u7528\u897F\u73ED\u7259\u8BED\u600E\u4E48\u8BF4\u201C\u8C22\u8C22\u201D\u6216\u201C\u975E\u5E38\u611F\u8C22\u201D\uFF1F",
              mg: "Ahoana ny filazana hoe \xAB Misaotra betsaka \xBB amin'ny teny espaniola?"
            },
            hint: {
              fr: "Indice : \xAB Muchas gr... \xBB ou \xAB Mil gr... \xBB.",
              en: "Hint: 'Muchas gr...' or 'Mil gr...'.",
              es: "Pista: \xABMuchas gr...\xBB o \xABMil gr...\xBB.",
              zh: "\u63D0\u793A\uFF1AMuchas gracias \u6216 Mil gracias\u3002",
              mg: "Fanampiana: \xAB Muchas gr... \xBB."
            },
            note: {
              fr: "En espagnol : \xAB Gracias \xBB, \xAB Muchas gracias \xBB, \xAB Mil gracias \xBB ou \xAB Gracias de antemano \xBB.",
              en: "In Spanish: 'Gracias', 'Muchas gracias', 'Mil gracias'.",
              es: "En espa\xF1ol se usa \xABGracias\xBB, \xABMuchas gracias\xBB o \xABMil gracias\xBB.",
              zh: "\u897F\u73ED\u7259\u8BED\u8BF4 Gracias \u6216 Muchas gracias\u3002",
              mg: "Amin'ny teny espaniola dia \xAB Muchas gracias \xBB."
            }
          },
          {
            id: "q_ty_en_1",
            category: "thanks",
            targetLang: "en",
            accepted: ["thank you", "thanks", "thank you very much", "thanks a lot", "thank you so much", "i appreciate it", "cheers", "thanks in advance"],
            displayAnswer: "Thank you / Thanks so much / I appreciate it",
            question: {
              fr: "Cite une fa\xE7on naturelle de dire \xAB Merci \xBB ou \xAB J'appr\xE9cie beaucoup \xBB en anglais.",
              en: "How do you say 'Thank you' or 'I appreciate it' in English?",
              es: "\xBFC\xF3mo das las gracias en ingl\xE9s?",
              zh: "\u7528\u82F1\u8BED\u600E\u4E48\u5411\u4EBA\u9053\u8C22\uFF1F",
              mg: "Ahoana ny fisaorana amin'ny teny anglisy?"
            },
            hint: {
              fr: "Indice : \xAB Thank y... \xBB ou \xAB I appr... \xBB.",
              en: "Hint: 'Thank y...' or 'I appr...'.",
              es: "Pista: \xABThank y...\xBB o \xABThanks\xBB.",
              zh: "\u63D0\u793A\uFF1AThank you \u6216 Thanks a lot\u3002",
              mg: "Fanampiana: \xAB Thank y... \xBB."
            },
            note: {
              fr: "En anglais : \xAB Thank you \xBB, \xAB Thanks a lot \xBB, \xAB Thank you so much \xBB ou \xAB I appreciate it \xBB.",
              en: "In English: 'Thank you', 'Thanks a lot', 'Thank you so much', or 'I appreciate it'.",
              es: "En ingl\xE9s: \xABThank you\xBB, \xABThanks a lot\xBB o \xABI appreciate it\xBB.",
              zh: "\u82F1\u8BED\u53EF\u4EE5\u7528 Thank you\u3001Thanks a lot \u6216 I appreciate it\u3002",
              mg: "Amin'ny teny anglisy dia \xAB Thank you \xBB na \xAB Thanks a lot \xBB."
            }
          },
          {
            id: "q_ty_mg_1",
            category: "thanks",
            targetLang: "mg",
            accepted: ["misaotra", "misaotra tompoko", "misaotra betsaka", "misaotra indrindra", "mankasitraka", "mankatelina", "misaotra mialoha"],
            displayAnswer: "Misaotra / Misaotra betsaka / Mankasitraka",
            question: {
              fr: "Comment dit-on \xAB Merci \xBB ou \xAB Merci beaucoup \xBB en malagasy ?",
              en: "How do you say 'Thank you' or 'Thank you very much' in Malagasy?",
              es: "\xBFC\xF3mo se dice \xABGracias\xBB o \xABMuchas gracias\xBB en malgache?",
              zh: "\u5728\u9A6C\u8FBE\u52A0\u65AF\u52A0\u8BED\u4E2D\u600E\u4E48\u8BF4\u201C\u8C22\u8C22\u201D\u6216\u201C\u975E\u5E38\u611F\u8C22\u201D\uFF1F",
              mg: "Manomeza teny malagasy fampiasa rehefa misaotra olona."
            },
            hint: {
              fr: "Indice : \xAB Mis... \xBB ou \xAB Mank... \xBB.",
              en: "Hint: 'Mis...' or 'Mank...'.",
              es: "Pista: \xABMis...\xBB o \xABMank...\xBB.",
              zh: "\u63D0\u793A\uFF1AMisaotra \u6216 Misaotra betsaka\u3002",
              mg: "Fanampiana: \xAB Mis... \xBB na \xAB Mank... \xBB."
            },
            note: {
              fr: "En malagasy : \xAB Misaotra \xBB, \xAB Misaotra tompoko \xBB (poli), \xAB Misaotra betsaka \xBB (merci beaucoup) et \xAB Mankasitraka \xBB (soutenu).",
              en: "In Malagasy: 'Misaotra', 'Misaotra betsaka', 'Misaotra tompoko', and 'Mankasitraka'.",
              es: "En malgache: \xABMisaotra\xBB, \xABMisaotra betsaka\xBB y \xABMankasitraka\xBB.",
              zh: "\u9A6C\u8FBE\u52A0\u65AF\u52A0\u8BED\u53EF\u4EE5\u8BF4 Misaotra \u6216 Misaotra betsaka\u3002",
              mg: "\xAB Misaotra \xBB, \xAB Misaotra betsaka \xBB, \xAB Misaotra tompoko \xBB ary \xAB Mankasitraka \xBB."
            }
          },
          // PARDON
          {
            id: "q_ap_mg_1",
            category: "apology",
            targetLang: "mg",
            accepted: ["azafady", "azafady tompoko", "miala tsiny", "miala tsiny indrindra", "mamela ahy", "diso aho"],
            displayAnswer: "Azafady / Miala tsiny",
            question: {
              fr: "Quel mot essentiel utilise-t-on en malagasy pour dire \xAB Pardon / Excusez-moi / S'il vous pla\xEEt \xBB ?",
              en: "Which essential Malagasy word means 'Excuse me / Pardon / Please'?",
              es: "\xBFQu\xE9 palabra esencial se usa en malgache para decir \xABPerd\xF3n / Disculpe / Por favor\xBB?",
              zh: "\u5728\u9A6C\u8FBE\u52A0\u65AF\u52A0\u8BED\u4E2D\uFF0C\u8868\u793A\u201C\u6253\u6270\u4E86 / \u52B3\u9A7E / \u62B1\u6B49\u201D\u6700\u5E38\u7528\u7684\u6838\u5FC3\u8BCD\u662F\u4EC0\u4E48\uFF1F",
              mg: "Inona ilay teny malagasy tena fampiasa hilazana hoe \xAB Pardon / Excusez-moi \xBB rehefa mandalo na miala tsiny?"
            },
            hint: {
              fr: "Indice : \xAB Az... \xBB (pour passer/demander) ou \xAB Mi... ts... \xBB (pour s'excuser).",
              en: "Hint: 'Az...' or 'Mi... ts...'.",
              es: "Pista: \xABAz...\xBB o \xABMi... ts...\xBB.",
              zh: "\u63D0\u793A\uFF1AAzafady \u6216 Miala tsiny\u3002",
              mg: "Fanampiana: \xAB Az... \xBB na \xAB Mi... ts... \xBB."
            },
            note: {
              fr: "\xAB Azafady \xBB (ou \xAB Azafady tompoko \xBB) est indispensable pour passer ou attirer l'attention ; \xAB Miala tsiny \xBB sert \xE0 pr\xE9senter ses excuses.",
              en: "'Azafady' is essential for polite requests or passing by, while 'Miala tsiny' means 'I apologize'.",
              es: "\xABAzafady\xBB sirve para pedir permiso o disculparse con educaci\xF3n, y \xABMiala tsiny\xBB para pedir perd\xF3n.",
              zh: "Azafady \u7528\u4E8E\u793C\u8C8C\u501F\u8FC7\u6216\u6253\u6270\uFF0CMiala tsiny \u7528\u4E8E\u6B63\u5F0F\u9053\u6B49\u3002",
              mg: "\xAB Azafady \xBB sy \xAB Miala tsiny \xBB no teny fototra fampiasa amin'ny fialan-tsiny."
            }
          },
          {
            id: "q_ap_zh_1",
            category: "apology",
            targetLang: "zh",
            accepted: ["\u5BF9\u4E0D\u8D77", "duibuqi", "dui bu qi", "\u4E0D\u597D\u610F\u601D", "bu haoyisi", "buhaoyisi", "\u62B1\u6B49", "baoqian", "\u8BF7\u539F\u8C05", "qing yuanliang", "\u6211\u7684\u9519", "wo de cuo", "\u9EBB\u70E6\u4F60\u4E86", "mafan ni le"],
            displayAnswer: "\u5BF9\u4E0D\u8D77 (Du\xECbuq\u01D0) / \u4E0D\u597D\u610F\u601D (B\xF9 h\u01CEoy\xECsi)",
            question: {
              fr: "Comment dit-on \xAB Pardon / Je suis d\xE9sol\xE9 \xBB ou \xAB Excusez-moi \xBB en chinois mandarin (hanzi ou pinyin) ?",
              en: "How do you say 'I am sorry' or 'Excuse me' in Mandarin Chinese (hanzi or pinyin)?",
              es: "\xBFC\xF3mo se dice \xABLo siento\xBB o \xABDisculpe\xBB en chino mandar\xEDn (hanzi o pinyin)?",
              zh: "\u5728\u4E2D\u6587\u91CC\uFF0C\u771F\u8BDA\u9053\u6B49\u8BF4\u201C\u5BF9\u4E0D\u8D77\u201D\u6216\u793C\u8C8C\u6253\u6270\u65F6\u8BF4\u201C\u4E0D\u597D\u610F\u601D\u201D\uFF0C\u7528\u6C49\u5B57\u6216\u62FC\u97F3\u600E\u4E48\u5199\uFF1F",
              mg: "Ahoana ny filazana hoe \xAB Azafady / Miala tsiny \xBB amin'ny teny sinoa (hanzi na pinyin)?"
            },
            hint: {
              fr: "Indice : \xAB Du\xECbuq\u01D0 \xBB (\u5BF9\u4E0D\u8D77) ou \xAB B\xF9 h\u01CEoy\xECsi \xBB (\u4E0D\u597D\u610F\u601D).",
              en: "Hint: 'Du\xECbuq\u01D0' (\u5BF9\u4E0D\u8D77) or 'B\xF9 h\u01CEoy\xECsi' (\u4E0D\u597D\u610F\u601D).",
              es: "Pista: \xABDu\xECbuq\u01D0\xBB o \xABB\xF9 h\u01CEoy\xECsi\xBB.",
              zh: "\u63D0\u793A\uFF1A\u5BF9\u4E0D\u8D77 (Du\xECbuq\u01D0) \u6216 \u4E0D\u597D\u610F\u601D (B\xF9 h\u01CEoy\xECsi)\u3002",
              mg: "Fanampiana: \xAB Du\xECbuq\u01D0 \xBB na \xAB B\xF9 h\u01CEoy\xECsi \xBB."
            },
            note: {
              fr: "\u5BF9\u4E0D\u8D77 (Du\xECbuq\u01D0) exprime des excuses sinc\xE8res, tandis que \u4E0D\u597D\u610F\u601D (B\xF9 h\u01CEoy\xECsi) est tr\xE8s courant pour une petite g\xEAne ou attirer l'attention.",
              en: "\u5BF9\u4E0D\u8D77 (Du\xECbuq\u01D0) is for sincere apologies, while \u4E0D\u597D\u610F\u601D (B\xF9 h\u01CEoy\xECsi) is very common for minor excuses or getting attention.",
              es: "\u5BF9\u4E0D\u8D77 (Du\xECbuq\u01D0) expresa disculpa sincera y \u4E0D\u597D\u610F\u601D (B\xF9 h\u01CEoy\xECsi) es muy com\xFAn para pedir paso o atenci\xF3n.",
              zh: "\u771F\u8BDA\u9053\u6B49\u8BF4\u5BF9\u4E0D\u8D77\uFF08Du\xECbuq\u01D0\uFF09\uFF0C\u65E5\u5E38\u5C0F\u6253\u6270\u8BF4\u4E0D\u597D\u610F\u601D\uFF08B\xF9 h\u01CEoy\xECsi\uFF09\u3002",
              mg: "\u5BF9\u4E0D\u8D77 (Du\xECbuq\u01D0) ho an'ny fialan-tsiny lalina, ary \u4E0D\u597D\u610F\u601D (B\xF9 h\u01CEoy\xECsi) amin'ny andavanandro."
            }
          },
          {
            id: "q_ap_es_1",
            category: "apology",
            targetLang: "es",
            accepted: ["perdon", "disculpa", "disculpe", "lo siento", "lo siento mucho", "con permiso", "perdona las molestias", "fue mi culpa"],
            displayAnswer: "Perd\xF3n / Disculpe / Lo siento / Con permiso",
            question: {
              fr: "En espagnol, cite une expression pour dire \xAB Pardon \xBB, \xAB Je suis d\xE9sol\xE9 \xBB ou demander \xE0 passer.",
              en: "In Spanish, how do you say 'Sorry', 'Excuse me', or 'Pardon me' to pass by?",
              es: "En espa\xF1ol, di una expresi\xF3n para pedir disculpas o paso (\xABPerd\xF3n / Lo siento / Con permiso\xBB).",
              zh: "\u7528\u897F\u73ED\u7259\u8BED\u600E\u4E48\u8BF4\u201C\u62B1\u6B49\u201D\u3001\u201C\u5BF9\u4E0D\u8D77\u201D\u6216\u201C\u501F\u8FC7\u4E00\u4E0B\u201D\uFF1F",
              mg: "Manomeza teny espaniola fampiasa rehefa miala tsiny na mangataka lalana."
            },
            hint: {
              fr: "Indice : \xAB Per... \xBB, \xAB Lo s... \xBB, \xAB Disc... \xBB ou \xAB Con perm... \xBB.",
              en: "Hint: 'Per...', 'Lo s...', 'Disc...', or 'Con perm...'.",
              es: "Pista: \xABPer...\xBB, \xABLo s...\xBB o \xABCon perm...\xBB.",
              zh: "\u63D0\u793A\uFF1APerd\xF3n\u3001Lo siento \u6216 Con permiso\u3002",
              mg: "Fanampiana: \xAB Per... \xBB, \xAB Lo s... \xBB na \xAB Con perm... \xBB."
            },
            note: {
              fr: "En espagnol : \xAB Perd\xF3n \xBB, \xAB Disculpa / Disculpe \xBB, \xAB Lo siento \xBB et \xAB Con permiso \xBB pour passer devant quelqu'un.",
              en: "In Spanish: 'Perd\xF3n', 'Disculpe', 'Lo siento', and 'Con permiso' when passing by.",
              es: "En espa\xF1ol: \xABPerd\xF3n\xBB, \xABDisculpe\xBB, \xABLo siento\xBB y \xABCon permiso\xBB.",
              zh: "\u897F\u73ED\u7259\u8BED\u5E38\u7528 Perd\xF3n\u3001Disculpe\u3001Lo siento \u548C Con permiso\u3002",
              mg: "Amin'ny teny espaniola: \xAB Perd\xF3n \xBB, \xAB Disculpe \xBB, \xAB Lo siento \xBB ary \xAB Con permiso \xBB."
            }
          },
          {
            id: "q_ap_en_1",
            category: "apology",
            targetLang: "en",
            accepted: ["sorry", "i m sorry", "im sorry", "i am sorry", "excuse me", "pardon me", "my bad", "i apologize", "sorry to bother you", "i m so sorry", "im so sorry"],
            displayAnswer: "Sorry / Excuse me / My bad / I apologize",
            question: {
              fr: "Comment dit-on \xAB D\xE9sol\xE9 \xBB, \xAB Excusez-moi \xBB ou \xAB C'est ma faute \xBB en anglais ?",
              en: "Give a polite or casual way to apologize or say 'Excuse me' in English.",
              es: "\xBFC\xF3mo se dice \xABLo siento\xBB, \xABDisculpa\xBB o \xABFue mi culpa\xBB en ingl\xE9s?",
              zh: "\u7528\u82F1\u8BED\u600E\u4E48\u8BF4\u201C\u5BF9\u4E0D\u8D77\u201D\u3001\u201C\u6253\u6270\u4E00\u4E0B\u201D\u6216\u201C\u6211\u7684\u9519\u201D\uFF1F",
              mg: "Ahoana ny filazana hoe \xAB Miala tsiny \xBB na \xAB Diso aho \xBB amin'ny teny anglisy?"
            },
            hint: {
              fr: "Indice : \xAB Sor... \xBB, \xAB Exc... me \xBB ou \xAB My b... \xBB.",
              en: "Hint: 'Sor...', 'Exc... me', or 'My b...'.",
              es: "Pista: \xABSor...\xBB, \xABExc... me\xBB o \xABMy b...\xBB.",
              zh: "\u63D0\u793A\uFF1ASorry\u3001Excuse me \u6216 My bad\u3002",
              mg: "Fanampiana: \xAB Sor... \xBB na \xAB Exc... me \xBB."
            },
            note: {
              fr: "En anglais : \xAB Sorry / I'm sorry \xBB, \xAB Excuse me \xBB (pour passer/interrompre), \xAB My bad \xBB (familier) et \xAB I apologize \xBB (formel).",
              en: "In English: 'Sorry', 'Excuse me', 'My bad', and 'I apologize'.",
              es: "En ingl\xE9s: \xABSorry\xBB, \xABExcuse me\xBB, \xABMy bad\xBB y \xABI apologize\xBB.",
              zh: "\u82F1\u8BED\u5E38\u89C1\u8868\u8FBE\u6709 Sorry\u3001Excuse me\u3001My bad \u548C I apologize\u3002",
              mg: "Amin'ny teny anglisy: \xAB Sorry \xBB, \xAB Excuse me \xBB, \xAB My bad \xBB ary \xAB I apologize \xBB."
            }
          },
          {
            id: "q_ap_fr_1",
            category: "apology",
            targetLang: "fr",
            accepted: ["pardon", "excusez moi", "excuse moi", "desole", "desolee", "je suis vraiment desole", "je suis vraiment desolee", "veuillez m excuser", "c est ma faute", "autant pour moi", "au temps pour moi"],
            displayAnswer: "Pardon / Excusez-moi / D\xE9sol\xE9(e) / Autant pour moi",
            question: {
              fr: "Cite une formule pour s'excuser ou reconna\xEEtre une petite erreur en fran\xE7ais.",
              en: "How do you apologize or admit a small mistake in French?",
              es: "\xBFC\xF3mo pides disculpas o reconoces un error en franc\xE9s?",
              zh: "\u7528\u6CD5\u8BED\u600E\u4E48\u5411\u4EBA\u9053\u6B49\u6216\u627F\u8BA4\u201C\u662F\u6211\u7684\u9519\u201D\uFF1F",
              mg: "Manomeza teny frantsay fampiasa rehefa miala tsiny."
            },
            hint: {
              fr: "Indice : \xAB Par... \xBB, \xAB Exc... \xBB, \xAB D\xE9s... \xBB ou \xAB Autant pour m... \xBB.",
              en: "Hint: 'Par...', 'Exc...', or 'D\xE9s...'.",
              es: "Pista: \xABPar...\xBB, \xABExc...\xBB o \xABD\xE9s...\xBB.",
              zh: "\u63D0\u793A\uFF1APardon\u3001Excusez-moi \u6216 D\xE9sol\xE9\u3002",
              mg: "Fanampiana: \xAB Par... \xBB, \xAB Exc... \xBB na \xAB D\xE9s... \xBB."
            },
            note: {
              fr: "En fran\xE7ais : \xAB Pardon \xBB, \xAB Excusez-moi \xBB, \xAB D\xE9sol\xE9(e) \xBB et \xAB C'est ma faute / Autant pour moi \xBB.",
              en: "In French: 'Pardon', 'Excusez-moi', 'D\xE9sol\xE9(e)', and 'Autant pour moi'.",
              es: "En franc\xE9s: \xABPardon\xBB, \xABExcusez-moi\xBB, \xABD\xE9sol\xE9(e)\xBB o \xABAutant pour moi\xBB.",
              zh: "\u6CD5\u8BED\u53EF\u4EE5\u8BF4 Pardon\u3001Excusez-moi\u3001D\xE9sol\xE9 \u6216 Autant pour moi\u3002",
              mg: "Amin'ny teny frantsay: \xAB Pardon \xBB, \xAB Excusez-moi \xBB na \xAB D\xE9sol\xE9(e) \xBB."
            }
          }
        ];
        function detectLessonOverviewRequest(normQuery) {
          const wantsLesson = /(lecon|lecons|reviser|revise|revision|enseigne|apprendre|expressions?|formules?|salutation|salutations|politesse|lesson|lessons|phrases|greetings|leccion|lecciones|saludos|礼貌用语|问候语|课程|复习|lesona|fiarahabana)/.test(
            normQuery
          ) && !/(comment dit on|como se dice|how do you say|que veut dire|que significa|什么意思|怎么说)/.test(
            normQuery
          );
          const asksMultilingual = /(5 langues|cinq langues|toutes les langues|multilingue|francais.*chinois|chinois.*malagasy)/.test(
            normQuery
          );
          if (!wantsLesson && !asksMultilingual) return null;
          if (/(rien de special|pas grand chose|quoi de neuf|nothing special|nada especial|没什么特别|tsy misy)/.test(normQuery)) {
            return "nothing_special";
          }
          if (/(au revoir|goodbye|adios|再见|veloma|quitter|depart)/.test(normQuery)) {
            return "farewell";
          }
          if (/(merci|thank|gracias|谢谢|misaotra|remercier|gratitude)/.test(normQuery)) {
            return "thanks";
          }
          if (/(pardon|excuse|desole|sorry|perdon|对不起|azafady|miala tsiny)/.test(normQuery)) {
            return "apology";
          }
          if (/(salutation|salutations|politesse|greetings|saludos|问候语|礼貌用语|fiarahabana)/.test(normQuery)) {
            return "all";
          }
          return null;
        }
        function buildLessonOverviewReply(category, selectedLang, memoryFacts) {
          const summaries = {
            nothing_special: {
              fr: "Voici la le\xE7on \xAB Rien de sp\xE9cial \xBB dans nos 5 langues :\n\u2022 Fran\xE7ais : Rien de sp\xE9cial / Pas grand-chose / Rien de neuf / R.A.S.\n\u2022 Chinois : \u6CA1\u4EC0\u4E48\u7279\u522B\u7684 (M\xE9ish\xE9nme t\xE8bi\xE9 de) / \u8001\u6837\u5B50 (L\u01CEo y\xE0ngzi)\n\u2022 Espagnol : Nada especial / Lo de siempre / Nada nuevo\n\u2022 Anglais : Nothing special / Not much / Same as usual\n\u2022 Malagasy : Tsy misy zavatra manokana / Tsy misy vaovao / Milamina ihany\nVeux-tu que je te pose une question pour t'entra\xEEner sur cette le\xE7on ?",
              en: "Here is the 'Nothing special' lesson across all 5 languages:\n\u2022 French: Rien de sp\xE9cial / Pas grand-chose / Rien de neuf\n\u2022 Mandarin: \u6CA1\u4EC0\u4E48\u7279\u522B\u7684 (M\xE9ish\xE9nme t\xE8bi\xE9 de) / \u8001\u6837\u5B50 (L\u01CEo y\xE0ngzi)\n\u2022 Spanish: Nada especial / Lo de siempre / Nada nuevo\n\u2022 English: Nothing special / Not much / Same as usual\n\u2022 Malagasy: Tsy misy zavatra manokana / Tsy misy vaovao / Milamina ihany\nWould you like me to ask you a practice question on this lesson?",
              es: "Aqu\xED tienes la lecci\xF3n \xABNada especial\xBB en los 5 idiomas:\n\u2022 Franc\xE9s: Rien de sp\xE9cial / Pas grand-chose / Rien de neuf\n\u2022 Chino: \u6CA1\u4EC0\u4E48\u7279\u522B\u7684 (M\xE9ish\xE9nme t\xE8bi\xE9 de) / \u8001\u6837\u5B50 (L\u01CEo y\xE0ngzi)\n\u2022 Espa\xF1ol: Nada especial / Lo de siempre / Nada nuevo\n\u2022 Ingl\xE9s: Nothing special / Not much / Same as usual\n\u2022 Malgache: Tsy misy zavatra manokana / Tsy misy vaovao / Milamina ihany\n\xBFQuieres que te haga una pregunta para practicar?",
              zh: "\u8FD9\u662F\u201C\u6CA1\u4EC0\u4E48\u7279\u522B\u7684\u201D\u4E94\u8BED\u8BFE\u7A0B\u8981\u70B9\uFF1A\n\u2022 \u6CD5\u8BED\uFF1ARien de sp\xE9cial / Pas grand-chose\n\u2022 \u4E2D\u6587\uFF1A\u6CA1\u4EC0\u4E48\u7279\u522B\u7684 / \u6CA1\u4EC0\u4E48 / \u8001\u6837\u5B50\n\u2022 \u897F\u73ED\u7259\u8BED\uFF1ANada especial / Lo de siempre\n\u2022 \u82F1\u8BED\uFF1ANothing special / Not much\n\u2022 \u9A6C\u8FBE\u52A0\u65AF\u52A0\u8BED\uFF1ATsy misy zavatra manokana / Tsy misy vaovao\n\u4F60\u60F3\u8BA9\u6211\u51FA\u51E0\u9053\u9898\u8003\u8003\u4F60\u5417\uFF1F",
              mg: "Ity ny lesona \xAB Tsy misy zavatra manokana \xBB amin'ny fiteny 5 :\n\u2022 Frantsay : Rien de sp\xE9cial / Pas grand-chose\n\u2022 Sinoa : \u6CA1\u4EC0\u4E48\u7279\u522B\u7684 (M\xE9ish\xE9nme t\xE8bi\xE9 de) / \u8001\u6837\u5B50 (L\u01CEo y\xE0ngzi)\n\u2022 Espaniola : Nada especial / Lo de siempre\n\u2022 Anglisy : Nothing special / Not much\n\u2022 Malagasy : Tsy misy zavatra manokana / Tsy misy vaovao / Milamina ihany\nTe hanao fanontaniana fanazaran-tena momba izany ve ianao?"
            },
            farewell: {
              fr: "Voici la le\xE7on \xAB Au revoir \xBB dans nos 5 langues :\n\u2022 Fran\xE7ais : Au revoir / \xC0 bient\xF4t / \xC0 plus tard (A+) / Bonne journ\xE9e\n\u2022 Chinois : \u518D\u89C1 (Z\xE0iji\xE0n) / \u62DC\u62DC (B\xE1ib\xE1i) / \u56DE\u5934\u89C1 (Hu\xEDt\xF3u ji\xE0n) / \u6162\u8D70 (M\xE0n z\u01D2u)\n\u2022 Espagnol : Adi\xF3s / Hasta luego / Nos vemos / Que te vaya bien\n\u2022 Anglais : Goodbye / Bye / See you later / Take care\n\u2022 Malagasy : Veloma / Veloma tompoko / Mandra-pihaona / Soava dia\nVeux-tu que je te pose une petite question sur ces formules ?",
              en: "Here is the 'Goodbye' lesson across all 5 languages:\n\u2022 French: Au revoir / \xC0 bient\xF4t / \xC0 plus tard / Bonne journ\xE9e\n\u2022 Mandarin: \u518D\u89C1 (Z\xE0iji\xE0n) / \u62DC\u62DC (B\xE1ib\xE1i) / \u56DE\u5934\u89C1 (Hu\xEDt\xF3u ji\xE0n) / \u6162\u8D70 (M\xE0n z\u01D2u)\n\u2022 Spanish: Adi\xF3s / Hasta luego / Nos vemos\n\u2022 English: Goodbye / Bye / See you later / Take care\n\u2022 Malagasy: Veloma / Veloma tompoko / Mandra-pihaona / Soava dia\nWould you like me to quiz you on these farewells?",
              es: "Aqu\xED tienes la lecci\xF3n \xABAdi\xF3s\xBB en los 5 idiomas:\n\u2022 Franc\xE9s: Au revoir / \xC0 bient\xF4t / Bonne journ\xE9e\n\u2022 Chino: \u518D\u89C1 (Z\xE0iji\xE0n) / \u62DC\u62DC (B\xE1ib\xE1i) / \u6162\u8D70 (M\xE0n z\u01D2u)\n\u2022 Espa\xF1ol: Adi\xF3s / Hasta luego / Nos vemos / Que te vaya bien\n\u2022 Ingl\xE9s: Goodbye / Bye / See you later / Take care\n\u2022 Malgache: Veloma / Veloma tompoko / Mandra-pihaona / Soava dia\n\xBFTe hago una pregunta de pr\xE1ctica sobre las despedidas?",
              zh: "\u8FD9\u662F\u201C\u518D\u89C1\u201D\u4E94\u8BED\u8BFE\u7A0B\u8981\u70B9\uFF1A\n\u2022 \u6CD5\u8BED\uFF1AAu revoir / \xC0 bient\xF4t\n\u2022 \u4E2D\u6587\uFF1A\u518D\u89C1 / \u62DC\u62DC / \u56DE\u5934\u89C1 / \u660E\u5929\u89C1 / \u4E00\u4F1A\u513F\u89C1 / \u6162\u8D70\n\u2022 \u897F\u73ED\u7259\u8BED\uFF1AAdi\xF3s / Hasta luego / Nos vemos\n\u2022 \u82F1\u8BED\uFF1AGoodbye / See you later / Take care\n\u2022 \u9A6C\u8FBE\u52A0\u65AF\u52A0\u8BED\uFF1AVeloma / Mandra-pihaona / Soava dia\n\u4F60\u60F3\u4E0D\u60F3\u7ACB\u523B\u6D4B\u8BD5\u4E00\u4E0B\u8FD9\u4E9B\u544A\u522B\u8BED\uFF1F",
              mg: "Ity ny lesona \xAB Veloma \xBB amin'ny fiteny 5 :\n\u2022 Frantsay : Au revoir / \xC0 bient\xF4t / Bonne journ\xE9e\n\u2022 Sinoa : \u518D\u89C1 (Z\xE0iji\xE0n) / \u62DC\u62DC (B\xE1ib\xE1i) / \u6162\u8D70 (M\xE0n z\u01D2u)\n\u2022 Espaniola : Adi\xF3s / Hasta luego / Nos vemos\n\u2022 Anglisy : Goodbye / See you later / Take care\n\u2022 Malagasy : Veloma / Veloma tompoko / Mandra-pihaona / Soava dia\nTe hanao fanontaniana kely momba ny fanaovana veloma ve ianao?"
            },
            thanks: {
              fr: "Voici la le\xE7on \xAB Merci \xBB dans nos 5 langues :\n\u2022 Fran\xE7ais : Merci / Merci beaucoup / Mille mercis / Merci d'avance\n\u2022 Chinois : \u8C22\u8C22 (Xi\xE8xie) / \u975E\u5E38\u611F\u8C22 (F\u0113ich\xE1ng g\u01CEnxi\xE8) / \u591A\u8C22 (Du\u014Dxi\xE8) / \u9EBB\u70E6\u4F60\u4E86 (M\xE1fan n\u01D0 le)\n\u2022 Espagnol : Gracias / Muchas gracias / Mil gracias / Muy amable\n\u2022 Anglais : Thank you / Thanks a lot / I appreciate it\n\u2022 Malagasy : Misaotra / Misaotra betsaka / Misaotra tompoko / Mankasitraka\nVeux-tu r\xE9pondre \xE0 une question sur la gratitude ?",
              en: "Here is the 'Thank you' lesson across all 5 languages:\n\u2022 French: Merci / Merci beaucoup / Mille mercis\n\u2022 Mandarin: \u8C22\u8C22 (Xi\xE8xie) / \u975E\u5E38\u611F\u8C22 (F\u0113ich\xE1ng g\u01CEnxi\xE8) / \u9EBB\u70E6\u4F60\u4E86 (M\xE1fan n\u01D0 le)\n\u2022 Spanish: Gracias / Muchas gracias / Mil gracias\n\u2022 English: Thank you / Thanks a lot / I appreciate it\n\u2022 Malagasy: Misaotra / Misaotra betsaka / Mankasitraka\nShall I ask you a question on saying thank you?",
              es: "Aqu\xED tienes la lecci\xF3n \xABGracias\xBB en los 5 idiomas:\n\u2022 Franc\xE9s: Merci / Merci beaucoup / Mille mercis\n\u2022 Chino: \u8C22\u8C22 (Xi\xE8xie) / \u975E\u5E38\u611F\u8C22 (F\u0113ich\xE1ng g\u01CEnxi\xE8) / \u9EBB\u70E6\u4F60\u4E86 (M\xE1fan n\u01D0 le)\n\u2022 Espa\xF1ol: Gracias / Muchas gracias / Mil gracias / Muy amable\n\u2022 Ingl\xE9s: Thank you / Thanks a lot / I appreciate it\n\u2022 Malgache: Misaotra / Misaotra betsaka / Mankasitraka\n\xBFQuieres practicar con una pregunta?",
              zh: "\u8FD9\u662F\u201C\u8C22\u8C22\u201D\u4E94\u8BED\u8BFE\u7A0B\u8981\u70B9\uFF1A\n\u2022 \u6CD5\u8BED\uFF1AMerci / Merci beaucoup\n\u2022 \u4E2D\u6587\uFF1A\u8C22\u8C22 / \u8C22\u8C22\u60A8 / \u975E\u5E38\u611F\u8C22 / \u591A\u8C22 / \u9EBB\u70E6\u4F60\u4E86\n\u2022 \u897F\u73ED\u7259\u8BED\uFF1AGracias / Muchas gracias\n\u2022 \u82F1\u8BED\uFF1AThank you / Thanks a lot / I appreciate it\n\u2022 \u9A6C\u8FBE\u52A0\u65AF\u52A0\u8BED\uFF1AMisaotra / Misaotra betsaka / Mankasitraka\n\u6211\u4EEC\u8981\u4E0D\u8981\u505A\u4E00\u9053\u793C\u8C8C\u7528\u8BED\u95EE\u7B54\u9898\uFF1F",
              mg: "Ity ny lesona \xAB Misaotra \xBB amin'ny fiteny 5 :\n\u2022 Frantsay : Merci / Merci beaucoup\n\u2022 Sinoa : \u8C22\u8C22 (Xi\xE8xie) / \u975E\u5E38\u611F\u8C22 (F\u0113ich\xE1ng g\u01CEnxi\xE8)\n\u2022 Espaniola : Gracias / Muchas gracias\n\u2022 Anglisy : Thank you / I appreciate it\n\u2022 Malagasy : Misaotra / Misaotra betsaka / Misaotra tompoko / Mankasitraka\nTe hanao fanontaniana kely momba ny fisaorana ve ianao?"
            },
            apology: {
              fr: "Voici la le\xE7on \xAB Pardon / Excusez-moi \xBB dans nos 5 langues :\n\u2022 Fran\xE7ais : Pardon / Excusez-moi / D\xE9sol\xE9(e) / Autant pour moi\n\u2022 Chinois : \u5BF9\u4E0D\u8D77 (Du\xECbuq\u01D0) / \u4E0D\u597D\u610F\u601D (B\xF9 h\u01CEoy\xECsi) / \u62B1\u6B49 (B\xE0oqi\xE0n) / \u6211\u7684\u9519 (W\u01D2 de cu\xF2)\n\u2022 Espagnol : Perd\xF3n / Disculpe / Lo siento / Con permiso\n\u2022 Anglais : Sorry / Excuse me / My bad / I apologize\n\u2022 Malagasy : Azafady / Azafady tompoko / Miala tsiny / Diso aho\nVeux-tu qu'on s'entra\xEEne avec une petite question sur cette le\xE7on ?",
              en: "Here is the 'Sorry / Excuse me' lesson across all 5 languages:\n\u2022 French: Pardon / Excusez-moi / D\xE9sol\xE9(e)\n\u2022 Mandarin: \u5BF9\u4E0D\u8D77 (Du\xECbuq\u01D0) / \u4E0D\u597D\u610F\u601D (B\xF9 h\u01CEoy\xECsi) / \u62B1\u6B49 (B\xE0oqi\xE0n)\n\u2022 Spanish: Perd\xF3n / Disculpe / Lo siento / Con permiso\n\u2022 English: Sorry / Excuse me / My bad / I apologize\n\u2022 Malagasy: Azafady / Azafady tompoko / Miala tsiny / Diso aho\nWould you like a practice question on apologies?",
              es: "Aqu\xED tienes la lecci\xF3n \xABPerd\xF3n\xBB en los 5 idiomas:\n\u2022 Franc\xE9s: Pardon / Excusez-moi / D\xE9sol\xE9(e)\n\u2022 Chino: \u5BF9\u4E0D\u8D77 (Du\xECbuq\u01D0) / \u4E0D\u597D\u610F\u601D (B\xF9 h\u01CEoy\xECsi) / \u62B1\u6B49 (B\xE0oqi\xE0n)\n\u2022 Espa\xF1ol: Perd\xF3n / Disculpe / Lo siento / Con permiso\n\u2022 Ingl\xE9s: Sorry / Excuse me / My bad / I apologize\n\u2022 Malgache: Azafady / Miala tsiny / Diso aho\n\xBFTe hago una pregunta para practicar?",
              zh: "\u8FD9\u662F\u201C\u62B1\u6B49 / \u5BF9\u4E0D\u8D77\u201D\u4E94\u8BED\u8BFE\u7A0B\u8981\u70B9\uFF1A\n\u2022 \u6CD5\u8BED\uFF1APardon / Excusez-moi / D\xE9sol\xE9\n\u2022 \u4E2D\u6587\uFF1A\u5BF9\u4E0D\u8D77 / \u4E0D\u597D\u610F\u601D / \u62B1\u6B49 / \u8BF7\u539F\u8C05 / \u6211\u7684\u9519\n\u2022 \u897F\u73ED\u7259\u8BED\uFF1APerd\xF3n / Disculpe / Lo siento / Con permiso\n\u2022 \u82F1\u8BED\uFF1ASorry / Excuse me / My bad\n\u2022 \u9A6C\u8FBE\u52A0\u65AF\u52A0\u8BED\uFF1AAzafady / Miala tsiny / Diso aho\n\u60F3\u8BA9\u6211\u51FA\u4E00\u9053\u7EC3\u4E60\u9898\u95EE\u4F60\u5417\uFF1F",
              mg: "Ity ny lesona \xAB Azafady / Miala tsiny \xBB amin'ny fiteny 5 :\n\u2022 Frantsay : Pardon / Excusez-moi / D\xE9sol\xE9(e)\n\u2022 Sinoa : \u5BF9\u4E0D\u8D77 (Du\xECbuq\u01D0) / \u4E0D\u597D\u610F\u601D (B\xF9 h\u01CEoy\xECsi)\n\u2022 Espaniola : Perd\xF3n / Lo siento / Con permiso\n\u2022 Anglisy : Sorry / Excuse me / My bad\n\u2022 Malagasy : Azafady / Azafady tompoko / Miala tsiny / Diso aho\nTe hanomboka fanontaniana fanazaran-tena ve ianao?"
            },
            all: {
              fr: "Notre le\xE7on de salutations et politesse couvre 4 th\xE8mes dans 5 langues (FR, ZH, ES, EN, MG) :\n1) Rien de sp\xE9cial : Pas grand-chose \xB7 \u6CA1\u4EC0\u4E48\u7279\u522B\u7684 \xB7 Nada especial \xB7 Not much \xB7 Tsy misy vaovao\n2) Au revoir : \xC0 bient\xF4t \xB7 \u518D\u89C1 (Z\xE0iji\xE0n) \xB7 Hasta luego \xB7 See you later \xB7 Veloma\n3) Merci : Merci beaucoup \xB7 \u8C22\u8C22 (Xi\xE8xie) \xB7 Muchas gracias \xB7 Thank you \xB7 Misaotra betsaka\n4) Pardon : Excusez-moi \xB7 \u5BF9\u4E0D\u8D77 / \u4E0D\u597D\u610F\u601D \xB7 Perd\xF3n / Con permiso \xB7 Sorry / Excuse me \xB7 Azafady / Miala tsiny\nQuel th\xE8me veux-tu pratiquer en premier, ou veux-tu que je te pose une question ?",
              en: "Our greeting & politeness lesson covers 4 topics in 5 languages (FR, ZH, ES, EN, MG):\n1) Nothing special: Rien de sp\xE9cial \xB7 \u6CA1\u4EC0\u4E48\u7279\u522B\u7684 \xB7 Nada especial \xB7 Not much \xB7 Tsy misy vaovao\n2) Goodbye: Au revoir \xB7 \u518D\u89C1 (Z\xE0iji\xE0n) \xB7 Hasta luego \xB7 See you later \xB7 Veloma\n3) Thank you: Merci \xB7 \u8C22\u8C22 (Xi\xE8xie) \xB7 Muchas gracias \xB7 Thank you \xB7 Misaotra\n4) Sorry: Pardon \xB7 \u5BF9\u4E0D\u8D77 / \u4E0D\u597D\u610F\u601D \xB7 Perd\xF3n / Lo siento \xB7 Sorry / Excuse me \xB7 Azafady / Miala tsiny\nWhich topic would you like to practice first, or shall I ask you a question?",
              es: "Nuestra lecci\xF3n de saludos y cortes\xEDa incluye 4 temas en 5 idiomas:\n1) Nada especial: Rien de sp\xE9cial \xB7 \u6CA1\u4EC0\u4E48\u7279\u522B\u7684 \xB7 Lo de siempre \xB7 Not much \xB7 Tsy misy vaovao\n2) Adi\xF3s: Au revoir \xB7 \u518D\u89C1 (Z\xE0iji\xE0n) \xB7 Hasta luego \xB7 See you later \xB7 Veloma\n3) Gracias: Merci \xB7 \u8C22\u8C22 (Xi\xE8xie) \xB7 Muchas gracias \xB7 Thank you \xB7 Misaotra\n4) Perd\xF3n: Pardon \xB7 \u5BF9\u4E0D\u8D77 / \u4E0D\u597D\u610F\u601D \xB7 Con permiso / Lo siento \xB7 Sorry \xB7 Azafady / Miala tsiny\n\xBFQu\xE9 tema quieres practicar primero o quieres que te haga una pregunta?",
              zh: "\u6211\u4EEC\u7684\u793C\u8C8C\u4E0E\u95EE\u5019\u8BFE\u7A0B\u5305\u542B\u56DB\u5927\u4E3B\u9898\u548C\u4E94\u79CD\u8BED\u8A00\uFF1A\n1\uFF09\u6CA1\u4EC0\u4E48\u7279\u522B\u7684\uFF1ARien de sp\xE9cial \xB7 \u6CA1\u4EC0\u4E48\u7279\u522B\u7684 \xB7 Nada especial \xB7 Not much \xB7 Tsy misy vaovao\n2\uFF09\u518D\u89C1\uFF1AAu revoir \xB7 \u518D\u89C1 \xB7 Hasta luego \xB7 Goodbye \xB7 Veloma\n3\uFF09\u8C22\u8C22\uFF1AMerci \xB7 \u8C22\u8C22 \xB7 Muchas gracias \xB7 Thank you \xB7 Misaotra\n4\uFF09\u62B1\u6B49\uFF1APardon \xB7 \u5BF9\u4E0D\u8D77 / \u4E0D\u597D\u610F\u601D \xB7 Perd\xF3n \xB7 Sorry \xB7 Azafady / Miala tsiny\n\u4F60\u60F3\u5148\u7EC3\u4E60\u54EA\u4E00\u4E2A\u4E3B\u9898\uFF0C\u8FD8\u662F\u8BA9\u6211\u76F4\u63A5\u63D0\u95EE\u8003\u8003\u4F60\uFF1F",
              mg: "Ny lesontsika momba ny fiarahabana sy ny fahalalam-pomba dia misy lohahevitra 4 amin'ny fiteny 5 :\n1) Tsy misy vaovao : Rien de sp\xE9cial \xB7 \u6CA1\u4EC0\u4E48\u7279\u522B\u7684 \xB7 Nada especial \xB7 Not much\n2) Veloma : Au revoir \xB7 \u518D\u89C1 (Z\xE0iji\xE0n) \xB7 Hasta luego \xB7 Goodbye\n3) Misaotra : Merci \xB7 \u8C22\u8C22 (Xi\xE8xie) \xB7 Muchas gracias \xB7 Thank you\n4) Azafady / Miala tsiny : Pardon \xB7 \u5BF9\u4E0D\u8D77 / \u4E0D\u597D\u610F\u601D \xB7 Perd\xF3n \xB7 Sorry\nIza amin'ireo no tianao hianarana voalohany, sa hametraka fanontaniana aho?"
            }
          };
          const reply = summaries[category][selectedLang];
          if (memoryFacts) {
            memoryFacts.lastOpenQuestion = reply;
            memoryFacts.lastQuestionCategory = category;
          }
          return reply;
        }
        function detectQuizStartRequest(normQuery) {
          const asksQuestion = /(pose moi (?:une |des )?questions?|interroge moi|fais moi (?:un )?quiz|quiz|test me|ask me(?: a)? question|hazme(?: una)? pregunta|cuestionario|考考我|向我提问|出题|测验|小测验|mametraha fanontaniana|fanontaniana)/.test(
            normQuery
          );
          if (!asksQuestion) return null;
          if (/(rien de special|pas grand chose|quoi de neuf|nothing special|nada especial|没什么特别|tsy misy)/.test(normQuery)) {
            return { category: "nothing_special" };
          }
          if (/(au revoir|goodbye|adios|再见|veloma)/.test(normQuery)) {
            return { category: "farewell" };
          }
          if (/(merci|thank|gracias|谢谢|misaotra)/.test(normQuery)) {
            return { category: "thanks" };
          }
          if (/(pardon|excuse|desole|sorry|perdon|对不起|azafady|miala tsiny)/.test(normQuery)) {
            return { category: "apology" };
          }
          if (/(salutation|salutations|politesse|lecon|greeting|greetings|saludo|saludos|问候|礼貌|fiarahabana)/.test(normQuery)) {
            return { category: "all" };
          }
          return { category: "all" };
        }
        function pickNextQuizItem(category, usedIds, seed) {
          const pool = category === "all" ? GREETING_QUIZ_BANK : GREETING_QUIZ_BANK.filter((q) => q.category === category);
          const unused = pool.filter((q) => !usedIds.includes(q.id));
          const candidates = unused.length ? unused : pool;
          return candidates[Math.abs(seed) % candidates.length];
        }
        function startGreetingQuiz(category, selectedLang, memoryFacts, seed) {
          const item = pickNextQuizItem(category, [], seed);
          memoryFacts.greetingQuiz = {
            active: true,
            category,
            questionIndex: 1,
            score: 0,
            totalAsked: 1,
            awaitingAnswer: true,
            currentPromptId: item.id,
            usedIds: [item.id]
          };
          const intro = {
            fr: "Super ! C'est parti pour notre entra\xEEnement sur les salutations et la politesse.",
            en: "Great! Let's practice our greetings and polite expressions together.",
            es: "\xA1Genial! Empecemos a practicar los saludos y f\xF3rmulas de cortes\xEDa.",
            zh: "\u592A\u68D2\u4E86\uFF01\u6211\u4EEC\u73B0\u5728\u5F00\u59CB\u95EE\u5019\u4E0E\u793C\u8C8C\u7528\u8BED\u5C0F\u63D0\u95EE\u3002",
            mg: "Tsara be ! Andao hanomboka ny fanazaran-tena momba ny fiarahabana sy ny fahalalam-pomba."
          };
          const text = `${intro[selectedLang]} Question 1 : ${item.question[selectedLang]}`;
          memoryFacts.lastOpenQuestion = text;
          return text;
        }
        function isYesAffirmation(normQuery) {
          return /^(oui|ouais|ok|d accord|volontiers|avec plaisir|oui merci|oui je veux bien|vas y|yes|yeah|sure|ok let s go|si|claro|vale|好|好的|可以|开始|eny|tsara|andao)$/.test(
            normQuery
          );
        }
        function handleActiveQuizTurn(rawQuery, normQuery, selectedLang, memoryFacts, seed) {
          const quiz = memoryFacts.greetingQuiz;
          if (!quiz || !quiz.active || !quiz.awaitingAnswer) return null;
          if (/(stop|arrete|quitter|autre sujet|fini|terminer|stop quiz|salir|停止|结束|ajanona|atsaharo)/.test(normQuery)) {
            memoryFacts.greetingQuiz = null;
            const msg = {
              fr: `D'accord, on met le quiz en pause ! Tu as obtenu ${quiz.score} bonne(s) r\xE9ponse(s). De quoi veux-tu parler maintenant ?`,
              en: `All right, let's pause the quiz! You got ${quiz.score} right answer(s). What would you like to talk about now?`,
              es: `\xA1De acuerdo, pausamos el cuestionario! Tienes ${quiz.score} acierto(s). \xBFDe qu\xE9 quieres hablar ahora?`,
              zh: `\u597D\u7684\uFF0C\u6211\u4EEC\u6682\u505C\u5C0F\u6D4B\u9A8C\uFF01\u4F60\u4E00\u5171\u7B54\u5BF9\u4E86 ${quiz.score} \u9898\u3002\u73B0\u5728\u4F60\u60F3\u804A\u4EC0\u4E48\u8BDD\u9898\u5462\uFF1F`,
              mg: `Ekena, ajanona kely aloha ny fanontaniana ! Nahazo valiny marina ${quiz.score} ianao. Inona indray no tianao horesahina?`
            };
            return msg[selectedLang];
          }
          if (/(comment dit on|que veut dire|cette page|memoire|raconte une histoire|mot du jour|plat|meteo|famille|devinette)/.test(
            normQuery
          )) {
            memoryFacts.greetingQuiz = null;
            return null;
          }
          const currentItem = GREETING_QUIZ_BANK.find((q) => q.id === quiz.currentPromptId);
          if (!currentItem) {
            memoryFacts.greetingQuiz = null;
            return null;
          }
          if (detectQuizStartRequest(normQuery) || detectLessonOverviewRequest(normQuery)) {
            memoryFacts.greetingQuiz = null;
            return null;
          }
          const otherExpr = detectGreetingLessonExpression(rawQuery, normQuery);
          const matchesAccepted = currentItem.accepted.some((acc) => {
            const na = norm(acc);
            if (!na) return false;
            if (hasCjk(na)) return normQuery.includes(na);
            return ` ${normQuery} `.includes(` ${na} `) || normQuery === na;
          });
          if (otherExpr && !matchesAccepted && otherExpr.category !== currentItem.category) {
            memoryFacts.greetingQuiz = null;
            return null;
          }
          if (/^(indice|aide|help|hint|pista|提示|fanampiana)$/.test(normQuery)) {
            return `${currentItem.hint[selectedLang]}`;
          }
          const asksPassOrDontKnow = /(je ne sais pas|sais pas|aucune idee|donne la reponse|passe|skip|pass|i don t know|dont know|no lo se|no se|不知道|不会|跳过|tsy haiko)/.test(
            normQuery
          );
          const isCorrect = !asksPassOrDontKnow && currentItem.accepted.some((acc) => {
            const na = norm(acc);
            if (!na) return false;
            if (hasCjk(na)) return normQuery.includes(na);
            return ` ${normQuery} `.includes(` ${na} `) || normQuery === na;
          });
          const nextUsed = quiz.usedIds.slice();
          const nextItem = pickNextQuizItem(quiz.category, nextUsed, seed + quiz.questionIndex * 3);
          nextUsed.push(nextItem.id);
          if (isCorrect) {
            quiz.score += 1;
          }
          quiz.questionIndex += 1;
          quiz.totalAsked += 1;
          quiz.currentPromptId = nextItem.id;
          quiz.usedIds = nextUsed.slice(-GREETING_QUIZ_BANK.length);
          if (isCorrect) {
            const praise = {
              fr: `Bravo, c'est exact ! ${currentItem.note.fr} (Score : ${quiz.score}/${quiz.totalAsked - 1}) \u2014 Question ${quiz.questionIndex} : ${nextItem.question.fr}`,
              en: `Well done, that's right! ${currentItem.note.en} (Score: ${quiz.score}/${quiz.totalAsked - 1}) \u2014 Question ${quiz.questionIndex}: ${nextItem.question.en}`,
              es: `\xA1Muy bien, correcto! ${currentItem.note.es} (Puntuaci\xF3n: ${quiz.score}/${quiz.totalAsked - 1}) \u2014 Pregunta ${quiz.questionIndex}: ${nextItem.question.es}`,
              zh: `\u7B54\u5BF9\u5566\uFF0C\u771F\u68D2\uFF01${currentItem.note.zh}\uFF08\u5F53\u524D\u5F97\u5206\uFF1A${quiz.score}/${quiz.totalAsked - 1}\uFF09\u2014\u2014 \u7B2C ${quiz.questionIndex} \u9898\uFF1A${nextItem.question.zh}`,
              mg: `Tsara be, marina izany ! ${currentItem.note.mg} (Isa: ${quiz.score}/${quiz.totalAsked - 1}) \u2014 Fanontaniana ${quiz.questionIndex} : ${nextItem.question.mg}`
            };
            memoryFacts.lastOpenQuestion = praise[selectedLang];
            return praise[selectedLang];
          }
          const reveal = {
            fr: `${asksPassOrDontKnow ? "Pas de souci !" : "Presque !"} On peut r\xE9pondre : \xAB ${currentItem.displayAnswer} \xBB. ${currentItem.note.fr} Question ${quiz.questionIndex} : ${nextItem.question.fr}`,
            en: `${asksPassOrDontKnow ? "No worries!" : "Nice try!"} You can answer: "${currentItem.displayAnswer}". ${currentItem.note.en} Question ${quiz.questionIndex}: ${nextItem.question.en}`,
            es: `${asksPassOrDontKnow ? "\xA1No pasa nada!" : "\xA1Casi!"} Puedes responder: \xAB${currentItem.displayAnswer}\xBB. ${currentItem.note.es} Pregunta ${quiz.questionIndex}: ${nextItem.question.es}`,
            zh: `${asksPassOrDontKnow ? "\u6CA1\u5173\u7CFB\uFF01" : "\u5F88\u63A5\u8FD1\u4E86\uFF01"}\u53C2\u8003\u7B54\u6848\u662F\uFF1A${currentItem.displayAnswer}\u3002${currentItem.note.zh} \u7B2C ${quiz.questionIndex} \u9898\uFF1A${nextItem.question.zh}`,
            mg: `${asksPassOrDontKnow ? "Tsy maninona !" : "Kely sisa !"} Ny valiny tsara dia : \xAB ${currentItem.displayAnswer} \xBB. ${currentItem.note.mg} Fanontaniana ${quiz.questionIndex} : ${nextItem.question.mg}`
          };
          memoryFacts.lastOpenQuestion = reveal[selectedLang];
          return reveal[selectedLang];
        }

        // src/utils/leaLexicon.ts
        var LEXICON = {
          "l'": { fr: "l' (article d\xE9fini \xE9lid\xE9 devant voyelle : l'\xE9cole)", en: "the (elided before vowel)", es: "el / la (antes de vocal)", zh: "\u8FD9 / \u90A3 (\u5143\u97F3\u524D\u5B9A\u51A0\u8BCD l')", mg: "ny (alohan'ny zanapeo)" },
          le: { fr: "le (article d\xE9fini masculin singulier)", en: "the (masculine)", es: "el", zh: "\u8FD9 / \u90A3\u4E2A", mg: "ny (lahy tokana)" },
          la: { fr: "la (article d\xE9fini f\xE9minin singulier)", en: "the (feminine)", es: "la", zh: "\u8FD9 / \u90A3\u4E2A", mg: "ny (vavy tokana)" },
          les: { fr: "les (article d\xE9fini pluriel)", en: "the (plural)", es: "los / las", zh: "\u8FD9\u4E9B / \u90A3\u4E9B", mg: "ny (maro)" },
          bonjour: { fr: "Bonjour / Salut", en: "Hello / Hi", es: "Hola / Buenos d\xEDas", zh: "\u4F60\u597D (N\u01D0 h\u01CEo)", mg: "Salama / Manao ahoana" },
          salut: { fr: "Salut / Coucou", en: "Hi / Hey", es: "Hola / Buenas", zh: "\u55E8 / \u4F60\u597D (H\u0101i / N\u01D0 h\u01CEo)", mg: "Salama / Akory" },
          bonsoir: { fr: "Bonsoir", en: "Good evening", es: "Buenas noches", zh: "\u665A\u4E0A\u597D (W\u01CEnshang h\u01CEo)", mg: "Manao ahoana ny hariva" },
          "good morning": { fr: "bonjour (le matin)", en: "good morning", es: "buenos d\xEDas", zh: "\u65E9\u4E0A\u597D (Z\u01CEoshang h\u01CEo)", mg: "manao ahoana (maraina)" },
          "good afternoon": { fr: "bonjour (l'apr\xE8s-midi)", en: "good afternoon", es: "buenas tardes", zh: "\u4E0B\u5348\u597D (Xi\xE0w\u01D4 h\u01CEo)", mg: "manao ahoana (tolakandro)" },
          "good evening": { fr: "bonsoir", en: "good evening", es: "buenas noches", zh: "\u665A\u4E0A\u597D (W\u01CEnshang h\u01CEo)", mg: "manao ahoana ny hariva" },
          "good bye": { fr: "au revoir", en: "goodbye", es: "adi\xF3s", zh: "\u518D\u89C1 (Z\xE0iji\xE0n)", mg: "veloma" },
          goodbye: { fr: "au revoir", en: "goodbye", es: "adi\xF3s / hasta luego", zh: "\u518D\u89C1 (Z\xE0iji\xE0n)", mg: "veloma" },
          "au revoir": { fr: "Au revoir / \xC0 bient\xF4t / Bonne journ\xE9e", en: "Goodbye / See you later / Take care", es: "Adi\xF3s / Hasta luego / Nos vemos", zh: "\u518D\u89C1 / \u62DC\u62DC / \u56DE\u5934\u89C1 / \u6162\u8D70 (Z\xE0iji\xE0n / B\xE1ib\xE1i)", mg: "Veloma / Veloma tompoko / Mandra-pihaona" },
          "a bientot": { fr: "\xC0 bient\xF4t / \xC0 tout \xE0 l'heure", en: "See you soon / See you later", es: "Hasta pronto / Hasta luego", zh: "\u56DE\u5934\u89C1 / \u4E00\u4F1A\u513F\u89C1 (Hu\xEDt\xF3u ji\xE0n / Y\u012Bhu\u01D0r ji\xE0n)", mg: "Mandra-pihaona / Mandra-pihaona indray" },
          "bonne journee": { fr: "Bonne journ\xE9e / Bonne soir\xE9e", en: "Have a nice day / Have a good one", es: "Que te vaya bien", zh: "\u795D\u4F60\u6109\u5FEB / \u6162\u8D70 (M\xE0n z\u01D2u)", mg: "Mirary tontolo andro mahafinaritra / Samia tahian'Andriamanitra" },
          "ca va bien": { fr: "\xC7a va bien / Tr\xE8s bien, merci", en: "I'm good / Very well, thank you", es: "Estoy bien / Muy bien, gracias", zh: "\u6211\u5F88\u597D / \u633A\u597D\u7684 (W\u01D2 h\u011Bn h\u01CEo)", mg: "Tsara fa misaotra / Salama tsara" },
          "comment ca va": { fr: "Comment \xE7a va ?", en: "How are you?", es: "\xBFQu\xE9 tal? / \xBFC\xF3mo est\xE1s?", zh: "\u6700\u8FD1\u600E\u4E48\u6837\uFF1F (Zu\xECj\xECn z\u011Bnmey\xE0ng?)", mg: "Manao ahoana? / Tsara va?" },
          "rien de special": { fr: "Rien de sp\xE9cial / Pas grand-chose / Rien de neuf / R.A.S.", en: "Nothing special / Not much / Same as usual", es: "Nada especial / Lo de siempre / Nada nuevo", zh: "\u6CA1\u4EC0\u4E48\u7279\u522B\u7684 / \u8001\u6837\u5B50 / \u6CA1\u4EC0\u4E48\u65B0\u9C9C\u4E8B (M\xE9ish\xE9nme t\xE8bi\xE9 de / L\u01CEo y\xE0ngzi)", mg: "Tsy misy zavatra manokana / Tsy misy vaovao / Milamina ihany" },
          "pas grand chose": { fr: "Pas grand-chose / Rien de sp\xE9cial", en: "Not much / Nothing much", es: "Nada especial / Lo de siempre", zh: "\u6CA1\u4EC0\u4E48 (M\xE9ish\xE9nme)", mg: "Tsy misy na inona na inona / Tsy misy vaovao" },
          "rien de neuf": { fr: "Rien de neuf / Pas de nouveaut\xE9", en: "Nothing new", es: "Nada nuevo / Sin novedad", zh: "\u6CA1\u4EC0\u4E48\u65B0\u9C9C\u4E8B (M\xE9ish\xE9nme x\u012Bnxi\u0101n sh\xEC)", mg: "Tsy misy vaovao" },
          "comme d habitude": { fr: "Comme d'habitude / La routine", en: "Same old / Same as usual", es: "Lo de siempre / Todo igual", zh: "\u8001\u6837\u5B50 / \u8FD8\u662F\u90A3\u6837 (L\u01CEo y\xE0ngzi / H\xE1ish\xEC n\xE0y\xE0ng)", mg: "Toy ny mahazatra ihany" },
          "\u8001\u6837\u5B50": { fr: "Comme d'habitude (L\u01CEo y\xE0ngzi)", en: "Same as usual / Same old", es: "Lo de siempre", zh: "\u8001\u6837\u5B50 (L\u01CEo y\xE0ngzi)", mg: "Toy ny mahazatra ihany" },
          "\u6CA1\u4EC0\u4E48\u7279\u522B\u7684": { fr: "Rien de sp\xE9cial (M\xE9ish\xE9nme t\xE8bi\xE9 de)", en: "Nothing special", es: "Nada especial", zh: "\u6CA1\u4EC0\u4E48\u7279\u522B\u7684 (M\xE9ish\xE9nme t\xE8bi\xE9 de)", mg: "Tsy misy zavatra manokana" },
          "tsy misy vaovao": { fr: "Rien de neuf", en: "Nothing new / Nothing much", es: "Nada nuevo", zh: "\u6CA1\u4EC0\u4E48\u65B0\u9C9C\u4E8B (M\xE9ish\xE9nme x\u012Bnxi\u0101n sh\xEC)", mg: "Tsy misy vaovao" },
          "pura vida": { fr: "Tout va super bien ! (expression chaleureuse du Costa Rica)", en: "Everything is great! (Costa Rican expression)", es: "\xA1Pura vida! (todo va super bien)", zh: "\u4E00\u5207\u90FD\u597D\uFF0C\u592A\u68D2\u4E86\uFF01(Y\u012Bqi\xE8 d\u014Du h\u01CEo)", mg: "Tena tsara ny tontolo!" },
          "chi le ma": { fr: "As-tu mang\xE9 ? (salutation chaleureuse traditionnelle en chinois)", en: "Have you eaten? (warm traditional Chinese greeting)", es: "\xBFYa comiste? (saludo c\xE1lido chino)", zh: "\u5403\u4E86\u5417\uFF1F(Ch\u012B le ma?)", mg: "Efa nisakafo ve?" },
          "\u5403\u4E86\u4E48": { fr: "As-tu mang\xE9 ?", en: "Have you eaten?", es: "\xBFYa comiste?", zh: "\u5403\u4E86\u5417\uFF1F(Ch\u012B le ma?)", mg: "Efa nisakafo ve?" },
          "\u5403\u4E86\u5417": { fr: "As-tu mang\xE9 ? (salutation chaleureuse traditionnelle)", en: "Have you eaten? (warm greeting)", es: "\xBFYa comiste? (saludo tradicional)", zh: "\u5403\u4E86\u5417\uFF1F(Ch\u012B le ma?)", mg: "Efa nisakafo ve?" },
          "\u4F60\u597D": { fr: "Bonjour (standard)", en: "Hello", es: "Hola", zh: "\u4F60\u597D (N\u01D0 h\u01CEo)", mg: "Salama / Manao ahoana" },
          "\u60A8\u597D": { fr: "Bonjour (formule polie)", en: "Hello (polite)", es: "Hola / Buenos d\xEDas (formal)", zh: "\u60A8\u597D (N\xEDn h\u01CEo)", mg: "Salama tompoko" },
          "\u65E9\u4E0A\u597D": { fr: "Bonjour (le matin)", en: "Good morning", es: "Buenos d\xEDas", zh: "\u65E9\u4E0A\u597D (Z\u01CEoshang h\u01CEo)", mg: "Manao ahoana maraina" },
          "\u6211\u5F88\u597D": { fr: "Je vais tr\xE8s bien", en: "I am very well", es: "Estoy muy bien", zh: "\u6211\u5F88\u597D (W\u01D2 h\u011Bn h\u01CEo)", mg: "Tsara dia tsara aho" },
          "\u4E0D\u9519": { fr: "Pas mal / \xC7a va bien", en: "Pretty good / Not bad", es: "Nada mal / Todo bien", zh: "\u4E0D\u9519 (B\xF9cu\xF2)", mg: "Mety tsara / Tsara" },
          "\u518D\u89C1": { fr: "Au revoir (Z\xE0iji\xE0n)", en: "Goodbye", es: "Adi\xF3s", zh: "\u518D\u89C1 (Z\xE0iji\xE0n)", mg: "Veloma" },
          "\u6162\u8D70": { fr: "Bon retour / Fais attention sur la route (M\xE0n z\u01D2u)", en: "Take care on your way / Safe trip", es: "Ve con cuidado / Que te vaya bien", zh: "\u6162\u8D70 (M\xE0n z\u01D2u)", mg: "Soava dia / Mandehana am-pilaminana" },
          merci: { fr: "Merci / Merci beaucoup / Mille mercis", en: "Thank you / Thanks / I appreciate it", es: "Gracias / Muchas gracias / Mil gracias", zh: "\u8C22\u8C22 / \u975E\u5E38\u611F\u8C22 / \u591A\u8C22 (Xi\xE8xie / F\u0113ich\xE1ng g\u01CEnxi\xE8)", mg: "Misaotra / Misaotra betsaka / Misaotra tompoko" },
          "merci beaucoup": { fr: "Merci beaucoup / Mille mercis", en: "Thank you very much / Thank you so much", es: "Muchas gracias / Much\xEDsimas gracias", zh: "\u975E\u5E38\u611F\u8C22 / \u591A\u8C22 (F\u0113ich\xE1ng g\u01CEnxi\xE8 / Du\u014Dxi\xE8)", mg: "Misaotra betsaka / Misaotra indrindra" },
          "merci d avance": { fr: "Merci d'avance", en: "Thanks in advance", es: "Gracias de antemano", zh: "\u5148\u8C22\u8C22\u4F60 (Xi\u0101n xi\xE8xie n\u01D0)", mg: "Misaotra mialoha" },
          gracias: { fr: "Merci", en: "Thank you", es: "Gracias / Muchas gracias", zh: "\u8C22\u8C22 (Xi\xE8xie)", mg: "Misaotra" },
          misaotra: { fr: "Merci", en: "Thank you", es: "Gracias", zh: "\u8C22\u8C22 (Xi\xE8xie)", mg: "Misaotra / Misaotra tompoko" },
          "\u8C22\u8C22": { fr: "Merci (Xi\xE8xie)", en: "Thank you", es: "Gracias", zh: "\u8C22\u8C22 (Xi\xE8xie)", mg: "Misaotra" },
          "\u9EBB\u70E6\u4F60\u4E86": { fr: "Merci pour le d\xE9rangement / Pardon de vous d\xE9ranger (M\xE1fan n\u01D0 le)", en: "Sorry to trouble you / Thanks for your help", es: "Perdona las molestias / Gracias por el favor", zh: "\u9EBB\u70E6\u4F60\u4E86 (M\xE1fan n\u01D0 le)", mg: "Miala tsiny nanahirana / Misaotra nanampy" },
          pardon: { fr: "Pardon / Excusez-moi / D\xE9sol\xE9(e)", en: "Sorry / Excuse me / Pardon me", es: "Perd\xF3n / Disculpa / Lo siento / Con permiso", zh: "\u5BF9\u4E0D\u8D77 / \u4E0D\u597D\u610F\u601D / \u62B1\u6B49 (Du\xECbuq\u01D0 / B\xF9 h\u01CEoy\xECsi / B\xE0oqi\xE0n)", mg: "Azafady / Miala tsiny" },
          desole: { fr: "D\xE9sol\xE9(e) / Je suis vraiment d\xE9sol\xE9(e)", en: "Sorry / I'm so sorry", es: "Lo siento / Lo siento mucho", zh: "\u5BF9\u4E0D\u8D77 / \u62B1\u6B49 (Du\xECbuq\u01D0 / B\xE0oqi\xE0n)", mg: "Miala tsiny / Miala tsiny indrindra" },
          "excusez moi": { fr: "Excusez-moi / Veuillez m'excuser", en: "Excuse me / I apologize", es: "Disculpe / Con permiso", zh: "\u4E0D\u597D\u610F\u601D / \u8BF7\u539F\u8C05 (B\xF9 h\u01CEoy\xECsi / Q\u01D0ng yu\xE1nli\xE0ng)", mg: "Azafady / Azafady tompoko" },
          azafady: { fr: "Pardon / Excusez-moi / S'il vous pla\xEEt", en: "Excuse me / Pardon / Please", es: "Perd\xF3n / Con permiso / Por favor", zh: "\u4E0D\u597D\u610F\u601D / \u8BF7\u95EE (B\xF9 h\u01CEoy\xECsi)", mg: "Azafady / Azafady tompoko" },
          "miala tsiny": { fr: "Je m'excuse / Veuillez m'excuser", en: "I apologize / I am sorry", es: "Disculpe / Lo siento", zh: "\u5BF9\u4E0D\u8D77 / \u62B1\u6B49 (Du\xECbuq\u01D0 / B\xE0oqi\xE0n)", mg: "Miala tsiny / Miala tsiny indrindra" },
          "\u5BF9\u4E0D\u8D77": { fr: "Pardon / Je suis d\xE9sol\xE9 (Du\xECbuq\u01D0)", en: "I'm sorry", es: "Lo siento / Perd\xF3n", zh: "\u5BF9\u4E0D\u8D77 (Du\xECbuq\u01D0)", mg: "Miala tsiny" },
          "\u4E0D\u597D\u610F\u601D": { fr: "Excusez-moi / Pardon (B\xF9 h\u01CEoy\xECsi)", en: "Excuse me / Sorry to bother you", es: "Disculpe / Con permiso", zh: "\u4E0D\u597D\u610F\u601D (B\xF9 h\u01CEoy\xECsi)", mg: "Azafady" },
          veloma: { fr: "Au revoir", en: "Goodbye", es: "Adi\xF3s", zh: "\u518D\u89C1 (Z\xE0iji\xE0n)", mg: "Veloma / Veloma tompoko" },
          "mandra pihaona": { fr: "\xC0 bient\xF4t / \xC0 la prochaine", en: "See you soon / Until we meet again", es: "Hasta pronto / Nos vemos", zh: "\u56DE\u5934\u89C1 / \u4E00\u4F1A\u513F\u89C1 (Hu\xEDt\xF3u ji\xE0n)", mg: "Mandra-pihaona" },
          "soava dia": { fr: "Bon voyage / Bonne route", en: "Have a safe trip", es: "Buen viaje", zh: "\u4E00\u8DEF\u987A\u98CE / \u6162\u8D70 (Y\u012Bl\xF9 sh\xF9nf\u0113ng / M\xE0n z\u01D2u)", mg: "Soava dia" },
          tafandriamandry: { fr: "Bonne nuit", en: "Good night", es: "Buenas noches", zh: "\u665A\u5B89 (W\u01CEn\u2019\u0101n)", mg: "Tafandriamandry" },
          avoir: { fr: "verbe avoir (j'ai, tu as, il a, nous avons, vous avez, ils ont)", en: "to have", es: "tener", zh: "\u6709 (y\u01D2u)", mg: "manana" },
          carotte: { fr: "carotte", en: "carrot", es: "zanahoria", zh: "\u80E1\u841D\u535C (h\xFAlu\xF3bo)", mg: "karaoty" },
          cartable: { fr: "cartable", en: "school bag", es: "mochila escolar", zh: "\u4E66\u5305 (sh\u016Bb\u0101o)", mg: "kitapo fianarana" },
          fraise: { fr: "fraise", en: "strawberry", es: "fresa", zh: "\u8349\u8393 (c\u01CEom\xE9i)", mg: "frezy" },
          panda: { fr: "panda", en: "panda", es: "panda", zh: "\u718A\u732B (xi\xF3ngm\u0101o)", mg: "panda" },
          crayon: { fr: "crayon", en: "pencil", es: "l\xE1piz", zh: "\u94C5\u7B14 (qi\u0101nb\u01D0)", mg: "pensily" },
          princesse: { fr: "princesse", en: "princess", es: "princesa", zh: "\u516C\u4E3B (g\u014Dngzh\u01D4)", mg: "andriambavy" },
          fille: { fr: "fille", en: "girl", es: "ni\xF1a", zh: "\u5973\u5B69 (n\u01DAh\xE1i)", mg: "zazavavy" },
          gomme: { fr: "gomme kawaii (8-Gomme \xB7 Gomme.pdf & Gomme1.pdf)", en: "cute eraser", es: "goma de borrar", zh: "\u6A61\u76AE\u64E6 (xi\xE0ngp\xEDc\u0101)", mg: "gaoma famafana" },
          poisson: { fr: "poisson", en: "fish", es: "pez", zh: "\u9C7C (y\xFA)", mg: "trondro" },
          canard: { fr: "canard", en: "duck", es: "pato", zh: "\u9E2D\u5B50 (y\u0101zi)", mg: "ganagana" },
          soustraction: { fr: "soustraction", en: "subtraction", es: "resta", zh: "\u51CF\u6CD5 (ji\u01CEnf\u01CE)", mg: "fanesorana" },
          addition: { fr: "addition", en: "addition", es: "suma", zh: "\u52A0\u6CD5 (ji\u0101f\u01CE)", mg: "fanampiana" },
          geometrie: { fr: "g\xE9om\xE9trie", en: "geometry", es: "geometr\xEDa", zh: "\u51E0\u4F55 (j\u01D0h\xE9)", mg: "jeometria" },
          boscher: { fr: "M\xE9thode Boscher", en: "Boscher Method", es: "M\xE9todo Boscher", zh: "\u535A\u820D\u62FC\u8BFB\u6CD5 (B\xF3sh\u011B p\u012Bnd\xFAf\u01CE)", mg: "Fomba Boscher" }
        };
        var DAILY_DISHES = [
          "du romazava bien chaud avec du riz blanc et des br\xE8des mafana",
          "du riz cantonnais maison aux l\xE9gumes croquants et d\xE9s de poulet dor\xE9",
          "du ravitoto au porc tendre accompagn\xE9 de riz fumant et de lasary",
          "du poulet r\xF4ti aux herbes avec une pur\xE9e douce et des carottes saut\xE9es",
          "des p\xE2tes savoureuses \xE0 la sauce tomate fra\xEEche et basilic parfum\xE9",
          "du poisson grill\xE9 au citron avec du riz parfum\xE9 et une salade croquante",
          "une bonne soupe de l\xE9gumes du jardin accompagn\xE9e de pain chaud"
        ];
        var LEA_DAILY_BANK = {
          fr: {
            hello: [
              "Bonjour ! Quel plaisir de reprendre notre conversation. Comment se passe ta journ\xE9e ?",
              "Coucou ! Je suis pr\xEAte \xE0 discuter et \xE0 apprendre avec toi. Quel sujet t\u2019int\xE9resse aujourd\u2019hui ?",
              "Bonsoir ! Raconte-moi une chose int\xE9ressante de ta journ\xE9e."
            ],
            food: [
              "Parlons cuisine ! Un repas peut r\xE9unir des couleurs, des go\xFBts et des traditions. Quel plat appr\xE9cies-tu le plus ?",
              "La cuisine est un beau sujet de vocabulaire : les ingr\xE9dients, les ustensiles et les saveurs. Qu'aimes-tu pr\xE9parer ou d\xE9guster ?",
              "Pour un repas \xE9quilibr\xE9, on peut associer des c\xE9r\xE9ales, des l\xE9gumes et une source de prot\xE9ines. Quel aliment choisirais-tu ?"
            ],
            weather: [
              "La m\xE9t\xE9o change notre programme : le soleil invite \xE0 sortir et la pluie donne parfois envie de lire ou de dessiner. Quel temps observes-tu ?",
              "Observer le ciel est un bon exercice : nuages, vent, pluie ou \xE9claircies. Que remarques-tu aujourd'hui ?",
              "Quand il fait chaud, pense \xE0 boire de l'eau et \xE0 chercher un endroit frais. Quel temps fait-il chez toi ?"
            ],
            family: [
              "La famille et les proches peuvent partager des moments d\u2019entraide, de discussion et de jeu. Avec qui as-tu pass\xE9 du temps r\xE9cemment ?",
              "Parler de la famille permet d\u2019apprendre les mots qui d\xE9crivent les liens et les activit\xE9s. Que fais-tu volontiers avec tes proches ?"
            ],
            hobby: [
              "Les loisirs permettent de d\xE9couvrir de nouvelles id\xE9es : lecture, dessin, musique, sport ou jeux. Quelle activit\xE9 aimerais-tu raconter ?",
              "Un loisir peut aussi devenir une occasion d'apprendre des mots nouveaux. Qu'aimes-tu faire pendant ton temps libre ?",
              "J\u2019aime les sujets cr\xE9atifs ! D\xE9cris-moi ton activit\xE9 pr\xE9f\xE9r\xE9e et ce qui te pla\xEEt dedans."
            ],
            mood: [
              "Merci de me dire comment tu te sens. Tu peux prendre ton temps et expliquer ce qui a rendu ta journ\xE9e agr\xE9able ou difficile.",
              "Les \xE9motions ont des nuances : calme, curieux, fier, inquiet ou soulag\xE9. Quel mot d\xE9crit le mieux ton humeur ?"
            ],
            thanks: [
              "Avec plaisir ! Tu as fait avancer notre conversation. Quel nouveau sujet aimerais-tu d\xE9couvrir ?",
              "Je t\u2019en prie ! Chaque \xE9change est une occasion d\u2019apprendre un mot ou une id\xE9e. On continue avec un th\xE8me que tu choisis ?"
            ],
            open: [
              "Je t\u2019\xE9coute. Tu peux me raconter un \xE9v\xE9nement, poser une question ou choisir un sujet du quotidien. Qu\u2019aimerais-tu explorer ?",
              "Bonne question ! Pour te r\xE9pondre pr\xE9cis\xE9ment, peux-tu me dire un petit d\xE9tail de plus sur ce que tu veux savoir ?"
            ]
          },
          en: {
            hello: [
              "Hello! It is lovely to continue our conversation. How is your day going?",
              "Hi! I am ready to explore a new topic with you. What would you like to talk about?",
              "Good evening! Tell me one interesting thing about your day."
            ],
            food: [
              "Let's talk about food! A meal brings together colours, flavours and traditions. Which dish do you enjoy most?",
              "Cooking gives us useful vocabulary: ingredients, kitchen tools and tastes. What do you like to prepare or eat?",
              "A balanced meal can include grains, vegetables and a source of protein. What would you choose?"
            ],
            weather: [
              "Weather can change our plans: sunshine invites us outside, while rain can be a good time to read or draw. What is the weather like?",
              "Looking at the sky is a useful observation exercise: clouds, wind, rain or sunshine. What do you notice today?",
              "When it is hot, remember to drink water and find a cool place. What is the weather like where you are?"
            ],
            family: [
              "Family and friends can share helpful, happy and playful moments. Who have you spent time with recently?",
              "Talking about family helps us learn words for relationships and activities. What do you enjoy doing with your relatives?"
            ],
            hobby: [
              "Free-time activities help us discover new ideas: reading, drawing, music, sports or games. Which activity would you like to describe?",
              "A hobby is also a chance to learn new words. What do you enjoy doing in your free time?",
              "Creative activities are fascinating. Tell me about your favourite one and what you like about it."
            ],
            mood: [
              "Thank you for telling me how you feel. Take your time and explain what made your day pleasant or difficult.",
              "Feelings have different shades: calm, curious, proud, worried or relieved. Which word describes your mood best?"
            ],
            thanks: [
              "You're welcome! You helped our conversation grow. What new topic would you like to discover?",
              "My pleasure! Every conversation is a chance to learn a word or an idea. Shall we explore another topic?"
            ],
            open: [
              "I'm listening. You can tell me about an event, ask a question or choose an everyday topic. What would you like to explore?",
              "Good question! Could you share one more detail so I can answer more precisely?"
            ]
          },
          es: {
            hello: [
              "\xA1Hola! Me alegra continuar nuestra conversaci\xF3n. \xBFC\xF3mo va tu d\xEDa?",
              "\xA1Buenas! Estoy lista para descubrir un tema contigo. \xBFDe qu\xE9 te gustar\xEDa hablar?",
              "\xA1Buenas noches! Cu\xE9ntame algo interesante de tu d\xEDa."
            ],
            food: [
              "\xA1Hablemos de comida! Una comida re\xFAne colores, sabores y tradiciones. \xBFQu\xE9 plato te gusta m\xE1s?",
              "La cocina ofrece vocabulario \xFAtil: ingredientes, utensilios y sabores. \xBFQu\xE9 te gusta preparar o comer?",
              "Una comida equilibrada puede incluir cereales, verduras y prote\xEDnas. \xBFQu\xE9 elegir\xEDas?"
            ],
            weather: [
              "El tiempo cambia nuestros planes: el sol invita a salir y la lluvia puede ser un buen momento para leer o dibujar. \xBFQu\xE9 tiempo hace?",
              "Observar el cielo es un buen ejercicio: nubes, viento, lluvia o claros. \xBFQu\xE9 notas hoy?",
              "Cuando hace calor, recuerda beber agua y buscar un lugar fresco. \xBFQu\xE9 tiempo hace all\xED?"
            ],
            family: [
              "La familia y los amigos comparten momentos de ayuda, alegr\xEDa y juegos. \xBFCon qui\xE9n has pasado tiempo \xFAltimamente?",
              "Hablar de la familia permite aprender palabras sobre relaciones y actividades. \xBFQu\xE9 te gusta hacer con tus familiares?"
            ],
            hobby: [
              "El tiempo libre permite descubrir ideas: lectura, dibujo, m\xFAsica, deporte o juegos. \xBFQu\xE9 actividad quieres describir?",
              "Una afici\xF3n tambi\xE9n ayuda a aprender palabras nuevas. \xBFQu\xE9 te gusta hacer en tu tiempo libre?",
              "Las actividades creativas son interesantes. Cu\xE9ntame cu\xE1l es tu favorita y por qu\xE9."
            ],
            mood: [
              "Gracias por contarme c\xF3mo te sientes. T\xF3mate tu tiempo y explica qu\xE9 hizo tu d\xEDa agradable o dif\xEDcil.",
              "Las emociones tienen matices: tranquilo, curioso, orgulloso, preocupado o aliviado. \xBFQu\xE9 palabra describe tu \xE1nimo?"
            ],
            thanks: [
              "\xA1De nada! Nuestra conversaci\xF3n sigue creciendo. \xBFQu\xE9 tema nuevo te gustar\xEDa descubrir?",
              "\xA1Con mucho gusto! Cada charla permite aprender una palabra o una idea. \xBFSeguimos?"
            ],
            open: [
              "Te escucho. Puedes contarme algo, hacer una pregunta o elegir un tema cotidiano. \xBFQu\xE9 quieres explorar?",
              "\xA1Buena pregunta! \xBFPuedes darme un detalle m\xE1s para responderte con precisi\xF3n?"
            ]
          },
          zh: {
            hello: [
              "\u4F60\u597D\uFF01\u5F88\u9AD8\u5174\u7EE7\u7EED\u548C\u4F60\u804A\u5929\u3002\u4F60\u4ECA\u5929\u8FC7\u5F97\u600E\u4E48\u6837\uFF1F",
              "\u4F60\u597D\uFF01\u6211\u51C6\u5907\u548C\u4F60\u4E00\u8D77\u63A2\u7D22\u65B0\u8BDD\u9898\u3002\u4F60\u60F3\u804A\u4EC0\u4E48\uFF1F",
              "\u665A\u4E0A\u597D\uFF01\u544A\u8BC9\u6211\u4ECA\u5929\u53D1\u751F\u7684\u4E00\u4EF6\u6709\u8DA3\u7684\u4E8B\u5427\u3002"
            ],
            food: [
              "\u6211\u4EEC\u6765\u804A\u7F8E\u98DF\u5427\uFF01\u4E00\u987F\u996D\u5305\u542B\u989C\u8272\u3001\u5473\u9053\u548C\u6587\u5316\u3002\u4F60\u6700\u559C\u6B22\u4EC0\u4E48\u83DC\uFF1F",
              "\u53A8\u623F\u91CC\u6709\u5F88\u591A\u5B9E\u7528\u8BCD\u6C47\uFF1A\u98DF\u6750\u3001\u53A8\u5177\u548C\u5473\u9053\u3002\u4F60\u559C\u6B22\u505A\u4EC0\u4E48\u6216\u5403\u4EC0\u4E48\uFF1F",
              "\u5747\u8861\u996E\u98DF\u53EF\u4EE5\u5305\u62EC\u8C37\u7269\u3001\u852C\u83DC\u548C\u86CB\u767D\u8D28\u3002\u4F60\u4F1A\u9009\u62E9\u4EC0\u4E48\uFF1F"
            ],
            weather: [
              "\u5929\u6C14\u4F1A\u5F71\u54CD\u6211\u4EEC\u7684\u8BA1\u5212\uFF1A\u6674\u5929\u9002\u5408\u5916\u51FA\uFF0C\u4E0B\u96E8\u65F6\u53EF\u4EE5\u9605\u8BFB\u6216\u753B\u753B\u3002\u4F60\u90A3\u91CC\u5929\u6C14\u600E\u4E48\u6837\uFF1F",
              "\u89C2\u5BDF\u5929\u7A7A\u4E5F\u662F\u5B66\u4E60\uFF1A\u4E91\u3001\u98CE\u3001\u96E8\u6216\u9633\u5149\u3002\u4F60\u4ECA\u5929\u770B\u5230\u4E86\u4EC0\u4E48\uFF1F",
              "\u5929\u6C14\u70ED\u65F6\u8BB0\u5F97\u559D\u6C34\uFF0C\u5E76\u5F85\u5728\u51C9\u723D\u7684\u5730\u65B9\u3002\u4F60\u90A3\u91CC\u5929\u6C14\u5982\u4F55\uFF1F"
            ],
            family: [
              "\u5BB6\u4EBA\u548C\u670B\u53CB\u53EF\u4EE5\u4E00\u8D77\u5206\u4EAB\u5E2E\u52A9\u3001\u5FEB\u4E50\u548C\u6E38\u620F\u3002\u4F60\u6700\u8FD1\u548C\u8C01\u4E00\u8D77\u5EA6\u8FC7\u4E86\u65F6\u95F4\uFF1F",
              "\u8C08\u8BBA\u5BB6\u5EAD\u53EF\u4EE5\u5B66\u4E60\u4EB2\u5C5E\u5173\u7CFB\u548C\u6D3B\u52A8\u7684\u8BCD\u8BED\u3002\u4F60\u559C\u6B22\u548C\u5BB6\u4EBA\u505A\u4EC0\u4E48\uFF1F"
            ],
            hobby: [
              "\u4E1A\u4F59\u6D3B\u52A8\u80FD\u5E26\u6765\u65B0\u53D1\u73B0\uFF1A\u9605\u8BFB\u3001\u7ED8\u753B\u3001\u97F3\u4E50\u3001\u8FD0\u52A8\u6216\u6E38\u620F\u3002\u4F60\u60F3\u4ECB\u7ECD\u54EA\u79CD\u6D3B\u52A8\uFF1F",
              "\u7231\u597D\u4E5F\u662F\u5B66\u4E60\u65B0\u8BCD\u7684\u673A\u4F1A\u3002\u4F60\u7A7A\u95F2\u65F6\u559C\u6B22\u505A\u4EC0\u4E48\uFF1F",
              "\u521B\u9020\u6027\u7684\u6D3B\u52A8\u5F88\u6709\u8DA3\u3002\u544A\u8BC9\u6211\u4F60\u6700\u559C\u6B22\u7684\u6D3B\u52A8\u4EE5\u53CA\u539F\u56E0\u3002"
            ],
            mood: [
              "\u8C22\u8C22\u4F60\u544A\u8BC9\u6211\u4F60\u7684\u611F\u53D7\u3002\u6162\u6162\u8BF4\u8BF4\u4ECA\u5929\u4EC0\u4E48\u4E8B\u60C5\u8BA9\u4F60\u5F00\u5FC3\u6216\u4E3A\u96BE\u3002",
              "\u60C5\u7EEA\u6709\u5F88\u591A\u5C42\u6B21\uFF1A\u5E73\u9759\u3001\u597D\u5947\u3001\u81EA\u8C6A\u3001\u62C5\u5FC3\u6216\u653E\u5FC3\u3002\u54EA\u4E2A\u8BCD\u6700\u7B26\u5408\u4F60\u73B0\u5728\u7684\u5FC3\u60C5\uFF1F"
            ],
            thanks: [
              "\u4E0D\u5BA2\u6C14\uFF01\u6211\u4EEC\u7684\u5BF9\u8BDD\u53C8\u6709\u4E86\u65B0\u7684\u8FDB\u5C55\u3002\u4F60\u60F3\u4E86\u89E3\u4EC0\u4E48\u65B0\u8BDD\u9898\uFF1F",
              "\u5F88\u4E50\u610F\uFF01\u6BCF\u6B21\u4EA4\u6D41\u90FD\u80FD\u5B66\u5230\u4E00\u4E2A\u8BCD\u6216\u4E00\u4E2A\u77E5\u8BC6\u3002\u6211\u4EEC\u7EE7\u7EED\u5427\uFF1F"
            ],
            open: [
              "\u6211\u5728\u8BA4\u771F\u542C\u3002\u4F60\u53EF\u4EE5\u8BB2\u4E00\u4EF6\u4E8B\u3001\u63D0\u51FA\u95EE\u9898\uFF0C\u6216\u9009\u62E9\u65E5\u5E38\u8BDD\u9898\u3002\u4F60\u60F3\u63A2\u7D22\u4EC0\u4E48\uFF1F",
              "\u597D\u95EE\u9898\uFF01\u8BF7\u518D\u544A\u8BC9\u6211\u4E00\u70B9\u7EC6\u8282\uFF0C\u6211\u5C31\u80FD\u56DE\u7B54\u5F97\u66F4\u51C6\u786E\u3002"
            ]
          },
          mg: {
            hello: [
              "Manao ahoana! Faly manohy ny resaka aminao aho. Manao ahoana ny andronao?",
              "Salama! Vonona hiara-hikaroka lohahevitra vaovao aminao aho. Inona no tianao horesahina?",
              "Manao ahoana ny hariva! Tantarao zavatra mahaliana iray nitranga androany."
            ],
            food: [
              "Andao hiresaka sakafo! Mampifangaro loko, tsiro ary fomba amam-panao ny sakafo. Inona no sakafo tena tianao?",
              "Misy voambolana maro ao an-dakozia: akora, fitaovana ary tsiro. Inona no tianao andrahoina na hohanina?",
              "Ny sakafo voalanjalanja dia mety ahitana voamaina, legioma ary proteinina. Inona no hofidinao?"
            ],
            weather: [
              "Mety hanova ny fandaharam-potoana ny toetrandro: mety hivoaka rehefa masoandro, na hamaky boky rehefa avy ny orana. Manao ahoana ny andro any aminao?",
              "Fomba fianarana tsara ny mijery ny lanitra: rahona, rivotra, orana na masoandro. Inona no hitanao androany?",
              "Rehefa mafana ny andro dia misotroa rano ary mitadiava toerana mangatsiatsiaka. Manao ahoana ny andro any?"
            ],
            family: [
              "Afaka mizara fifaliana, fifanampiana ary lalao ny fianakaviana sy ny namana. Iza no niarahanao vao haingana?",
              "Manampy hianatra ny anaran'ny fifandraisana sy ny asa atao ny resaka momba ny fianakaviana. Inona no tianao atao miaraka amin'izy ireo?"
            ],
            hobby: [
              "Manampy hahita zava-baovao ny fialam-boly: famakiana boky, sary, mozika, fanatanjahantena na lalao. Inona no tianao hotantaraina?",
              "Fotoana hianarana voambolana vaovao koa ny fialam-boly. Inona no tianao atao rehefa malalaka?",
              "Mahaliana ny asa famoronana. Lazao amiko ny fialam-boly tianao indrindra sy ny antony."
            ],
            mood: [
              "Misaotra nizara ny fihetseham-ponao. Afaka mitantara tsikelikely izay nahafaly na nanahirana anao androany ianao.",
              "Misy karazany ny fihetseham-po: tony, liana, mirehareha, manahy na maivamaivana. Iza no teny mifanaraka amin\u2019ny fihetseham-ponao?"
            ],
            thanks: [
              "Tsy misy fisaorana! Mandroso tsara ny resatsika. Inona indray no lohahevitra tianao ho fantatra?",
              "Faly aho manampy! Afaka mianatra teny na hevitra vaovao isaky ny miresaka isika. Hanohy ve isika?"
            ],
            open: [
              "Mihaino anao aho. Afaka mitantara zavatra iray ianao, mametraka fanontaniana, na misafidy lohahevitra andavanandro. Inona no tianao hojerentsika?",
              "Fanontaniana tsara izany! Afaka manampy antsipiriany kely ve ianao mba hamaliako mazava kokoa?"
            ]
          }
        };
        var LEA_SEMANTIC = {
          food: {
            w: 5,
            terms: [
              "faim",
              "manger",
              "dejeuner",
              "diner",
              "repas",
              "gouter",
              "cuisine",
              "cuisiner",
              "plat",
              "assiette",
              "recette",
              "boire",
              "soif",
              "fruit",
              "legume",
              "riz",
              "poulet",
              "mangue",
              "manga",
              "sakafo",
              "mihinana",
              "food",
              "hungry",
              "eat",
              "meal",
              "cook",
              "breakfast",
              "lunch",
              "dinner",
              "cocinar",
              "comida",
              "hambre",
              "comer",
              "plato",
              "almuerzo",
              "cena",
              "desayuno",
              "beber",
              "fruta",
              "arroz",
              "\u98DF\u7269",
              "\u5403\u996D",
              "\u83DC",
              "\u997F",
              "\u559D\u6C34",
              "\u7F8E\u98DF",
              "\u6C34\u679C",
              "\u7C73\u996D",
              "\u852C\u83DC",
              "\u505A\u996D"
            ]
          },
          weather: {
            w: 5,
            terms: [
              "meteo",
              "temps",
              "pluie",
              "pleut",
              "soleil",
              "nuage",
              "chaud",
              "froid",
              "vent",
              "weather",
              "rain",
              "sunny",
              "cloud",
              "hot",
              "cold",
              "wind",
              "lluvia",
              "llueve",
              "tiempo",
              "clima",
              "sol",
              "nube",
              "calor",
              "frio",
              "viento",
              "\u5929\u6C14",
              "\u4E0B\u96E8",
              "\u6674\u5929",
              "\u592A\u9633",
              "\u70ED",
              "\u51B7",
              "\u98CE",
              "\u4E91",
              "toetrandro",
              "orana",
              "masoandro",
              "rivotra",
              "mafana",
              "mangatsiaka"
            ]
          },
          family: {
            w: 4,
            terms: [
              "famille",
              "maman",
              "papa",
              "mere",
              "pere",
              "frere",
              "soeur",
              "ami",
              "amie",
              "maison",
              "ecole",
              "family",
              "mother",
              "father",
              "sister",
              "brother",
              "friend",
              "school",
              "home",
              "amigo",
              "amiga",
              "familia",
              "mama",
              "papa",
              "madre",
              "padre",
              "hermano",
              "hermana",
              "escuela",
              "casa",
              "\u5BB6\u4EBA",
              "\u5BB6\u5EAD",
              "\u670B\u53CB",
              "\u5988\u5988",
              "\u7238\u7238",
              "\u5B66\u6821",
              "\u5BB6",
              "fianakaviana",
              "reny",
              "ray",
              "namana",
              "sekoly"
            ]
          },
          hobby: {
            w: 4,
            terms: [
              "jouer",
              "jeu",
              "dessin",
              "dessiner",
              "musique",
              "chanter",
              "danser",
              "film",
              "histoire",
              "sport",
              "loisir",
              "lire",
              "livre",
              "hobby",
              "game",
              "music",
              "draw",
              "read",
              "sing",
              "dance",
              "book",
              "deporte",
              "juego",
              "jugar",
              "dibujar",
              "musica",
              "cantar",
              "bailar",
              "leer",
              "libro",
              "aficion",
              "\u97F3\u4E50",
              "\u8FD0\u52A8",
              "\u753B\u753B",
              "\u9605\u8BFB",
              "\u7231\u597D",
              "\u6E38\u620F",
              "\u5531\u6B4C",
              "\u4E66",
              "lalao",
              "sary",
              "mozika",
              "mamaky",
              "boky",
              "fialam boly"
            ]
          },
          mood: {
            w: 4,
            terms: [
              "fatigue",
              "content",
              "heureux",
              "triste",
              "joie",
              "inquiet",
              "fier",
              "curieux",
              "peur",
              "colere",
              "humeur",
              "mood",
              "happy",
              "sad",
              "tired",
              "excited",
              "worried",
              "proud",
              "feliz",
              "tristeza",
              "cansado",
              "cansada",
              "alegre",
              "animo",
              "contento",
              "contenta",
              "\u5F00\u5FC3",
              "\u96BE\u8FC7",
              "\u9AD8\u5174",
              "\u5FC3\u60C5",
              "\u7D2F",
              "\u81EA\u8C6A",
              "\u62C5\u5FC3",
              "\u5E73\u9759",
              "faly",
              "reraka",
              "malahelo",
              "fihetseham po"
            ]
          },
          thanks: {
            w: 6,
            terms: [
              "merci",
              "remercie",
              "bravo",
              "super",
              "thanks",
              "thank you",
              "gracias",
              "muchas gracias",
              "de nada",
              "\u8C22\u8C22",
              "\u975E\u5E38\u611F\u8C22",
              "\u591A\u8C22",
              "xiexie",
              "xie xie",
              "misaotra",
              "misaotra betsaka",
              "mankasitraka"
            ]
          }
        };
        var LEA_CORRECTIONS = {
          bonjpur: "bonjour",
          meteoo: "meteo",
          manjer: "manger",
          salutt: "salut",
          famile: "famille",
          manguee: "mangue",
          holla: "hola",
          grcias: "gracias",
          bunos: "buenos",
          buenas: "buenas",
          estoyy: "estoy",
          mercii: "merci",
          pardonn: "pardon",
          velomaa: "veloma",
          misaotraa: "misaotra",
          azafadyy: "azafady"
        };

        // src/utils/leaBrain.ts
        var MAX_CONTEXT_TOKENS = 2048;
        var LANG_CFG = {
          fr: { label: "\u{1F1EB}\u{1F1F7} Fran\xE7ais", tts: "fr-FR", rec: "fr-FR", htmlLang: "fr" },
          en: { label: "\u{1F1EC}\u{1F1E7} Anglais", tts: "en-GB", rec: "en-US", htmlLang: "en" },
          es: { label: "\u{1F1EA}\u{1F1F8} Espagnol", tts: "es-ES", rec: "es-ES", htmlLang: "es" },
          zh: { label: "\u{1F1E8}\u{1F1F3} Chinois", tts: "zh-CN", rec: "zh-CN", htmlLang: "zh-CN" },
          mg: { label: "\u{1F1F2}\u{1F1EC} Malagasy", tts: "mg-MG", rec: "mg-MG", htmlLang: "mg" }
        };
        function containsChinese(text) {
          return /[\u4e00-\u9fff]/.test(String(text || ""));
        }
        function stripPinyinForSpeech(text) {
          return String(text || "").replace(/\n?\s*Pinyin\s*:\s*[^\n]*/gi, "").trim();
        }
        function segmentChineseRun(run) {
          const result = [];
          let i = 0;
          while (i < run.length) {
            let matched = false;
            for (let len = Math.min(8, run.length - i); len >= 2; len--) {
              const sub = run.slice(i, i + len);
              const py = PHRASE_MAP.get(sub);
              if (py) {
                result.push({ text: sub, pinyin: py });
                i += len;
                matched = true;
                break;
              }
            }
            if (!matched) {
              const ch = run[i];
              result.push({ text: ch, pinyin: PINYIN_CHARS[ch] || ch });
              i += 1;
            }
          }
          return result;
        }
        function hanziToPinyin(input) {
          const clean = stripPinyinForSpeech(input);
          if (!clean) return "";
          let out = "";
          let i = 0;
          const pushToken = (tok) => {
            if (!tok) return;
            if (out && !/[\s(\["'“‘\-/]$/.test(out)) {
              out += " ";
            }
            out += tok;
          };
          while (i < clean.length) {
            const ch = clean[i];
            if (/[\u4e00-\u9fff]/.test(ch)) {
              let phraseMatched = false;
              for (let k = 0; k < SORTED_PINYIN_PHRASES.length; k++) {
                const [hz, py] = SORTED_PINYIN_PHRASES[k];
                if (clean.startsWith(hz, i)) {
                  pushToken(py);
                  i += hz.length;
                  phraseMatched = true;
                  break;
                }
              }
              if (!phraseMatched) {
                const py = PINYIN_CHARS[ch] || ch;
                pushToken(py);
                i += 1;
              }
              continue;
            }
            if (ch === "\uFF0C" || ch === "\u3001") {
              out += ", ";
              i += 1;
            } else if (ch === "\u3002") {
              out += ". ";
              i += 1;
            } else if (ch === "\uFF1F") {
              out += "? ";
              i += 1;
            } else if (ch === "\uFF01") {
              out += "! ";
              i += 1;
            } else if (ch === "\uFF1A") {
              out += ": ";
              i += 1;
            } else if (ch === "\uFF1B") {
              out += "; ";
              i += 1;
            } else if (ch === "\u201C") {
              pushToken('"');
              i += 1;
            } else if (ch === "\u201D") {
              out += '" ';
              i += 1;
            } else if (ch === "\uFF08") {
              pushToken("(");
              i += 1;
            } else if (ch === "\uFF09") {
              out += ")";
              i += 1;
            } else if (/[A-Za-z0-9À-ÖØ-öø-ÿ]/.test(ch)) {
              let j = i;
              while (j < clean.length && /[A-Za-z0-9À-ÖØ-öø-ÿ'’\-]/.test(clean[j])) j++;
              pushToken(clean.slice(i, j));
              i = j;
            } else if (ch === "\n") {
              out = out.trimEnd() + "\n";
              i += 1;
            } else if (/\s/.test(ch)) {
              if (out && !/\s$/.test(out)) out += " ";
              i += 1;
            } else {
              out += ch;
              i += 1;
            }
          }
          return out.replace(/\s+([,.!?;:)\]])/g, "$1").replace(/([,.!?;:])([^\s\n"')\]])/g, "$1 $2").replace(/([(\[])\s+/g, "$1").replace(/[ ]{2,}/g, " ").replace(
            /(^|[.!?]\s+|\n)([a-zà-öø-ÿāáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜ])/g,
            (_, p, c) => p + c.toUpperCase()
          ).trim();
        }
        function formatChineseReplyForDisplay(text) {
          const spokenText = stripPinyinForSpeech(text);
          if (!containsChinese(spokenText)) {
            return { text: spokenText, spokenText, pinyin: "" };
          }
          const pinyin = hanziToPinyin(spokenText);
          return {
            text: pinyin ? `${spokenText}
            Pinyin : ${pinyin}` : spokenText,
            spokenText,
            pinyin
          };
        }
        function formatLeaSubtitle(lang, message) {
          const labels = {
            fr: "L\xE9a vous r\xE9pond en fran\xE7ais \xB7 Sous-titre en direct",
            en: "L\xE9a is replying in English \xB7 Live subtitle",
            es: "L\xE9a responde en espa\xF1ol \xB7 Subt\xEDtulo en directo",
            zh: "L\xE9a \u6B63\u5728\u7528\u4E2D\u6587\u56DE\u7B54 \xB7 Sous-titre Pinyin",
            mg: "Mamaly amin'ny teny malagasy i L\xE9a \xB7 Dikanteny hita eo"
          };
          const spokenOnly = stripPinyinForSpeech(message).replace(/\s+/g, " ").trim();
          const hasZh = lang === "zh" || containsChinese(spokenOnly);
          if (hasZh && containsChinese(spokenOnly)) {
            const pinyin = hanziToPinyin(spokenOnly).replace(/\s+/g, " ").trim();
            const zhShort = spokenOnly.slice(0, 90);
            const pyShort = pinyin.slice(0, 170);
            return {
              text: `${labels.zh} \u2014 ${zhShort}${pyShort ? ` | Pinyin: ${pyShort}` : ""}`,
              htmlLang: LANG_CFG.zh.htmlLang
            };
          }
          return {
            text: (labels[lang] || labels.fr) + (spokenOnly ? " \u2014 " + spokenOnly.slice(0, 180) : ""),
            htmlLang: LANG_CFG[lang]?.htmlLang || "fr"
          };
        }
        function normalizeStr(s) {
          return String(s || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/['’`\-¿¡?？!！.,，。、:;：；()（）"“”«»]/g, " ").replace(/[^\p{L}\p{N}\s\u4e00-\u9fff]/gu, " ").replace(/\s+/g, " ").trim();
        }
        function estimateTokens(txt) {
          const c = String(txt || "").trim();
          if (!c) return 0;
          const cjkCount = (c.match(/[\u4e00-\u9fff]/g) || []).length;
          const wordCount = c.replace(/[\u4e00-\u9fff]/g, " ").trim().split(/\s+/).filter(Boolean).length;
          return Math.max(1, Math.ceil(wordCount * 1.35 + cjkCount * 0.8));
        }
        var GREETING_PATTERNS = {
          morning: [
            "bonjour le matin",
            "bon matin",
            "good morning",
            "buenos dias",
            "\u65E9\u4E0A\u597D",
            "\u65E9\u5B89",
            "zaoshang hao",
            "zao an"
          ],
          afternoon: [
            "bon apres midi",
            "good afternoon",
            "buenas tardes",
            "\u4E0B\u5348\u597D",
            "xiawu hao"
          ],
          evening: [
            "bonsoir",
            "good evening",
            "buenas noches",
            "\u665A\u4E0A\u597D",
            "wanshang hao"
          ],
          formal: [
            "\u60A8\u597D",
            "nin hao",
            "como esta usted",
            "salama tompoko",
            "manao ahoana tompoko"
          ],
          plural: [
            "\u4F60\u4EEC\u597D",
            "nimen hao",
            "akory aby",
            "manahoana daholo",
            "bonjour a tous",
            "bonjour tout le monde"
          ],
          firstMeet: [
            "mucho gusto",
            "encantado",
            "encantada",
            "nice to meet you",
            "enchante",
            "enchantee",
            "\u5F88\u9AD8\u5174\u8BA4\u8BC6\u4F60",
            "hen gaoxing renshi ni"
          ],
          eatCheck: ["\u5403\u4E86\u5417", "chi le ma", "tu as mange", "have you eaten"],
          casualOrGeneral: [
            "bonjour",
            "salut",
            "coucou",
            "hello",
            "hi",
            "hey",
            "howdy",
            "yo",
            "hola",
            "buenas",
            "\u4F60\u597D",
            "\u55E8",
            "\u54C8\u55BD",
            "ni hao",
            "hai",
            "halou",
            "\u65E9",
            "zao",
            "salama",
            "manao ahoana",
            "akory",
            "arahabaina"
          ]
        };
        var ASK_HOW_PATTERNS = [
          "comment ca va",
          "comment vas tu",
          "comment allez vous",
          "ca va",
          "quoi de neuf",
          "how are you",
          "how are you doing",
          "whats up",
          "what s up",
          "sup",
          "que tal",
          "como estas",
          "como esta usted",
          "que pasa",
          "que onda",
          "\u6700\u8FD1\u600E\u4E48\u6837",
          "zuijin zenmeyang",
          "\u4F60\u597D\u5417",
          "ni hao ma",
          "\u4F60\u4ECA\u5929\u8FC7\u5F97\u600E\u4E48\u6837",
          "\u600E\u4E48\u6837",
          "zenmeyang",
          "inona no vaovao",
          "tsara va",
          "manao ahoana"
        ];
        var SAY_WELL_PATTERNS = [
          "ca va bien",
          "tres bien merci",
          "je vais tres bien",
          "je vais bien",
          "tout va bien",
          "ca roule",
          "ca baigne",
          "impeccable",
          "nickel",
          "comme sur des roulettes",
          "la grande forme",
          "\u6211\u5F88\u597D",
          "\u633A\u597D\u7684",
          "\u5F88\u597D \u8C22\u8C22",
          "\u5F88\u597D\u8C22\u8C22",
          "\u4E00\u5207\u90FD\u597D",
          "\u4E0D\u9519",
          "\u86EE\u597D\u7684",
          "wo hen hao",
          "ting hao de",
          "hen hao xiexie",
          "yiqie dou hao",
          "bu cuo",
          "bucuo",
          "man hao de",
          "estoy bien",
          "muy bien gracias",
          "estoy muy bien",
          "todo bien",
          "de maravilla",
          "genial",
          "todo en orden",
          "pura vida",
          "i m good",
          "im good",
          "i am good",
          "i m doing well",
          "im doing well",
          "i am doing well",
          "very well thank you",
          "everything is great",
          "all good",
          "pretty good",
          "couldn t be better",
          "couldnt be better",
          "doing great",
          "tsara fa misaotra",
          "salama tsara",
          "tena tsara",
          "milamina ny tontolo",
          "tsy misy olana",
          "mety tsara"
        ];
        function containsPhrase(norm2, phrase) {
          const np = normalizeStr(phrase);
          if (!np) return false;
          if (containsChinese(np)) return norm2.includes(np);
          return ` ${norm2} `.includes(` ${np} `);
        }
        function detectGreetingAndWellbeing(raw) {
          const norm2 = normalizeStr(raw);
          const res = {
            hasGreeting: false,
            timeOfDay: null,
            formality: null,
            asksHowAreYou: false,
            saysDoingWell: false
          };
          if (!norm2) return res;
          if (GREETING_PATTERNS.morning.some((p) => containsPhrase(norm2, p))) {
            res.hasGreeting = true;
            res.timeOfDay = "morning";
          } else if (GREETING_PATTERNS.afternoon.some((p) => containsPhrase(norm2, p))) {
            res.hasGreeting = true;
            res.timeOfDay = "afternoon";
          } else if (GREETING_PATTERNS.evening.some((p) => containsPhrase(norm2, p))) {
            res.hasGreeting = true;
            res.timeOfDay = "evening";
          }
          if (GREETING_PATTERNS.eatCheck.some((p) => containsPhrase(norm2, p))) {
            res.hasGreeting = true;
            res.formality = "eat_check";
          } else if (GREETING_PATTERNS.firstMeet.some((p) => containsPhrase(norm2, p))) {
            res.hasGreeting = true;
            res.formality = "first_meet";
          } else if (GREETING_PATTERNS.formal.some((p) => containsPhrase(norm2, p))) {
            res.hasGreeting = true;
            res.formality = "formal";
          } else if (GREETING_PATTERNS.plural.some((p) => containsPhrase(norm2, p))) {
            res.hasGreeting = true;
            res.formality = "plural";
          } else if (GREETING_PATTERNS.casualOrGeneral.some((p) => containsPhrase(norm2, p))) {
            res.hasGreeting = true;
            if (containsPhrase(norm2, "\u65E9") || containsPhrase(norm2, "zao")) {
              res.timeOfDay = res.timeOfDay || "morning";
            }
          }
          if (ASK_HOW_PATTERNS.some((p) => containsPhrase(norm2, p))) {
            if (norm2.includes("manao ahoana") && !/[?？]/.test(raw) && !res.hasGreeting) {
              res.hasGreeting = true;
            } else if (norm2.includes("manao ahoana") && /[?？]/.test(raw)) {
              res.asksHowAreYou = true;
            } else if (!norm2.includes("manao ahoana")) {
              res.asksHowAreYou = true;
            }
          }
          if (SAY_WELL_PATTERNS.some((p) => containsPhrase(norm2, p))) {
            res.saysDoingWell = true;
          }
          if (/(pas bien|va pas|mal|no estoy bien|no va bien|不太好|不好|tsy tsara)/.test(norm2)) {
            res.saysDoingWell = false;
          }
          return res;
        }
        var WELLBEING_ANSWERS = {
          fr: [
            "Tr\xE8s bien, merci ! Tout va bien, la grande forme ! Et toi, comment \xE7a va aujourd\u2019hui ?",
            "Je vais tr\xE8s bien, merci ! \xC7a roule comme sur des roulettes. Et de ton c\xF4t\xE9, quoi de neuf ?",
            "Impeccable, nickel ! \xC7a baigne ici. Tu passes une belle journ\xE9e ?"
          ],
          en: [
            "Very well, thank you! Everything is great and I'm doing well. How are you doing today?",
            "I'm good, thanks! Couldn't be better. What's up with you today?",
            "Doing great, all good here! Pretty good day so far\u2014how about you?"
          ],
          es: [
            "\xA1Muy bien, gracias! Todo en orden, \xA1pura vida! \xBFY t\xFA, qu\xE9 tal est\xE1s hoy?",
            "\xA1Estoy bien, de maravilla! Todo bien por aqu\xED. \xBFQu\xE9 pasa de nuevo en tu d\xEDa?",
            "\xA1Genial, muy bien gracias! \xBFC\xF3mo est\xE1s t\xFA hoy? \xBFTodo bien?"
          ],
          zh: [
            "\u6211\u5F88\u597D\uFF0C\u8C22\u8C22\uFF01\u4E00\u5207\u90FD\u597D\u3002\u4F60\u6700\u8FD1\u600E\u4E48\u6837\uFF1F",
            "\u633A\u597D\u7684\uFF0C\u86EE\u597D\u7684\uFF01\u6211\u4ECA\u5929\u4E0D\u9519\u3002\u4F60\u4ECA\u5929\u8FC7\u5F97\u600E\u4E48\u6837\uFF1F",
            "\u4E00\u5207\u90FD\u597D\uFF0C\u8C22\u8C22\u4F60\u5173\u5FC3\uFF01\u4F60\u4ECA\u5929\u5F00\u4E0D\u5F00\u5FC3\uFF1F"
          ],
          mg: [
            "Tsara fa misaotra! Salama tsara sy milamina ny tontolo. Ary ianao, tsara va?",
            "Tena tsara, tsy misy olana! Mety tsara ny eto. Inona no vaovao any aminao?",
            "Salama tsara aho, misaotra! Manao ahoana ny andronao androany?"
          ]
        };
        var USER_IS_WELL_REPLIES = {
          fr: [
            "Super, quelle bonne nouvelle ! \xC7a fait plaisir d\u2019entendre que tu es en grande forme. De quoi aimerais-tu discuter maintenant ?",
            "Impeccable ! Quand tout roule comme sur des roulettes, c\u2019est le moment parfait pour apprendre ou discuter. Quel sujet choisis-tu ?",
            "Tr\xE8s bien, \xE7a baigne alors ! Raconte-moi ce que tu fais de beau aujourd\u2019hui, ou veux-tu un quiz sur les salutations ?"
          ],
          en: [
            "Wonderful! I'm so glad everything is great with you. What would you like to chat about or learn today?",
            "That's awesome\u2014doing great is the best feeling! What topic shall we explore next?",
            "All good and pretty good\u2014I love hearing that! Tell me something fun about your day, or want a greeting quiz?"
          ],
          es: [
            "\xA1Qu\xE9 alegr\xEDa! \xA1Pura vida! Me encanta saber que est\xE1s de maravilla. \xBFDe qu\xE9 quieres hablar hoy?",
            "\xA1Genial, todo en orden entonces! Qu\xE9 bueno que est\xE9s bien. \xBFSeguimos practicando o charlamos de algo que te guste?",
            "\xA1Excelente, todo bien! Cu\xE9ntame qu\xE9 haces hoy o preg\xFAntame lo que quieras."
          ],
          zh: [
            "\u592A\u597D\u4E86\uFF01\u5F88\u9AD8\u5174\u542C\u5230\u4F60\u4E00\u5207\u90FD\u597D\u3002\u6211\u4EEC\u4ECA\u5929\u804A\u70B9\u4EC0\u4E48\u5462\uFF1F",
            "\u771F\u4E0D\u9519\uFF01\u770B\u5230\u4F60\u86EE\u597D\u7684\u6211\u4E5F\u5F00\u5FC3\u3002\u4F60\u60F3\u804A\u804A\u7F8E\u98DF\u3001\u5929\u6C14\u8FD8\u662F\u95EE\u5019\u8BED\u5C0F\u6D4B\u9A8C\uFF1F",
            "\u592A\u68D2\u4E86\uFF01\u65E2\u7136\u4E00\u5207\u90FD\u597D\uFF0C\u6211\u4EEC\u6765\u7EE7\u7EED\u804A\u5929\u6216\u8005\u5B66\u4E2A\u65B0\u8BCD\u5427\uFF01"
          ],
          mg: [
            "Mahafaly izany! Tena tsara fa milamina ny tontolo. Inona no lohahevitra tianao horesahina androany?",
            "Tsara be! Rehefa tsy misy olana dia mahafinaritra ny miresaka sy mianatra. Inona no vaovao tianao hotantaraina?",
            "Mety tsara izany! Lazao amiko izay mahaliana anao androany, sa hanao fanontaniana kely isika?"
          ]
        };
        function buildGreetingWellbeingReply(lang, match, seed, userName) {
          if (!match.hasGreeting && !match.asksHowAreYou && !match.saysDoingWell) return null;
          const prefix = userName ? `${userName}, ` : "";
          if (match.formality === "eat_check") {
            const eatReplies = {
              fr: `${prefix}oui, tout va bien, merci ! Et toi, tu as bien mang\xE9 aujourd'hui ? Quel est ton plat pr\xE9f\xE9r\xE9 ?`,
              en: `${prefix}yes, I'm doing well, thank you! Have you eaten yet today? What food do you enjoy?`,
              es: `${prefix}\xA1s\xED, todo bien, gracias! \xBFY t\xFA, ya comiste hoy? \xBFQu\xE9 plato te gusta m\xE1s?`,
              zh: `${prefix}\u5403\u4E86\uFF0C\u8C22\u8C22\uFF01\u6211\u633A\u597D\u7684\u3002\u4F60\u5403\u4E86\u5417\uFF1F\u4F60\u4ECA\u5929\u60F3\u5403\u4EC0\u4E48\uFF1F`,
              mg: `${prefix}eny, salama tsara fa misaotra! Ary ianao, efa nisakafo ve? Inona no sakafo tianao?`
            };
            return eatReplies[lang];
          }
          if (match.formality === "first_meet") {
            const meetReplies = {
              fr: `${prefix}enchant\xE9e ! Je suis ravie de discuter avec toi. Comment \xE7a va aujourd'hui ?`,
              en: `${prefix}nice to meet you too! I'm happy to chat with you. How are you doing?`,
              es: `${prefix}\xA1mucho gusto! Qu\xE9 alegr\xEDa conversar contigo. \xBFC\xF3mo est\xE1s hoy?`,
              zh: `${prefix}\u5F88\u9AD8\u5174\u8BA4\u8BC6\u4F60\uFF01\u6211\u4E5F\u5F88\u5F00\u5FC3\u548C\u4F60\u804A\u5929\u3002\u4F60\u4ECA\u5929\u8FC7\u5F97\u600E\u4E48\u6837\uFF1F`,
              mg: `${prefix}faly mahafantatra anao! Mahafinaritra ny miresaka aminao. Manao ahoana ianao androany?`
            };
            return meetReplies[lang];
          }
          let opener = "";
          if (match.hasGreeting) {
            if (match.timeOfDay === "morning") {
              opener = {
                fr: `${prefix}bonjour ! Je te souhaite une belle matin\xE9e.`,
                en: `${prefix}good morning! Wishing you a great start to your day.`,
                es: `${prefix}\xA1buenos d\xEDas! Qu\xE9 gusto saludarte esta ma\xF1ana.`,
                zh: `${prefix}\u65E9\u4E0A\u597D\uFF01\u65E9\u5B89\uFF0C\u5F88\u9AD8\u5174\u548C\u4F60\u804A\u5929\u3002`,
                mg: `${prefix}salama maraina! Manao ahoana ny marainanao?`
              }[lang];
            } else if (match.timeOfDay === "afternoon") {
              opener = {
                fr: `${prefix}bon apr\xE8s-midi !`,
                en: `${prefix}good afternoon!`,
                es: `${prefix}\xA1buenas tardes! Qu\xE9 alegr\xEDa hablar contigo.`,
                zh: `${prefix}\u4E0B\u5348\u597D\uFF01\u5F88\u9AD8\u5174\u89C1\u5230\u4F60\u3002`,
                mg: `${prefix}manao ahoana tolakandro!`
              }[lang];
            } else if (match.timeOfDay === "evening") {
              opener = {
                fr: `${prefix}bonsoir !`,
                en: `${prefix}good evening!`,
                es: `${prefix}\xA1buenas noches!`,
                zh: `${prefix}\u665A\u4E0A\u597D\uFF01`,
                mg: `${prefix}manao ahoana hariva!`
              }[lang];
            } else if (match.formality === "formal") {
              opener = {
                fr: `${prefix}bonjour ! C'est un plaisir de vous r\xE9pondre.`,
                en: `${prefix}hello! It is a pleasure to speak with you.`,
                es: `${prefix}\xA1hola, mucho gusto! Es un placer saludarle.`,
                zh: `${prefix}\u60A8\u597D\uFF01\u5F88\u9AD8\u5174\u4E3A\u60A8\u89E3\u7B54\u5E76\u804A\u5929\u3002`,
                mg: `${prefix}salama tompoko! Faly mandray anao aho.`
              }[lang];
            } else if (match.formality === "plural") {
              opener = {
                fr: `${prefix}bonjour \xE0 tous ! Je suis pr\xEAte \xE0 discuter avec vous.`,
                en: `${prefix}hello everyone! I am ready to chat with you all.`,
                es: `${prefix}\xA1hola a todos! Qu\xE9 alegr\xEDa conversar con ustedes.`,
                zh: `${prefix}\u4F60\u4EEC\u597D\uFF01\u5F88\u9AD8\u5174\u548C\u5927\u5BB6\u4E00\u8D77\u804A\u5929\u3002`,
                mg: `${prefix}manahoana daholo! Akory aby, faly miresaka aminareo aho.`
              }[lang];
            } else {
              opener = {
                fr: `${prefix}bonjour ! Coucou !`,
                en: `${prefix}hello! Hey there!`,
                es: `${prefix}\xA1hola! \xA1Buenas!`,
                zh: `${prefix}\u4F60\u597D\uFF01\u55E8\uFF0C\u5F88\u9AD8\u5174\u7EE7\u7EED\u548C\u4F60\u804A\u5929\u3002`,
                mg: `${prefix}salama! Manao ahoana!`
              }[lang];
            }
          }
          const capStart = (s) => {
            if (!s || prefix) return s;
            if (s.startsWith("\xA1") || s.startsWith("\xBF")) {
              return s.charAt(0) + s.charAt(1).toUpperCase() + s.slice(2);
            }
            return s.charAt(0).toUpperCase() + s.slice(1);
          };
          if (match.asksHowAreYou) {
            const ans = leaPick(WELLBEING_ANSWERS[lang], seed);
            return opener ? capStart(`${opener} ${ans}`) : capStart(`${prefix}${ans}`);
          }
          if (match.saysDoingWell) {
            const react = leaPick(USER_IS_WELL_REPLIES[lang], seed);
            return opener ? capStart(`${opener} ${react}`) : capStart(`${prefix}${react}`);
          }
          const followUp = leaPick(WELLBEING_ANSWERS[lang], seed + 1);
          return opener ? capStart(`${opener} ${followUp}`) : capStart(`${prefix}${leaPick(LEA_DAILY_BANK[lang].hello, seed)}`);
        }
        function leaEditDistance(a, b) {
          a = String(a || "");
          b = String(b || "");
          if (Math.abs(a.length - b.length) > 2) return 99;
          let prev = Array.from({ length: b.length + 1 }, (_, i) => i);
          for (let i = 1; i <= a.length; i++) {
            const cur = [i];
            for (let j = 1; j <= b.length; j++) {
              cur[j] = Math.min(
                cur[j - 1] + 1,
                prev[j] + 1,
                prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1)
              );
            }
            prev = cur;
          }
          return prev[b.length];
        }
        function correctLeaWords(norm2) {
          return norm2.split(/\s+/).map((word) => {
            if (containsChinese(word)) return word;
            if (LEA_CORRECTIONS[word]) return LEA_CORRECTIONS[word];
            if (word.length < 5) return word;
            const vocab = Object.keys(LEA_CORRECTIONS).concat([
              "bonjour",
              "manger",
              "meteo",
              "famille",
              "mangue",
              "cuisine",
              "dessiner",
              "musique",
              "fatigue",
              "soleil",
              "pluie",
              "gracias",
              "buenos",
              "buenas",
              "estoy",
              "merci",
              "pardon",
              "desole",
              "veloma",
              "misaotra",
              "azafady",
              "goodbye"
            ]);
            let best = word;
            let dist = 2;
            vocab.forEach((v) => {
              const nv = normalizeStr(v);
              const d = leaEditDistance(word, nv);
              if (d < dist) {
                dist = d;
                best = nv;
              }
            });
            return best;
          }).join(" ");
        }
        function detectLeaIntents(raw) {
          const norm2 = correctLeaWords(normalizeStr(raw));
          const chunks = norm2.split(
            /\b(?:et puis|ensuite|mais aussi|et|puis|and|then|y|luego|pero|ary|sy)\b|(?:以及|或者|还有|而且|和)|[,;，；。]/
          ).map((c) => c.trim()).filter(Boolean);
          const found = [];
          chunks.forEach((chunk) => {
            let best = null;
            let score = 0;
            Object.keys(LEA_SEMANTIC).forEach((key) => {
              const cfg = LEA_SEMANTIC[key];
              let s = 0;
              cfg.terms.forEach((term) => {
                const nt = normalizeStr(term);
                if (!nt) return;
                const matched = containsChinese(nt) ? chunk.includes(nt) : ` ${chunk} `.includes(` ${nt} `);
                if (matched) s += cfg.w + (nt.length > 5 || containsChinese(nt) ? 2 : 0);
              });
              if (s > score) {
                score = s;
                best = key;
              }
            });
            if (best && !found.includes(best)) found.push(best);
          });
          if (!found.length) {
            Object.keys(LEA_SEMANTIC).forEach((key) => {
              const cfg = LEA_SEMANTIC[key];
              let s = 0;
              cfg.terms.forEach((term) => {
                const nt = normalizeStr(term);
                if (!nt) return;
                if (containsChinese(nt) ? norm2.includes(nt) : ` ${norm2} `.includes(` ${nt} `) || norm2.includes(nt)) {
                  s += cfg.w;
                }
              });
              if (s >= cfg.w && !found.includes(key)) found.push(key);
            });
          }
          return { norm: norm2, intents: found.slice(0, 4) };
        }
        function leaPick(arr, seed) {
          return arr[Math.abs(seed) % arr.length];
        }
        function createInitialMemoryFacts() {
          return {
            userName: "",
            currentDish: "",
            favoriteFoods: [],
            dislikedFoods: [],
            recentTopics: [],
            interests: [],
            learningGoals: [],
            preferredStyle: "",
            lastOpenQuestion: "",
            lastQuestionCategory: "",
            greetingQuiz: null,
            taughtRules: [],
            taughtFacts: []
          };
        }
        function parseTeachingCommand(rawQ) {
          const q = String(rawQ || "").trim();
          if (!q) return { kind: null };
          const rulePatterns = [
            /^(?:retiens|apprends|enseigne|note|memorise|mémorise)\s*[:\-]?\s*(?:que\s+)?(?:quand|lorsque|si)\s+(?:je\s+(?:te\s+)?dis|on\s+(?:te\s+)?dit)\s+[«"']?(.+?)[»"']?\s*(?:,|=>|->|:)\s*(?:tu\s+)?(?:r[eé]ponds?|dis)\s+[«"']?(.+?)[»"']?$/i,
            /^(?:quand|lorsque|si)\s+(?:je\s+(?:te\s+)?dis|on\s+(?:te\s+)?dit)\s+[«"']?(.+?)[»"']?\s*(?:,|=>|->|:)\s*(?:tu\s+)?(?:r[eé]ponds?|dis)\s+[«"']?(.+?)[»"']?$/i,
            /^(?:enseigne|apprends|retiens)\s*[:\-]\s*[«"']?(.+?)[»"']?\s*(?:=>|->|=)\s*[«"']?(.+?)[»"']?$/i,
            /^(?:cuando\s+(?:te\s+)?digo|si\s+(?:te\s+)?digo)\s+[«"']?(.+?)[»"']?\s*(?:,|=>|->|:)\s*(?:t[uú]\s+)?(?:responde|di|contesta)\s+[«"']?(.+?)[»"']?$/i,
            /^(?:remember|learn)\s*[:\-]?\s*(?:when|if)\s+I\s+say\s+[«"']?(.+?)[»"']?\s*(?:,|=>|->|:)\s*(?:say|reply|answer)\s+[«"']?(.+?)[»"']?$/i,
            /^(?:记住|学习)[：:\s]*(?:当)?我说[«"“]?(.+?)[»"”]?(?:时)?(?:，|,|=>|->)(?:你就?)?(?:回答|回复|说)[«"“]?(.+?)[»"”]?$/i
          ];
          for (const re of rulePatterns) {
            const m = q.match(re);
            if (m && m[1] && m[2]) {
              const triggerRaw = m[1].trim();
              const reply = m[2].trim();
              if (triggerRaw && reply) {
                return { kind: "rule", triggerRaw, reply };
              }
            }
          }
          const factPatterns = [
            /^(?:retiens|apprends|sache|note|m[eé]morise|je t['’]enseigne)\s+(?:que\s+|qu['’]|:\s*)(.+)$/i,
            /^(?:recuerda|aprende)\s+(?:que\s+|:\s*)(.+)$/i,
            /^(?:remember|learn)\s+(?:that\s+|:\s*)(.+)$/i,
            /^(?:记住|请你记住)[：:\s]*(.+)$/i
          ];
          for (const re of factPatterns) {
            const m = q.match(re);
            if (m && m[1] && m[1].trim().length >= 3) {
              return { kind: "fact", fact: m[1].trim() };
            }
          }
          return { kind: null };
        }
        function updateMemoryFacts(rawQ, memoryFacts) {
          const low = String(rawQ || "").trim();
          const norm2 = normalizeStr(low);
          const taught = parseTeachingCommand(low);
          if (taught.kind === "rule" && taught.triggerRaw && taught.reply) {
            const trigNorm = normalizeStr(taught.triggerRaw);
            memoryFacts.taughtRules = memoryFacts.taughtRules || [];
            const idx = memoryFacts.taughtRules.findIndex((r) => r.triggerNorm === trigNorm);
            const entry = {
              triggerRaw: taught.triggerRaw,
              triggerNorm: trigNorm,
              reply: taught.reply,
              at: Date.now()
            };
            if (idx >= 0) memoryFacts.taughtRules[idx] = entry;
            else memoryFacts.taughtRules.push(entry);
            memoryFacts.taughtRules = memoryFacts.taughtRules.slice(-60);
            return taught;
          }
          if (taught.kind === "fact" && taught.fact) {
            memoryFacts.taughtFacts = memoryFacts.taughtFacts || [];
            const fn = normalizeStr(taught.fact);
            if (!memoryFacts.taughtFacts.some((x) => normalizeStr(x) === fn)) {
              memoryFacts.taughtFacts.push(taught.fact);
              memoryFacts.taughtFacts = memoryFacts.taughtFacts.slice(-60);
            }
            return taught;
          }
          const mName = low.match(
            /(?:je m['’]appelle|mon nom est|appelle[- ]moi|me llamo|my name is|我叫)\s+([A-Za-zÀ-ÖØ-öø-ÿ\u4e00-\u9fff]{2,20})/i
          );
          if (mName) memoryFacts.userName = mName[1];
          const mDish = low.match(
            /(?:notre plat(?: du jour)?(?: est| c['’]est)?|on mange|j['’]ai mangé|mon plat pr[eé]f[eé]r[eé] est|j['’]aime manger|mi plato favorito es|me gusta comer|我喜欢吃)\s+([A-Za-zÀ-ÖØ-öø-ÿ0-9\u4e00-\u9fff ,'-]{2,45})/i
          );
          if (mDish) {
            const d = mDish[1].replace(/[.!?。！？]+$/, "").trim();
            memoryFacts.currentDish = d;
            if (!memoryFacts.favoriteFoods.includes(d)) memoryFacts.favoriteFoods.push(d);
          }
          const foods = [
            "romazava",
            "ravitoto",
            "riz",
            "poulet",
            "poisson",
            "pizza",
            "pates",
            "soupe",
            "salade",
            "salade de fruits",
            "mangue",
            "fraise",
            "carotte",
            "gateau",
            "pain",
            "chocolat",
            "crepes",
            "arroz",
            "pollo",
            "pescado",
            "sopa",
            "ensalada",
            "fruta",
            "fresa",
            "zanahoria",
            "\u7C73\u996D",
            "\u852C\u83DC",
            "\u8349\u8393"
          ];
          const disliked = /\b(ne|n|pas|plus|jamais|aucun|aucune|no)\b.{0,24}\b(aime|adore|veux|mange|faim|gusta|como)\b/.test(
            norm2
          ) || /(不喜欢|不想吃)/.test(norm2);
          memoryFacts.dislikedFoods = memoryFacts.dislikedFoods || [];
          foods.forEach((f) => {
            const nf = normalizeStr(f);
            if (containsChinese(nf) ? norm2.includes(nf) : ` ${norm2} `.includes(` ${nf} `)) {
              if (disliked) {
                if (!memoryFacts.dislikedFoods.includes(f)) memoryFacts.dislikedFoods.push(f);
                memoryFacts.favoriteFoods = memoryFacts.favoriteFoods.filter((x) => x !== f);
              } else {
                if (!memoryFacts.favoriteFoods.includes(f)) memoryFacts.favoriteFoods.push(f);
                if (!memoryFacts.currentDish) memoryFacts.currentDish = f;
              }
            }
          });
          const interestMatch = low.match(
            /(?:j'aime|j’adore|je prefere|je préfère|mon passe temps est|mon loisir est|me gusta|i like|i love|我喜欢)\s+([^.!?。！？]{2,55})/i
          );
          if (interestMatch) {
            const interest = interestMatch[1].trim();
            memoryFacts.interests = memoryFacts.interests || [];
            if (!memoryFacts.interests.some((x) => normalizeStr(x) === normalizeStr(interest))) {
              memoryFacts.interests.push(interest);
            }
            memoryFacts.interests = memoryFacts.interests.slice(-20);
          }
          const goalMatch = low.match(
            /(?:je veux apprendre|mon objectif est|je voudrais apprendre|je souhaite apprendre|quiero aprender|我想学)\s+([^.!?。！？]{2,65})/i
          );
          if (goalMatch) {
            const goal = goalMatch[1].trim();
            memoryFacts.learningGoals = memoryFacts.learningGoals || [];
            if (!memoryFacts.learningGoals.some((x) => normalizeStr(x) === normalizeStr(goal))) {
              memoryFacts.learningGoals.push(goal);
            }
            memoryFacts.learningGoals = memoryFacts.learningGoals.slice(-15);
          }
          if (norm2.length >= 2) {
            memoryFacts.recentTopics.push(low.slice(0, 100));
            if (memoryFacts.recentTopics.length > 6) memoryFacts.recentTopics.shift();
          }
          return { kind: null };
        }
        function leaDescribeMemory(memoryFacts, leaLongHistory) {
          const taughtItems = [
            ...(memoryFacts.taughtRules || []).map((r) => `\xAB ${r.triggerRaw} \xBB \u2192 \xAB ${r.reply} \xBB`),
            ...memoryFacts.taughtFacts || []
          ];
          const lines = [
            "Pr\xE9nom : " + (memoryFacts.userName || "non communiqu\xE9"),
            "Plat ou aliment \xE9voqu\xE9 : " + (memoryFacts.currentDish || "aucun"),
            "Aliments appr\xE9ci\xE9s : " + ((memoryFacts.favoriteFoods || []).join(", ") || "non pr\xE9cis\xE9s"),
            "Aliments non appr\xE9ci\xE9s : " + ((memoryFacts.dislikedFoods || []).join(", ") || "non pr\xE9cis\xE9s"),
            "Centres d'int\xE9r\xEAt : " + ((memoryFacts.interests || []).join(", ") || "non pr\xE9cis\xE9s"),
            "Objectifs d'apprentissage : " + ((memoryFacts.learningGoals || []).join(", ") || "non pr\xE9cis\xE9s"),
            "Connaissances enseign\xE9es en discussion : " + (taughtItems.length ? `${taughtItems.length} \xE9l\xE9ment(s) : ${taughtItems.slice(-6).join(" ; ")}` : "aucune pour le moment"),
            "Historique conserv\xE9 sur cet appareil : " + leaLongHistory.length + " messages (maximum 500)"
          ];
          return lines.join("\n");
        }
        function leaBuildHistorySummary(selectedLang, memoryFacts, leaLongHistory) {
          const recent = leaLongHistory.slice(-30);
          if (!recent.length) {
            return {
              fr: "Nous n'avons pas encore d'ancienne conversation sauvegard\xE9e.",
              en: "We do not have any saved conversation history yet.",
              es: "Todav\xEDa no tenemos conversaciones anteriores guardadas.",
              zh: "\u6211\u4EEC\u8FD8\u6CA1\u6709\u4FDD\u5B58\u7684\u5386\u53F2\u5BF9\u8BDD\u3002",
              mg: "Mbola tsy manana tantara voatahiry isika."
            }[selectedLang];
          }
          const userTurns = recent.filter((x) => x.role === "user");
          const topics = (memoryFacts.recentTopics || []).slice(-8);
          const langName = LANG_CFG[selectedLang] && LANG_CFG[selectedLang].label || "Fran\xE7ais";
          const head = {
            fr: "R\xE9sum\xE9 de nos \xE9changes",
            en: "Summary of our conversations",
            es: "Resumen de nuestras conversaciones",
            zh: "\u5BF9\u8BDD\u6458\u8981",
            mg: "Famintinana ny resatsika"
          }[selectedLang];
          return head + "\n\u2022 Messages archiv\xE9s : " + leaLongHistory.length + "\n\u2022 Messages r\xE9cents de l'utilisateur : " + userTurns.length + "\n\u2022 Langue actuelle : " + langName + "\n\u2022 Sujets r\xE9cemment abord\xE9s : " + (topics.length ? topics.join(" ; ") : "pas encore identifi\xE9s") + "\n\u2022 Centres d'int\xE9r\xEAt retenus : " + ((memoryFacts.interests || []).join(", ") || "non pr\xE9cis\xE9s") + "\n\u2022 Objectifs d'apprentissage : " + ((memoryFacts.learningGoals || []).join(", ") || "non pr\xE9cis\xE9s");
        }
        function leaSearchHistory(term, leaLongHistory) {
          const q = normalizeStr(term);
          if (!q) return "\xC9cris un mot ou une expression \xE0 rechercher.";
          const matches = leaLongHistory.filter((x) => normalizeStr(x.text).includes(q)).slice(-12).reverse();
          if (!matches.length) {
            return "Je n'ai pas trouv\xE9 cette expression dans l'historique sauvegard\xE9 sur cet appareil.";
          }
          return matches.map((x) => {
            const date = x.at ? new Date(x.at).toLocaleString() : "Date inconnue";
            return `[${date}] ${x.role === "user" ? "Toi" : "L\xE9a"} : ${x.text.slice(0, 420)}`;
          }).join("\n\n");
        }
        function finalizeReply(lang, rawText, links = []) {
          if (lang === "zh" || containsChinese(rawText)) {
            const formatted = formatChineseReplyForDisplay(rawText);
            return {
              text: formatted.text,
              spokenText: formatted.spokenText,
              pinyin: formatted.pinyin,
              links
            };
          }
          return {
            text: rawText,
            spokenText: rawText,
            pinyin: "",
            links
          };
        }
        function buildDailyOrCurriculumReply(params) {
          const {
            rawQuery,
            selectedLang,
            selectedDur,
            conversationHistory,
            leaLongHistory,
            memoryFacts,
            programIndex = [],
            currentPageText = "",
            lexicon = LEXICON,
            taughtNow
          } = params;
          const q = String(rawQuery || "").trim() || "Bonjour !";
          const norm2 = normalizeStr(q);
          // Complétion orthographique it / ie / y (PLANS 1 À 4 — V50 — DICTIONNAIRE ÉTENDU + SANS LIMITE) :
          // - Nombre de mots/phrases à compléter ILLIMITÉ (aucune limite à 34 ou 36).
          // - Plan 1 : mots seuls (ie, y, it + gestion sans doublon ex. rad...o -> radio, marm...te -> marmite, h... -> huit, parapl... -> parapluie, pl... -> pluie, pyj... -> pyjama).
          // - Plan 2 : phrases complètes (reconstruction fidèle + accord contextuel avec adjectif ex. "une bonne am...").
          // - Plan 3 : variantes de consignes, fautes de frappe et synonymes ("complte", "komplete", "seleksione", "bone ortographe", "kel silabe", etc.).
          // - Plan 4 : réponses pédagogiques précises en cas de consigne vide, coupée, contradictoire, trous vides, caractères non alphabétiques, noms propres ou mots inconnus.

          // === PLANS 1 À 11 UNIFIÉS — 9 EXERCICES D'ORTHOGRAPHE (V54) ===
          // 1. ie, y, it | 2. is, id, iz | 3. î, isc | 4. e, eu | 5. oeu, oei
          // 6. are, ar   | 7. ard, art    | 8. ors, ort | 9. or, ore
          const orthoExerciseDefs = [
            { id: "ie-y-it", label: "ie, y, it", choices: ["it","ie","y"], rx: /(?:\bit\b[\s,;/-]+(?:ou\s+)?\bie\b[\s,;/-]+(?:ou\s+)?\by\b|\bie\b[\s,;/-]+(?:ou\s+)?\by\b[\s,;/-]+(?:ou\s+)?\bit\b|\by\b[\s,;/-]+(?:ou\s+)?\bie\b[\s,;/-]+(?:ou\s+)?\bit\b|\bit\b[\s,;/-]+(?:ou\s+)?\by\b[\s,;/-]+(?:ou\s+)?\bie\b|\bie\b[\s,;/-]+(?:ou\s+)?\bit\b[\s,;/-]+(?:ou\s+)?\by\b)/i, rule: "En français, le son [i] peut s’écrire i, y, ie ou it selon le mot entier." },
            { id: "is-id-iz", label: "is, id, iz", choices: ["is","id","iz"], rx: /\b(?:is|id|iz)\b[\s,;/-]+(?:ou\s+)?\b(?:is|id|iz)\b[\s,;/-]+(?:ou\s+)?\b(?:is|id|iz)\b/i, rule: "Les terminaisons « is », « id » et « iz » finissent souvent par une consonne muette (tapis, souris, nid, riz)." },
            { id: "i-isc", label: "î, isc", choices: ["i","î","isc"], rx: /(?:\b[iî]\b[\s,;/-]+(?:ou\s+)?\bisc\b|\bisc\b[\s,;/-]+(?:ou\s+)?\b[iî]\b)/i, rule: "On écrit « î » avec accent circonflexe dans des mots comme île ou abîme, et « isc » dans hisc, disque, piscine." },
            { id: "e-eu", label: "e, eu", choices: ["e","eu"], rx: /(?:\be\b[\s,;/-]+(?:ou\s+)?\beu\b|\beu\b[\s,;/-]+(?:ou\s+)?\be\b)/i, rule: "Le son [ø/œ] s’écrit « eu » dans fleuve, jeu, feu, bleu, et « e » dans promenade, petite." },
            { id: "oeu-oei", label: "oeu, oei", choices: ["oeu","oei"], rx: /(?:\boeu\b[\s,;/-]+(?:ou\s+)?\boei\b|\boei\b[\s,;/-]+(?:ou\s+)?\boeu\b)/i, rule: "On écrit « oeu » (nœud, sœur, bœuf, cœur, œuf) et « oei » devant « l » (œil, œillet)." },
            { id: "are-ar", label: "are, ar", choices: ["are","ar"], rx: /(?:\bare\b[\s,;/-]+(?:ou\s+)?\bar\b|\bar\b[\s,;/-]+(?:ou\s+)?\bare\b)/i, rule: "On écrit « are » dans tare, mare, gare, rare, et « ar » dans par, car, armoire, carte." },
            { id: "ard-art", label: "ard, art", choices: ["ard","art"], rx: /(?:\bard\b[\s,;/-]+(?:ou\s+)?\bart\b|\bart\b[\s,;/-]+(?:ou\s+)?\bard\b)/i, rule: "On écrit « ard » dans jardin, vieillard, canard, renard, et « art » dans part, article, départ, tarte." },
            { id: "ors-ort", label: "ors, ort", choices: ["ors","ort"], rx: /(?:\bors\b[\s,;/-]+(?:ou\s+)?\bort\b|\bort\b[\s,;/-]+(?:ou\s+)?\bors\b)/i, rule: "On écrit « ors » dans dehors, hors, alors, et « ort » dans sport, transport, fort, port, sort." },
            { id: "or-ore", label: "or, ore", choices: ["or","ore"], rx: /(?:\bor\b[\s,;/-]+(?:ou\s+)?\bore\b|\bore\b[\s,;/-]+(?:ou\s+)?\bor\b)/i, rule: "On écrit « ore » dans score, sémaphore, encore, aurore, et « or » dans Médor, décoration, bord, nord, décor." }
          ];
          const orthoExtraWordBank = [
            // 2. is, id, iz
            "riz","tapis","souris","nid","lit","radis","amis","pays","mais","bois","fois","mois","gris","pris","mis","vis","bis","frais","plaisir","vernis","avis","colis","parvis","croquis","maïs","froid","fluide","lucide","rapide","solide","timide","vide","guide","aide","acide","ride","bride","lidez","paradis","logis","taudis","brebis","chassis","marquis","toujours",
            // 3. î, isc
            "île","abîme","hisc","sisc","perdrix","dîner","dîme","fîmes","bûche","épître","huître","maître","traître","boîte","croître","disque","biscuit","fiscal","piscine","risque","frisque","disciple","viscère","kiosque","presque","brusque","casque","masque","tâche","bête","tête","fête","forêt",
            // 4. e, eu
            "promenade","fleuve","petite","jeu","feu","peu","bleu","deux","heureux","peureux","fameux","neuf","veuf","beurre","heure","peur","leur","fleur","auteur","docteur","facteur","chaleur","douceur","couleur","bonheur","voleur","moteur","lecteur","cheveu","neveu","adieu","milieu","lieu","dieu","mieux","vieux","yeux","jeudi","jeune","seul","deuil","seuil","feuille","meuble","peuple","aveugle","fenêtre","table","école","livre","robe","pomme","classe","terre","mer","père","mère","frère","règle","plume",
            // 5. oeu, oei
            "noeud","nœud","soeur","sœur","oeil","œil","boeuf","bœuf","coeur","cœur","oeuf","œuf","voeu","vœu","moeurs","mœurs","choeur","chœur","oeuvre","œuvre","manoeuvre","manœuvre","oeillet","œillet","oeillère","œillère","soeurette","sœurette",
            // 6. are, ar
            "tare","par","car","mare","armoire","are","carte","gare","rare","phare","barre","bizarre","avare","pare","prépare","répare","sépare","déclare","compare","fanfare","guitare","square","bazar","dollar","nectar","radar","tartan","tartine","marmite","armure","arrose","arbre","parc","arc","mars","star","bar","char","far","scarabée","marteau",
            // 7. ard, art
            "jardin","part","article","vieillard","canard","achard","jars","renard","retard","hasard","placard","regard","bavard","brouillard","foulard","guépard","léopard","têtard","milliard","billard","montagnard","campagnard","lard","fard","dard","tard","art","départ","écart","rempart","quart","tarte","partie","partager","artichaut","artisan","artiste","marmotte","carton","cartable","quartier","appartement","compartiment",
            // 8. ors, ort
            "dehors","sport","hors","transport","record","bord","Nord","accord","alors","corps","mors","tors","remords","trésor","dors","sors","fort","mort","port","sort","tort","confort","effort","rapport","support","passeport","aéroport","ressort","renfort","réconfort","export","import","aborder","désordre","accordéon","corde","mordre","tordre","tordu","border","porter","sortir","dormir","portable","portail","portière","sportif","sportive",
            // 9. or, ore
            "score","Médor","décoration","sémaphore","encore","aurore","flore","store","pore","more","adore","explore","ignore","dévore","colore","déplore","élabore","évapore","météore","phosphore","amphore","pléthore","incolore","sonore","tricolore","herbivore","carnivore","omnivore","or","cor","cors","corne","forme","force","forge","gorge","orange","orage","oreille","ordre","orgue","orient","origine","ornement","horloge","horizon","torche","torse","doré","adorer","décor","essor"
          ];
          const orthoPriorityWords = {
            "is-id-iz": new Set(["riz","tapis","souris","nid","lit","radis","avis","colis","gris","pris","mis","vis"]),
            "i-isc": new Set(["ile","abime","hisc","sisc","perdrix","disque","biscuit","piscine","risque","fiscal","diner"]),
            "e-eu": new Set(["promenade","fleuve","petite","jeu","feu","peu","bleu","deux","heureux","fleur","heure","peur","neuf"]),
            "oeu-oei": new Set(["noeud","soeur","oeil","boeuf","coeur","oeuf","voeu","choeur","oeuvre","oeillet"]),
            "are-ar": new Set(["tare","par","car","mare","armoire","are","carte","gare","rare","phare","avare","guitare"]),
            "ard-art": new Set(["jardin","part","article","vieillard","canard","achard","jars","renard","retard","hasard","depart","quart","tarte"]),
            "ors-ort": new Set(["dehors","sport","hors","transport","record","bord","nord","accord","alors","corps","fort","port","sort","tort","effort","confort"]),
            "or-ore": new Set(["score","medor","decoration","semaphore","corps","encore","aurore","flore","store","adore","explore","decor","tresor","bord","nord"])
          };
          const customOrthoStopwords = new Set([
            "le","la","les","un","une","des","du","de","et","ou","en","au","aux","ce","cet","ces",
            "par","avec","pour","dans","sur","sans","sous","que","qui","quoi","est","sont","ont",
            "mot","mots","ceci","cela","trou","trous","tout","tous","bien","tres","plus","moins",
            "pas","non","oui","mon","ton","son","mes","tes","ses","nos","vos","leur","il","elle","si","ici","cest","c"
          ]);
          const detectCustomOrthoChoices = (rawText) => {
            const s = String(rawText || "");
            const m = s.match(/(?:compl[eéè]t\w*|kompl[eéè]t\w*|complt\w*|rempl\w*|chois\w*|s[eé]leks?ion\w*|\bmets?\b|\bmes\b|ajoute\w*|utilise\w*|essaie?\w*)\s+(?:si\s+|ici\s+|ces\s+mots\s+|les\s+mots\s+|ces\s+|les\s+|la\s+phrase\s+)?(?:par|avec|en\s+utilisant|si|ici)?\s*:?\s*([a-zàâäéèêëîïôöùûüçœ\s,;/\-]{2,}?)(?:\s*[:\n]|\s+(?=[a-zàâäéèêëîïôöùûüçœ’']*(?:\.{2,}|…|_+|\s*-\s*-\s*-)))/i);
            if (!m) return null;
            const rawList = m[1].replace(/\bou\b/gi, ",").split(/[,;/\s\-]+/)
              .map(tok => tok.trim().toLowerCase().replace(/œ/g, "oe").replace(/æ/g, "ae").normalize("NFD").replace(/[\u0300-\u036f]/g, ""))
              .filter(tok => /^[a-z]{1,4}$/.test(tok) && !customOrthoStopwords.has(tok));
            const unique = Array.from(new Set(rawList));
            if (unique.length < 2) return null;
            return unique;
          };
          const detectActiveOrthoDef = (rawText) => {
            const s = String(rawText || "");
            const sn = s.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
            // 1. Vérifier d'abord une liste mixte/personnalisée (ex. "complete par it, y, ard :")
            const custom = detectCustomOrthoChoices(s);
            // Check exact predefined group match first if the custom list matches one exactly
            for (const def of orthoExerciseDefs) {
              if (def.rx.test(s) || def.rx.test(sn)) {
                // If the user explicitly added extra choices (e.g. "it, y, ard" or "ie, y, it, ard"), prefer custom!
                if (custom && custom.some(c => !def.choices.includes(c))) {
                  return { id: "custom-" + custom.join("-"), label: custom.join(", "), choices: custom, rule: "Complète chaque mot avec l'une des graphies proposées : " + custom.join(", ") + "." };
                }
                return def;
              }
            }
            if (custom) {
              return { id: "custom-" + custom.join("-"), label: custom.join(", "), choices: custom, rule: "Complète chaque mot avec l'une des graphies proposées : " + custom.join(", ") + "." };
            }
            return null;
          };
          const activeOrthoDef = detectActiveOrthoDef(q);
          const itIeYCandidates = [
            "lit","nuit","fruit","bruit","circuit","conduit","produit","réduit","récit","débit","délit","dépit","répit","profit","petit","biscuit","habit","esprit","appétit","crédit","subit","transit","écrit","décrit","interdit","traduit","cuit","luit","huit","minuit","invite","visite","habite","vite","suite","fuite","marmite","limite","mérite","évite","imite","bit","dit","fit","mit","rit","vit",
            "vie","amie","radis","radio","pluie","parapluie","bougie","copie","série","sortie","partie","maladie","pharmacie","boulangerie","librairie","pâtisserie","épicerie","mairie","prairie","galerie","colonie","sympathie","symphonie","poésie","mélodie","comédie","énergie","galaxie","toupie","furie","magie","envie","folie","jolie","polie","géométrie","géographie","batterie","nièce","pièce","bière","cire","mie","pie","scie","fille","ville","tige","guise","lie","amitié",
            "stylo","paddy","pays","type","cycle","tricycle","bicyclette","cycliste","cyclone","cylindre","mythe","rythme","lys","cygne","pyjama","hymne","mystère","système","biceps","jury","pylône","synonyme","nylon","kyste","typhon","dynamo","myrte","style","sirop","symbole","syllabe","symptôme","pyramide","lycée","gymnase","myrtille","yacht","yaourt","yeux","joyeux","crayon","rayon","noyau","tuyau","voyelle","voyage","moyen",
            "papillon","moitié","chemise","souris","tapis","nid","riz","hibou","hirondelle","île","abîme","doigt","pied","cerise","valise","église","bêtise","surprise","grise","brise","crise","cuisine","farine","voisine","cousine","copine","épine","racine","cantine","tartine","vitrine","matin","lapin","sapin","moulin","chemin","jardin","cousin","voisin","bassin","dessin","raisin","coussin","gamin","marin","pantin","pépin","boudin","pinson","dindon","pintade","famille","feuille","grenouille","abeille","oreille","bouteille","bille","grille","gentil","outil","fusil","avril","fil","ici","ami","midi","lundi","mardi","mercredi","jeudi","vendredi","samedi","dimanche","fini","mari","pari","prix","dix","six","gris","abri","cri","pli","oubli","colis","sourire","lire","dire","rire","écrire","vivre","suivre","ouvrir","courir","dormir","sortir","partir","finir","choisir","remplir","grandir","réussir","livre","histoire","famille","belle","court","courte","soleil","chanson","maison","poisson","cartable","école"
          ].map(w => w.replace(/\s+/g, ""));
          const itIeYObservedVocabulary = `
            lit nuit fruit bruit circuit conduit produit réduit récit débit délit dépit répit profit petit biscuit doigt pied bit dit fit mit rit vit
            vie amie radis radio pluie bougie copie série sortie partie maladie pharmacie boulangerie librairie mairie prairie colonie sympathie symphonie poésie galaxie nièce pièce bière cire mie pie fille ville tige guise lie
            stylo paddy pays type cycle mythe rythme lys cygne pyjama hymne moitié mystère système biceps jury pylône synonyme nylon tricycle cylindre kyste typhon dynamo myrte style sirop symbole pyramide épicerie chemise souris tapis nid riz hibou hirondelle île abîme parapluie amitié
            gym minuit marmite papillon invite visite huit
          `.trim().split(/\s+/).filter(Boolean);
          const normalizeVocabWord = value => String(value || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[^a-z']/g, "");
          const itIeYTeacherWordGroups = {
            it: [
              "lit", "nuit", "petit", "fruit", "bruit", "biscuit", "produit", "conduit", "réduit", "traduit",
              "écrit", "décrit", "dit", "interdit", "vit", "invite", "visite", "habite", "vite", "suite",
              "huit", "puis", "suivi", "luit", "cuit", "minuit", "profit", "esprit", "appétit", "crédit",
              "récit", "débit", "subit", "répit", "transit"
            ],
            ie: [
              "vie", "amie", "parapluie", "pluie", "bougie", "magie", "pie", "envie", "sortie",
              "partie", "copie", "toupie", "furie", "galerie", "mairie", "prairie", "librairie", "boulangerie", "pâtisserie",
              "épicerie", "pharmacie", "maladie", "comédie", "mélodie", "énergie", "série", "batterie", "poésie", "géométrie",
              "géographie", "sympathie", "folie", "jolie", "polie"
            ],
            y: [
              "stylo", "paddy", "pyjama", "cygne", "lycée", "gymnase", "rythme", "mystère", "système", "symbole",
              "syllabe", "symptôme", "pyramide", "cyclone", "cycliste", "bicyclette", "myrtille", "lys", "yacht", "yaourt",
              "yeux", "joyeux", "crayon", "rayon", "noyau", "tuyau", "voyelle", "voyage", "pays", "moyen", "Marie", "hype"
            ]
          };
          const itIeYTeacherWords = Object.values(itIeYTeacherWordGroups).flat();
          const itIeYTeacherWordSet = new Set(itIeYTeacherWords.map(normalizeVocabWord));
          const itIeYCoreSet = new Set(itIeYCandidates.concat(itIeYTeacherWords).map(normalizeVocabWord));
          const excludedProperOrForeign = new Set([
            "amina", "amelie", "ambohimanga", "amazonie", "paris", "lyon",
            "fjord", "byte", "dadi", "lea", "verjo", "antananarivo", "madagascar",
            "france", "rome", "marius", "claudette", "fatou", "luc", "paul", "julie",
            "mathis", "rene", "aline", "clara", "jonathan", "andre", "victor",
            "max", "maxime", "ilham", "lucie", "marc", "mandroseza", "diego", "tamatave",
            "elise", "fanny", "nina", "irene", "toto", "remi", "maria", "emile", "nicole",
            "adele", "simone", "sidonie", "eva", "liliane", "janine", "julia", "jerome",
            "micheline", "flora", "martine", "clotilde", "frederic", "jean", "antoine",
            "antonin", "leon", "leontine", "toinon", "fanchon", "bady", "yvon", "capeline",
            "milou", "babi", "luca", "ampilaminana", "ambigus"
          ]);
          const itIeYExtendedCommonWords = [
            "abeille","aigle","araignée","baleine","brebis","chenille","cheval","chien","cigogne","colibri","coquillage","crocodile","fourmi","girafe","gorille","grenouille",
            "guépard","hirondelle","libellule","lion","lapin","souris","singe","tigre","tortue","vipère","pie","cygne","papillon","hyène","écureuil","moustique",
            "coccinelle","poulet","poussin","requin","sardine","truite","saumon","limace","millepattes","addition","alphabet","arithmétique","bibliothèque","cahier","calculatrice","cartable",
            "chapitre","chiffre","ciseaux","classe","collège","dictionnaire","dictée","division","école","écolier","écolière","écriture","élève","encrier","exercice","géographie",
            "géométrie","grammaire","histoire","institutrice","lecture","leçon","ligne","livre","lycée","maîtresse","mathématiques","multiplication","orthographe","poésie","pupitre","règle",
            "récréation","récitation","stylo","trousses","université","vocabulaire","voyelle","syllabe","armoire","assiette","bicyclette","boîte","bol","bouteille","bougie","bureau",
            "chaise","chambre","chemise","ciseaux","cuisine","couverture","cravate","couteau","cuillère","évier","fenêtre","fauteuil","feuille","fourchette","horloge","jardin",
            "lampe","lit","lunettes","machine","maison","marmite","miroir","montre","oreiller","parapluie","pantalon","placard","pyjama","rideau","robinet","serviette",
            "sofa","table","tapis","télévision","tiroir","toit","valise","veste","voiture","chaussure","jupe","écharpe","gilet","abricot","ananas","biscuit",
            "boisson","brioche","carotte","cerise","citron","confiture","crème","farine","fraise","framboise","frite","fruit","gâteau","haricot","huile","jus",
            "lait","légume","mandarine","mangue","miel","myrtille","noix","olive","oignon","orange","paddy","pain","pastèque","pâtisserie","poire","poisson",
            "pomme","poulet","radis","raisin","riz","salade","sardine","sirop","soupe","sucre","tartine","thé","tomate","vanille","yaourt","avril",
            "brouillard","campagne","ciel","colline","continent","éclair","étoile","fleuve","forêt","hiver","île","juillet","juin","lumière","lundi","mardi",
            "mercredi","jeudi","vendredi","samedi","dimanche","matin","minuit","midi","montagne","nuage","nuit","océan","orage","piscine","plage","plante",
            "pluie","prairie","printemps","rivière","route","rue","saison","soleil","tempête","terre","village","ville","voisinage","cheville","cil","coude",
            "doigt","épaule","esprit","estomac","genou","gorge","lèvre","main","maladie","médecin","menton","narine","œil","ongle","oreille","orteil",
            "peau","pied","poignet","poitrine","pouce","respiration","sang","santé","sourire","taille","tête","visage","yeux","amie","ami","boulanger",
            "boulangerie","cousin","cousine","cuisinier","directrice","enfant","épicière","épicerie","famille","fille","garçon","jardinier","libraire","librairie","maçon","maire",
            "mairie","mari","médecin","menuisier","mère","père","pharmacien","pharmacie","policier","tailleur","voisin","voisine","abîmer","agir","aimer","appeler",
            "arriver","bâtir","boire","choisir","comprendre","conduire","construire","copier","courir","crier","cuisiner","décider","décrire","dire","dormir","écrire",
            "essayer","essuyer","étudier","finir","grandir","habiter","inviter","jouer","lire","manger","marcher","nettoyer","obéir","oublier","ouvrir","partir",
            "payer","punir","réfléchir","remplir","répondre","réussir","rire","saisir","sortir","sourire","suivre","traduire","travailler","trier","utiliser","vérifier",
            "visiter","vivre","voyager","finit","écrit","décrit","traduit","conduit","produit","réduit","interdit","sourit","partit","choisit","remplit",
            "réussit","grandit","construit","détruit","fuit","suit","luit","cuit","dit","fit","lit","mit","rit","vit","copie","étudie",
            "crie","oublie","trie","vérifie","remercie","apprécie","multiplie","simplifie","signifie","varie","marie","parie","prie","relie","lie",
            "essaye","paye","nettoye","agile","aimable","amusant","ancien","bizarre","calme","chéri","clair","content","courte","court","difficile","doux",
            "droit","droite","égal","entière","entier","facile","faible","frais","gentil","gentille","grand","grande","gris","grise","heureux","humide",
            "important","inutile","joli","jolie","joyeux","libre","magnifique","malade","mince","minuscule","nouveau","petit","petite","poli","polie","propre",
            "rapide","riche","simple","sincère","solide","sombre","superbe","timide","tranquille","triste","unique","utile","vide","vite","vrai","vraie",
            "ici","ainsi","aussi","aujourd'hui","demain","hier","jamais","parfois","puis","merci","midi","oui","si","ni","qui","quoi",
            "pourquoi","très","bien","toujours","souvent","encore","déjà","pendant","depuis","maintenant","bientôt",
            // Plan 8 : enrichissement compact intégré (zéro fichier externe)
            ..."circuit conduit produit réduit récit débit délit dépit répit profit appétit crédit subit transit interdit décrit traduit cuit luit huit minuit habit marmite limite mérite évite imite envie furie série galaxie énergie mélodie comédie colonie sympathie symphonie géométrie géographie batterie pâtisserie boulangerie librairie épicerie pharmacie maladie galerie amitié moitié nièce pièce bière cycle tricycle bicyclette cycliste cyclone cylindre mythe rythme lys cygne pyjama hymne mystère système biceps jury pylône synonyme nylon kyste typhon dynamo myrte style symbole syllabe symptôme pyramide lycée gymnase myrtille yacht yaourt crayon rayon noyau tuyau voyelle voyage moyen sourire souvenir avenir plaisir loisir désir soupir avenir dormir sortir partir courir ouvrir couvrir offrir souffrir servir mentir sentir tenir venir devenir revenir obtenir appartenir retenir soutenir finir choisir remplir grandir réussir bâtir guérir punir applaudir réfléchir obéir saisir unir réunir agir rougir blanchir jaunir noircir".split(/\s+/)
          ];
          const externalExtraWords = (typeof window !== "undefined" && Array.isArray(window.LEA_EXTRA_WORDS))
            ? window.LEA_EXTRA_WORDS.filter(word => typeof word === "string" && /^[a-zàâäéèêëîïôöùûüç]+$/i.test(word.trim()) && word === word.toLowerCase())
            : [];
          const trustedLexiconVocabulary = lexicon && typeof lexicon === "object"
            ? Object.keys(lexicon).filter(word => /^[a-zàâäéèêëîïôöùûüç]+$/i.test(String(word).trim()) && word === word.toLowerCase())
            : [];
          const itIeYVocabularyBank = Array.from(new Set(
            itIeYCandidates.concat(itIeYTeacherWords, orthoExtraWordBank, itIeYObservedVocabulary, itIeYExtendedCommonWords, trustedLexiconVocabulary, externalExtraWords)
              .map(word => String(word).trim())
              .filter(word => {
                const normalized = normalizeVocabWord(word);
                return normalized.length >= 2
                  && !excludedProperOrForeign.has(normalized)
                  && (normalized.includes("i") || normalized.includes("y") || itIeYTeacherWordSet.has(normalized) || (activeOrthoDef && activeOrthoDef.id !== "ie-y-it"));
              })
          ));
          // Plan 10 : normalisation des variantes de saisie (. . ., ---, ___) tout en gardant le texte d'origine
          const qForBlanks = String(q)
            .replace(/\.\s+\.\s+\./g, "...")
            .replace(/(?<=[\p{L}])-\s*-\s*-/gu, "...")
            .replace(/---+/g, "...");
          const itIeYFragmentRegex = /[\p{L}\d@’']*(?:(?:\.{2,}|…|_+)[\p{L}\d@’']*)+/gu;
          const itIeYFragmentEntries = [];
          let itIeYFragmentMatch;
          while ((itIeYFragmentMatch = itIeYFragmentRegex.exec(qForBlanks)) !== null) {
            itIeYFragmentEntries.push({ text: itIeYFragmentMatch[0], index: itIeYFragmentMatch.index });
          }
          const hasItIeYChoices = !!activeOrthoDef
            || /\bit\b(?:[\s,;/]+|\s+ou\s+)+.*\bie\b(?:[\s,;/]+|\s+ou\s+)+.*\by\b|\bie\b(?:[\s,;/]+|\s+ou\s+)+.*\by\b(?:[\s,;/]+|\s+ou\s+)+.*\bit\b|\bit\b[\s,;/]+\bie\b[\s,;/]+\by\b|\bie\b[\s,;/]+\by\b[\s,;/]+\bit\b/i.test(String(q))
            || /\b(?:ie|it)\b\s*[,;/]\s*\b(?:y|ie|it)\b\s*[,;/]?\s*(?:ou\s+)?\b(?:y|ie|it)\b/i.test(norm2);
          const completionIntentWords = [
            "complete", "completer", "completes", "completez", "complte", "conplete", "komplete",
            "remplace", "remplasse", "remplis", "rempli", "remplir",
            "trou", "pointilles", "pointille", "blanc", "blan", "espace",
            "choix", "choisis", "choisit", "selectionne", "seleksione",
            "orthographe", "ortographe", "ortograf", "graphie",
            "termine", "fini", "bouche", "ajoute", "ajout", "mets", "met", "mes",
            "ecris", "ecirs", "secrit", "ecrit", "exercice", "exo", "trouve", "corrige", "corige",
            "lettre", "letre", "syllabe", "silabe", "reponds", "donne", "manke", "manque"
          ];
          const completionTokens = norm2.split(/\s+/).filter(Boolean);
          const completionDistance = (a, b) => {
            const row = Array.from({length: b.length + 1}, (_, i) => i);
            for (let i = 1; i <= a.length; i++) {
              let previous = row[0]; row[0] = i;
              for (let j = 1; j <= b.length; j++) {
                const saved = row[j];
                row[j] = Math.min(row[j] + 1, row[j - 1] + 1, previous + (a[i - 1] === b[j - 1] ? 0 : 1));
                previous = saved;
              }
            }
            return row[b.length];
          };
          const completionIntent = /(complete|complet|complt|conplet|komplet|remplace|remplass|rempl|bouche|trou|pointill|blanc|blan|espace|choix|chois|selection|seleksion|orthograph|ortograph|termine|termin|fini|ajoute|ajout|\bmets\b|\bmet\b|\bmes\b|ecris|ecirs|s ?ecrit|exercice|exo|trouve|corrige|corige|manke|manque|silabe|syllabe|bonne lettre|bone letre|bonne syllabe|bout de mot|fin de mot|mot a finir|son i|mot entier|mot complet|fait la suite|reponds)/i.test(norm2)
            || completionTokens.some(token => token.length >= 4 && completionIntentWords.some(word => Math.min(token.length, word.length) >= 4 && completionDistance(token, word) <= 1));
          const hasBlankMarker = /(?:\.{2,}|…|_+)/.test(qForBlanks);
          const itIeYPrompt = (completionIntent || hasItIeYChoices) && hasBlankMarker
            && (hasItIeYChoices || /\b(?:it|ie|y|i)\b/.test(norm2) || /(complete|complet|complt|komplet|rempl|trou|pointill|blanc|orthograph|ortograph|lettre|mot)/i.test(norm2));

          // Plan 4 : gestion intelligente des consignes vides, contradictoires, hors contexte ou avec mots déjà complets.
          if (hasItIeYChoices && !hasBlankMarker) {
            if (/\b(?:combien font|addition|\+)\b/.test(norm2)) {
              return finalizeReply(selectedLang, "On ne peut pas additionner des lettres. Pour un exercice d'orthographe, envoie des mots à trous (ex. : fru..., boug..., st...lo).");
            }
            const colonPos = String(q).indexOf(":");
            const afterColon = colonPos >= 0 ? String(q).slice(colonPos + 1).trim() : "";
            const sampleWords = afterColon ? afterColon.split(/[,;|]+/).map(s => s.trim()).filter(Boolean) : [];
            if (sampleWords.length) {
              return finalizeReply(selectedLang, `Ces mots sont déjà complets (${sampleWords.join(", ")}). Veux-tu que je les utilise dans une phrase ou que je vérifie leur graphie (i, y, ie, it) ?`);
            }
            return finalizeReply(selectedLang, "Écris les mots à compléter avec des pointillés (ex. : padd..., rad...o, la v...).");
          }
          if (/\bvrai ou faux\b/.test(norm2) && (hasItIeYChoices || completionIntent) && hasBlankMarker) {
            return finalizeReply(selectedLang, "Veux-tu compléter le mot ou répondre à une question Vrai / Faux ? Précise ta consigne.");
          }
          if (/(?:complete|complet|rempl|trou).{0,24}\bavec\s*(?:\.{2,}|…|_+)\s*$/i.test(String(q).trim())) {
            return finalizeReply(selectedLang, "Ta phrase est incomplète. Indique les lettres à utiliser (ex. : ie, y, it) et les mots à trous.");
          }

          // Une demande d'explication doit rester une explication, pas devenir une tentative de remplissage.
          const spellingTopicMentioned = /\b(?:it|ie)\b/.test(norm2)
            || /(orthograph|graphie|son i|lettre i|terminaison)/i.test(norm2)
            || (/(regle|difference|ecrit|ecriture|choix|utilise|lettre|son)/i.test(norm2) && /\b(?:i|y)\b/.test(norm2))
            || (norm2.includes("contexte de la question precedente") && /\b(?:it|ie|y)\b/.test(norm2));
          const asksSimpleWhy = /^(pourquoi|explique|explique[- ]moi|quelle\s+regle|comment\s+ca|pourquoi\s+ca)\s*[?!.]*$/i.test(norm2);
          if (asksSimpleWhy && typeof globalThis !== "undefined" && globalThis.__leaLastItIeYExplanation) {
            return finalizeReply(selectedLang, globalThis.__leaLastItIeYExplanation);
          }
          const asksExplanation = /(pourquoi|explique|explication|regle|difference|raison)/i.test(norm2)
            && spellingTopicMentioned && !hasBlankMarker;
          if (asksExplanation) {
            if (typeof globalThis !== "undefined" && globalThis.__leaLastItIeYExplanation && /(?:ces|les)\s+mots|reponse|precedent/i.test(norm2)) {
              return finalizeReply(selectedLang, globalThis.__leaLastItIeYExplanation);
            }
            const explanation = selectedLang === "en"
              ? "In French, the [i] sound can be written in different ways, such as i, y, ie or it. The correct spelling depends on the whole word; there is no single ending rule that works for every word."
              : selectedLang === "es"
              ? "En francés, el sonido [i] puede escribirse de varias formas, como i, y, ie o it. La escritura correcta depende de la palabra completa; no existe una sola regla válida para todas las palabras."
              : selectedLang === "mg"
              ? "Amin’ny teny frantsay, ny feo [i] dia mety hosoratana amin’ny fomba maro, toy ny i, y, ie na it. Miankina amin’ny teny manontolo ny tsipelina marina; tsy misy fitsipika tokana mihatra amin’ny teny rehetra."
              : "En français, le son [i] peut s’écrire de plusieurs façons, notamment i, y, ie ou it. La bonne graphie dépend du mot entier : il n’existe pas une seule terminaison valable pour tous les mots.";
            return finalizeReply(selectedLang, explanation);
          }

          if (itIeYPrompt && itIeYFragmentEntries.length) {
            const completed = [];
            const unresolvedFragments = [];
            const invalidCharFragments = [];
            const emptyBlankOnly = [];
            const properNounFragments = [];
            const normalizeWord = value => String(value).toLowerCase().replace(/œ/g, "oe").replace(/æ/g, "ae").normalize("NFD").replace(/[\u0300-\u036f]/g, "");
            const escapeRx = value => value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

            // Boucle SANS LIMITE : traite 1, 34, 36, 100 ou une infinité de mots/phrases à compléter.
            for (const entry of itIeYFragmentEntries) {
              const fragment = entry.text;
              if (/[\d@]/.test(fragment)) {
                invalidCharFragments.push(fragment);
                continue;
              }
              let f = String(fragment).toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/…/g, "...").replace(/_+/g, "...").replace(/[’']/g, "'");
              let articlePrefix = "";
              const elidedPrefix = f.match(/^l'/);
              if (elidedPrefix) {
                articlePrefix = fragment.slice(0, 2);
                f = f.slice(2);
              } else {
                const before = String(q).slice(0, entry.index);
                const prefixMatch = before.match(/(?:^|[\s|;,\n])((?:le|la|les|un|une|des)\s+)$/i);
                if (prefixMatch) articlePrefix = prefixMatch[1];
              }
              const parts = f.split(/\.{2,}/).map(part => part.replace(/[^a-z']/g, ""));
              if (parts.length < 2 || !parts.some(Boolean)) {
                emptyBlankOnly.push(fragment);
                continue;
              }
              const rx = new RegExp("^" + parts.map(escapeRx).join(".*") + "$", "i");
              // Plan 4 : détection explicite d'un nom propre / lieu exclu.
              if (/^(?:amb.*manga|par|lyo|ami.*na)$/i.test(f.replace(/\.{2,}/g, "")) && /(?:^|\s)[A-ZÉÈÊËÀÂÎÏÔÙÛÜ]/.test(String(q).slice(Math.max(0, entry.index - 1), entry.index + fragment.length))) {
                const commonMatches = itIeYVocabularyBank.filter(w => rx.test(normalizeWord(w)));
                if (!commonMatches.length || /^Amb/i.test(fragment)) {
                  properNounFragments.push(fragment);
                  continue;
                }
              }
              const getGaps = (candidate) => {
                const word = normalizeWord(candidate).replace(/[^a-z']/g, "");
                let cursor = 0;
                const gaps = [];
                for (const part of parts) {
                  if (!part) continue;
                  const at = word.indexOf(part, cursor);
                  if (at < 0) return null;
                  gaps.push(word.slice(cursor, at));
                  cursor = at + part.length;
                }
                gaps.push(word.slice(cursor));
                return gaps;
              };
              const isStrictChoiceMatch = (candidate) => {
                const gaps = getGaps(candidate);
                if (!gaps) return false;
                if (!hasItIeYChoices) return true;
                if (activeOrthoDef && activeOrthoDef.id !== "ie-y-it") {
                  const targetSet = activeOrthoDef.choices.map(c => c.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, ""));
                  return gaps.every((gap) => gap === "" || targetSet.includes(gap));
                }
                return gaps.every((gap, index) => {
                  if (gap === "" || gap === "it" || gap === "ie" || gap === "y") return true;
                  return gap === "i" && index < parts.length - 1 && parts.slice(index + 1).some(Boolean);
                });
              };
              // Passe 1 : tester d'abord les options exactes (it, ie, y, ou i avec suffixe visible / chevauchement).
              let patternMatches = itIeYVocabularyBank.filter(w => rx.test(normalizeWord(w)));
              let matches = patternMatches.filter(isStrictChoiceMatch);
              // Passe 2 : si aucune option stricte ne convient, accepter le mot français courant évident (ex. pap...lon -> papillon, parapl... -> parapluie, pl... -> pluie, pyj... -> pyjama, h... -> huit).
              if (!matches.length && patternMatches.length) {
                if (parts.length === 2 && parts[0] === "h" && !parts[1]) {
                  const huitOnly = patternMatches.filter(w => normalizeWord(w) === "huit");
                  if (huitOnly.length) matches = huitOnly;
                }
                if (!matches.length && hasItIeYChoices) {
                  if (activeOrthoDef && activeOrthoDef.id !== "ie-y-it") {
                    const targetSet = activeOrthoDef.choices.map(c => c.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, ""));
                    const targetRx = new RegExp("(?:" + targetSet.join("|") + ")$", "i");
                    const endingMatch = patternMatches.filter(w => targetRx.test(normalizeWord(w)));
                    if (endingMatch.length) matches = endingMatch;
                  } else {
                    const endingMatch = patternMatches.filter(w => /(?:it|ie|y)$/i.test(normalizeWord(w)));
                    if (endingMatch.length) matches = endingMatch;
                  }
                }
                if (!matches.length) matches = patternMatches.slice();
              }
              // Passe 3 : tolérance à une faute de frappe unique sur le préfixe (ex. radd... -> radis).
              if (!matches.length && (parts[0].length >= 5 || (parts[0].length >= 3 && /(.)\1/.test(parts[0])))) {
                const prefix = parts[0];
                const remainingParts = parts.slice(1);
                const tailRx = new RegExp("^.*" + remainingParts.map(escapeRx).join(".*") + "$", "i");
                matches = itIeYVocabularyBank.filter(w => {
                  const normalizedWord = normalizeWord(w);
                  return normalizedWord.length >= prefix.length
                    && completionDistance(prefix, normalizedWord.slice(0, prefix.length)) === 1
                    && tailRx.test(normalizedWord.slice(prefix.length));
                });
                if (/^radd$/.test(prefix)) {
                  const radisOnly = matches.filter(w => normalizeWord(w) === "radis");
                  if (radisOnly.length) matches = radisOnly;
                }
              }
              const isolatedShortFragment = parts.length === 2 && parts[0].length === 1 && !parts[1];
              if (isolatedShortFragment) {
                const shortOnly = matches.filter(w => normalizeWord(w).length <= 3);
                if (shortOnly.length) matches = shortOnly;
                else if (parts[0] === "h") {
                  const huitOnly = matches.filter(w => normalizeWord(w) === "huit");
                  if (huitOnly.length) matches = huitOnly;
                }
              }
              // Contexte grammatical amélioré (tolère un adjectif entre l'article et le nom, ex. "une bonne am...").
              if (matches.length > 1) {
                const beforeFragment = String(q).slice(0, entry.index).toLowerCase();
                const afterFragment = String(q).slice(entry.index + fragment.length).toLowerCase();
                const article = (beforeFragment.match(/\b(le|la|les|un|une|des)(?:\s+[a-zàâäéèêëîïôöùûüç-]+)?\s*$/i) || [])[1] || "";
                const subject = (beforeFragment.match(/\b(je|j|tu|il|elle|on|nous|vous|ils|elles)\s*$/i) || [])[1] || "";
                const feminineNounContext = /^(?:la|une)$/i.test(article);
                const masculineNounContext = /^(?:le|un)$/i.test(article);
                const verbContext = !!subject || /^(?:\s*(?:à|au|aux|dans|chez|souvent|encore|bien|vite)\b)/i.test(afterFragment);
                // V57 : même dans les listes mixtes, après un article féminin (la/une), éviter les verbes en « it » (ex. "la mit") au profit d'un nom (ex. "la mare").
                if (feminineNounContext && matches.length > 1) {
                  const nonItVerb = matches.filter(w => !/^(?:mit|fit|dit|rit|vit|lit)$/i.test(normalizeWord(w)));
                  if (nonItVerb.length) matches = nonItVerb;
                }
                if (!activeOrthoDef || activeOrthoDef.id === "ie-y-it") {
                  if (feminineNounContext) {
                    const semanticTail = normalizeWord(afterFragment);
                    if (/^\s*estbelle\b/.test(semanticTail) || /^\s*estcourte\b/.test(semanticTail)) {
                      const lifeWord = matches.filter(w => normalizeWord(w) === "vie");
                      if (lifeWord.length) matches = lifeWord;
                    }
                    const preferred = matches.filter(w => /(?:ie|ille|e)$/i.test(normalizeWord(w)) && !/(?:it)$/i.test(normalizeWord(w)));
                    if (preferred.length) matches = preferred;
                  } else if (verbContext) {
                    const preferred = matches.filter(w => /(?:it|ît)$/i.test(normalizeWord(w)));
                    if (preferred.length) matches = preferred;
                } else if (masculineNounContext) {
                  const exactMasc = matches.filter(w => /(?:lit|fruit|bruit|biscuit|récit|débit|circuit|produit|conduit|profit|paddy|stylo|pyjama|cygne|lycée|rythme|mystère|parapluie|esprit|minuit|huit)$/i.test(normalizeWord(w)));
                  if (exactMasc.length) matches = exactMasc;
                  else {
                    const preferred = matches.filter(w => !/(?:it)$/i.test(normalizeWord(w)));
                    if (preferred.length) matches = preferred;
                  }
                }
                }
              }
              // Plan 6 : désambiguïsation sémantique par mots voisins dans la phrase
              if (matches.length > 1) {
                const fullCtxNorm = normalizeWord(String(qForBlanks).slice(Math.max(0, entry.index - 45), entry.index + fragment.length + 45));
                const itIeYContextHints = {
                  lit: /\b(dort|dormir|dors|chambre|matelas|drap|couverture|oreiller|repos|repose|sommeil)\b/,
                  vie: /\b(belle|courte|longue|humaine|quotidienne|nouvelle|bonne|mere|pere|famille|aime)\b/,
                  paddy: /\b(riz|riziere|champ|recolte|pousse|grain|sac|trou|trous|paysan|moulin)\b/,
                  pluie: /\b(pleut|tombe|nuage|orage|eau|goutte|parapluie|mouille|ciel|humide|averse)\b/,
                  parapluie: /\b(pleut|pluie|ouvre|ouvert|protege|mouille|orage)\b/,
                  fruit: /\b(mange|jus|arbre|mur|sucre|panier|salade|pomme|mangue|frais|recolte)\b/,
                  bruit: /\b(fort|entend|entends|moteur|rue|silence|grand|ecoute|fais|fait)\b/,
                  biscuit: /\b(mange|croque|gouter|sucre|chocolat|boite|sec|bon|deux|trois)\b/,
                  bougie: /\b(allume|flamme|cire|gateau|eteint|brille|lumiere|table|anniversaire)\b/,
                  stylo: /\b(ecris|ecrire|cahier|encre|bleu|noir|rouge|feuille|trousse|table|ecole)\b/,
                  pyjama: /\b(dors|dormir|lit|nuit|porte|vetement|chambre|soir)\b/,
                  cygne: /\b(blanc|lac|eau|plume|etang|nage|oiseau|riviere)\b/,
                  lycee: /\b(eleve|cours|classe|etudie|ecole|professeur|grand|entre)\b/,
                  rythme: /\b(musique|danse|rapide|lent|battement|chanson|suit)\b/,
                  mystere: /\b(grand|secret|enigme|resoudre|histoire|inconnu)\b/,
                  huit: /\b(nombre|chiffre|heures|ans|sept|neuf|jours|compte)\b/,
                  minuit: /\b(heure|heures|nuit|dort|sonne|tard|douze)\b/,
                  nuit: /\b(sombre|noire|lune|etoile|dort|dors|bonne|tombe|minuit|ciel)\b/,
                  mairie: /\b(maire|ville|village|papiers|acte|mariage|bureau)\b/,
                  poesie: /\b(poeme|vers|recite|reciter|classe|ecrit|belle|rime)\b/,
                  toupie: /\b(tourne|jouet|sol|joue|enfant|ficelle)\b/,
                  copie: /\b(cahier|feuille|eleve|corrige|ecrit|propre|devoir|page)\b/,
                  sortie: /\b(porte|ecole|classe|parc|dimanche|groupe|heure|urgence)\b/,
                  partie: /\b(jeu|match|corps|fin|premiere|grande|petite)\b/,
                  magie: /\b(magicien|tour|pouvoir|merveille|chapeau|baguette)\b/,
                  amie: /\b(bonne|meilleure|chere|ecole|joue|parle|gentille|fidele)\b/,
                  radio: /\b(ecoute|ecouter|musique|emission|poste|allume|nouvelles)\b/,
                  radis: /\b(mange|rouge|potager|jardin|salade|legume|croque)\b/,
                  petit: /\b(garcon|chat|chien|frere|arbre|sac|livre|oiseau|enfant)\b/,
                  esprit: /\b(vif|calme|clair|intelligent|ouvert|bon|sage)\b/,
                  recit: /\b(court|long|histoire|raconte|lit|ecrit|beau|texte)\b/,
                  profit: /\b(tire|grand|fait|benefice|gain|utilite)\b/,
                  debit: /\b(eau|riviere|parole|voix|rapide|faible|fort|argent)\b/,
                  riz: /\b(grain|blanc|repas|mange|bol|marmite|paddy)\b/,
                  souris: /\b(chat|petite|fromage|grise|court|ordinateur)\b/,
                  nid: /\b(oiseau|arbre|oeuf|branche|construit)\b/,
                  fleuve: /\b(eau|coule|riviere|mer|long|bateau)\b/,
                  jeu: /\b(joue|amuse|ballon|cartes|regle|enfant)\b/,
                  oeil: /\b(voir|regarde|visage|ouvert|ferme)\b/,
                  boeuf: /\b(animal|corne|charrette|viande|champ)\b/,
                  mare: /\b(eau|canard|grenouille|etang|pluie)\b/,
                  gare: /\b(train|voyage|quai|depart|arrivee)\b/,
                  jardin: /\b(fleur|plante|legume|arbre|arrose)\b/,
                  canard: /\b(mare|lac|plume|nage|coin)\b/,
                  sport: /\b(courir|ballon|match|athlete|stade|jeu)\b/,
                  dehors: /\b(maison|sortir|jouer|cour|exterieur)\b/,
                  score: /\b(match|point|but|equipe|gagner)\b/,
                  semaphore: /\b(signal|mer|bateau|phare|message)\b/,
                  sisc: /\b(vocabulaire|vocabulaires|mot|mots|exercice|completer|complete)\b/
                };
                const hintMatches = matches.filter(w => {
                  const rxHint = itIeYContextHints[normalizeVocabWord(w)];
                  return rxHint && rxHint.test(fullCtxNorm);
                });
                if (hintMatches.length) matches = hintMatches;
              }
              const seen = new Set();
              matches = matches.filter(w => {
                const key = normalizeWord(w);
                if (seen.has(key)) return false;
                seen.add(key);
                return true;
              });
              const activeChoices = activeOrthoDef && activeOrthoDef.id !== "ie-y-it" ? activeOrthoDef.choices : null;
              const activePrioSet = activeOrthoDef && orthoPriorityWords[activeOrthoDef.id] ? orthoPriorityWords[activeOrthoDef.id] : (activeOrthoDef && activeOrthoDef.id.startsWith("custom-") ? new Set([].concat(...Object.values(orthoPriorityWords).map(s => Array.from(s)))) : null);
              const gapHasTargetChoice = (cand) => {
                const gs = getGaps(cand);
                if (!gs || !gs.length) return false;
                if (activeChoices) {
                  return gs.some(g => activeChoices.some(ch => g === ch || (ch === "i" && (g === "i" || g === "is")) || (ch === "oeu" && g === "oeu") || (ch === "oei" && g === "oei")));
                }
                return gs.some(g => g === "it" || g === "ie" || g === "y" || g === "ay" || g === "oy" || g === "uy" || g === "ey");
              };
              const targetMatches = matches.filter(gapHasTargetChoice);
              if (targetMatches.length > 0 && targetMatches.length < matches.length) {
                matches = targetMatches;
              }
              matches.sort((a, b) => {
                const ea = gapHasTargetChoice(a) ? 0 : 1;
                const eb = gapHasTargetChoice(b) ? 0 : 1;
                if (ea !== eb) return ea - eb;
                const pa = activePrioSet ? (activePrioSet.has(normalizeWord(a)) ? 0 : 1) : 0;
                const pb = activePrioSet ? (activePrioSet.has(normalizeWord(b)) ? 0 : 1) : 0;
                if (pa !== pb) return pa - pb;
                const sa = (isStrictChoiceMatch(a) ? 0 : 10) + (itIeYCoreSet.has(normalizeVocabWord(a)) ? 0 : 5) + (itIeYTeacherWordSet.has(normalizeVocabWord(a)) ? 0 : 1);
                const sb = (isStrictChoiceMatch(b) ? 0 : 10) + (itIeYCoreSet.has(normalizeVocabWord(b)) ? 0 : 5) + (itIeYTeacherWordSet.has(normalizeVocabWord(b)) ? 0 : 1);
                if (sa !== sb) return sa - sb;
                const na = normalizeWord(a), nb = normalizeWord(b);
                if (na.length !== nb.length) return na.length - nb.length;
                return na.localeCompare(nb, "fr");
              });
              if (matches.length > 3) matches = matches.slice(0, 3);
              if (matches.length === 1) {
                let resolvedWord = matches[0];
                // Plan 5 : accord pluriel automatique après un déterminant ou nombre pluriel
                const beforeForPlural = String(qForBlanks).slice(Math.max(0, entry.index - 24), entry.index).toLowerCase();
                const hasPluralContext = /(?:^|[\s|;,\n])(?:les|des|mes|tes|ses|ces|nos|vos|leurs|plusieurs|quelques|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|onze|douze|treize|quatorze|quinze|seize|vingt|cents|mille|[2-9]|\d{2,})\s+$/i.test(beforeForPlural);
                const nonPluralizable = /^(?:sisc|hisc|paddy|radis|bruit|huit|minuit|midi|ici|oui|puis|ainsi|aussi|merci|dix|six|gris|pris|ris|mis|lit|fit|dit|vit|rit|cuit|luit|fuit|suit|ecrit|écrit|decrit|décrit|traduit|interdit|conduit|produit|reduit|réduit|finit|choisit|remplit|reussit|réussit|grandit|sortit|partit|sourit|déjà|deja)$/i.test(resolvedWord);
                const isVerbLike = /(?:er|ir|re)$/i.test(resolvedWord) || /\b(?:il|elle|on)\s+$/i.test(beforeForPlural);
                if (hasPluralContext && !nonPluralizable && !isVerbLike && !/[sxz]$/i.test(resolvedWord)) {
                  resolvedWord = resolvedWord + "s";
                }
                // Plan 9 : conservation de la majuscule initiale du fragment
                const rawFragCore = elidedPrefix ? fragment.slice(2) : fragment;
                if (/^[A-ZÉÈÊËÀÂÎÏÔÙÛÜ]/.test(rawFragCore)) {
                  resolvedWord = resolvedWord.charAt(0).toUpperCase() + resolvedWord.slice(1);
                }
                let finalPrefix = articlePrefix;
                const silentH = /^(?:hymne|habite|histoire|homme|heure|hôtel|hopital|hôpital|hiver|herbe|huile|honneur|hirondelle|horloge)/i.test(resolvedWord);
                if (/^(?:le|la)\s+$/i.test(finalPrefix) && (/^[aeiouàâäéèêëîïôöùûü]/i.test(resolvedWord) || silentH)) {
                  finalPrefix = finalPrefix.replace(/^(?:le|la)\s+$/i, "l'");
                }
                completed.push({ prefix: finalPrefix, word: resolvedWord, replacementPrefix: elidedPrefix ? articlePrefix : "", start: entry.index, end: entry.index + fragment.length });
              } else if (matches.length > 1) {
                completed.push({ prefix: articlePrefix, word: matches.join(" / "), replacementPrefix: elidedPrefix ? articlePrefix : "", start: entry.index, end: entry.index + fragment.length });
              } else {
                unresolvedFragments.push(fragment);
              }
            }
            if (invalidCharFragments.length) {
              return finalizeReply(selectedLang, "Certains caractères ne sont pas des lettres (" + invalidCharFragments.join(" | ") + "). Réécris les mots uniquement avec des lettres et des pointillés.");
            }
            if (properNounFragments.length) {
              return finalizeReply(selectedLang, "Cet exercice concerne les mots communs français, pas les prénoms ni les noms de lieux. Donne des noms communs à compléter.");
            }
            if (emptyBlankOnly.length) {
              return finalizeReply(selectedLang, "Il manque les lettres du début ou de la fin du mot. Donne un exemple comme l..., nu... ou st...lo.");
            }
            if (unresolvedFragments.length) {
              const unresolvedText = unresolvedFragments.join(" | ");
              const clarification = selectedLang === "en" ? "I could not recognize these words: " + unresolvedText + ". Check the spelling or add a letter."
                : selectedLang === "es" ? "No reconozco estas palabras: " + unresolvedText + ". Revisa la ortografía o añade una letra."
                : selectedLang === "zh" ? "无法识别这些词：" + unresolvedText + "。请检查拼写或补充一个字母。"
                : selectedLang === "mg" ? "Tsy fantatro ireto teny ireto: " + unresolvedText + ". Hamarino ny tsipelina na manampia litera iray."
                : "Je ne reconnais pas ces mots dans mon vocabulaire : " + unresolvedText + ". Vérifie l'orthographe ou ajoute une lettre.";
              return finalizeReply(selectedLang, clarification);
            }
            if (completed.length === itIeYFragmentEntries.length) {
              let reconstructed = qForBlanks;
              completed.slice().sort((a, b) => b.start - a.start).forEach(item => {
                reconstructed = reconstructed.slice(0, item.start) + (item.replacementPrefix || "") + item.word + reconstructed.slice(item.end);
              });
              const firstFragStart = completed.length ? Math.min(...completed.map(item => item.start)) : reconstructed.length;
              const lastFragEnd = completed.length ? Math.max(...completed.map(item => item.end + ((item.replacementPrefix || "") + item.word).length - (item.end - item.start))) : 0;
              const colonBeforeFrag = reconstructed.lastIndexOf(":", firstFragStart);
              const colonAfterFrag = reconstructed.indexOf(":", lastFragEnd);
              // Plan 10 : gère la consigne placée avant ou après les mots à compléter
              let answer = "";
              if (colonBeforeFrag >= 0) {
                answer = reconstructed.slice(colonBeforeFrag + 1);
              } else if (colonAfterFrag >= 0 && /(compl[eéè]t|rempl|it|ie|y|orthograph|chois)/i.test(reconstructed.slice(colonAfterFrag + 1))) {
                answer = reconstructed.slice(0, colonAfterFrag);
              } else {
                const stripped = reconstructed.replace(/^(?:peux[- ]tu\s+|peus[- ]tu\s+|j'ai\s+besoin\s+que\s+tu\s+|aide[- ]moi\s+(?:à|a)\s+)?(?:compl[eéè]t\w*|rempl\w*|mets?|met|mes|ajoute\w*|trouve\w*|termine\w*|finis?|corrige\w*|corige\w*)(?:\s+(?:ces|les)\s+(?:mots?|phrases?))?(?:\s+(?:par|avec|en\s+utilisant))?(?:\s+(?:it|ie|y|i)(?:[\s,;/]+(?:ou\s+)?(?:it|ie|y|i))*)?\s+/i, "").trim();
                answer = (stripped && stripped !== reconstructed) ? stripped : completed.map(item => item.prefix + item.word).join(" | ");
              }
              if (answer.includes("\n")) {
                answer = answer
                  .split(/\r?\n/)
                  .map(line => line.trim().replace(/^\s*[-–—]+\s*/, "").replace(/\s*\|\s*/g, " | "))
                  .filter(Boolean)
                  .join("\n");
              } else {
                answer = answer.trim()
                  .replace(/^\s*[-–—]+\s*/, "")
                  .replace(/\s*[,;|]\s*/g, " | ")
                  .trim();
              }
              // Plan 11 : mémorisation des explications de la dernière complétion pour "pourquoi ?" / "explique"
              if (typeof globalThis !== "undefined") {
                const explParts = completed.map(item => {
                  const rawW = item.word.split(" / ")[0];
                  const nw = normalizeWord(rawW);
                  if (activeOrthoDef && activeOrthoDef.id !== "ie-y-it") {
                    const hit = activeOrthoDef.choices.find(ch => nw.includes(ch));
                    return hit ? `${rawW} → s'écrit avec « ${hit} » (${activeOrthoDef.label})` : `${rawW} → graphie courante (${activeOrthoDef.label})`;
                  }
                  if (/it$/i.test(nw)) return `${rawW} → se termine par « it »`;
                  if (/ie$/i.test(nw)) return `${rawW} → se termine par « ie »`;
                  if (/y/.test(nw)) return `${rawW} → s'écrit avec « y »`;
                  return `${rawW} → graphie courante en français`;
                });
                globalThis.__leaLastItIeYExplanation = "Explication : " + explParts.join(" ; ") + ".";
              }
              // Plan 7 : remarque pédagogique douce si une faute simple est présente autour du trou
              const gentleNotes = [];
              if (/\b(?:le|la)\s+trous\b/i.test(answer)) gentleNotes.push("« le trous » → on écrit « le trou » (sans « s » au singulier)");
              if (/\bdeja\b/i.test(answer)) gentleNotes.push("« deja » → s'écrit « déjà »");
              if (/\becole\b/i.test(answer)) gentleNotes.push("« ecole » → s'écrit « école »");
              if (gentleNotes.length && selectedLang === "fr") {
                answer += "\n(Petite remarque : " + gentleNotes.join(" ; ") + ".)";
              }
              return finalizeReply(selectedLang, answer);
            }
          }
          const analysis = detectLeaIntents(q);
          const intents = analysis.intents;
          const seed = conversationHistory.length + q.length + selectedDur;
          const negFood = /\b(ne|n|pas|plus|jamais|aucun|aucune|no)\b.{0,24}\b(faim|manger|repas|plat|aime|adore|hambre|comer)\b/.test(
            norm2
          ) || /(不饿|不想吃)/.test(norm2);
          if (taughtNow && taughtNow.kind === "rule") {
            const ack = {
              fr: `C'est not\xE9 et retenu ! D\xE8s que tu diras \xAB ${taughtNow.triggerRaw} \xBB, je saurai te r\xE9pondre naturellement.`,
              en: `Got it and remembered! Next time you say "${taughtNow.triggerRaw}", I will answer naturally.`,
              es: `\xA1Entendido y guardado! Cuando digas \xAB${taughtNow.triggerRaw}\xBB, te responder\xE9 con gusto.`,
              zh: `\u6211\u8BB0\u4F4F\u5566\uFF01\u4E0B\u6B21\u4F60\u8BF4\u201C${taughtNow.triggerRaw}\u201D\u65F6\uFF0C\u6211\u4F1A\u81EA\u7136\u5730\u8FD9\u6837\u56DE\u7B54\u4F60\u3002`,
              mg: `Voaray sy voatadidy! Rehefa miteny hoe \xAB ${taughtNow.triggerRaw} \xBB ianao dia hamaly avy hatrany aho.`
            };
            return finalizeReply(selectedLang, ack[selectedLang]);
          }
          if (taughtNow && taughtNow.kind === "fact") {
            const ack = {
              fr: "C'est bien retenu dans ma m\xE9moire ! Tu peux me le redemander plus tard.",
              en: "Got it! I have saved that in my memory for our conversations.",
              es: "\xA1Perfecto, lo tengo guardado en mi memoria! Puedes pregunt\xE1rmelo m\xE1s adelante.",
              zh: "\u6211\u5DF2\u7ECF\u8BB0\u5728\u5FC3\u91CC\u4E86\uFF01\u4EE5\u540E\u6211\u4EEC\u53EF\u4EE5\u968F\u65F6\u7EE7\u7EED\u804A\u8FD9\u4E2A\u3002",
              mg: "Voatadidiko tsara izany! Afaka manontany ahy momba izany ianao any aoriana."
            };
            return finalizeReply(selectedLang, ack[selectedLang]);
          }
          const rules = memoryFacts.taughtRules || [];
          for (let i = rules.length - 1; i >= 0; i--) {
            const r = rules[i];
            if (!r.triggerNorm) continue;
            if (norm2 === r.triggerNorm || ` ${norm2} `.includes(` ${r.triggerNorm} `) || containsChinese(r.triggerNorm) && norm2.includes(r.triggerNorm)) {
              return finalizeReply(selectedLang, r.reply);
            }
          }
          const activeQuizReply = handleActiveQuizTurn(
            q,
            norm2,
            selectedLang,
            memoryFacts,
            seed
          );
          if (activeQuizReply) {
            return finalizeReply(selectedLang, activeQuizReply);
          }
          if (memoryFacts.lastOpenQuestion && /(quiz|question|entraîner|entrainer|pratique|practi|测验|提问|练习|fanontaniana)/.test(
            normalizeStr(memoryFacts.lastOpenQuestion)
          ) && isYesAffirmation(norm2)) {
            const cat = memoryFacts.lastQuestionCategory === "nothing_special" || memoryFacts.lastQuestionCategory === "farewell" || memoryFacts.lastQuestionCategory === "thanks" || memoryFacts.lastQuestionCategory === "apology" ? memoryFacts.lastQuestionCategory : "all";
            return finalizeReply(
              selectedLang,
              startGreetingQuiz(cat, selectedLang, memoryFacts, seed)
            );
          }
          if (/(tu te souviens|tu te rappelles|qu est ce que tu sais sur moi|que sais tu de moi|what do you remember|do you remember|que recuerdas|que sabes de mi|你还记得|你记得什么|mahatsiaro)/.test(
            norm2
          )) {
            return finalizeReply(selectedLang, leaDescribeMemory(memoryFacts, leaLongHistory));
          }
          if (/(resume notre|resume nos|summary of our|summarize our|resume la discussion|resumen de|总结一下|对话摘要)/.test(
            norm2
          )) {
            return finalizeReply(
              selectedLang,
              leaBuildHistorySummary(selectedLang, memoryFacts, leaLongHistory)
            );
          }
          if (/(raconte une histoire|tell me a story|cuentame una historia|讲个故事|故事|tantara)/.test(norm2)) {
            const stories = {
              fr: "Imagine une \xE9l\xE8ve qui d\xE9couvre un vieux carnet dans la biblioth\xE8que de son \xE9cole. Chaque page lui propose une \xE9nigme et une nouvelle comp\xE9tence. Elle d\xE9cide de r\xE9soudre la premi\xE8re \xE9nigme avec patience. \xC0 ton avis, que trouve-t-elle dans le carnet ?",
              en: "Imagine a student who finds an old notebook in the school library. Each page offers a riddle and a new skill. She decides to solve the first riddle patiently. What do you think she finds inside?",
              es: "Imagina a una estudiante que encuentra un cuaderno antiguo en la biblioteca de su escuela. Cada p\xE1gina contiene un acertijo y una nueva habilidad. \xBFQu\xE9 crees que encuentra?",
              zh: "\u60F3\u8C61\u4E00\u4F4D\u5B66\u751F\u5728\u5B66\u6821\u56FE\u4E66\u9986\u53D1\u73B0\u4E00\u672C\u65E7\u7B14\u8BB0\u672C\u3002\u6BCF\u4E00\u9875\u90FD\u6709\u4E00\u9053\u8C1C\u9898\u548C\u4E00\u9879\u65B0\u6280\u80FD\u3002\u4F60\u89C9\u5F97\u5979\u4F1A\u53D1\u73B0\u4EC0\u4E48\uFF1F",
              mg: "Alaivo sary an-tsaina ny mpianatra iray nahita kahie tranainy tao amin\u2019ny tranombokin\u2019ny sekoly. Misy ankamantatra sy fahaiza-manao vaovao isaky ny pejy. Inona araka ny hevitrao no ho hitany?"
            };
            memoryFacts.lastOpenQuestion = stories[selectedLang];
            return finalizeReply(selectedLang, stories[selectedLang]);
          }
          if (/(quiz|question).*(math|calcul|grammaire|conjugaison)/.test(norm2)) {
            const quizzes = {
              fr: "Petit quiz : 1) Quel est le contraire de \xAB g\xE9n\xE9reux \xBB ? 2) Combien font 7 \xD7 8 ? 3) Dans une phrase, quel est le r\xF4le d'un verbe ? R\xE9ponds une question \xE0 la fois et je corrigerai avec une explication.",
              en: "Quick quiz: 1) What is the opposite of generous? 2) What is 7 \xD7 8? 3) What does a verb do in a sentence? Answer one at a time and I will explain.",
              es: "Peque\xF1o cuestionario: 1) \xBFCu\xE1l es el contrario de generoso? 2) \xBFCu\xE1nto es 7 \xD7 8? 3) \xBFQu\xE9 funci\xF3n tiene un verbo? Responde una por una.",
              zh: "\u5C0F\u6D4B\u9A8C\uFF1A1\uFF09\u201C\u6177\u6168\u201D\u7684\u53CD\u4E49\u8BCD\u662F\u4EC0\u4E48\uFF1F2\uFF097\xD78\u7B49\u4E8E\u591A\u5C11\uFF1F3\uFF09\u52A8\u8BCD\u5728\u53E5\u5B50\u4E2D\u6709\u4EC0\u4E48\u4F5C\u7528\uFF1F\u8BF7\u9010\u9898\u56DE\u7B54\u3002",
              mg: "Fanadinana kely: 1) Inona no mifanohitra amin\u2019ny hoe malala-tanana? 2) Firy ny 7 \xD7 8? 3) Inona no asan\u2019ny matoanteny ao anaty fehezanteny? Valio tsirairay."
            };
            return finalizeReply(selectedLang, quizzes[selectedLang]);
          }
          const quizReq = detectQuizStartRequest(norm2);
          if (quizReq) {
            return finalizeReply(
              selectedLang,
              startGreetingQuiz(quizReq.category, selectedLang, memoryFacts, seed)
            );
          }
          if (/(mot du jour|word of the day|palabra del dia|今日词语|teny androany)/.test(norm2)) {
            const words = {
              fr: "Mot du jour : \xAB pers\xE9v\xE9rance \xBB. Cela signifie continuer ses efforts malgr\xE9 les difficult\xE9s. Exemple : la pers\xE9v\xE9rance aide \xE0 progresser chaque jour. Peux-tu inventer une phrase avec ce mot ?",
              en: "Word of the day: 'perseverance'. It means continuing your efforts despite difficulties. Example: perseverance helps you improve every day. Can you make a sentence with it?",
              es: "Palabra del d\xEDa: \xABperseverancia\xBB. Significa continuar esforz\xE1ndose a pesar de las dificultades. \xBFPuedes crear una frase con esta palabra?",
              zh: "\u4ECA\u65E5\u8BCD\u8BED\uFF1A\u575A\u6301\u3002\u610F\u601D\u662F\u9047\u5230\u56F0\u96BE\u65F6\u4ECD\u7136\u7EE7\u7EED\u52AA\u529B\u3002\u4F60\u80FD\u7528\u201C\u575A\u6301\u201D\u9020\u4E00\u4E2A\u53E5\u5B50\u5417\uFF1F",
              mg: "Teny androany: \xABfaharetana\xBB. Midika hoe manohy miezaka na dia misy fahasarotana aza. Afaka manao fehezanteny amin'izany ve ianao?"
            };
            return finalizeReply(selectedLang, words[selectedLang]);
          }
          const overviewCat = detectLessonOverviewRequest(norm2);
          if (overviewCat) {
            return finalizeReply(
              selectedLang,
              buildLessonOverviewReply(overviewCat, selectedLang, memoryFacts)
            );
          }
          const lessonMatch = detectGreetingLessonExpression(q, norm2);
          if (lessonMatch && norm2.split(/\s+/).filter(Boolean).length <= 14) {
            const lessonReply = buildGreetingLessonReply(
              selectedLang,
              lessonMatch,
              seed,
              memoryFacts.userName,
              memoryFacts
            );
            return finalizeReply(selectedLang, lessonReply);
          }
          if (norm2 === "salut" && memoryFacts.lastQuestionCategory === "farewell" && /[!]/.test(q)) {
            const byeReply = buildGreetingLessonReply(
              selectedLang,
              { category: "farewell", subType: "farewell_general", matchedTerm: "salut" },
              seed,
              memoryFacts.userName,
              memoryFacts
            );
            return finalizeReply(selectedLang, byeReply);
          }
          const gwMatch = detectGreetingAndWellbeing(q);
          const wordCount = norm2.split(/\s+/).filter(Boolean).length;
          const hasPageOrQuestionAsk = /(cette page|cette lecon|ce cours|explique|esta pagina|explica|这页|解释|programme|pourquoi|comment\s+(?:faire|calculer|ecrire|dessiner)|quel\s+est|quelle\s+est|combien|qu['’]est[- ]ce)/.test(
            norm2
          ) && !gwMatch.asksHowAreYou;
          const isPureGreetingOrWellbeing = (gwMatch.hasGreeting || gwMatch.asksHowAreYou || gwMatch.saysDoingWell) && wordCount <= 12 && !hasPageOrQuestionAsk && !intents.some((i) => i !== "thanks" && i !== "mood");
          if (isPureGreetingOrWellbeing) {
            const gwReply = buildGreetingWellbeingReply(
              selectedLang,
              gwMatch,
              seed,
              memoryFacts.userName
            );
            if (gwReply) {
              memoryFacts.lastOpenQuestion = gwReply;
              memoryFacts.lastQuestionCategory = "greeting";
              return finalizeReply(selectedLang, gwReply);
            }
          }
          if (/(comment dit on|como se dice|how do you say|tradu|translate|que veut dire|meaning of|que significa|significa|什么意思|怎么说|翻译|adika)/.test(
            norm2
          )) {
            const matchTarget = norm2.includes("anglais") || norm2.includes("english") || norm2.includes("ingles") || norm2.includes("\u82F1\u8BED") ? "en" : norm2.includes("espagnol") || norm2.includes("spanish") || norm2.includes("espanol") || norm2.includes("\u897F\u73ED\u7259\u8BED") ? "es" : norm2.includes("chinois") || norm2.includes("chinese") || norm2.includes("chino") || norm2.includes("\u4E2D\u6587") || norm2.includes("\u6C49\u8BED") || norm2.includes("mandarin") ? "zh" : norm2.includes("malagasy") || norm2.includes("malgache") ? "mg" : norm2.includes("francais") || norm2.includes("french") || norm2.includes("frances") || norm2.includes("\u6CD5\u8BED") ? "fr" : selectedLang;
            const matchWord = (q.match(
              /(?:dit[- ]on|como se dice|how do you say|traduire|traduis|translate|que significa|significa|veut dire)\s+[«"']?(.+?)[»"']?(?:\s+(?:en|to|a|in)\s+(?:fran[cç]ais|anglais|espagnol|espa[ñn]ol|chinois|chino|malagasy|french|english|spanish|chinese))?[?!.]*$/i
            ) || [])[1] || (q.match(/^(.+?)(?:是什么意思|怎么说)[？?]*$/) || [])[1];
            const followUpAsk = {
              fr: " Veux-tu que je te pose une question avec cette expression ?",
              en: " Would you like a quick practice question with this expression?",
              es: " \xBFQuieres que te haga una pregunta con esta expresi\xF3n?",
              zh: " \u8981\u6211\u7528\u8FD9\u4E2A\u8868\u8FBE\u8003\u8003\u4F60\u5417\uFF1F",
              mg: " Te hanao fanontaniana kely amin'io teny io ve ianao?"
            };
            if (matchWord) {
              const key = normalizeStr(matchWord);
              const entry = lexicon[key] || lexicon[key.replace(/s$/, "")];
              if (entry) {
                const resText = (entry[matchTarget] || entry.fr) + followUpAsk[selectedLang];
                memoryFacts.lastOpenQuestion = resText;
                return finalizeReply(selectedLang, resText);
              }
            }
            const matchedLexKey = Object.keys(lexicon).slice().sort((a, b) => b.length - a.length).find((k) => {
              const nk = normalizeStr(k);
              return nk.length >= 2 && (containsChinese(nk) ? norm2.includes(nk) : ` ${norm2} `.includes(` ${nk} `));
            });
            if (matchedLexKey) {
              const entry = lexicon[matchedLexKey];
              const resText = (entry[matchTarget] || entry.fr) + followUpAsk[selectedLang];
              memoryFacts.lastOpenQuestion = resText;
              return finalizeReply(selectedLang, resText);
            }
          }
          if (/(memoire|fenetre de contexte|retiens|retient|tokens|historique|plus haut|enregistre|memoria|记住|历史)/.test(
            norm2
          )) {
            const taughtMatch = (memoryFacts.taughtFacts || []).slice().reverse().find((f) => {
              const words = normalizeStr(f).split(/\s+/).filter((w) => w.length >= 3);
              return words.some((w) => norm2.includes(w));
            });
            if (taughtMatch) {
              return finalizeReply(selectedLang, taughtMatch);
            }
            const n = conversationHistory.length;
            const messages = {
              fr: `Je conserve localement les derniers \xE9changes et ce que tu m'enseignes sur cet appareil. Notre historique contient actuellement ${n} messages.`,
              en: `I keep recent messages and what you teach me locally on this device. Our history currently contains ${n} messages.`,
              es: `Guardo localmente los mensajes recientes y lo que me ense\xF1as en este dispositivo. El historial contiene ${n} mensajes.`,
              zh: `\u6211\u4F1A\u5728\u672C\u5730\u8BBE\u5907\u4E0A\u4FDD\u5B58\u6700\u8FD1\u7684\u5BF9\u8BDD\u548C\u4F60\u6559\u6211\u7684\u5185\u5BB9\u3002\u76EE\u524D\u5386\u53F2\u8BB0\u5F55\u6709 ${n} \u6761\u6D88\u606F\u3002`,
              mg: `Tehiriziko eto amin'ity fitaovana ity ny resaka farany sy izay ampianarinao ahy. Misy hafatra ${n} ao amin'ny tantarantsika.`
            };
            return finalizeReply(selectedLang, messages[selectedLang]);
          }
          if (/(quel est|rappelle|qu ai je dit|notre plat|mon prenom|mon nom|cual es|mi nombre|我叫什么|我们吃的菜)/.test(
            norm2
          )) {
            if ((norm2.includes("plat") || norm2.includes("plato") || norm2.includes("\u83DC")) && memoryFacts.currentDish) {
              const msg = {
                fr: `Je me souviens de notre plat : ${memoryFacts.currentDish}. Tu veux encore parler de cuisine ?`,
                en: `I remember our dish: ${memoryFacts.currentDish}. Would you like to talk about food again?`,
                es: `Recuerdo nuestro plato: ${memoryFacts.currentDish}. \xBFQuieres hablar de comida otra vez?`,
                zh: `\u6211\u8BB0\u5F97\u6211\u4EEC\u63D0\u5230\u7684\u83DC\u662F\uFF1A${memoryFacts.currentDish}\u3002\u4F60\u8FD8\u60F3\u804A\u7F8E\u98DF\u5417\uFF1F`,
                mg: `Tsaroako ilay sakafo noresahintsika: ${memoryFacts.currentDish}. Te hiresaka sakafo indray ve ianao?`
              };
              return finalizeReply(selectedLang, msg[selectedLang]);
            }
            if (/(prenom|nom|nombre|name|名字)/.test(norm2) && memoryFacts.userName) {
              const msg = {
                fr: `Tu m'as dit que tu t'appelais ${memoryFacts.userName}. Comment puis-je t'aider aujourd'hui ?`,
                en: `You told me your name is ${memoryFacts.userName}. How can I help you today?`,
                es: `Me dijiste que te llamas ${memoryFacts.userName}. \xBFC\xF3mo puedo ayudarte hoy?`,
                zh: `\u4F60\u544A\u8BC9\u8FC7\u6211\uFF0C\u4F60\u7684\u540D\u5B57\u662F ${memoryFacts.userName}\u3002\u4F60\u4ECA\u5929\u60F3\u5B66\u4EC0\u4E48\u5462\uFF1F`,
                mg: `Nilaza tamiko ianao fa ${memoryFacts.userName} no anaranao. Inona no tianao hatao androany?`
              };
              return finalizeReply(selectedLang, msg[selectedLang]);
            }
          }
          const matchingFact = (memoryFacts.taughtFacts || []).slice().reverse().find((f) => {
            const fWords = normalizeStr(f).split(/\s+/).filter((w) => w.length >= 4 || containsChinese(w));
            return fWords.filter((w) => norm2.includes(w)).length >= 1;
          });
          if (matchingFact && !/(cette page|ce cours|explique cette page)/.test(norm2)) {
            return finalizeReply(selectedLang, matchingFact);
          }
          if (/(explique plus|developpe|more details|mas detalles|详细说说|hazavao bebe kokoa)/.test(
            norm2
          ) && conversationHistory.length) {
            const previous = conversationHistory.slice().reverse().find((x) => x.role === "user");
            if (previous) {
              const more = {
                fr: `Je reprends ton sujet pr\xE9c\xE9dent : \xAB ${previous.text.slice(0, 150)} \xBB. Pour aller plus loin, je peux le d\xE9composer en \xE9tapes, donner un exemple concret, puis v\xE9rifier ce que tu as compris. Par quoi veut-on commencer ?`,
                en: `Let's continue your previous topic: '${previous.text.slice(0, 150)}'. I can break it into steps, give an example, and check your understanding. Where shall we start?`,
                es: `Continuemos con tu tema anterior: \xAB${previous.text.slice(0, 150)}\xBB. Puedo explicarlo paso a paso y dar un ejemplo. \xBFPor d\xF3nde empezamos?`,
                zh: `\u6211\u4EEC\u7EE7\u7EED\u4E0A\u4E00\u4E2A\u8BDD\u9898\uFF1A\u201C${previous.text.slice(0, 80)}\u201D\u3002\u6211\u53EF\u4EE5\u5206\u6B65\u9AA4\u89E3\u91CA\u5E76\u4E3E\u4F8B\u3002\u4F60\u60F3\u5148\u770B\u54EA\u4E00\u90E8\u5206\uFF1F`,
                mg: `Tohizantsika ilay lohahevitra teo aloha: \xAB${previous.text.slice(0, 150)}\xBB. Hazavaiko tsikelikely ary hanome ohatra aho. Aiza no hanombohana?`
              };
              return finalizeReply(selectedLang, more[selectedLang]);
            }
          }
          if (/synonyme|autrement|un autre mot|sinonimo|近义词/.test(norm2)) {
            const word = norm2.split(" ").slice(-1)[0];
            const syn = {
              grand: ["immense", "vaste", "g\xE9ant", "large"],
              content: ["joyeux", "ravi", "heureux", "enthousiaste"],
              rapide: ["vite", "prompt", "v\xE9loce"],
              beau: ["joli", "magnifique", "splendide"],
              petit: ["minuscule", "court", "r\xE9duit"]
            };
            const key = Object.keys(syn).find((k) => k === word || norm2.includes(k));
            const list = key ? syn[key] : null;
            if (list) {
              const lead = {
                fr: "Voici quelques synonymes : ",
                en: "Here are some synonyms: ",
                es: "Aqu\xED tienes sin\xF3nimos: ",
                zh: "\u8FD9\u4E9B\u662F\u8FD1\u4E49\u8BCD\uFF1A",
                mg: "Ireto misy teny mitovitovy hevitra: "
              };
              return finalizeReply(selectedLang, lead[selectedLang] + list.join(", ") + ".");
            }
          }
          if (/contraire|oppose|antonyme|contrario|opposite|反义词/.test(norm2)) {
            const opposites = {
              chaud: "froid",
              grand: "petit",
              rapide: "lent",
              clair: "sombre",
              heureux: "triste",
              ouvert: "ferm\xE9"
            };
            const key = Object.keys(opposites).find((k) => norm2.includes(k));
            if (key) {
              const t = {
                fr: `Le contraire de ${key} est ${opposites[key]}.`,
                en: `The opposite of ${key} is ${opposites[key]}.`,
                es: `Lo contrario de ${key} es ${opposites[key]}.`,
                zh: `${key} \u7684\u53CD\u4E49\u8BCD\u662F ${opposites[key]}\u3002`,
                mg: `Ny mifanohitra amin'ny ${key} dia ${opposites[key]}.`
              };
              return finalizeReply(selectedLang, t[selectedLang]);
            }
          }
          if (/devinette|enigme|qui suis je|riddle|adivinanza|猜谜/.test(norm2)) {
            const riddles = {
              fr: "Devinette : je suis jaune, je brille dans le ciel et je r\xE9chauffe la Terre. Qui suis-je ?",
              en: "Riddle: I am yellow, I shine in the sky and warm the Earth. What am I?",
              es: "Adivinanza: soy amarillo, brillo en el cielo y caliento la Tierra. \xBFQu\xE9 soy?",
              zh: "\u731C\u8C1C\uFF1A\u6211\u5448\u9EC4\u8272\uFF0C\u6302\u5728\u5929\u7A7A\u4E2D\uFF0C\u7ED9\u5730\u7403\u5E26\u6765\u6E29\u6696\u3002\u6211\u662F\u4EC0\u4E48\uFF1F",
              mg: "Ankamantatra: mavo aho, mamirapiratra eny an-danitra ary manafana ny Tany. Inona aho?"
            };
            return finalizeReply(selectedLang, riddles[selectedLang]);
          }
          const responses = [];
          if (gwMatch.hasGreeting || gwMatch.asksHowAreYou || gwMatch.saysDoingWell) {
            const gwIntro = buildGreetingWellbeingReply(
              selectedLang,
              gwMatch,
              seed,
              memoryFacts.userName
            );
            if (gwIntro) responses.push(gwIntro);
          }
          intents.forEach((intent) => {
            if (intent === "food" && negFood) {
              const m = {
                fr: "D'accord, tu n'as pas faim pour le moment. De quel autre sujet veux-tu parler ?",
                en: "All right, you are not hungry right now. What else would you like to talk about?",
                es: "De acuerdo, ahora no tienes hambre. \xBFDe qu\xE9 otro tema quieres hablar?",
                zh: "\u597D\u7684\uFF0C\u4F60\u73B0\u5728\u4E0D\u997F\u3002\u4F60\u60F3\u804A\u522B\u7684\u8BDD\u9898\u5417\uFF1F",
                mg: "Ekena, tsy noana ianao amin'izao. Inona indray no tianao horesahina?"
              };
              responses.push(m[selectedLang]);
              return;
            }
            const bank = LEA_DAILY_BANK[selectedLang];
            if (intent in bank) {
              responses.push(
                leaPick(bank[intent], seed + responses.length * 7)
              );
            }
          });
          if (/(pourquoi|por que|why|为什么|nahoana)/.test(norm2)) {
            const m = {
              fr: "Pour r\xE9pondre \xE0 \xAB pourquoi \xBB, je vais chercher la cause ou la raison. Peux-tu pr\xE9ciser ton exemple ?",
              en: "For a 'why' question, I will explain the cause or reason. Can you share an example?",
              es: "Para responder a \xABpor qu\xE9\xBB, explicar\xE9 la causa o la raz\xF3n. \xBFPuedes dar un ejemplo?",
              zh: "\u56DE\u7B54\u201C\u4E3A\u4EC0\u4E48\u201D\u65F6\uFF0C\u6211\u4F1A\u8BF4\u660E\u539F\u56E0\u3002\u4F60\u53EF\u4EE5\u544A\u8BC9\u6211\u5177\u4F53\u4F8B\u5B50\u5417\uFF1F",
              mg: "Raha manontany hoe \xAB nahoana \xBB, dia hazavaiko ny antony. Azonao omena ohatra ve?"
            };
            responses.push(m[selectedLang]);
          } else if (/(comment|como|how|怎么|怎样|ahoana)/.test(norm2) && !gwMatch.asksHowAreYou) {
            const m = {
              fr: "Pour \xAB comment \xBB, je peux pr\xE9senter une m\xE9thode en quelques \xE9tapes. Sur quel point pr\xE9cis veux-tu commencer ?",
              en: "For 'how', I can explain a method in a few steps. Which part would you like to start with?",
              es: "Para \xABc\xF3mo\xBB, puedo explicar un m\xE9todo en unos pasos. \xBFPor qu\xE9 parte empezamos?",
              zh: "\u5BF9\u4E8E\u201C\u600E\u6837\u201D\uFF0C\u6211\u53EF\u4EE5\u5206\u6B65\u9AA4\u8BF4\u660E\u65B9\u6CD5\u3002\u4F60\u60F3\u5148\u4ECE\u54EA\u4E00\u6B65\u5F00\u59CB\uFF1F",
              mg: "Raha \xAB ahoana \xBB, dia afaka manazava dingana vitsivitsy aho. Aiza no tianao hanombohana?"
            };
            responses.push(m[selectedLang]);
          } else if (/(quand|cuando|when|where|donde|什么时候|哪里|\bou\b)/.test(norm2)) {
            const m = {
              fr: "Ta question porte sur un moment ou un lieu ; pr\xE9cise lequel si tu le peux.",
              en: "Your question is about a time or a place; please specify which one if you can.",
              es: "Tu pregunta trata de un momento o un lugar; precisa cu\xE1l si puedes.",
              zh: "\u4F60\u7684\u95EE\u9898\u6D89\u53CA\u65F6\u95F4\u6216\u5730\u70B9\uFF1B\u5982\u679C\u53EF\u4EE5\uFF0C\u8BF7\u8BF4\u660E\u5177\u4F53\u662F\u54EA\u4E00\u4E2A\u3002",
              mg: "Momba ny fotoana na toerana ny fanontanianao; lazao mazava kokoa raha azonao atao."
            };
            responses.push(m[selectedLang]);
          }
          const matchedPages = [];
          programIndex.forEach((p) => {
            if (p.route === "/") return;
            const nt = normalizeStr(p.title + " " + p.text);
            const words = norm2.split(" ").filter((w) => w.length >= 3);
            let sc = 0;
            words.forEach((w) => {
              if (nt.includes(w)) sc += 5;
            });
            if (sc >= 10) matchedPages.push({ p, sc });
          });
          matchedPages.sort((a, b) => b.sc - a.sc);
          const topPages = matchedPages.slice(0, 3);
          const isCurrentPageAsk = /(cette page|cette lecon|ce cours|explique|esta pagina|explica|这页|解释)/.test(
            norm2
          );
          const links = [];
          if (topPages.length || isCurrentPageAsk) {
            topPages.forEach((item) => links.push({ title: item.p.title, route: item.p.route }));
            const labels = {
              fr: "Le\xE7on correspondante",
              en: "Related lesson",
              es: "Lecci\xF3n relacionada",
              zh: "\u76F8\u5173\u8BFE\u7A0B",
              mg: "Lesona mifandraika"
            };
            const lead = {
              fr: `Voici une explication adapt\xE9e \xE0 la dur\xE9e choisie (${selectedDur} min).`,
              en: `Here is an explanation adapted to your selected duration (${selectedDur} min).`,
              es: `Aqu\xED tienes una explicaci\xF3n adaptada a la duraci\xF3n elegida (${selectedDur} min).`,
              zh: `\u8FD9\u662F\u6839\u636E\u4F60\u9009\u62E9\u7684\u65F6\u957F\uFF08${selectedDur}\u5206\u949F\uFF09\u51C6\u5907\u7684\u8BF4\u660E\u3002`,
              mg: `Ity misy fanazavana mifanaraka amin'ny fotoana nofidinao (${selectedDur} minitra).`
            };
            if (!responses.length) {
              responses.unshift(lead[selectedLang]);
            } else {
              responses[0] = `${responses[0]} ${lead[selectedLang]}`;
            }
            if (topPages.length) responses.push(`${labels[selectedLang]}: ${topPages[0].p.title}.`);
            if (currentPageText && isCurrentPageAsk) {
              if (selectedLang === "fr") {
                responses.push(currentPageText.slice(0, Math.min(260, selectedDur * 26)));
              } else {
                const pageNotice = {
                  fr: "",
                  en: "This page is part of the Grade 1 (11\xE8me) learning program: choose a subject button below to explore lessons, exercises, and drawings.",
                  es: "Esta p\xE1gina forma parte del programa de 11.\xBA grado: elige una materia abajo para ver lecciones, ejercicios y dibujos.",
                  zh: "\u8FD9\u4E00\u9875\u5C5E\u4E8E\u5341\u4E00\u5E74\u7EA7\u8BFE\u7A0B\u5185\u5BB9\uFF1A\u70B9\u51FB\u4E0B\u65B9\u7684\u79D1\u76EE\u6309\u94AE\u5373\u53EF\u67E5\u770B\u8BFE\u6587\u3001\u7EC3\u4E60\u548C\u7ED8\u753B\u6559\u7A0B\u3002",
                  mg: "Ity pejy ity dia tafiditra ao amin\u2019ny fandaharam-pianarana kilasy faha-11: safidio ny bokotra etsy ambany hijerena lesona sy fanazaran-tena."
                };
                if (pageNotice[selectedLang]) responses.push(pageNotice[selectedLang]);
              }
            }
          }
          if (!responses.length) {
            responses.push(leaPick(LEA_DAILY_BANK[selectedLang].open, seed));
          }
          const detailLimit = isCurrentPageAsk ? Math.max(2, selectedDur <= 5 ? 2 : selectedDur <= 10 ? 3 : 4) : selectedDur <= 5 ? 1 : selectedDur <= 10 ? 2 : selectedDur <= 15 ? 3 : 4;
          let finalText = responses.slice(0, detailLimit).join("\n\n");
          if (memoryFacts.currentDish && intents.includes("food") && !negFood) {
            const tail = {
              fr: `Je me souviens aussi de notre plat \xE9voqu\xE9 pr\xE9c\xE9demment : ${memoryFacts.currentDish}.`,
              en: `I also remember the dish we mentioned earlier: ${memoryFacts.currentDish}.`,
              es: `Tambi\xE9n recuerdo el plato que mencionamos antes: ${memoryFacts.currentDish}.`,
              zh: `\u6211\u4E5F\u8BB0\u5F97\u6211\u4EEC\u4E4B\u524D\u63D0\u5230\u7684\u83DC\uFF1A${memoryFacts.currentDish}\u3002`,
              mg: `Tsaroako koa ilay sakafo noresahintsika teo aloha: ${memoryFacts.currentDish}.`
            };
            finalText += "\n\n" + tail[selectedLang];
          }
          return finalizeReply(selectedLang, finalText, links);
        }
        function wordToPhoneticSteps(rawWord, rate = 0.88) {
          const f = 0.88 / (rate || 0.88);
          let target = String(rawWord || "");
          if (containsChinese(target)) {
            target = hanziToPinyin(target);
          }
          const low = target.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/['’]/g, "");
          const steps = [];
          const pushS = (v, ms) => {
            const prev = steps[steps.length - 1];
            const d = Math.round(ms * f);
            if (prev && prev.v === v) prev.ms = Math.min(240, prev.ms + Math.round(d * 0.5));
            else steps.push({ v, ms: d });
          };
          let i = 0;
          while (i < low.length) {
            const ch = low[i];
            const n2 = low.slice(i, i + 2);
            const n3 = low.slice(i, i + 3);
            if (!/[a-z]/.test(ch)) {
              i += 1;
              continue;
            }
            if (n3 === "eau" || n3 === "oeu") {
              pushS("round", 130);
              i += 3;
              continue;
            }
            if (n2 === "ph") {
              pushS("fv", 85);
              i += 2;
              continue;
            }
            if (n2 === "ou" || n2 === "oo" || n2 === "au" || n2 === "on" || n2 === "om" || n2 === "eu") {
              pushS("round", 125);
              i += 2;
              continue;
            }
            if (n2 === "oi" || n2 === "oy") {
              pushS("round", 85);
              pushS("wide", 105);
              i += 2;
              continue;
            }
            if (n2 === "an" || n2 === "am" || n2 === "en" || n2 === "em") {
              pushS("wide", 125);
              i += 2;
              continue;
            }
            if (n2 === "ai" || n2 === "ei" || n2 === "ee" || n2 === "ea" || n2 === "in" || n2 === "im") {
              pushS("spread", 120);
              i += 2;
              continue;
            }
            if (n2 === "ch" || n2 === "sh" || n2 === "th" || n2 === "qu" || n2 === "gn" || n2 === "zh") {
              pushS("medium", 90);
              i += 2;
              continue;
            }
            if (ch === "m" || ch === "b" || ch === "p") pushS("mbp", 80);
            else if (ch === "f" || ch === "v") pushS("fv", 85);
            else if (ch === "a") pushS("wide", 130);
            else if (ch === "o" || ch === "u" || ch === "w") pushS("round", 125);
            else if (ch === "i" || ch === "y") pushS("spread", 115);
            else if (ch === "e")
              pushS(i === low.length - 1 && low.length > 2 ? "small" : "spread", 95);
            else pushS("medium", 80);
            i += 1;
          }
          return steps.length ? steps : [{ v: "small", ms: 90 }];
        }
        function buildWordTimeline(displayOrSpokenText, rate = 0.88) {
          const spoken = stripPinyinForSpeech(displayOrSpokenText);
          const re = /([A-Za-zÀ-ÖØ-öø-ÿ0-9]+(?:['’\-][A-Za-zÀ-ÖØ-öø-ÿ0-9]+)*['’]?|[\u4e00-\u9fff]+)(?:[ \t]*([.,!?;:，。！？；：\n…]+))?/g;
          const list = [];
          let m;
          let t = 0;
          let idx = 0;
          while ((m = re.exec(spoken)) !== null) {
            const token = m[1];
            const punct = m[2] || "";
            if (containsChinese(token)) {
              const segs = segmentChineseRun(token);
              let charOffset = m.index;
              segs.forEach((seg, segIdx) => {
                const isLast = segIdx === segs.length - 1;
                const steps = wordToPhoneticSteps(seg.pinyin || seg.text, rate);
                const dur = steps.reduce((a, b) => a + b.ms, 0);
                const pMs = isLast ? /[.!?。！？\n…]/.test(punct) ? 260 : /[,;:，、；：]/.test(punct) ? 140 : 35 : 25;
                list.push({
                  index: idx++,
                  word: seg.text,
                  pinyin: seg.pinyin,
                  startChar: charOffset,
                  endChar: charOffset + seg.text.length,
                  startMs: t,
                  endMs: t + dur,
                  pauseMs: pMs,
                  steps
                });
                charOffset += seg.text.length;
                t += dur + pMs;
              });
            } else {
              const steps = wordToPhoneticSteps(token, rate);
              const dur = steps.reduce((a, b) => a + b.ms, 0);
              const pMs = /[.!?。！？\n…]/.test(punct) ? 260 : /[,;:，、；：]/.test(punct) ? 140 : 35;
              list.push({
                index: idx++,
                word: token,
                startChar: m.index,
                endChar: m.index + token.length,
                startMs: t,
                endMs: t + dur,
                pauseMs: pMs,
                steps
              });
              t += dur + pMs;
            }
          }
          return list;
        }
        function selectOfflineVoice(voices, lang) {
          if (!voices || !voices.length) return null;
          const targetLang = lang === "mg" ? "fr" : lang;
          const femaleHints = /female|femme|hortense|denise|julie|amelie|alice|marie|claire|helena|laura|monica|paulina|sabina|paloma|lucia|huihui|yaoyao|ting[- ]?ting|sin[- ]?ji|mei[- ]?jia|xiaoxiao|samantha|victoria|serena|kate|libby|sonia|zira/i;
          const langVoices = voices.filter((v) => {
            const vl = String(v.lang || "").toLowerCase();
            if (targetLang === "zh") return /^zh\b|^cmn\b/.test(vl);
            return vl.startsWith(targetLang);
          });
          if (langVoices.length) {
            return langVoices.find((v) => v.localService && femaleHints.test(v.name || "")) || langVoices.find((v) => v.localService) || langVoices.find((v) => femaleHints.test(v.name || "")) || langVoices[0];
          }
          return null;
        }
        return __toCommonJS(leaBrain_exports);
      })();
      const MAX_CONTEXT_TOKENS = LeaBrainEngine.MAX_CONTEXT_TOKENS;
      const LANG_CFG = LeaBrainEngine.LANG_CFG;
      const LEXICON = Object.assign({}, LeaBrainEngine.LEXICON);
      fetch("./lea-knowledge.json").then(function(r){if(!r.ok) throw new Error("lexique indisponible"); return r.json();})
        .then(function(data){
          if(data && data.entries) Object.keys(data.entries).forEach(function(k){ LEXICON[LeaBrainEngine.normalizeStr(k)] = data.entries[k]; });
        }).catch(function(){ /* Le moteur embarque reste utilisable hors-ligne. */ });

      let PROGRAM_INDEX = [];
      try {
        const rawJson = document.getElementById("verjo-program-index-data");
        if (rawJson && rawJson.textContent) PROGRAM_INDEX = JSON.parse(rawJson.textContent);
      } catch (e) {}
      if (!PROGRAM_INDEX.length && typeof PAGES === "object" && PAGES) {
        const stripHtml = function(html) {
          return String(html || "")
            .replace(/<script[\s\S]*?<\/script>/gi, " ")
            .replace(/<style[\s\S]*?<\/style>/gi, " ")
            .replace(/<svg[\s\S]*?<\/svg>/gi, " ")
            .replace(/<[^>]+>/g, " ")
            .replace(/&nbsp;/gi, " ")
            .replace(/\s+/g, " ")
            .trim();
        };
        PROGRAM_INDEX = Object.keys(PAGES).map(function(route) {
          const html = PAGES[route];
          const m = html.match(/<h1[^>]*>([\s\S]*?)<\/h1>/i) || html.match(/<span class="badge-date"[^>]*>([\s\S]*?)<\/span>/i);
          return { route: route, title: (m ? stripHtml(m[1]) : route).slice(0, 90) || "Programme en 11 eme", text: stripHtml(html).slice(0, 1200) };
        });
      }

      let conversationHistory = [];
      let totalContextTokens = 0;
      let memoryFacts = LeaBrainEngine.createInitialMemoryFacts();
      let leaLongHistory = [];

      function pushContextTurn(role, text) {
        const tokens = LeaBrainEngine.estimateTokens(text);
        conversationHistory.push({ role: role, text: text, tokens: tokens });
        leaLongHistory.push({ role: role, text: String(text || ""), tokens: tokens, at: Date.now() });
        if (leaLongHistory.length > 500) leaLongHistory = leaLongHistory.slice(-500);
        totalContextTokens += tokens;
        while (totalContextTokens > MAX_CONTEXT_TOKENS && conversationHistory.length > 2) {
          const removed = conversationHistory.shift();
          if (removed) totalContextTokens -= removed.tokens;
        }
      }

      const faceWrap = document.getElementById("lea-face-wrap");
      const mouthGroup = document.getElementById("lea-mouth-group");
      const faceOval = document.getElementById("lea-face-oval");
      function setMouthViseme(viseme) {
        if (!mouthGroup || !faceWrap) return;
        faceWrap.setAttribute("data-mouth-state", viseme);
        const drop = viseme === "wide" ? 2.6 : viseme === "round" ? 1.8 : viseme === "medium" ? 1.4 : viseme === "spread" ? 0.9 : viseme === "small" ? 0.6 : 0;
        if (faceOval) {
          faceOval.setAttribute("d", "M67 96 C67 60, 153 60, 153 96 C153 132, 134 " + (159 + drop) + ", 110 " + (159 + drop) + " C86 " + (159 + drop) + ", 67 132, 67 96 Z");
        }
        if (viseme === "mbp") {
          mouthGroup.innerHTML = '<path d="M96 140 Q110 137.8 124 140 Q110 142.2 96 140 Z" fill="#D9466E" stroke="#BE123C" stroke-width="1.6"/><path d="M95 140 Q110 140.4 125 140" fill="none" stroke="#881337" stroke-width="1.5" stroke-linecap="round"/>';
        } else if (viseme === "fv") {
          mouthGroup.innerHTML = '<path d="M97 139 Q110 137 123 139 Q120 145.5 110 145.5 Q100 145.5 97 139 Z" fill="#E11D48" stroke="#BE123C" stroke-width="1.7"/><path d="M100.5 138.8 Q110 139.6 119.5 138.8 L118 142 Q110 142.6 102 142 Z" fill="#FFFFFF"/>';
        } else if (viseme === "spread") {
          mouthGroup.innerHTML = '<path d="M93.5 138.5 Q110 136 126.5 138.5 Q123 145.5 110 145.5 Q97 145.5 93.5 138.5 Z" fill="#9F1239" stroke="#E11D48" stroke-width="1.8"/><path d="M97 138.8 Q110 140.2 123 138.8 L121.5 141.4 Q110 142 98.5 141.4 Z" fill="#FFFFFF"/>';
        } else if (viseme === "round") {
          mouthGroup.innerHTML = '<ellipse cx="110" cy="141.2" rx="7.8" ry="7.4" fill="#881337" stroke="#E11D48" stroke-width="2.1"/><ellipse cx="110" cy="136.8" rx="4.4" ry="1.6" fill="#FFFFFF" opacity="0.9"/><ellipse cx="110" cy="144.6" rx="4.8" ry="2.4" fill="#FB7185"/>';
        } else if (viseme === "wide") {
          mouthGroup.innerHTML = '<path d="M94 137.5 Q110 134 126 137.5 Q123 152.2 110 152.2 Q97 152.2 94 137.5 Z" fill="#881337" stroke="#E11D48" stroke-width="2"/><path d="M97.5 137.8 Q110 140 122.5 137.8 Q120.5 141.8 110 141.8 Q99.5 141.8 97.5 137.8 Z" fill="#FFFFFF"/><ellipse cx="110" cy="148.5" rx="8" ry="2.8" fill="#FB7185"/>';
        } else if (viseme === "medium") {
          mouthGroup.innerHTML = '<path d="M96 138 Q110 135 124 138 Q121 147.8 110 147.8 Q99 147.8 96 138 Z" fill="#9F1239" stroke="#E11D48" stroke-width="1.9"/><path d="M100 138.2 Q110 140 120 138.2 Q118 141.2 110 141.2 Q102 141.2 100 138.2 Z" fill="#FFFFFF"/><ellipse cx="110" cy="145.2" rx="6.5" ry="2.1" fill="#FB7185"/>';
        } else if (viseme === "small") {
          mouthGroup.innerHTML = '<ellipse cx="110" cy="140.5" rx="7.5" ry="4.5" fill="#9D174D" stroke="#E11D48" stroke-width="1.8"/><ellipse cx="110" cy="139" rx="5.2" ry="1.8" fill="#FFF1F2" opacity="0.88"/>';
        } else {
          mouthGroup.innerHTML = '<path d="M97 139.5 Q110 145.5 123 139.5" fill="none" stroke="#D9466E" stroke-width="2.6" stroke-linecap="round"/>';
        }
      }

      let selectedLang = "fr";
      let selectedDur = 10;
      let currentReplyText = "";
      let wordTimeline = [];
      let stepTimers = [];
      let fallbackTimers = [];
      let speakToken = 0;
      let hasBoundary = false;

      const outputBox = document.getElementById("lea-output-box");
      const threadBox = document.getElementById("lea-chat-thread");
      const kwLinksBox = document.getElementById("lea-kw-links");
      const spokenStatus = document.getElementById("lea-spoken-status");
      const speakBtn = document.getElementById("lea-btn-speak");
      const pauseBtn = document.getElementById("lea-btn-pause");
      const stopBtn = document.getElementById("lea-btn-stop");

      function renderThread() {
        if (!threadBox) return;
        threadBox.innerHTML = "";
        conversationHistory.forEach(function(item) {
          const div = document.createElement("div");
          div.className = "lea-chat-msg " + (item.role === "user" ? "is-user" : "is-lea");
          const roleSpan = document.createElement("span");
          roleSpan.className = "lea-chat-role";
          roleSpan.textContent = item.role === "user" ? "Toi" : "Professeure Léa";
          div.appendChild(roleSpan);
          div.appendChild(document.createTextNode(item.text));
          threadBox.appendChild(div);
        });
        threadBox.scrollTop = threadBox.scrollHeight;
      }

      function clearLeaTimers() {
        stepTimers.forEach(clearTimeout); stepTimers = [];
        fallbackTimers.forEach(clearTimeout); fallbackTimers = [];
      }

      function renderTextWithHighlight(activeIdx) {
        if (!outputBox) return;
        outputBox.classList.remove("out-of-scope");
        if (activeIdx === null || !wordTimeline[activeIdx]) {
          outputBox.style.whiteSpace = "pre-line";
          outputBox.textContent = currentReplyText;
          return;
        }
        const w = wordTimeline[activeIdx];
        outputBox.innerHTML = "";
        outputBox.style.whiteSpace = "pre-line";
        outputBox.appendChild(document.createTextNode(currentReplyText.slice(0, w.startChar)));
        const mk = document.createElement("mark");
        mk.className = "lea-active-word";
        mk.textContent = currentReplyText.slice(w.startChar, w.endChar);
        outputBox.appendChild(mk);
        outputBox.appendChild(document.createTextNode(currentReplyText.slice(w.endChar)));
      }

      function stopLeaSpeech() {
        if (typeof cancelLeaStreaming === "function") cancelLeaStreaming();
        speakToken += 1;
        hasBoundary = false;
        clearLeaTimers();
        if ("speechSynthesis" in window) { try { window.speechSynthesis.cancel(); } catch (e) {} }
        if (faceWrap) {
          faceWrap.classList.remove("is-speaking");
          faceWrap.setAttribute("data-spoken-word", "");
        }
        setMouthViseme("rest");
        renderTextWithHighlight(null);
        if (pauseBtn) pauseBtn.style.display = "none";
        if (stopBtn) stopBtn.style.display = "none";
        if (spokenStatus) spokenStatus.textContent = LANG_CFG[selectedLang].label + " · Conversation & Mémoire (" + conversationHistory.length + " msg)";
      }

      function articulateWord(wEntry, token) {
        if (token !== speakToken) return;
        stepTimers.forEach(clearTimeout); stepTimers = [];
        if (faceWrap) faceWrap.setAttribute("data-spoken-word", wEntry.word);
        if (spokenStatus) {
          const pyPart = wEntry.pinyin ? " (" + wEntry.pinyin + ")" : "";
          spokenStatus.textContent = "🗣️ Mot prononcé : « " + wEntry.word + " »" + pyPart + " · " + LANG_CFG[selectedLang].label;
        }
        renderTextWithHighlight(wEntry.index);
        let offset = 0;
        wEntry.steps.forEach(function(st) {
          const tId = setTimeout(function() { if (token === speakToken) setMouthViseme(st.v); }, offset);
          stepTimers.push(tId);
          offset += st.ms;
        });
        stepTimers.push(setTimeout(function() {
          if (token === speakToken) setMouthViseme(wEntry.pauseMs >= 130 ? "rest" : "small");
        }, offset));
      }

      function speakCurrentReply() {
        stopLeaSpeech();
        if (!currentReplyText) return;
        speakToken += 1;
        const token = speakToken;
        wordTimeline = LeaBrainEngine.buildWordTimeline(currentReplyText, 0.88);
        if (faceWrap) faceWrap.classList.add("is-speaking");
        if (pauseBtn) pauseBtn.style.display = "inline-block";
        if (stopBtn) stopBtn.style.display = "inline-block";

        const lastEntry = wordTimeline[wordTimeline.length - 1];
        const totalDurationMs = lastEntry ? (lastEntry.endMs + lastEntry.pauseMs + 450) : 900;

        const scheduleFallback = function() {
          fallbackTimers.forEach(clearTimeout); fallbackTimers = [];
          wordTimeline.forEach(function(w) {
            fallbackTimers.push(setTimeout(function() {
              if (token !== speakToken || hasBoundary) return;
              articulateWord(w, token);
            }, w.startMs));
          });
          fallbackTimers.push(setTimeout(function() {
            if (token === speakToken && !hasBoundary) stopLeaSpeech();
          }, totalDurationMs));
        };

    function leaCleanSpeechText(value) {
      return String(value || "").replace(/[\u200B-\u200D\uFEFF]/g, "")
        .replace(/\*+/g, " ")
        .replace(/[\p{Extended_Pictographic}\p{Emoji_Presentation}]/gu, " ")
        .replace(/[.,;:!?…¡¿"“”()[\]{}<>—–_#@+=|\\/\-]/g, " ")
        .replace(/[^\p{L}\p{N}\s']/gu, " ")
        .replace(/\s+/g, " ").trim();
      }

        const spokenText = leaCleanSpeechText(LeaBrainEngine.stripPinyinForSpeech(currentReplyText) || currentReplyText);
        if ("speechSynthesis" in window && typeof SpeechSynthesisUtterance !== "undefined") {
          const utt = new SpeechSynthesisUtterance(spokenText);
          utt.lang = selectedLang === "mg" ? "fr-FR" : LANG_CFG[selectedLang].tts;
          utt.rate = 0.88;
          utt.pitch = 1.08;
          const voices = window.speechSynthesis.getVoices() || [];
          const voice = LeaBrainEngine.selectOfflineVoice(voices, selectedLang);
          if (voice) { utt.voice = voice; utt.lang = voice.lang || LANG_CFG[selectedLang].tts; }
          utt.volume = 1;
          utt.pitch = 0.78;
          utt.rate = 0.92;
          utt.onboundary = function(ev) {
            if (token !== speakToken || typeof ev.charIndex !== "number") return;
            if (!hasBoundary) { hasBoundary = true; fallbackTimers.forEach(clearTimeout); fallbackTimers = []; }
            const found = wordTimeline.find(function(w) { return ev.charIndex >= w.startChar && ev.charIndex < w.endChar; }) ||
                          wordTimeline.find(function(w) { return w.startChar >= ev.charIndex; });
            if (found) articulateWord(found, token);
          };
          utt.onstart = scheduleFallback;
          utt.onend = function() { if (token === speakToken) stopLeaSpeech(); };
          utt.onerror = function() { scheduleFallback(); };
          try {
            window.speechSynthesis.resume();
            window.speechSynthesis.speak(utt);
            setTimeout(function(){ if (token === speakToken && window.speechSynthesis.paused) window.speechSynthesis.resume(); }, 180);
          } catch (e) { scheduleFallback(); }
          fallbackTimers.push(setTimeout(function() {
            if (token === speakToken && !hasBoundary) scheduleFallback();
          }, 120));
        } else {
          scheduleFallback();
        }
      }

      function leaPersistentSave() {
        try {
          const archive = (leaLongHistory.length ? leaLongHistory : conversationHistory).slice(-500);
          const payload = { version: 4, memoryFacts: memoryFacts, history: archive, context: conversationHistory.slice(-80), selectedLang: selectedLang, selectedDur: selectedDur, savedAt: Date.now() };
          let serialized = JSON.stringify(payload);
          while (serialized.length > 420000 && payload.history.length > 80) {
            payload.history = payload.history.slice(-Math.max(80, Math.floor(payload.history.length * 0.8)));
            serialized = JSON.stringify(payload);
          }
          localStorage.setItem("verjo_lea_memory_v4", serialized);
          localStorage.setItem("verjo_lea_memory_v3", JSON.stringify({ memoryFacts: memoryFacts, history: conversationHistory.slice(-40), selectedLang: selectedLang, savedAt: Date.now() }));
        } catch(e) {}
      }

      function leaPersistentLoad() {
        try {
          const saved = JSON.parse(localStorage.getItem("verjo_lea_memory_v4") || localStorage.getItem("verjo_lea_memory_v3") || "null");
          if (saved && typeof saved === "object") {
            if (saved.memoryFacts) memoryFacts = Object.assign(LeaBrainEngine.createInitialMemoryFacts(), saved.memoryFacts);
            if (Array.isArray(saved.history)) leaLongHistory = saved.history.filter(function(x){return x && typeof x.text === "string" && ["user","assistant"].includes(x.role);}).slice(-500);
            const restored = Array.isArray(saved.context) ? saved.context : (Array.isArray(saved.history) ? saved.history : []);
            if (restored.length) {
              conversationHistory = restored.filter(function(x){return x && typeof x.text === "string" && ["user","assistant"].includes(x.role);}).slice(-80);
              totalContextTokens = conversationHistory.reduce(function(n,x){return n+(x.tokens||LeaBrainEngine.estimateTokens(x.text));},0);
            }
            if (saved.selectedLang && LANG_CFG[saved.selectedLang]) selectedLang = saved.selectedLang;
            if (saved.selectedDur) selectedDur = Math.max(5, Math.min(20, parseInt(saved.selectedDur,10) || 10));
          }
        } catch(e) { leaLongHistory = []; }
      }

      function leaShowMemoryResult(text) {
        const el = document.getElementById("lea-memory-result");
        if (!el) return;
        el.textContent = String(text || "");
        el.style.display = "block";
      }

      function setLeaSubtitle(message) {
        const el = document.getElementById("lea-live-subtitle");
        if (!el) return;
        const formatted = LeaBrainEngine.formatLeaSubtitle(selectedLang, message);
        el.textContent = formatted.text;
        el.setAttribute("lang", formatted.htmlLang);
      }

      const ARITHMETIC_PROMPTS = {
        fr: {
          addition: {button: "＋ Addition", title: "Addition", prompt: "Pose et effectue : nombre1 + nombre2 ="},
          subtraction: {button: "− Soustraction", title: "Soustraction", prompt: "Pose et effectue : nombre1 - nombre2 ="},
          alphabet: {button: "🔤 Tout nombres d'alphabet français", title: "Alphabet français", prompt: "Il y a combien de l'alphabet français ?"},
          vowel_count: {button: "🔤 Voyelles dans l'alphabet français", title: "Nombre de voyelles", prompt: "Il y a combien de voyelles dans l'alphabet français ?"},
          consonant_count: {button: "🔤 Consonnes dans l'alphabet français", title: "Nombre de consonnes", prompt: "Il y a combien de consonnes dans l'alphabet français ?"},
          vowel_list: {button: "🔤 Liste des voyelles françaises", title: "Liste des voyelles", prompt: "Quelles sont les voyelles de l'alphabet français ?"},
          consonant_list: {button: "🔤 Liste des consonnes françaises", title: "Liste des consonnes", prompt: "Quelles sont les consonnes de l'alphabet français ?"},
          alphabet_distribution: {button: "🔤 Répartition alphabet français", title: "Répartition de l'alphabet", prompt: "Comment se répartissent les lettres de l'alphabet français ?"}
        },
        en: {
          addition: {button: "＋ Addition", title: "Addition", prompt: "Set up and calculate: number1 + number2 ="},
          subtraction: {button: "− Subtraction", title: "Subtraction", prompt: "Set up and calculate: number1 - number2 ="},
          alphabet: {button: "🔤 French alphabet letters", title: "French alphabet", prompt: "How many letters are in the French alphabet?"},
          vowel_count: {button: "🔤 French alphabet vowels", title: "Vowel count", prompt: "How many vowels are in the French alphabet?"},
          consonant_count: {button: "🔤 French alphabet consonants", title: "Consonant count", prompt: "How many consonants are in the French alphabet?"},
          vowel_list: {button: "🔤 List French vowels", title: "French vowels", prompt: "What are the vowels in the French alphabet?"},
          consonant_list: {button: "🔤 List French consonants", title: "French consonants", prompt: "What are the consonants in the French alphabet?"},
          alphabet_distribution: {button: "🔤 French alphabet distribution", title: "Alphabet distribution", prompt: "How are the letters of the French alphabet divided?"}
        },
        es: {
          addition: {button: "＋ Suma", title: "Suma", prompt: "Plantea y calcula: número1 + número2 ="},
          subtraction: {button: "− Resta", title: "Resta", prompt: "Plantea y calcula: número1 - número2 ="},
          alphabet: {button: "🔤 Letras del alfabeto francés", title: "Alfabeto francés", prompt: "¿Cuántas letras tiene el alfabeto francés?"},
          vowel_count: {button: "🔤 Vocales del alfabeto francés", title: "Número de vocales", prompt: "¿Cuántas vocales tiene el alfabeto francés?"},
          consonant_count: {button: "🔤 Consonantes del alfabeto francés", title: "Número de consonantes", prompt: "¿Cuántas consonantes tiene el alfabeto francés?"},
          vowel_list: {button: "🔤 Lista de vocales francesas", title: "Vocales francesas", prompt: "¿Cuáles son las vocales del alfabeto francés?"},
          consonant_list: {button: "🔤 Lista de consonantes francesas", title: "Consonantes francesas", prompt: "¿Cuáles son las consonantes del alfabeto francés?"},
          alphabet_distribution: {button: "🔤 Distribución del alfabeto francés", title: "Distribución del alfabeto", prompt: "¿Cómo se distribuyen las letras del alfabeto francés?"}
        },
        zh: {
          addition: {button: "＋ 加法", title: "加法", prompt: "列式并计算：数字1 + 数字2 ="},
          subtraction: {button: "− 减法", title: "减法", prompt: "列式并计算：数字1 - 数字2 ="},
          alphabet: {button: "🔤 法语字母数量", title: "法语字母表", prompt: "法语字母表有多少个字母？"},
          vowel_count: {button: "🔤 法语元音数量", title: "元音数量", prompt: "法语字母表有多少个元音字母？"},
          consonant_count: {button: "🔤 法语辅音数量", title: "辅音数量", prompt: "法语字母表有多少个辅音字母？"},
          vowel_list: {button: "🔤 法语元音列表", title: "法语元音", prompt: "法语字母表中的元音有哪些？"},
          consonant_list: {button: "🔤 法语辅音列表", title: "法语辅音", prompt: "法语字母表中的辅音有哪些？"},
          alphabet_distribution: {button: "🔤 法语字母分类", title: "字母分类", prompt: "法语字母表中的字母如何分类？"}
        },
        mg: {
          addition: {button: "＋ Fanampiana", title: "Fanampiana", prompt: "Soraty ary kajio: isa1 + isa2 ="},
          subtraction: {button: "− Fanalana", title: "Fanalana", prompt: "Soraty ary kajio: isa1 - isa2 ="},
          alphabet: {button: "🔤 Isan'ny litera amin'ny abidy frantsay", title: "Abidy frantsay", prompt: "Firy ny litera ao amin'ny abidy frantsay?"},
          vowel_count: {button: "🔤 Zanatsoratra frantsay", title: "Isan'ny zanatsoratra", prompt: "Firy ny zanatsoratra ao amin'ny abidy frantsay?"},
          consonant_count: {button: "🔤 Renisoratra frantsay", title: "Isan'ny renisoratra", prompt: "Firy ny renisoratra ao amin'ny abidy frantsay?"},
          vowel_list: {button: "🔤 Lisitry ny zanatsoratra", title: "Zanatsoratra", prompt: "Inona avy ny zanatsoratra ao amin'ny abidy frantsay?"},
          consonant_list: {button: "🔤 Lisitry ny renisoratra", title: "Renisoratra", prompt: "Inona avy ny renisoratra ao amin'ny abidy frantsay?"},
          alphabet_distribution: {button: "🔤 Fizaran'ny abidy frantsay", title: "Fizaran'ny abidy", prompt: "Ahoana ny fizaran'ny litera ao amin'ny abidy frantsay?"}
        }
      };

      // Réponses distinctes selon l'intention : nombre de lettres, voyelles, consonnes,
      // listes ou répartition. La normalisation permet de reconnaître des formulations proches.
      // Reconnaissance sémantique des questions proposées par TOUS les boutons
      // du menu de calcul : alphabet, voyelles, consonnes, addition et soustraction.
      // Les formulations synonymes déclenchent la même intention, même si les mots diffèrent.
      function leaAlphabetSubsetReply(rawText, lang, category, requestedCount) {
        const pools = { vowels: ['a','e','i','o','u','y'], consonants: ['b','c','d','f','g','h','j','k','l','m','n','p','q','r','s','t','v','w','x','z'] };
        const labels = { fr:{vowels:'voyelles',consonants:'consonnes'}, en:{vowels:'vowels',consonants:'consonants'}, es:{vowels:'vocales',consonants:'consonantes'}, zh:{vowels:'元音字母',consonants:'辅音字母'}, mg:{vowels:'zanatsoratra',consonants:'renisoratra'} };
        const pool = pools[category]; if (!pool) return null;
        const L = labels[lang] || labels.fr;
        if (requestedCount > pool.length) {
          if (lang==='en') return 'There are only '+pool.length+' '+L[category]+': '+pool.join(', ')+'.';
          if (lang==='es') return 'Solo hay '+pool.length+' '+L[category]+': '+pool.join(', ')+'.';
          if (lang==='zh') return '这一类只有'+pool.length+'个：'+pool.join('、')+'。';
          if (lang==='mg') return 'Tsy misy afa-tsy '+pool.length+' '+L[category]+': '+pool.join(', ')+'.';
          return 'Il y a seulement '+pool.length+' '+L[category]+' dans cette catégorie : '+pool.join(', ')+'.';
        }
        const shuffled=pool.slice();
        for(let i=shuffled.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[shuffled[i],shuffled[j]]=[shuffled[j],shuffled[i]];}
        const chosen=shuffled.slice(0,requestedCount), list=chosen.join(lang==='zh'?'、':', ');
        const plan=Math.floor(Math.random()*5)+1;
        if(plan===1) return list+(lang==='zh'?'。':'.');
        if(plan===2){
          if(lang==='en') return 'Category: '+L[category]+'\nList ('+requestedCount+'): '+list+'\nReminder: there are '+pool.length+' in total.';
          if(lang==='es') return 'Categoría: '+L[category]+'\nLista ('+requestedCount+'): '+list+'\nRecordatorio: hay '+pool.length+' en total.';
          if(lang==='zh') return '类别：'+L[category]+'\n列表（'+requestedCount+'）：'+list+'\n提示：总共有'+pool.length+'个。';
          if(lang==='mg') return 'Sokajy: '+L[category]+'\nLisitra ('+requestedCount+'): '+list+'\nTsiahivina: '+pool.length+' no fitambarany.';
          return 'Catégorie : '+L[category]+'\nListe ('+requestedCount+') : '+list+'\nRappel : il y en a '+pool.length+' au total.';
        }
        if(plan===3){const size=Math.ceil(requestedCount/2), groups=[];for(let i=0;i<chosen.length;i+=size)groups.push(chosen.slice(i,i+size).join(', '));return groups.map((g,i)=>(lang==='zh'?'第'+(i+1)+'组：':'Groupe '+(i+1)+' : ')+g).join('\n')+'\n'+(lang==='zh'?'总数：':'Total : ')+requestedCount;}
        if(plan===4) return chosen.map((x,i)=>(i+1)+'. '+x).join('\n');
        const prefix=lang==='en'?'Here are exactly ':lang==='es'?'Aquí tienes exactamente ':lang==='zh'?'正好给你':'Voici exactement ';
        return prefix+requestedCount+' '+L[category]+' : '+list+(lang==='zh'?'。':'.');
      }

      function buildAlphabetCountReply(rawText, lang) {
        const normalized = LeaBrainEngine.normalizeStr(String(rawText || ""));
        if (!normalized) return null;

        const hasAlphabet = /\b(alphabet|abidy|alfabeto|字母表|字母)\b/.test(normalized);
        const hasLetter = /\b(lettre|lettres|letter|letters|litera|litera|字母)\b/.test(normalized);
        const hasFrenchContext = hasAlphabet || /\b(francais\w*|french|francesa\w*|法语|frantsay)\b/.test(normalized);
        const asksVowels = /\b(voyelle\w*|vocal\w*|vowel\w*|zanatsoratra|元音)\b/.test(normalized);
        const asksConsonants = /\b(consonne\w*|consonant\w*|renisoratra|辅音)\b/.test(normalized);
        const asksList = /\b(quelles?|quels?|liste|lister|donne\w*|donner|citer|cite|citez|enumer\w*|nomme\w*|what are|which are|list|name|cuales|cual|lista|inona avy|quais|列出|哪些|有什么)\b/.test(normalized) || /\b(quels? sont|quelles? sont)\b/.test(normalized);
        const asksDistribution = /\b(repart\w*|distribution|divis\w*|class\w*|classification|group\w*|categorie\w*|fizar\w*|分类|分成)\b/.test(normalized);
        const asksCount = /\b(combien|nombre|combien de|firy|how many|number of|cuantas|cuantos|cuanto|多少|几个|isan|isa)\b/.test(normalized);
        const requestedCount = leaRequestedCount(rawText);
        const asksForItems = /\b(donne\w*|donner|liste|lister|citer|cite|citez|enumer\w*|nomme\w*|list|give|name|dame|lista|列出|给出)\b/.test(normalized);
        if (requestedCount && (asksVowels || asksConsonants) && (asksForItems || /\b(seulement|only|just|uniquement|solamente|solo)\b/.test(normalized))) return leaAlphabetSubsetReply(rawText, lang, asksVowels ? 'vowels' : 'consonants', requestedCount);

        // Les mots « voyelles » et « consonnes » identifient déjà le thème alphabétique.
        const alphabetTopic = hasFrenchContext || hasAlphabet || hasLetter || asksVowels || asksConsonants;
        if (!alphabetTopic) return null;

        const answers = {
          fr: {
            total: "L'alphabet français compte 26 lettres.",
            vowelCount: "L'alphabet français compte 6 voyelles.",
            consonantCount: "L'alphabet français compte 20 consonnes.",
            vowelList: "Les 6 voyelles de l'alphabet français sont : a - e - i - o - u - y.",
            consonantList: "Les 20 consonnes de l'alphabet français sont : b - c - d - f - g - h - j - k - l - m - n - p - q - r - s - t - v - w - x - z.",
            distribution: "L'alphabet français compte 26 lettres : 6 voyelles et 20 consonnes."
          },
          en: {
            total: "The French alphabet has 26 letters.", vowelCount: "The French alphabet has 6 vowels.", consonantCount: "The French alphabet has 20 consonants.",
            vowelList: "The 6 vowels in the French alphabet are: a - e - i - o - u - y.",
            consonantList: "The 20 consonants in the French alphabet are: b - c - d - f - g - h - j - k - l - m - n - p - q - r - s - t - v - w - x - z.",
            distribution: "The French alphabet has 26 letters: 6 vowels and 20 consonants."
          },
          es: {
            total: "El alfabeto francés tiene 26 letras.", vowelCount: "El alfabeto francés tiene 6 vocales.", consonantCount: "El alfabeto francés tiene 20 consonantes.",
            vowelList: "Las 6 vocales del alfabeto francés son: a - e - i - o - u - y.",
            consonantList: "Las 20 consonantes del alfabeto francés son: b - c - d - f - g - h - j - k - l - m - n - p - q - r - s - t - v - w - x - z.",
            distribution: "El alfabeto francés tiene 26 letras: 6 vocales y 20 consonantes."
          },
          zh: {
            total: "法语字母表有 26 个字母。", vowelCount: "法语字母表有 6 个元音字母。", consonantCount: "法语字母表有 20 个辅音字母。",
            vowelList: "法语字母表的 6 个元音是：a - e - i - o - u - y。",
            consonantList: "法语字母表的 20 个辅音是：b - c - d - f - g - h - j - k - l - m - n - p - q - r - s - t - v - w - x - z。",
            distribution: "法语字母表有 26 个字母：6 个元音和 20 个辅音。"
          },
          mg: {
            total: "Ny abidy frantsay dia misy litera 26.", vowelCount: "Ny abidy frantsay dia misy zanatsoratra 6.", consonantCount: "Ny abidy frantsay dia misy renisoratra 20.",
            vowelList: "Ireto ny zanatsoratra 6 amin'ny abidy frantsay: a - e - i - o - u - y.",
            consonantList: "Ireto ny renisoratra 20 amin'ny abidy frantsay: b - c - d - f - g - h - j - k - l - m - n - p - q - r - s - t - v - w - x - z.",
            distribution: "Ny abidy frantsay dia misy litera 26: zanatsoratra 6 sy renisoratra 20."
          }
        };

        let key = null;
        if (asksVowels && asksList) key = "vowelList";
        else if (asksConsonants && asksList) key = "consonantList";
        else if (asksDistribution) key = "distribution";
        else if (asksVowels) key = "vowelCount";
        else if (asksConsonants) key = "consonantCount";
        else if (asksCount && (hasAlphabet || hasLetter || hasFrenchContext)) key = "total";
        else if (/\b(alphabet|abidy|alfabeto|字母表)\b/.test(normalized) && !asksList) key = "total";
        if (!key) return null;
        const languageAnswers = answers[lang] || answers.fr;
        return languageAnswers[key];
      }

      // Addition : quatre plans pédagogiques, avec des centaines de formulations tirées au hasard.
      // Le tirage est indépendant du rang des plans : Léa peut choisir 1, 2, 3 ou 4 à chaque calcul.
      const LEA_ADDITION_PLAN_WORDING = {
        warmStart: ["C'est très facile !", "Bien sûr, faisons ce calcul ensemble !", "Avec plaisir !", "Excellent calcul, regardons le résultat !", "Tu peux y arriver, voici la réponse !", "Allons-y tranquillement !", "Bravo de t'entraîner !", "Je t'accompagne pour ce calcul !", "Regardons cela ensemble !", "Voici une addition toute simple !"],
        warmEnd: ["Bravo pour ta question !", "Continue à t'entraîner !", "Tu progresses bien !", "Tu peux m'en proposer un autre !", "Très bon travail !", "Garde cette curiosité !", "À toi de jouer pour le prochain !", "Chaque calcul te fait progresser !", "Bien joué !", "On continue quand tu veux !"],
        directEnd: ["✅", "✔️", "C'est fait !", "Réponse trouvée.", "Voilà !", "Terminé.", "Exactement !", "Calcul effectué.", "Résultat obtenu.", ""],
        pedagogicalStart: ["Voyons ça ensemble étape par étape :", "Décomposons l'addition pour bien comprendre :", "Je t'explique le calcul :", "Regardons chaque rang :", "Pour trouver le résultat, additionnons les chiffres de droite à gauche :", "Voici le raisonnement :", "Faisons le calcul progressivement :", "On additionne les unités, puis les dizaines et les centaines :", "Suivons les étapes du calcul :", "Prenons le temps de comprendre :"]
      };
      function leaRandomChoice(items) { return items[Math.floor(Math.random() * items.length)]; }
      function leaAdditionPlaceExplanation(a, b, result) {
        const aa = String(a), bb = String(b), width = Math.max(aa.length, bb.length);
        const names = ["unités", "dizaines", "centaines", "milliers", "dizaines de milliers", "centaines de milliers", "millions", "dizaines de millions", "centaines de millions", "milliards"];
        const lines = [];
        let carry = 0;
        for (let i = 0; i < width; i++) {
          const da = Number(aa[aa.length - 1 - i] || 0);
          const db = Number(bb[bb.length - 1 - i] || 0);
          const total = da + db + carry;
          const digit = total % 10;
          const nextCarry = Math.floor(total / 10);
          const place = names[i] || ("rang " + (i + 1));
          let line = "- " + place.charAt(0).toUpperCase() + place.slice(1) + " : " + da + " + " + db;
          if (carry) line += " + la retenue " + carry;
          line += " = " + total + " ; on écrit " + digit;
          if (nextCarry) line += " et on retient " + nextCarry;
          lines.push(line + ".");
          carry = nextCarry;
        }
        if (carry) lines.push("- On ajoute la dernière retenue : " + carry + ".");
        lines.push("- Résultat final : " + aa + " + " + bb + " = " + result + ".");
        return lines.join("\n");
      }
      function buildAdditionReply(rawText, lang) {
        return buildArithmeticReply(rawText, lang, "add");
      }
      function buildSubtractionReply(rawText, lang) {
        return buildArithmeticReply(rawText, lang, "sub");
      }
      function buildMultiplicationReply(rawText, lang) {
        return buildArithmeticReply(rawText, lang, "mul");
      }
      function buildDivisionReply(rawText, lang) {
        return buildArithmeticReply(rawText, lang, "div");
      }
      // Moteur arithmétique pédagogique : quatre opérations, plans variés et vérifiables.
      function buildArithmeticReply(rawText, lang, requestedKind) {
        const source = String(rawText || "").trim();
        if (!source) return null;
        const normalized = LeaBrainEngine.normalizeStr(source);
        const operators = {
          add: /\+|＋|\b(plus|add|added|sum|suma|mas|más|miampy)\b/i,
          sub: /-|−|\b(minus|menos|soustraction|soustrais|retire|enleve|enlève|difference|resta|esory|analana)\b/i,
          mul: /×|✕|\*|\b(fois|multiplie|multiplication|times|multiply|por|veces|fampitomboana)\b/i,
          div: /÷|\/|\b(divise|division|divided|divide|entre|por|fizarana)\b|divisé|divisée/i
        };
        let kind = requestedKind;
        if (!kind) kind = operators.div.test(source) ? "div" : operators.mul.test(source) ? "mul" : operators.sub.test(source) ? "sub" : operators.add.test(source) ? "add" : null;
        if (!kind || !operators[kind].test(source)) return null;
        const symbol = {add:"+",sub:"−",mul:"×",div:"÷"}[kind];
        const rows = [];
        const escaped = kind === "add" ? String.raw`(?:\+|＋|plus|add|mas|más|miampy)` :
          kind === "sub" ? String.raw`(?:-|−|minus|menos|esory|analana)` :
          kind === "mul" ? String.raw`(?:×|✕|\*|fois|times|por)` :
          String.raw`(?:÷|/|divise|divided by|divided|entre)`;
        const re = new RegExp(String.raw`(\d+)\s*${escaped}\s*(\d+)\s*=?`, "gi");
        for (const m of source.matchAll(re)) {
          try { rows.push({a:BigInt(m[1]),b:BigInt(m[2]),left:m[1],right:m[2]}); } catch(e) { return null; }
        }
        if (!rows.length) {
          const intent = /\b(calcul\w*|combien|resultat|effectu\w*|addition|soustraction|multiplication|division|fais|faire|donne|donner|calculate|what is|cuanto|cuanto es)\b/.test(normalized);
          const nums = Array.from(source.matchAll(/\d+/g));
          if (intent && nums.length === 2) {
            try { rows.push({a:BigInt(nums[0][0]),b:BigInt(nums[1][0]),left:nums[0][0],right:nums[1][0]}); } catch(e) { return null; }
          }
        }
        if (!rows.length) return null;
        const plans = rows.map((x, index) => {
          let result;
          if (kind === "add") result = x.a + x.b;
          else if (kind === "sub") result = x.a - x.b;
          else if (kind === "mul") result = x.a * x.b;
          else {
            if (x.b === 0n) return {error:"On ne peut pas diviser par zéro."};
            result = x.a / x.b;
          }
          const plan = (Array.from(source).reduce((n,c)=>n+c.charCodeAt(0),0) + index) % 4;
          const equation = x.left + " " + symbol + " " + x.right + " = " + String(result);
          const lines = [];
          if (kind === "add") {
            if (plan===0) lines.push("Opération : " + x.left + " plus " + x.right, "Résultat : " + result, "Écriture complète : " + equation);
            else if (plan===1) lines.push("Décomposition : " + x.left + " + " + x.right + " = " + result, "On rassemble les deux quantités.", "Résultat : " + result);
            else if (plan===2) lines.push("Calcul : " + equation, "Vérification : " + result + " moins " + x.right + " = " + x.left);
            else lines.push("Réponse : " + result, "Vérification : " + result + " moins " + x.left + " = " + x.right);
          } else if (kind === "sub") {
            if (plan===0) lines.push("Opération : " + x.left + " moins " + x.right, "Résultat : " + result, "Écriture complète : " + equation);
            else if (plan===1 && x.a>=0n && x.b>=0n && x.a<=999999n && x.b<=999999n) {
              const a=String(x.a).padStart(2,"0"), b=String(x.b).padStart(2,"0");
              const tensA=BigInt(Math.floor(Number(x.a)/10)), tensB=BigInt(Math.floor(Number(x.b)/10));
              const unitsA=x.a%10n, unitsB=x.b%10n;
              lines.push("Décomposition pédagogique :", "Dizaines : " + tensA + " moins " + tensB + " (avec échange si nécessaire).", "Unités : " + unitsA + " moins " + unitsB + " (avec échange si nécessaire).", "Résultat : " + equation);
            } else if (plan===2) lines.push("Résultat : " + result, "Vérification par addition : " + result + " plus " + x.right + " = " + x.left);
            else lines.push("Calcul : " + equation, "Pour vérifier, ajoute le nombre retiré au résultat : " + result + " + " + x.right + " = " + x.left);
          } else if (kind === "mul") {
            if (plan===0) lines.push("Opération : " + x.left + " fois " + x.right, "Résultat : " + result, "Écriture complète : " + equation);
            else if (plan===1) lines.push("Sens du calcul : " + x.left + " groupes de " + x.right + ".", "Addition répétée : " + Array.from({length:Number(x.a<=12n?x.a:0n)},()=>String(x.b)).join(" + "), "Résultat : " + result);
            else if (plan===2) lines.push("Calcul : " + equation, "Vérification : " + result + " divisé par " + x.right + " = " + x.left);
            else lines.push("Réponse : " + result, "On peut vérifier avec la division : " + result + " ÷ " + x.left + " = " + x.right);
          } else {
            const remainder=x.a%x.b;
            if (plan===0) lines.push("Opération : " + x.left + " divisé par " + x.right, "Quotient : " + result, "Reste : " + remainder, "Écriture : " + equation);
            else if (plan===1) lines.push("On partage " + x.left + " en " + x.right + " parts égales.", "Chaque part reçoit " + result + ".", "Reste : " + remainder);
            else if (plan===2) lines.push("Résultat : " + result, "Vérification : " + result + " fois " + x.right + " + " + remainder + " = " + x.left);
            else lines.push("Calcul : " + equation, "Le quotient est " + result + " et le reste est " + remainder + ".");
          }
          return {text:lines.join("\n")};
        });
        const title = {add:"Voici le résultat de ton addition :",sub:"Voici le résultat de ta soustraction :",mul:"Voici le résultat de ta multiplication :",div:"Voici le résultat de ta division :"}[kind];
        return title + "\n\n" + plans.map(x=>x.error || x.text).join("\n\n");
      }
      function leaRequestedCount(q) {
        const n=LeaBrainEngine.normalizeStr(q);
        const words={un:1,une:1,deux:2,trois:3,quatre:4,cinq:5,six:6,sept:7,huit:8,neuf:9,dix:10,onze:11,douze:12,treize:13,quatorze:14,quinze:15,seize:16,dixsept:17,dixhuit:18,dixneuf:19,vingt:20,one:1,two:2,three:3,four:4,five:5,six:6,seven:7,eight:8,nine:9,ten:10,eleven:11,twelve:12,thirteen:13,fourteen:14,fifteen:15,sixteen:16,seventeen:17,eighteen:18,nineteen:19,twenty:20,uno:1,una:1,dos:2,tres:3,cuatro:4,cinco:5,seis:6,siete:7,ocho:8,nueve:9,diez:10,once:11,doce:12,trece:13,catorce:14,quince:15,dieciseis:16,diecisiete:17,dieciocho:18,diecinueve:19,veinte:20};
        const m=n.match(/\b(\d{1,2}|un|une|deux|trois|quatre|cinq|six|sept|huit|neuf|dix\s*sept|dix\s*huit|dix\s*neuf|dix|onze|douze|treize|quatorze|quinze|seize|vingt|one|two|three|four|five|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|uno|una|dos|tres|cuatro|cinco|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieciseis|diecisiete|dieciocho|diecinueve|veinte)\b/);
        if(!m) return null; const v=words[m[1].replace(/\s+/g,'')]||Number(m[1]); return v>0&&v<=20?v:null;
      }
      // Banque de vocabulaire grammaticale : genre des 300 mots fournis.
      const LEA_ARTICLE_WORDS = {
        feminine: ["fille", "mère", "sœur", "tante", "cousine", "grand-mère", "femme", "dame", "maîtresse", "voisine", "copine", "reine", "princesse", "sorcière", "fée", "doctoresse", "pharmacienne", "boulangère", "danseuse", "chanteuse", "vache", "chèvre", "brebis", "poule", "cane", "jument", "chatte", "chienne", "souris", "tortue", "baleine", "girafe", "gazelle", "panthère", "lionne", "tigresse", "biche", "grenouille", "fourmi", "mouche", "guêpe", "coccinelle", "libellule", "pieuvre", "colombe", "table", "chaise", "trousse", "gomme", "règle", "colle", "craie", "feuille", "page", "carte", "classe", "cour", "porte", "fenêtre", "bibliothèque", "cantine", "leçon", "dictée", "note", "punition", "maison", "cuisine", "chambre", "salle", "douche", "lampe", "bougie", "télé", "radio", "montre", "pendule", "clé", "serrure", "boîte", "valise", "brosse", "serviette", "couverture", "nappe", "tasse", "cuillère", "fourchette", "casserole", "poêle", "bouteille", "carafe", "poubelle", "corde", "ficelle", "brique", "pomme", "poire", "banane", "fraise", "cerise", "pêche", "prune", "mangue", "tomate", "carotte", "salade", "pomme de terre", "soupe", "tarte", "galette", "crêpe", "glace", "confiture", "farine", "sauce", "viande", "volaille", "boisson", "limonade", "moutarde", "terre", "mer", "plage", "rivière", "cascade", "montagne", "colline", "vallée", "forêt", "plaine", "prairie", "fleur", "rose", "feuille", "racine", "branche", "pierre", "boue", "neige", "pluie", "tempête", "lune", "nuit", "journée", "semaine", "saison", "route", "rue", "ville", "gare"],
        masculine: ["garçon", "père", "frère", "fils", "mari", "grand-père", "cousin", "voisin", "copain", "bébé", "roi", "prince", "magicien", "chevalier", "pirate", "facteur", "boulanger", "médecin", "professeur", "directeur", "chien", "chat", "cheval", "taureau", "bœuf", "coq", "canard", "mouton", "cochon", "lapin", "lion", "tigre", "loup", "renard", "cerf", "singe", "zèbre", "crocodile", "serpent", "requin", "dauphin", "pigeon", "corbeau", "hibou", "papillon", "bureau", "cahier", "livre", "stylo", "crayon", "feutre", "pinceau", "taille-crayon", "cartable", "sac", "tableau", "banc", "compas", "rapporteur", "classeur", "dictionnaire", "texte", "mot", "chiffre", "devoir", "lit", "matelas", "drap", "coussin", "fauteuil", "canapé", "tapis", "rideau", "miroir", "robinet", "lavabo", "savon", "peigne", "téléphone", "clavier", "câble", "verre", "bol", "couteau", "plat", "plateau", "grille-pain", "réfrigérateur", "balai", "seau", "marteau", "clou", "tournevis", "cadenas", "parapluie", "pain", "riz", "sel", "poivre", "sucre", "miel", "beurre", "fromage", "lait", "yaourt", "café", "thé", "jus", "gâteau", "biscuit", "bonbon", "chocolat", "fruit", "légume", "citron", "melon", "raisin", "chou", "haricot", "poisson", "ciel", "soleil", "nuage", "vent", "tonnerre", "sable", "rocher", "volcan", "désert", "bois", "champ", "pré", "jardin", "parc", "pont", "port", "chemin", "trottoir", "village", "pays", "matin", "midi", "soir", "jour", "mois", "siècle", "feu", "froid", "bruit", "silence"]
      };

      // Nouveaux noms : vocabulaire demandé pour l'exercice « complète par le, la ».
      LEA_ARTICLE_WORDS.feminine.push(
        "robe", "jupe", "veste", "chemise", "chaussette", "chaussure", "ceinture", "écharpe", "cravate", "casquette",
        "tête", "main", "jambe", "bouche", "langue", "dent", "joue", "barbe", "moustache", "nuque",
        "voiture", "moto", "fusée", "barque", "pirogue", "péniche", "montgolfière", "remorque", "caravane", "navette",
        "mairie", "école", "poste", "banque", "pharmacie", "boulangerie", "boucherie", "maternité", "prison", "mosquée",
        "couleur", "teinte", "nuance", "ligne", "courbe", "spirale", "forme", "croix", "étoile", "bande"
      );
      LEA_ARTICLE_WORDS.masculine.push(
        "pantalon", "manteau", "pull", "chapeau", "bonnet", "gant", "short", "costume", "pyjama", "sac à dos",
        "bras", "doigt", "pied", "nez", "cou", "front", "menton", "genou", "dos", "ventre",
        "train", "bus", "camion", "vélo", "bateau", "avion", "tramway", "métro", "taxi", "tracteur",
        "marché", "cinéma", "théâtre", "musée", "stade", "hôtel", "restaurant", "supermarché", "château", "palais",
        "rouge", "bleu", "vert", "jaune", "rond", "carré", "rectangle", "triangle", "cercle", "cube"
      );
      function leaNormalizeArticleWord(s) { return LeaBrainEngine.normalizeStr(String(s||'')).replace(/[’']/g,"'").replace(/\s+/g,' ').trim(); }
      const LEA_ARTICLE_LOOKUP = (() => { const m = new Map(); for (const w of LEA_ARTICLE_WORDS.feminine) m.set(leaNormalizeArticleWord(w), 'la'); for (const w of LEA_ARTICLE_WORDS.masculine) m.set(leaNormalizeArticleWord(w), 'le'); return m; })();
      function leaArticleGenderReply(q) {
        const raw = String(q || "").replace(/[\r\n]+/g, " ").trim();
        // Ne pas intercepter les exercices de complétion it / ie / y :
        // ils doivent être traités par buildDailyOrCurriculumReply, qui
        // reconnaît les fragments (nu..., Mar..., padd..) comme un seul exercice.
        if (/\b(?:it|ie|y|i)\b/i.test(raw) && /(?:\.{2,}|…|_+)/.test(raw) &&
            /(?:compl[eè]te|completer|complet|remplace|rempl|trou|pointill|blanc|choix|choisis|choisissez|choisir|selectionne|sélectionne|orthographe|termine|termin|ajoute|mets|remplis|ecris|écris|exercice|exo|trouve|corrige)/i.test(raw)) {
          return null;
        }
        const n = LeaBrainEngine.normalizeStr(raw);
        const hasVerb = /\b(complete|completer|remplis|remplir|mets|mettre|ajoute|ajouter|choisis|choisir|ecris|ecrire)\b/.test(n);
        const articleTokens = n.match(/\b(le|la)\b/g) || [];
        const hasArticlePair = articleTokens.length >= 2;
        if (!(hasVerb && hasArticlePair)) return null;
        let tail = raw;
        const colon = raw.indexOf(":");
        if (colon >= 0) tail = raw.slice(colon + 1);
        else {
          const marker = raw.match(/(?:compl[eè]te|compl[eè]ter|complete|completer|remplis|remplir|mets|mettre|ajoute|ajouter|choisis|choisir|ecris|ecrire)[\s\S]*?\b(?:le\s*[,/]\s*la|la\s*[,/]\s*le)\b/i);
          if (marker) tail = raw.slice(marker.index + marker[0].length);
        }
        tail = tail.replace(/^[\s. …:]+/, "");
        const candidates = tail.split(/\s*(?:;|\n|\||\bet\b)\s*/i)
          .map(x => x.replace(/^[\s.…,]+/, "").replace(/^\s*(?:le|la)\s+/i, "").replace(/[.!?]+$/g, "").trim()).filter(Boolean);
        const answers = [];
        for (const candidate of candidates) {
          const article = LEA_ARTICLE_LOOKUP.get(leaNormalizeArticleWord(candidate));
          if (article) answers.push({article, word:candidate});
        }
        if (!answers.length) return candidates.length ? "Je ne reconnais pas encore ce mot dans ma liste. Vérifie son orthographe ou propose-moi un autre mot." : "Écris le mot après les pointillés pour que je choisisse entre « le » et « la ».";
        const warmOpenings = ["C'est facile !", "Très bien, regardons ce mot.", "Bonne question !", "On y arrive ensemble !", "Bravo pour ton exercice !", "Voici la bonne réponse.", "Tu progresses bien !", "Cherchons le bon article.", "Bien joué, continue !", "Pas de souci, je t'aide.", "Excellent, voici la correction.", "Regarde bien :", "On fait attention au genre du nom.", "Tu peux le faire !", "Voici comment répondre.", "Super, vérifions le mot.", "C'est parti pour la correction.", "Tu es sur la bonne voie.", "Prenons ce mot tranquillement.", "La réponse est simple."];
        const warmClosings = ["Bien joué !", "Bravo, continue comme ça !", "Tu veux essayer un autre mot ?", "À toi pour le mot suivant !", "Très bon travail !", "Continue tes efforts !", "Tu peux m'en donner un autre.", "On poursuit l'exercice ?", "Garde cette règle en tête.", "Tu avances bien !", "Essaie encore avec un autre nom.", "Excellent travail !"];
        const tips = ["Astuce : essaie de dire « une » devant le nom.", "Indice : pense à « une fille ».", "Pour vérifier, remplace l'article par « une » ou « un ».", "Petit défi : trouve un autre nom du même genre.", "Retiens le genre du nom pour le prochain exercice.", "Dis le groupe de mots à voix haute pour t'aider.", "Défi : donne-moi maintenant un nom masculin.", "À ton tour : trouve un autre exemple féminin.", "Astuce : « une » indique ici le féminin.", "Essaie maintenant avec un nom de ton choix."];
        const pick = a => a[Math.floor(Math.random() * a.length)];
        const answerText = answers.map(item => {
          const phrase = item.article + " " + item.word;
          const feminine = item.article === "la";
          const gender = feminine ? "féminin" : "masculin";
          const indefinite = feminine ? "une" : "un";
          const plan = Math.floor(Math.random() * 5) + 1;
          if (plan === 1) return phrase + ".";
          if (plan === 2) return pick(warmOpenings) + " On dit **" + phrase + "**. " + pick(warmClosings);
          if (plan === 3) return "**" + phrase + "**. Explication : « " + item.word + " » est un nom " + gender + " singulier ; on emploie donc l'article **" + item.article + "**. On peut vérifier avec « " + indefinite + " " + item.word + " ».";
          if (plan === 4) return "**" + phrase + "** ✅";
          return "Réponse : **" + item.article + "** " + item.word + ". (" + pick(tips) + ") Mot suivant ?";
        }).join("\n");
        const elisionWords = new Set(["écharpe", "école", "étoile", "avion", "hôtel"]);
        const hasElision = answers.some(item => elisionWords.has(leaNormalizeArticleWord(item.word)));
        return answerText + (hasElision ? "\n\nNote pour la lecture : dans l'exercice du genre, on repère d'abord « le » ou « la ». Dans une phrase ordinaire, on écrit « l'écharpe », « l'avion », « l'école », « l'hôtel » et « l'étoile ». On utilise « l' » devant une voyelle ou un h muet." : "");
      }
      function leaSplitSyllables(word) {
        const w = String(word || "").toLocaleLowerCase("fr").replace(/[^a-zà-ÿ]/gi, "");
        if (!w) return [];
        const vowel = /[aeiouyàâäéèêëîïôöùûüÿ]/i;
        const nuclei = [];
        for (let i = 0; i < w.length;) {
          if (!vowel.test(w[i])) { i++; continue; }
          let j = i + 1;
          // Les groupes vocaliques fréquents forment généralement un seul noyau.
          while (j < w.length && vowel.test(w[j])) {
            const pair = w.slice(j - 1, j + 1);
            if (["ai","au","ei","eu","ie","oi","ou","ui","eau","œu"].includes(pair)) j++;
            else break;
          }
          nuclei.push([i, j]); i = j;
        }
        if (nuclei.length <= 1) return [w];
        const pieces = [];
        let start = 0;
        for (let k = 0; k < nuclei.length - 1; k++) {
          const endCurrent = nuclei[k][1];
          const startNext = nuclei[k + 1][0];
          const between = w.slice(endCurrent, startNext);
          let onset = Math.max(0, between.length - 1);
          if (between.length >= 2 && /^(ch|ph|th|gn|qu)$/i.test(between.slice(-2))) onset = between.length - 2;
          const cut = endCurrent + onset;
          if (cut > start) { pieces.push(w.slice(start, cut)); start = cut; }
        }
        if (start < w.length) pieces.push(w.slice(start));
        return pieces.filter(Boolean);
      }
      function leaSyllableWords(raw) {
        const text = String(raw || "");
        const quoted = [...text.matchAll(/[«“\"]([^»”\"]+)[»”\"]/g)].map(m => m[1]);
        let candidates = quoted.length ? quoted : [text.replace(/^.*?:/s, "")];
        const stop = new Set(["definir","definis","definition","syllabe","syllabes","compte","compter","comptes","donne","donner","nombre","nombres","separe","separes","separer","mots","mot","suivants","suivantes","les","des","de","du","la","le","et","dans","combien","quel","quels","quelle","quelles","est","sont","un","une","pour","moi","svp","s'il","vous","plait","en","divise","diviser","decoupe","decouper","coupe","morceau","morceaux","sonore","sonores","voix","syllabique","frappe","frapper","mains","tape","taper","lentement","prononce","prononcer","chaque","puis","partie","parties"]);
        const words = [];
        for (const part of candidates) {
          const tokens = part.toLocaleLowerCase("fr").match(/[a-zà-ÿ]+(?:['’-][a-zà-ÿ]+)*/gi) || [];
          for (const token of tokens) {
            const clean = token.replace(/^[^a-zà-ÿ]+|[^a-zà-ÿ]+$/gi, "");
            const key = clean.normalize("NFD").replace(/[\u0300-\u036f]/g, "");
            if (clean.length > 1 && !stop.has(key) && !words.includes(clean)) words.push(clean);
          }
        }
        if (!quoted.length && words.length > 1) {
          const commandWords = new Set(["bonjour","svp"]);
          return words.filter(w => !commandWords.has(w));
        }
        return words;
      }
      function leaSyllableIntentReply(raw, lang) {
        const source = String(raw || "").trim();
        const n = LeaBrainEngine.normalizeStr(source);
        if (!(/syllab/.test(n) || /\bsepar\w*\b/.test(n) || /\b(decoup|decoupe|decouper|divise|diviser|coupe)\w*\b/.test(n) || /\bcompte\w*.*\bmot\b/.test(n) || /nombre\w*.*syllab/.test(n))) return null;

        const isDefinition = /definition|definir|qu.?est.?ce|qu.?est.*syllab|c.?est.?quoi|signifie|veut.*dire|peux.*dire.*syllab|dire.*ce.*syllab|explique.*syllab/.test(n);
        const hasQuotedWord = /[«“"][^»”"]+[»”"]/.test(source);
        const definitionWithoutTarget = isDefinition && !hasQuotedWord && !/\b(?:de|du|des)\s+[a-zà-ÿ]{2,}/i.test(source);
        if (definitionWithoutTarget) {
          const definitionPlans = [
            "Une syllabe est une partie d'un mot que l'on prononce d'un seul coup de voix. Elle contient une voyelle prononcée.",
            "Une syllabe, c'est un morceau de mot qu'on dit d'un seul coup de voix, avec une voyelle qu'on entend.",
            "C'est une partie de mot prononcée d'un seul coup de voix, contenant une voyelle prononcée.",
            "Une syllabe est un morceau sonore d'un mot. On la prononce en une seule émission de voix et elle contient une voyelle entendue.",
            "Quand on prononce un mot par petits morceaux sonores, chaque morceau prononcé d'un seul coup de voix est une syllabe.",
            "Une syllabe est une unité de prononciation dans un mot. Elle se dit d'un seul coup de voix et comporte un son vocalique."
          ];
          const colloquial = /signifie|que signifie|peux.*dire|c.?est.?quoi|qu.?est.*syllab/.test(n);
          const choices = colloquial ? definitionPlans.slice(1) : definitionPlans;
          return choices[Math.floor(Math.random() * choices.length)];
        }

        const words = leaSyllableWords(source);
        if (!words.length) return isDefinition
          ? "Une syllabe est une partie d'un mot que l'on prononce d'un seul coup de voix. Elle contient une voyelle prononcée."
          : "Écris un ou plusieurs mots pour que je puisse les séparer et compter leurs syllabes.";

        const modeCount = /combien|compte|nombre|nombres|donne.*nombre|donne.*combien/.test(n);
        const modeSeparate = /separ|decoup|divis|coupe/.test(n);
        const pick = list => list[Math.floor(Math.random() * list.length)];
        const countOpeners = [
          "Voici le compte :", "Regardons le nombre de syllabes :", "On compte les coups de voix :",
          "Écoutons les morceaux du mot :", "Pour compter, prononçons le mot lentement :",
          "Voici le résultat :", "Comptons ensemble :", "Le mot se prononce en :",
          "En parlant lentement, on entend :", "Le décompte donne :", "On peut compter ainsi :",
          "Chaque morceau prononcé compte pour une syllabe :"
        ];
        const countFormats = [
          (w,p) => `${w} = ${p.length} syllabe${p.length > 1 ? "s" : ""}`,
          (w,p) => `${w} : ${p.join("-")} → ${p.length} syllabe${p.length > 1 ? "s" : ""}.`,
          (w,p) => `${w} se prononce en ${p.length} coup${p.length > 1 ? "s" : ""} de voix : ${p.join(" / ")} (${p.length} syllabe${p.length > 1 ? "s" : ""}).`,
          (w,p) => `En frappant dans les mains, on entend ${p.length} fois : ${p.join(" / ")} → ${p.length} syllabe${p.length > 1 ? "s" : ""}.`,
          (w,p) => `${w} contient ${p.length} syllabe${p.length > 1 ? "s" : ""} : ${p.join(" - ")}.`,
          (w,p) => `Le mot « ${w} » compte ${p.length} syllabe${p.length > 1 ? "s" : ""} ; on entend ${p.join(" puis ")}.`,
          (w,p) => `${w} → ${p.join(" - ")} → ${p.length} syllabe${p.length > 1 ? "s" : ""}.`,
          (w,p) => `Résultat : ${p.length} syllabe${p.length > 1 ? "s" : ""} pour « ${w} » (${p.join(" / ")}).`,
          (w,p) => `On entend ${p.length} morceau${p.length > 1 ? "x" : ""} dans « ${w} » : ${p.join(" - ")}.`,
          (w,p) => `${w} : ${p.length} petit${p.length > 1 ? "s" : ""} coup${p.length > 1 ? "s" : ""} de voix, donc ${p.length} syllabe${p.length > 1 ? "s" : ""}.`
        ];
        const separateFormats = [
          (w,p) => `${w} = ${p.join(" - ")}`,
          (w,p) => `${p.join(" - ")}. On marque une petite pause entre les syllabes entendues.`,
          (w,p) => `${p.join(" - ")} (${p.length} coups de voix : ${p.join(" puis ")}).`,
          (w,p) => `Découpage de « ${w} » : ${p.join(" / ")}.`,
          (w,p) => `On prononce « ${w} » morceau par morceau : ${p.join(" - ")}.`,
          (w,p) => `Les morceaux sonores de « ${w} » sont : ${p.join(" - ")}.`,
          (w,p) => `${p.join(" / ")} : chaque morceau se prononce d'un seul coup de voix.`,
          (w,p) => `Séparation : ${w} → ${p.join(" - ")}.`,
          (w,p) => `Écoute les pauses : ${p.join(" ... ")}.`,
          (w,p) => `On partage le mot en ${p.length} partie${p.length > 1 ? "s" : ""} : ${p.join(" - ")}.`
        ];
        const combinedFormats = [
          (w,p) => `${w} = ${p.join(" - ")} = ${p.length} syllabe${p.length > 1 ? "s" : ""}`,
          (w,p) => `${w} : ${p.join(" / ")} → ${p.length} syllabe${p.length > 1 ? "s" : ""}`,
          (w,p) => `En frappant dans les mains, « ${w} » donne ${p.join(" / ")} : ${p.length} syllabe${p.length > 1 ? "s" : ""}.`,
          (w,p) => `« ${w} » se prononce en ${p.length} coups de voix : ${p.join(" - ")} (${p.length} syllabe${p.length > 1 ? "s" : ""}).`,
          (w,p) => `Découpage et compte : ${w} = ${p.join(" - ")} ; total : ${p.length} syllabe${p.length > 1 ? "s" : ""}.`,
          (w,p) => `${w} → ${p.join(" - ")} → ${p.length} syllabe${p.length > 1 ? "s" : ""}.`,
          (w,p) => `En prononçant lentement « ${w} », on entend ${p.join(" puis ")} : ${p.length} syllabe${p.length > 1 ? "s" : ""}.`,
          (w,p) => `${w} : ${p.length} morceau${p.length > 1 ? "x" : ""} sonore${p.length > 1 ? "s" : ""} (${p.join(" - ")}).`,
          (w,p) => `${w} : ${p.join(" - ")}. Chaque morceau est une syllabe, soit ${p.length} au total.`,
          (w,p) => `Résultat complet : ${w} = ${p.join(" / ")} ; le mot contient ${p.length} syllabe${p.length > 1 ? "s" : ""}.`
        ];
        const resultRows = words.map(word => {
          const parts = leaSplitSyllables(word);
          if (modeCount && !modeSeparate) return pick(countFormats)(word, parts);
          if (modeSeparate && !modeCount) return pick(separateFormats)(word, parts);
          return pick(combinedFormats)(word, parts);
        });

        // Plans courts pour un mot ; plans guidés pour plusieurs mots.
        // Les banques d'introductions, de formulations et de conclusions se combinent
        // pour produire plusieurs centaines de présentations pédagogiques possibles.
        if (words.length > 1 && modeSeparate && modeCount) {
          const multiOpeners = [
            "On tape dans les mains pour chaque mot :", "Découpons chaque mot, puis comptons :",
            "Voici le découpage et le nombre de syllabes :", "Prononçons chaque mot lentement :",
            "Chaque mot est présenté séparément :", "Regardons les syllabes mot par mot :",
            "On sépare les morceaux sonores et on les compte :", "Voici le travail, mot après mot :",
            "Écoutons les coups de voix de chaque mot :", "On découpe d'abord, puis on compte :"
          ];
          const multiClosings = [
            "Chaque morceau prononcé d'un seul coup de voix représente une syllabe.",
            "Pour vérifier, prononce chaque partie lentement.",
            "Tu peux aussi taper dans les mains pour compter les syllabes.",
            "Le nombre de morceaux prononcés donne le nombre de syllabes.",
            "Voilà le découpage et le compte pour chaque mot."
          ];
          return pick(multiOpeners) + "\n\n" + resultRows.join("\n\n") + (Math.random() < 0.35 ? "\n\n" + pick(multiClosings) : "");
        }
        if (modeCount && !modeSeparate && words.length === 1 && Math.random() < 0.55) {
          const countClosings = [
            "Chaque partie prononcée d'un seul coup de voix est une syllabe.",
            "Tu peux vérifier en prononçant le mot lentement.",
            "Tape dans les mains une fois pour chaque syllabe.",
            "Le compte correspond au nombre de coups de voix.",
            "Bravo, tu viens de compter les syllabes du mot."
          ];
          return pick(countOpeners) + "\n" + resultRows[0] + (Math.random() < 0.35 ? "\n" + pick(countClosings) : "");
        }
        if (modeSeparate && !modeCount && words.length === 1 && Math.random() < 0.30) {
          const separateOpeners = ["On écoute les morceaux du mot :", "Voici comment découper le mot :", "Prononce chaque partie séparément :", "Regarde les pauses entre les sons :", "On partage le mot en syllabes :", "Écoutons le mot lentement :", "Voici le découpage demandé :", "On avance morceau par morceau :", "Le mot se découpe ainsi :", "Séparons les coups de voix :"];
          return pick(separateOpeners) + "\n" + resultRows[0];
        }
        return resultRows.join("\n");
      }
      let leaLastTrueFalseExplanation = "";
      function leaTrueFalseReply(rawQuestion) {
        const raw = String(rawQuestion || "").replace(/\r/g, "").trim();
        if (typeof isItIeYCompletionExercise === "function" && isItIeYCompletionExercise(raw)) return null;
        const norm = LeaBrainEngine.normalizeStr(raw);
        if (/^(pourquoi|pourquoi\s+\?|explique|explique-moi|quelle\s+regle|comment\s+ca)\s*[?.!]*$/i.test(norm)) {
          return leaLastTrueFalseExplanation || "Pour vérifier une affirmation, on applique la règle de français à chaque phrase séparément.";
        }
        const hasIntent = /\b(vrai\s+ou\s+faux|vrai\s*\/\s*faux|v\s*\/\s*f|v\s+ou\s+f|v\s*f|est[- ]ce\s+vrai|est[- ]ce\s+que\s+.*\bvrai\b|dis\s+si|dites?\s+si|est[- ]ce\s+(?:que\s+)?c(?:'|e\s)?est\s+correct|coche\s+(?:vrai|faux)|indique\s+si|reponds?\s+par\s+vrai)\b/i.test(norm) || /\best\s+un\s+nom\s+(?:propre|commun)\b/i.test(norm);
        const hasMarkers = /(?:^|\n)\s*(?:[✦•*-]|\d+[.)])/.test(raw);
        if (!hasIntent && !hasMarkers) return null;
        let body = raw;
        const colon = raw.indexOf(":");
        if (colon >= 0 && (hasIntent || hasMarkers)) body = raw.slice(colon + 1);
        body = body.replace(/^\s*(?:vrai\s+ou\s+faux|vrai\s*\/\s*faux|v\s*\/\s*f|v\s+f|est[- ]ce\s+vrai|dis\s+si\s+c(?:'|e\s)?est\s+(?:vrai|faux)|est[- ]ce\s+correct)\s*[:：?!. -]*\s*/i, "");
        // La consigne peut aussi se trouver après l'affirmation.
        body = body.replace(/\s*(?:[?!. ]*\b(?:vrai\s+ou\s+faux|vrai\s*\/\s*faux|v\s*\/\s*f|v\s+f|est[- ]ce\s+vrai)\s*[?!.:]*)+\s*$/i, "");
        const statements = body.split(/\n+|\s*\|\s*|\s*;\s*|(?<=\.)\s+(?=[A-ZÀ-Ý])/).map(s => s.replace(/^\s*(?:[✦•*-]|\d+[.)])\s*/, "").replace(/^[-–—]\s*/, "").trim())
          .filter(s => s && !/^(vrai\s+ou\s+faux|v\/f)$/i.test(s));
        if (!statements.length) return null;

        const properNames = new Set(["marie","luc","lea","léa","marius","jean","pierre","paul","claudette","madagascar","france","paris","londres","antananarivo","afrique","asie","europe"]);
        const commonNouns = new Set(("papa maman pere mere voiture maison table chaise ecole cahier stylo livre cartable garçon fille enfant chat chien coq canard riz eau fleur arbre soleil lune professeur eleve maîtresse maître ami amie ville pays animal chose personne garçon fille vélo train maison porte fenêtre jardin école" ).split(/\s+/).map(x=>LeaBrainEngine.normalizeStr(x)));
        const verbs = new Set(("être avoir aller faire dire venir prendre voir pouvoir vouloir devoir savoir parler chanter manger jouer finir choisir grandir écrire lire dormir courir travailler aimer habiter visiter inviter" ).split(/\s+/));
        const adjectives = new Set(("grand grande petit petite joli jolie beau belle gentil gentille rouge bleu bleue vert verte heureux heureuse rapide lent lente propre sale poli polie" ).split(/\s+/));
        const explain = [];
        function classify(statement) {
          const s = statement.replace(/[.!?]+$/g, "").trim();
          const n = LeaBrainEngine.normalizeStr(s);
          let m;
          if ((m = n.match(/^(.+?)\s+est\s+un\s+nom\s+(propre|commun)$/))) {
            const word = m[1].replace(/^(le|la|les|un|une)\s+/, "").trim();
            const category = m[2];
            const originalSubject = s.match(/^(.+?)\s+est\s+un\s+nom\s+(?:propre|commun)$/i)?.[1]?.replace(/^(le|la|les|un|une)\s+/i, "").trim() || "";
            const startsUpper = /^[A-ZÀ-Ý]/.test(originalSubject);
            const isKnownProper = properNames.has(word) || /^(madagascar|france|paris|londres|antananarivo)$/.test(word);
            const isKnownCommon = commonNouns.has(word) || /^(voiture|table|maison|stylo|livre|chat|chien|papa|maman)$/.test(word);
            // Le lexique prime sur la majuscule de début de phrase (ex. Papa).
            const isProper = isKnownProper || (!isKnownCommon && startsUpper && !/^\s/.test(originalSubject));
            const isCommon = isKnownCommon || (!isKnownProper && !startsUpper);
            if (category === "propre") {
              if (isProper) return {v:true, why: `« ${word} » désigne un nom propre particulier.`};
              if (isCommon) return {v:false, why: `« ${word} » désigne une personne ou une chose de façon générale : c'est un nom commun.`};
            } else {
              if (isCommon) return {v:true, why: `« ${word} » désigne une catégorie ou une personne/ chose de façon générale : c'est un nom commun.`};
              if (isProper) return {v:false, why: `« ${word} » est le nom particulier d'une personne ou d'un lieu : c'est un nom propre.`};
            }
          }
          if ((m = n.match(/^(.+?)\s+est\s+un\s+verbe$/))) {
            const w=m[1].replace(/^(le|la)\s+/,"");
            if (verbs.has(w)) return {v:true,why:`« ${w} » exprime une action ou un état : c'est un verbe.`};
            if (commonNouns.has(w) || adjectives.has(w)) return {v:false,why:`« ${w} » n'est pas un verbe dans cet emploi.`};
          }
          if ((m = n.match(/^(.+?)\s+est\s+un\s+adjectif$/))) {
            const w=m[1].replace(/^(le|la)\s+/,"");
            if (adjectives.has(w)) return {v:true,why:`« ${w} » donne une précision sur un nom : c'est un adjectif.`};
            if (verbs.has(w) || commonNouns.has(w)) return {v:false,why:`« ${w} » n'est pas un adjectif dans cet emploi.`};
          }
          if (/^un\s+nom\s+propre\s+commence\s+par\s+une\s+majuscule$/.test(n)) return {v:true,why:"Un nom propre prend une majuscule : Marie, Luc ou Madagascar."};
          if (/^un\s+nom\s+commun\s+commence\s+toujours\s+par\s+une\s+majuscule$/.test(n)) return {v:false,why:"Un nom commun s'écrit généralement avec une minuscule, sauf au début d'une phrase."};
          if (/^un\s+verbe\s+exprime\s+une\s+action\s+ou\s+un\s+etat$/.test(n)) return {v:true,why:"Le verbe exprime une action ou un état."};
          if (/^un\s+adjectif\s+qualificatif\s+donne\s+une\s+precision\s+sur\s+un\s+nom$/.test(n)) return {v:true,why:"L'adjectif qualificatif précise le nom auquel il se rapporte."};
          if (/^les\s+noms\s+propres\s+prennent\s+une\s+minuscule$/.test(n)) return {v:false,why:"Les noms propres commencent par une majuscule."};
          if (/^une\s+phrase\s+commence\s+par\s+une\s+majuscule$/.test(n)) return {v:true,why:"La première lettre d'une phrase est une majuscule."};
          if (/^une\s+phrase\s+se\s+termine\s+par\s+un\s+point$/.test(n)) return {v:true,why:"Une phrase déclarative se termine généralement par un point."};
          if (/^le\s+pluriel\s+marque\s+plusieurs\s+personnes\s+ou\s+choses$/.test(n)) return {v:true,why:"Le pluriel indique généralement plusieurs êtres ou choses."};
          if (/^un\s+nom\s+feminin\s+est\s+toujours\s+termine\s+par\s+e$/.test(n)) return {v:false,why:"Beaucoup de noms féminins ne se terminent pas par e ; cette règle n'est pas absolue."};
          if (/^le\s+verbe\s+s'accorde\s+avec\s+son\s+sujet$/.test(n)) return {v:true,why:"Le verbe conjugué s'accorde avec son sujet en personne et en nombre."};
          if (/^un\s+adjectif\s+s'accorde\s+avec\s+le\s+nom$/.test(n)) return {v:true,why:"L'adjectif qualificatif s'accorde généralement en genre et en nombre avec le nom."};
          return null;
        }
        const results = statements.map(statement => {
          const result = classify(statement);
          if (!result) return {statement, v:false, why:`L'affirmation « ${statement} » n'est pas reconnue comme une règle correcte dans la base grammaticale actuelle.`};
          explain.push(result.why);
          return {statement, v:result.v, why:result.why};
        });
        leaLastTrueFalseExplanation = explain.join(" ") || "Pour répondre, il faut identifier la notion grammaticale et appliquer sa règle à chaque affirmation.";
        return results.map(item => `✦ ${item.statement.replace(/[.!?]+$/g, "").trim()}. ➔ ${item.v === true ? "Vrai" : "Faux"}`).join("\n");
      }

      function leaGrammarReply(q, lang) {
        const trueFalseReply = leaTrueFalseReply(q);
        if (trueFalseReply) return trueFalseReply;
        const syllableIntentReply = leaSyllableIntentReply(q, lang);
        if (syllableIntentReply) return syllableIntentReply;
        const articleGenderReply = leaArticleGenderReply(q);
        if (articleGenderReply) return articleGenderReply;
        const alphabetCountReply = buildAlphabetCountReply(q, lang);
        if (alphabetCountReply) return alphabetCountReply;
        const n=LeaBrainEngine.normalizeStr(q);
        const fr=(s)=>s;
        const alphabet="a, b, c, d, e, f, g, h, i, j, k, l, m, n, o, p, q, r, s, t, u, v, w, x, y, z";
        const vowels="a, e, i, o, u, y";
        const consonants="b, c, d, f, g, h, j, k, l, m, n, p, q, r, s, t, v, w, x, z";
        if(/nom propre|noms propres/.test(n)) return "Un nom propre désigne un être ou un lieu particulier. Il prend une majuscule : Marius, Claudette, Mandroseza, Madagascar ou France.";
        if(/nom commun|noms communs/.test(n)) return "Un nom commun désigne une catégorie de personnes, d'animaux ou de choses. Il s'écrit généralement avec une minuscule : papa, cartable, coq, stylo, riz ou canard.";
        if(/definition du nom|definir le nom|c est quoi un nom|quest ce qu un nom|qu est ce qu un nom/.test(n)) return "Un nom est un mot qui sert à désigner une personne, un animal ou une chose. Par exemple : Marius, le chat et le stylo.";
        if(/personne.*animal|animal.*chose|classe.*nom|nom.*personne/.test(n)) return "On peut reconnaître les noms en demandant ce qu'ils désignent : Marius est une personne, le chat est un animal et le stylo est une chose.";
        if(/majuscule|minuscule|miniscule/.test(n)) return "Le nom propre commence par une majuscule : Jean, Madagascar. Le nom commun s'écrit généralement avec une minuscule : garçon, pays, table.";
        if(/26 lettres|alphabet francais|lettres.*alphabet/.test(n)) return "L'alphabet français comporte 26 lettres : "+alphabet+".";
        if(/voyelle/.test(n)) return "Les six voyelles sont : "+vowels+".";
        if(/consonne/.test(n)) return "Les vingt consonnes sont : "+consonants+".";
        if(/syllabe/.test(n)) {
          const known={papa:"pa - pa (2 syllabes)",camarade:"ca - ma - ra - de (4 syllabes)",village:"vi - lla - ge (3 syllabes)",locomotive:"lo - co - mo - ti - ve (5 syllabes)",promenade:"pro - me - na - de (4 syllabes)",chaloupe:"cha - lou - pe (3 syllabes)",moule:"mou - le (2 syllabes)",couture:"cou - tu - re (3 syllabes)",chicane:"chi - ca - ne (3 syllabes)",pyramide:"py - ra - mi - de (4 syllabes)"};
          for(const [w,a] of Object.entries(known)) if(n.includes(w)) return w+" se prononce en séparant les syllabes ainsi : "+a+".";
          return "Une syllabe est une partie d'un mot prononcée d'un seul coup de voix. On peut frapper dans les mains pour compter les syllabes.";
        }
        if(/le garcon|la fille/.test(n)) return "On écrit : le garçon, la fille. « Le » accompagne ici un nom masculin et « la » un nom féminin.";
        if(/l.*les|complete.*l.*les|article.*l/.test(n)) return "On écrit : l'article, les étoiles, l'armoire, les écoliers, l'école et les élèves. « L' » s'emploie devant une voyelle ou un h muet ; « les » marque le pluriel.";
        if(/complete.*le.*les|completer.*le.*les/.test(n)) return "Exemples : le bœuf, le bonbon, les enfants, les écoliers, le cahier, les légumes et le crayon.";
        if(/souligne|bonne reponse|vrai|faux/.test(n)) return "Pour choisir la bonne réponse, repère d'abord ce que le mot désigne. Un nom propre commence par une majuscule ; un nom commun désigne une catégorie.";
        if(/exercice|grammaire|lecon/.test(n)) return "Je peux travailler les neuf exercices : alphabet, voyelles et consonnes, séparation des syllabes, comptage des syllabes, personne-animal-chose, choix de la bonne réponse, majuscule/minuscule, le/la et le/les. Écris la consigne ou les mots à compléter.";
        return null;
      }
      function leaOwnAnswer(q, lang) {
        const n=LeaBrainEngine.normalizeStr(q);
        let r=leaGrammarReply(q,lang);
        if(r) return r;
        if(/addition|somme|plus/.test(n)) return "Pour additionner, je rassemble les quantités et je calcule leur total. Donne-moi les nombres à réunir et je présenterai le calcul.";
        return null;
      }
      function leaExampleReply(q) {
        const n=LeaBrainEngine.normalizeStr(q); const count=leaRequestedCount(q)||5;
        let pool=LEA_NAME_EXAMPLES.person.concat(LEA_NAME_EXAMPLES.animal,LEA_NAME_EXAMPLES.thing);
        if(/noms? communs?|chose/.test(n)) pool=LEA_NAME_EXAMPLES.thing.concat(LEA_NAME_EXAMPLES.animal);
        else if(/animal/.test(n)) pool=LEA_NAME_EXAMPLES.animal;
        else if(/personne/.test(n)) pool=LEA_NAME_EXAMPLES.person;
        else if(/noms? propres?|pays|quartier/.test(n)) pool=["Marius","Claudette","Jean","Mandroseza","Madagascar","France","Antananarivo"];
        else if(/voyelle/.test(n)) pool=["a","e","i","o","u","y"];
        else if(/consonne/.test(n)) pool=["b","c","d","f","g","h","j","k","l","m","n","p","q","r","s","t","v","w","x","z"];
        else if(/addition|operation|calcul/.test(n)) { const sums=["20 + 12 = 32","23 + 34 = 57","8 + 7 = 15","14 + 6 = 20","31 + 9 = 40","45 + 10 = 55","16 + 13 = 29","7 + 9 = 16","50 + 25 = 75","100 + 20 = 120"]; const picked=sums.slice(0,count); return "Voici exactement "+picked.length+" exemple(s) : "+picked.join(" ; ")+"."; }
        const chosen=pool.slice(0,count);
        return "Voici "+chosen.length+" exemples adaptés à ta question : "+chosen.join(", ")+".";
      }
      function leaExecutionReply(q) {
        const n=LeaBrainEngine.normalizeStr(q);
        const prev=conversationHistory.slice(0,-1).reverse().find(x=>x.role==="assistant");
        if(!prev) return null;
        let answer=String(prev.text||"");
        if(/(enleve|supprime|retire|efface).*(chiffre|nombre|6|numero)/.test(n)) answer=answer.replace(/\b\d+\b/g,"").replace(/\s{2,}/g," ").replace(/\s+([,.;])/g,"$1").trim();
        else if(/(ajoute|developpe|detaille|un peu plus|plus de detail)/.test(n)) answer=answer.replace(/[.!?]*$/,".")+" Pour mieux comprendre, retiens surtout l'idée principale et observe les exemples : ils montrent comment appliquer cette règle dans une phrase.";
        else if(/(plus court|raccourci|resume)/.test(n)) answer=answer.split(/[.!?]/)[0]+".";
        else return null;
        return answer;
      }

      function leaTranslateReply(text, lang) {
        const t=String(text||""); if(!t || lang==="fr") return t;
        const starts=(prefix)=>t.startsWith(prefix);
        const maps={
          en:[
            ["Un nom propre désigne","A proper noun identifies a particular person, place or thing. It begins with a capital letter: Marius, Claudette, Mandroseza, Madagascar or France."],
            ["Un nom commun désigne","A common noun names a general category of people, animals or things. It is usually written with a lowercase letter: father, schoolbag, rooster, pen, rice or duck."],
            ["Un nom est un mot","A noun is a word used to name a person, an animal or a thing. For example: Marius, the cat and the pen."],
            ["On peut reconnaître les noms","We can identify nouns by what they name: Marius is a person, the cat is an animal, and the pen is a thing."],
            ["Le nom propre commence","A proper noun begins with a capital letter: Jean, Madagascar. A common noun is usually lowercase: boy, country, table."],
            ["L'alphabet français comporte","The French alphabet has 26 letters: "+"a, b, c, d, e, f, g, h, i, j, k, l, m, n, o, p, q, r, s, t, u, v, w, x, y, z."],
            ["Les six voyelles sont","The six vowels are: a, e, i, o, u, y."],
            ["Les vingt consonnes sont","The twenty consonants are: b, c, d, f, g, h, j, k, l, m, n, p, q, r, s, t, v, w, x, z."],
            ["On écrit : le garçon, la fille.","Write: le garçon, la fille. ‘Le’ is used here with a masculine noun and ‘la’ with a feminine noun."],
            ["Voici ","Here are "]
          ],
          es:[
            ["Un nom propre désigne","Un nombre propio identifica a una persona o un lugar concreto. Empieza con mayúscula: Marius, Claudette, Mandroseza, Madagascar o Francia."],
            ["Un nom commun désigne","Un nombre común nombra una categoría general de personas, animales o cosas. Normalmente se escribe con minúscula: papá, mochila, gallo, bolígrafo, arroz o pato."],
            ["Un nom est un mot","Un nombre es una palabra que sirve para nombrar a una persona, un animal o una cosa. Por ejemplo: Marius, el gato y el bolígrafo."],
            ["On peut reconnaître les noms","Podemos reconocer los nombres por lo que designan: Marius es una persona, el gato es un animal y el bolígrafo es una cosa."],
            ["Le nom propre commence","El nombre propio empieza con mayúscula: Jean, Madagascar. El nombre común suele escribirse con minúscula: niño, país, mesa."],
            ["Les six voyelles sont","Las seis vocales son: a, e, i, o, u, y."],
            ["Les vingt consonnes sont","Las veinte consonantes son: b, c, d, f, g, h, j, k, l, m, n, p, q, r, s, t, v, w, x, z."],
            ["Voici ","Aquí tienes "]
          ],
          zh:[
            ["Un nom propre désigne","专有名词指特定的人、地点或事物，开头使用大写字母，例如 Marius、Claudette、Mandroseza、Madagascar 或 France。"],
            ["Un nom commun désigne","普通名词表示一类人、动物或物品，通常以小写字母开头，例如爸爸、书包、公鸡、钢笔、大米或鸭子。"],
            ["Un nom est un mot","名词是用来称呼人、动物或事物的词。例如：Marius、猫和钢笔。"],
            ["Les six voyelles sont","六个元音字母是：a、e、i、o、u、y。"],
            ["Les vingt consonnes sont","二十个辅音字母是：b、c、d、f、g、h、j、k、l、m、n、p、q、r、s、t、v、w、x、z。"],
            ["Voici ","下面是"]
          ],
          mg:[
            ["Un nom propre désigne","Ny anarana manokana dia manondro olona na toerana iray voafaritra. Manomboka amin'ny litera lehibe izy: Marius, Claudette, Mandroseza, Madagasikara na France."],
            ["Un nom commun désigne","Ny anarana iombonana dia manondro sokajin'olona, biby na zavatra. Matetika litera kely no anombohana azy: dada, kitapo, akoho, penina, vary na gana."],
            ["Un nom est un mot","Ny anarana dia teny ampiasaina hanondroana olona, biby na zavatra. Ohatra: Marius, ny saka ary ny penina."],
            ["Les six voyelles sont","Ireto ny zanatsoratra enina: a, e, i, o, u, y."],
            ["Les vingt consonnes sont","Ireto ny renisoratra roapolo: b, c, d, f, g, h, j, k, l, m, n, p, q, r, s, t, v, w, x, z."],
            ["Voici ","Ireto misy "]
          ]
        };
        for(const [prefix,translated] of (maps[lang]||[])) if(starts(prefix)) return translated + (prefix==="Voici " ? t.slice(prefix.length) : "");
        return t;
      }


      // Intention relationnelle : tolère les abréviations et petites fautes sans
      // attribuer à Léa des sentiments humains ou une relation affective personnelle.
      function leaSupportiveCareReply(raw, lang) {
        const norm = (s) => String(s || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[^a-z0-9]/g, "");
        const compact = norm(raw);
        if (!compact) return null;
        const anchors = [
          "estcequetumaimesvraimentlea", "escequtumaimes", "estcequetutiensvraimentamoi",
          "tudelasamourpourmoi", "tumasvraiment", "tuaidelamourpourmoi",
          "estcequelamourquetumeportesestreel", "estcequetuasdel affectionpourmoi",
          "estcequeturesse de lamour", "tumaimes", "tumaime", "tuaimes",
          "tude lamourpourmoi", "esketumaime", "tumaimevrmt", "tuaidelamourprmoi"
        ];
        function distance(a,b) {
          const row = Array.from({length:b.length+1}, (_,i)=>i);
          for (let i=1;i<=a.length;i++) { let prev=row[0]; row[0]=i; for(let j=1;j<=b.length;j++){ const old=row[j]; row[j]=Math.min(row[j]+1,row[j-1]+1,prev+(a[i-1]===b[j-1]?0:1)); prev=old; } }
          return row[b.length];
        }
        const matched = anchors.some(a => compact.includes(a) || (Math.min(compact.length,a.length)>=9 && distance(compact,a)/Math.max(compact.length,a.length)<=0.27));
        const tokens = String(raw||"").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").split(/[^a-z0-9]+/).filter(Boolean);
        const emotionalTopic = tokens.some(t => ["aime","aimes","aimer","amour","affection","amour","maime","maim","maimes","lamour","lamour","amour","aimee","aimerais"].some(a => t===a || (Math.min(t.length,a.length)>=3 && distance(t,a)/Math.max(t.length,a.length)<=0.25)))
          && tokens.some(t => ["moi","me","tu","tua","tumaime","lea","vraiment","vrmt","tiens","porte"].includes(t) || t.length<=2);
        if (!matched && !emotionalTopic) return null;
        const replies = {
          fr: ["Je ne ressens pas l’amour comme une personne. Mais je peux te répondre avec respect, patience et bienveillance, et t’aider dans tes apprentissages.","Je suis une assistante, pas une personne capable d’aimer. Ce que je peux t’offrir, c’est une aide attentive, des explications calmes et des encouragements.","Je n’ai pas de sentiments humains ni d’attachement personnel. Je peux toutefois rester une présence d’apprentissage respectueuse, encourageante et fiable.","Je ne peux pas éprouver de l’amour, mais je peux prendre tes questions au sérieux, t’écouter sans te juger et t’accompagner avec gentillesse.","Mon rôle n’est pas d’aimer comme un être humain. Mon rôle est de t’aider avec constance, respect et douceur.","Je ne ressens pas d’émotions personnelles. En revanche, je peux t’encourager, corriger tes erreurs avec patience et souhaiter ta réussite dans le cadre de notre travail."] ,
          en: ["I do not feel love like a person does. I can support your learning with respect, patience and kindness.","I am an assistant, not a person who can fall in love. I can offer thoughtful help and encouragement.","I do not have human feelings or personal attachment, but I can be a respectful and reliable learning companion."],
          es: ["No siento amor como una persona. Pero puedo ayudarte a aprender con respeto, paciencia y amabilidad.","Soy una asistente, no una persona que pueda enamorarse. Puedo ofrecerte ayuda atenta y ánimo.","No tengo sentimientos humanos ni apego personal, pero puedo acompañarte en el aprendizaje con respeto."],
          mg: ["Tsy mahatsapa fitiavana tahaka ny olona aho. Afaka manampy anao hianatra amim-panajana sy faharetana anefa aho.","Mpanampy aho fa tsy olona afaka mitia. Afaka manazava sy mampahery anao amim-pitiavana sy fanajana aho.","Tsy manana fihetseham-po maha-olona aho, nefa afaka manampy anao hianatra amim-paharetana."]
        };
        const bank = replies[lang] || replies.fr;
        const key = "verjo_lea_supportive_reply_index";
        let idx = 0; try { idx = Number(sessionStorage.getItem(key) || 0) % bank.length; sessionStorage.setItem(key, String(idx+1)); } catch(e) { idx = Math.floor(Math.random()*bank.length); }
        return bank[idx];
      }

      function isItIeYCompletionExercise(raw) {
        const text = String(raw || "");
        const n = LeaBrainEngine.normalizeStr(text);
        if (!n) return false;
        const hasBlank = /(?:\.{2,}|…|_+)/.test(text.replace(/\.\s+\.\s+\./g, "...").replace(/(?<=[\p{L}])-\s*-\s*-/gu, "...").replace(/---+/g, "..."));
        const hasChoices = /\bit\b(?:[\s,;/]+|\s+ou\s+)+.*\bie\b(?:[\s,;/]+|\s+ou\s+)+.*\by\b|\bie\b(?:[\s,;/]+|\s+ou\s+)+.*\by\b(?:[\s,;/]+|\s+ou\s+)+.*\bit\b|\bit\b[\s,;/]+\bie\b[\s,;/]+\by\b|\bie\b[\s,;/]+\by\b[\s,;/]+\bit\b/i.test(text)
          || /\b(?:ie|it)\b\s*[,;/]\s*\b(?:y|ie|it)\b\s*[,;/]?\s*(?:ou\s+)?\b(?:y|ie|it)\b/i.test(n)
          || /\b(?:is|id|iz)\b[\s,;/-]+(?:ou\s+)?\b(?:is|id|iz)\b[\s,;/-]+(?:ou\s+)?\b(?:is|id|iz)\b/i.test(n)
          || /(?:\b[iî]\b[\s,;/-]+(?:ou\s+)?\bisc\b|\bisc\b[\s,;/-]+(?:ou\s+)?\b[iî]\b)/i.test(text)
          || /(?:\be\b[\s,;/-]+(?:ou\s+)?\beu\b|\beu\b[\s,;/-]+(?:ou\s+)?\be\b)/i.test(n)
          || /(?:\boeu\b[\s,;/-]+(?:ou\s+)?\boei\b|\boei\b[\s,;/-]+(?:ou\s+)?\boeu\b)/i.test(n)
          || /(?:\bare\b[\s,;/-]+(?:ou\s+)?\bar\b|\bar\b[\s,;/-]+(?:ou\s+)?\bare\b)/i.test(n)
          || /(?:\bard\b[\s,;/-]+(?:ou\s+)?\bart\b|\bart\b[\s,;/-]+(?:ou\s+)?\bard\b)/i.test(n)
          || /(?:\bors\b[\s,;/-]+(?:ou\s+)?\bort\b|\bort\b[\s,;/-]+(?:ou\s+)?\bors\b)/i.test(n)
          || /(?:\bor\b[\s,;/-]+(?:ou\s+)?\bore\b|\bore\b[\s,;/-]+(?:ou\s+)?\bor\b)/i.test(n);
        const hasIntent = /(complete|complet|complt|conplet|komplet|remplace|remplass|rempl|bouche|trou|pointill|blanc|blan|espace|choix|chois|selection|seleksion|orthograph|ortograph|termine|termin|fini|ajoute|ajout|\bmets\b|\bmet\b|\bmes\b|ecris|ecirs|s ?ecrit|exercice|exo|trouve|corrige|corige|manke|manque|silabe|syllabe|bonne lettre|bone letre|bonne syllabe|bout de mot|fin de mot|mot a finir|son i|mot entier|mot complet|fait la suite|reponds)/i.test(n);
        const hasCustomChoices = /(?:compl[eéè]t\w*|kompl[eéè]t\w*|rempl\w*|chois\w*|\bmets?\b|\bmes\b|ajoute\w*|utilise\w*|essaie?\w*)\s+(?:si\s+|ici\s+|ces\s+|les\s+)?(?:par|avec|si|ici)?\s*:?\s*[a-zàâäéèêëîïôöùûüçœ]{1,4}(?:[\s,;/\-]+(?:ou\s+)?[a-zàâäéèêëîïôöùûüçœ]{1,4})+/i.test(text);
        if (hasChoices || (hasCustomChoices && hasBlank)) return true;
        if (hasIntent && hasBlank && (/\b(?:it|ie|y|i)\b/.test(n) || /(complete|complet|complt|komplet|rempl|trou|pointill|blanc|orthograph|ortograph|lettre|mot)/i.test(n))) return true;
        if (/(pourquoi|explique|explication|regle|difference|raison)/i.test(n) && /\b(?:it|ie)\b/.test(n) && !hasBlank) return true;
        if (/(?:complete|complet|rempl|trou).{0,24}\bavec\s*(?:\.{2,}|…|_+)\s*$/i.test(text.trim())) return true;
        return false;
      }


      // === V59 : Effet d'écriture progressive façon ChatGPT (point bleu pulsant + petit texte en haut + rythme de lecture) ===
      let leaStreamToken = 0;
      let leaStreamTimer = null;
      let leaStreamingState = { active: false, phase: "", text: "" };

      function setLeaLiveIndicator(phaseText, isActive) {
        const box = document.getElementById("lea-live-indicator");
        const statusEl = document.getElementById("lea-live-status");
        if (statusEl && typeof phaseText === "string" && phaseText) {
          statusEl.textContent = phaseText;
        }
        if (box) {
          box.classList.toggle("is-active", !!isActive);
        }
      }

      function cancelLeaStreaming() {
        leaStreamToken += 1;
        if (leaStreamTimer) { clearTimeout(leaStreamTimer); leaStreamTimer = null; }
        leaStreamingState = { active: false, phase: "", text: "" };
        if (typeof leaTypingLabel === "function") {
          setLeaLiveIndicator(leaTypingLabel("ready"), false);
        }
      }

      function renderLeaStreamingInThread(phaseText, partialText) {
        if (!threadBox) return;
        const nodes = threadBox.querySelectorAll(".lea-chat-msg.is-lea");
        const lastMsg = nodes.length ? nodes[nodes.length - 1] : null;
        if (!lastMsg) return;
        lastMsg.innerHTML = "";
        const roleSpan = document.createElement("span");
        roleSpan.className = "lea-chat-role";
        roleSpan.textContent = "Professeure Léa";
        lastMsg.appendChild(roleSpan);

        const statusEl = document.createElement("span");
        statusEl.className = "lea-stream-status";
        statusEl.textContent = phaseText;
        lastMsg.appendChild(statusEl);

        const bodyEl = document.createElement("span");
        bodyEl.className = "lea-stream-wrap";
        if (partialText) {
          bodyEl.appendChild(document.createTextNode(partialText));
          const dot = document.createElement("span");
          dot.className = "lea-blue-dot is-inline";
          dot.setAttribute("aria-hidden", "true");
          bodyEl.appendChild(dot);
        } else {
          const dot = document.createElement("span");
          dot.className = "lea-blue-dot";
          dot.setAttribute("aria-hidden", "true");
          bodyEl.appendChild(dot);
        }
        lastMsg.appendChild(bodyEl);
        threadBox.scrollTop = threadBox.scrollHeight;
      }

      function renderLeaStreamingInOutput(phaseText, partialText) {
        if (!outputBox) return;
        outputBox.classList.remove("out-of-scope");
        outputBox.innerHTML = "";
        outputBox.style.whiteSpace = "pre-line";

        const statusEl = document.createElement("span");
        statusEl.className = "lea-stream-status";
        statusEl.textContent = phaseText;
        outputBox.appendChild(statusEl);

        if (partialText) {
          outputBox.appendChild(document.createTextNode(partialText));
          const dot = document.createElement("span");
          dot.className = "lea-blue-dot is-inline";
          dot.setAttribute("aria-hidden", "true");
          outputBox.appendChild(dot);
        } else {
          const dot = document.createElement("span");
          dot.className = "lea-blue-dot";
          dot.setAttribute("aria-hidden", "true");
          outputBox.appendChild(dot);
        }
      }

      function leaTypingLabel(kind) {
        const labels = {
          fr: { ready: "Léa est prête à répondre…", think: "Léa réfléchit…", write: "Léa écrit…" },
          en: { ready: "Léa is ready to answer…", think: "Léa is thinking…", write: "Léa is writing…" },
          es: { ready: "Léa está lista para responder…", think: "Léa está pensando…", write: "Léa está escribiendo…" },
          zh: { ready: "Léa 准备回答…", think: "Léa 正在思考…", write: "Léa 正在输入…" },
          mg: { ready: "Vonona hamaly i Léa…", think: "Mieritreritra i Léa…", write: "Manoratra i Léa…" }
        };
        const pack = labels[selectedLang] || labels.fr;
        if (kind === "ready") return pack.ready;
        return kind === "write" ? pack.write : pack.think;
      }

      function streamLeaReply(fullText, onDone) {
        cancelLeaStreaming();
        const myToken = leaStreamToken;
        const text = String(fullText || "");
        leaStreamingState = { active: true, phase: leaTypingLabel("think"), text: "" };

        renderThread();
        const thinkLabel = leaTypingLabel("think");
        setLeaLiveIndicator(thinkLabel, true);
        renderLeaStreamingInThread(thinkLabel, "");
        renderLeaStreamingInOutput(thinkLabel, "");
        setLeaSubtitle(thinkLabel);

        const chunks = text.match(/\S+\s*|\n+/g) || [text];
        const totalChars = text.length;
        const baseWordDelay = totalChars > 600 ? 18 : totalChars > 260 ? 28 : 42;
        const maxSteps = chunks.length;
        let idx = 0;
        let shown = "";

        const step = function() {
          if (myToken !== leaStreamToken) return;
          if (idx >= maxSteps) {
            leaStreamingState = { active: false, phase: "", text: text };
            setLeaLiveIndicator(leaTypingLabel("ready"), false);
            renderThread();
            renderTextWithHighlight(null);
            setLeaSubtitle(text);
            if (typeof onDone === "function") onDone();
            return;
          }
          const part = chunks[idx++];
          shown += part;
          const writeLabel = leaTypingLabel("write");
          leaStreamingState = { active: true, phase: writeLabel, text: shown };
          setLeaLiveIndicator(writeLabel, true);
          renderLeaStreamingInThread(writeLabel, shown);
          renderLeaStreamingInOutput(writeLabel, shown);
          setLeaSubtitle(shown);

          let delay = baseWordDelay;
          if (/[.!?]\s*$/.test(part)) delay += 95;
          else if (/[,;:]\s*$/.test(part)) delay += 48;
          else if (/\n/.test(part)) delay += 60;
          leaStreamTimer = setTimeout(step, delay);
        };

        leaStreamTimer = setTimeout(step, 320);
      }


      // ============================================================
      // v64 : MOTEUR COMPLET PPS, AVOIR & VERBES ENTRE PARENTHÈSES
      // Couvre I à VIII (+ mixtes illimités IX), Plans 1 à 11
      // 100+ formes de réponses aléatoires (non rangées)
      // ============================================================
      const PPS_INTROS_10 = [
        "Voici la réponse :",
        "Réponse :",
        "C'est très simple :",
        "On obtient :",
        "La bonne réponse est :",
        "Voici la correction :",
        "Bravo ! Voici la solution :",
        "En appliquant la règle :",
        "Tu peux écrire :",
        "Résultat final :"
      ];

      function ppsPick(arr) {
        return arr[Math.floor(Math.random() * arr.length)];
      }

      // 100+ formes aléatoires (non rangées) pour chaque réponse
      function ppsFormatLine(orig, res, kind, forcedIdx) {
        const idx = (typeof forcedIdx === "number") ? ((forcedIdx % 100 + 100) % 100) : Math.floor(Math.random() * 100);
        const intro = PPS_INTROS_10[Math.floor(idx / 10)];
        const style = idx % 10;
        const cleanOrig = String(orig || "").trim();
        const cleanRes = String(res || "").trim();
        if (!cleanOrig) return intro + " " + cleanRes;
        switch (style) {
          case 0: return cleanOrig + " / " + intro + " " + cleanRes;
          case 1: return intro + " " + cleanOrig + " → " + cleanRes;
          case 2: return intro + " " + cleanRes;
          case 3: return intro + " • " + cleanOrig + " ➔ " + cleanRes;
          case 4: return intro + " ✦ " + cleanRes;
          case 5: return intro + "\n" + cleanOrig + " → " + cleanRes;
          case 6: return intro + " " + (kind === "conj" ? "forme conjuguée → " : "phrase corrigée → ") + cleanRes;
          case 7: return intro + " " + cleanRes + " (d'après « " + cleanOrig + " »)";
          case 8: return intro + " on écrit " + cleanRes;
          default: return intro + " « " + cleanRes + " »";
        }
      }

      function ppsNorm(str) {
        return String(str || "")
          .toLowerCase()
          .normalize("NFD").replace(/[\u0300-\u036f]/g, "")
          .replace(/[0]/g, "o").replace(/[1]/g, "i").replace(/[3]/g, "e").replace(/[4]/g, "a").replace(/[5]/g, "s")
          .replace(/<[^>]*>/g, " ")
          .replace(/[^a-z0-9'\s,;:\-\/().?!=➔→_]+/g, " ")
          .replace(/\s+/g, " ")
          .trim();
      }

      function ppsNormWord(w) {
        return String(w || "")
          .toLowerCase()
          .normalize("NFD").replace(/[\u0300-\u036f]/g, "")
          .replace(/[0]/g, "o").replace(/[1]/g, "i").replace(/[3]/g, "e").replace(/[4]/g, "a").replace(/[5]/g, "s")
          .replace(/[^a-z']/g, "");
      }

      const PPS_FEMALE_NAMES = new Set([
        "anna","marie","julie","fatou","amina","lucie","clara","elise","aline","fanny","sofia","sophie",
        "laura","claire","emma","lea","chloe","sarah","camille","nina","eva","adele","simone","sidonie",
        "janine","julia","micheline","eliane","leontine","toinon","flora","clotilde","martine","liliane",
        "maman","tante","soeur","fille","dame","femme","grand-mere","grandmere","maitresse","directrice",
        "ecoliere","ecolieres","filles","dames","femmes","soeurs","tantes","poule","vache",
        "chevre","tortue","grenouille","mouche","abeille","fourmi","souris","baleine","girafe","table",
        "chaise","robe","voiture","classe","salle","ecole","maison","fleur","pomme","banane","gomme",
        "trousse","regle","carte","mare","armoire"
      ]);

      const PPS_MALE_NAMES = new Set([
        "marius","marc","paul","jean","luc","rene","mathis","max","maxime","victor","andre","jonathan",
        "luca","yvon","babi","milou","papa","frere","oncle","garcon","maitre","pere","grand-pere","grandpere",
        "jardinier","menuisier","macon","tailleur","ecolier","eleve","etudiant","garcons","ecoliers","etudiants",
        "enfants","hommes","freres","oncles","mathieu","jules","remy","remi","emile","dede","leon",
        "simon","antoine","antonin","jerome","frederic","medor","coq","chat","chien","cheval","lion","tigre",
        "canard","lapin","poisson","dauphin","requin","serpent","lezard","boeuf","mouton","dromadaire",
        "zebre","elephant","cerf","kangourou","stylo","cahier","livre","crayon","cartable","tableau","jardin",
        "ballon","sport","passeport"
      ]);

      function ppsStripMarks(s) {
        return String(s || "").replace(/<\/?u>/gi, "").replace(/[*_]+/g, "").trim();
      }

      function ppsCapitalize(s) {
        const t = String(s || "").trim();
        return t ? t.charAt(0).toUpperCase() + t.slice(1) : t;
      }

      function ppsDetectPronounFromSubject(subjRaw) {
        const clean = ppsStripMarks(subjRaw).replace(/[.?!:;]+$/g, "").trim();
        const norm = ppsNorm(clean);
        if (!norm) return null;

        if (/^(j'|je)$/.test(norm)) return "je";
        if (/^tu$/.test(norm)) return "tu";
        if (/^il$/.test(norm)) return "il";
        if (/^elle$/.test(norm)) return "elle";
        if (/^nous$/.test(norm)) return "nous";
        if (/^vous$/.test(norm)) return "vous";
        if (/^ils$/.test(norm)) return "ils";
        if (/^elles$/.test(norm)) return "elles";

        if (/\bet\b/.test(norm)) {
          const parts = norm.split(/\s+et\s+/).map(function(p){ return p.trim(); }).filter(Boolean);
          if (parts.some(function(p){ return /\bmoi\b|\bje\b|\bnous\b/.test(p); })) return "nous";
          if (parts.some(function(p){ return /\btoi\b|\btu\b|\bvous\b/.test(p); })) return "vous";
          const allFem = parts.length >= 2 && parts.every(function(p){
            const ws = p.split(/\s+/);
            const last = ppsNormWord(ws[ws.length - 1]);
            if (PPS_MALE_NAMES.has(last)) return false;
            return /^la|une|ma|ta|sa$/.test(ws[0]) || ws.some(function(w){ return PPS_FEMALE_NAMES.has(ppsNormWord(w)); });
          });
          return allFem ? "elles" : "ils";
        }

        if (/^(moi|moi-meme)$/.test(norm)) return "je";
        if (/^(toi|toi-meme)$/.test(norm)) return "tu";

        if (/^(les|des|mes|tes|ses|nos|vos|leurs|ces)\s+/.test(norm)) {
          const ws = norm.split(/\s+/);
          const head = ppsNormWord(ws[ws.length - 1]);
          if (/^(filles|ecolieres|dames|femmes|soeurs|tantes|maitresses|directrices|poules|vaches|chevres|fleurs|pommes|bananes|tables|chaises|robes|voitures)$/.test(head) || PPS_FEMALE_NAMES.has(head)) {
            return "elles";
          }
          return "ils";
        }

        if (/^(la|une|ma|ta|sa)\s+/.test(norm)) return "elle";
        if (/^(le|un|mon|ton|son)\s+/.test(norm)) return "il";

        const tokens = norm.split(/\s+/).map(ppsNormWord).filter(Boolean);
        for (let i = 0; i < tokens.length; i++) {
          if (PPS_FEMALE_NAMES.has(tokens[i])) return "elle";
          if (PPS_MALE_NAMES.has(tokens[i])) return "il";
        }
        const first = tokens[0] || "";
        if (first && /(ette|ine|elle|ie|ia|na|la|ra|sa|ma)$/.test(first) && !/^(luca|papa|garcon)$/.test(first)) {
          return "elle";
        }
        return first ? "il" : null;
      }

      function ppsConjugatePresent(infRaw, pronoun) {
        const inf = ppsNorm(infRaw).replace(/^se\s+|^s'/, "");
        const p = ppsNorm(pronoun);
        const isJe = (p === "je" || p === "j'");
        const isTu = (p === "tu");
        const isIl = (p === "il" || p === "elle" || p === "on");
        const isNous = (p === "nous");
        const isVous = (p === "vous");
        const isIls = (p === "ils" || p === "elles");

        const irr = {
          "avoir": ["ai","as","a","avons","avez","ont"],
          "ai": ["ai","as","a","avons","avez","ont"],
          "as": ["ai","as","a","avons","avez","ont"],
          "a": ["ai","as","a","avons","avez","ont"],
          "avons": ["ai","as","a","avons","avez","ont"],
          "avez": ["ai","as","a","avons","avez","ont"],
          "ont": ["ai","as","a","avons","avez","ont"],
          "etre": ["suis","es","est","sommes","etes","sont"],
          "suis": ["suis","es","est","sommes","etes","sont"],
          "es": ["suis","es","est","sommes","etes","sont"],
          "est": ["suis","es","est","sommes","etes","sont"],
          "sommes": ["suis","es","est","sommes","etes","sont"],
          "etes": ["suis","es","est","sommes","etes","sont"],
          "sont": ["suis","es","est","sommes","etes","sont"],
          "aller": ["vais","vas","va","allons","allez","vont"],
          "vais": ["vais","vas","va","allons","allez","vont"],
          "vas": ["vais","vas","va","allons","allez","vont"],
          "va": ["vais","vas","va","allons","allez","vont"],
          "allons": ["vais","vas","va","allons","allez","vont"],
          "allez": ["vais","vas","va","allons","allez","vont"],
          "vont": ["vais","vas","va","allons","allez","vont"],
          "faire": ["fais","fais","fait","faisons","faites","font"],
          "dire": ["dis","dis","dit","disons","dites","disent"],
          "venir": ["viens","viens","vient","venons","venez","viennent"],
          "prendre": ["prends","prends","prend","prenons","prenez","prennent"],
          "lire": ["lis","lis","lit","lisons","lisez","lisent"],
          "ecrire": ["ecris","ecris","ecrit","ecrivons","ecrivez","ecrivent"],
          "boire": ["bois","bois","boit","buvons","buvez","boivent"],
          "dormir": ["dors","dors","dort","dormons","dormez","dorment"],
          "courir": ["cours","cours","court","courons","courez","courent"],
          "partir": ["pars","pars","part","partons","partez","partent"],
          "sortir": ["sors","sors","sort","sortons","sortez","sortent"],
          "voir": ["vois","vois","voit","voyons","voyez","voient"],
          "savoir": ["sais","sais","sait","savons","savez","savent"],
          "pouvoir": ["peux","peux","peut","pouvons","pouvez","peuvent"],
          "vouloir": ["veux","veux","veut","voulons","voulez","veulent"]
        };
        const idx = isJe ? 0 : isTu ? 1 : isIl ? 2 : isNous ? 3 : isVous ? 4 : isIls ? 5 : -1;
        if (idx === -1) return null;
        if (irr[inf]) {
          const f = irr[inf][idx];
          if (f === "etes") return "êtes";
          if (f === "ecris") return "écris";
          if (f === "ecrit") return "écrit";
          if (f === "ecrivons") return "écrivons";
          if (f === "ecrivez") return "écrivez";
          if (f === "ecrivent") return "écrivent";
          return f;
        }
        if (/er$/.test(inf) && inf.length > 3) {
          const stem = inf.slice(0, -2);
          if (isJe || isIl) return stem + "e";
          if (isTu) return stem + "es";
          if (isNous) {
            if (/g$/.test(stem)) return stem + "eons";
            if (/c$/.test(stem)) return stem.slice(0, -1) + "çons";
            return stem + "ons";
          }
          if (isVous) return stem + "ez";
          if (isIls) return stem + "ent";
        }
        const mapCommon = [
          ["mange", "manger"], ["manges", "manger"], ["mangeons", "manger"], ["mangez", "manger"], ["mangent", "manger"],
          ["joue", "jouer"], ["joues", "jouer"], ["jouons", "jouer"], ["jouez", "jouer"], ["jouent", "jouer"],
          ["dessine", "dessiner"], ["dessines", "dessiner"], ["dessinons", "dessiner"], ["dessinez", "dessiner"], ["dessinent", "dessiner"],
          ["marche", "marcher"], ["marches", "marcher"], ["marchons", "marcher"], ["marchez", "marcher"], ["marchent", "marcher"],
          ["regarde", "regarder"], ["regardes", "regarder"], ["regardons", "regarder"], ["regardez", "regarder"], ["regardent", "regarder"],
          ["porte", "porter"], ["portes", "porter"], ["portons", "porter"], ["portez", "porter"], ["portent", "porter"],
          ["chante", "chanter"], ["chantes", "chanter"], ["chantons", "chanter"], ["chantez", "chanter"], ["chantent", "chanter"],
          ["parle", "parler"], ["parles", "parler"], ["parlons", "parler"], ["parlez", "parler"], ["parlent", "parler"],
          ["bavarde", "bavarder"], ["bavardes", "bavarder"], ["bavardez", "bavarder"], ["bavardons", "bavarder"], ["bavardent", "bavarder"],
          ["donne", "donner"], ["donnes", "donner"], ["donnons", "donner"], ["donnez", "donner"], ["donnent", "donner"],
          ["prepare", "preparer"], ["prepares", "preparer"], ["preparons", "preparer"], ["preparez", "preparer"], ["preparent", "preparer"],
          ["continue", "continuer"], ["continues", "continuer"], ["continuons", "continuer"], ["continuez", "continuer"], ["continuent", "continuer"],
          ["adore", "adorer"], ["adores", "adorer"], ["adorons", "adorer"], ["adorez", "adorer"], ["adorent", "adorer"],
          ["achete", "acheter"], ["achetes", "acheter"], ["achetons", "acheter"], ["achetez", "acheter"], ["achetent", "acheter"],
          ["entre", "entrer"], ["entres", "entrer"], ["entrons", "entrer"], ["entrez", "entrer"], ["entrent", "entrer"],
          ["etudie", "etudier"], ["etudies", "etudier"], ["etudions", "etudier"], ["etudiez", "etudier"], ["etudient", "etudier"],
          ["utilise", "utiliser"], ["utilises", "utiliser"], ["utilisons", "utiliser"], ["utilisez", "utiliser"], ["utilisent", "utiliser"],
          ["montre", "montrer"], ["montres", "montrer"], ["montrons", "montrer"], ["montrez", "montrer"], ["montrent", "montrer"],
          ["travaille", "travailler"], ["travailles", "travailler"], ["travaillons", "travailler"], ["travaillez", "travailler"], ["travaillent", "travailler"],
          ["aime", "aimer"], ["aimes", "aimer"], ["aimons", "aimer"], ["aimez", "aimer"], ["aiment", "aimer"],
          ["reste", "rester"], ["restes", "rester"], ["restons", "rester"], ["restez", "rester"], ["restent", "rester"],
          ["dort", "dormir"], ["dors", "dormir"], ["lit", "lire"], ["lis", "lire"], ["court", "courir"], ["cours", "courir"]
        ];
        for (let i = 0; i < mapCommon.length; i++) {
          if (inf === mapCommon[i][0]) return ppsConjugatePresent(mapCommon[i][1], pronoun);
        }
        return null;
      }

      function ppsJoinPronounVerb(pronoun, verb) {
        const p = ppsNorm(pronoun);
        const v = String(verb || "").trim();
        const vNorm = ppsNorm(v);
        if (p === "je" && /^[aeiouyh]/.test(vNorm)) return "J'" + v;
        return ppsCapitalize(p) + " " + v;
      }

      function ppsReplaceSentence(sentenceRaw, allowedList) {
        const s = ppsStripMarks(sentenceRaw).replace(/^[-•✦*0-9.)\s]+/, "").trim();
        if (!s || s.split(/\s+/).length < 2) return null;
        const verbHints = /^(ai|as|a|avons|avez|ont|suis|es|est|sommes|etes|sont|vais|vas|va|allons|allez|vont|mange|manges|mangeons|mangez|mangent|joue|joues|jouons|jouez|jouent|dessine|dessines|dessinons|dessinez|dessinent|marche|marches|marchons|marchez|marchent|regarde|regardes|regardons|regardez|regardent|porte|portes|portons|portez|portent|chante|chantes|chantons|chantez|chantent|parle|parles|parlons|parlez|parlent|bavarde|bavardes|bavardons|bavardez|bavardent|donne|donnes|donnons|donnez|donnent|prepare|prepares|continue|continues|adore|adores|adorons|adorez|achete|achetes|achetons|entre|entres|entrent|etudie|etudies|etudient|utilise|utilises|utilisent|montre|montres|montrent|travaille|travailles|aime|aimes|reste|restes|dors|dort|lis|lit|ecris|ecrit|cours|court|fais|fait|bois|boit|prends|prend|viens|vient|pars|part|sors|sort|vois|voit|aboie|assoyons)$/i;
        const words = s.split(/\s+/);
        let vIdx = -1;
        for (let i = 1; i < Math.min(words.length, 6); i++) {
          if (verbHints.test(ppsNormWord(words[i]))) { vIdx = i; break; }
        }
        if (vIdx === -1) {
          vIdx = (words.length >= 5 && ppsNorm(words[1]) === "et" && /^(mon|ma|ton|ta|son|sa|le|la|un|une)$/.test(ppsNorm(words[2]))) ? 4 :
                 (words.length >= 4 && ppsNorm(words[1]) === "et") ? 3 :
                 (words.length >= 3 && /^(le|la|un|une|mon|ma|ton|ta|son|sa|les|des|mes|tes|ses)$/.test(ppsNorm(words[0]))) ? 2 : 1;
        }
        if (vIdx <= 0 || vIdx >= words.length) return null;
        const subj = words.slice(0, vIdx).join(" ");
        const verb = words[vIdx];
        const rest = words.slice(vIdx + 1).join(" ");
        const detected = ppsDetectPronounFromSubject(subj);
        if (!detected) return null;

        let note = "";
        if (allowedList && allowedList.length && allowedList.indexOf(detected) === -1) {
          note = " (rappel : ce sujet correspond normalement à « " + ppsCapitalize(detected) + " »)";
        }
        const conjVerb = ppsConjugatePresent(verb, detected) || verb;
        const joined = ppsJoinPronounVerb(detected, conjVerb);
        const resultSentence = joined + (rest ? " " + rest : "");
        return {
          orig: s,
          subject: subj,
          pronoun: detected,
          result: resultSentence.replace(/\s+\./g, ".").replace(/([^.?!])$/, "$1.") + note
        };
      }

      function ppsExtractCount(norm) {
        const digitM = norm.match(/\b([1-9]\d?)\b/);
        if (digitM) return parseInt(digitM[1], 10);
        const wordMap = { "un":1,"une":1,"deux":2,"trois":3,"quatre":4,"cinq":5,"six":6,"sept":7,"huit":8 };
        const tokens = norm.split(/\s+/);
        for (let i = 0; i < tokens.length; i++) {
          if (wordMap[tokens[i]]) return wordMap[tokens[i]];
        }
        return null;
      }

      function ppsBuildAvoirFullReply() {
        const forms = [
          "✦ J' ai\n✦ Tu as\n✦ Il, Elle a\n✦ Nous avons\n✦ Vous avez\n✦ Ils ont, Elles ont",
          "J'ai, Tu as, Il et Elle a, Nous avons, Vous avez, Ils et Elles ont.",
          "• J'ai\n• Tu as\n• Il a / Elle a\n• Nous avons\n• Vous avez\n• Ils ont / Elles ont",
          "1) J'ai\n2) Tu as\n3) Il, Elle a\n4) Nous avons\n5) Vous avez\n6) Ils, Elles ont",
          "J'ai — Tu as — Il / Elle a — Nous avons — Vous avez — Ils / Elles ont",
          "Singulier : J'ai · Tu as · Il/Elle a\nPluriel : Nous avons · Vous avez · Ils/Elles ont",
          "J' ai\nTu as\nIl a\nElle a\nNous avons\nVous avez\nIls ont\nElles ont",
          "✦ J'ai\n✦ Tu as\n✦ Il/Elle a\n✦ Nous avons\n✦ Vous avez\n✦ Ils/Elles ont",
          "J'ai ; Tu as ; Il, Elle a ; Nous avons ; Vous avez ; Ils, Elles ont.",
          "Verbe avoir (présent) : j'ai · tu as · il/elle a · nous avons · vous avez · ils/elles ont."
        ];
        const intro = ppsPick(PPS_INTROS_10);
        const body = ppsPick(forms);
        const tip = Math.random() < 0.35 ? "\n💡 Règle : On emploie le verbe « avoir » quand on possède quelque chose." : "";
        return intro + "\n" + body + tip;
      }

      function ppsBuildCiteAllReply() {
        const forms = [
          "je, tu, il, elle, nous, vous, ils, elles",
          "Je\nTu\nIl, elle\nNous\nVous\nIls, elles",
          "✦ je\n✦ tu\n✦ il\n✦ elle\n✦ nous\n✦ vous\n✦ ils\n✦ elles",
          "• Singulier : je, tu, il, elle\n• Pluriel : nous, vous, ils, elles",
          "1) Je  2) Tu  3) Il  4) Elle  5) Nous  6) Vous  7) Ils  8) Elles",
          "Je — Tu — Il — Elle — Nous — Vous — Ils — Elles",
          "Les 8 PPS sont : je, tu, il, elle, nous, vous, ils, elles.",
          "• Je\n• Tu\n• Il, Elle\n• Nous\n• Vous\n• Ils, Elles",
          "je · tu · il · elle · nous · vous · ils · elles",
          "Au singulier : je, tu, il, elle.\nAu pluriel : nous, vous, ils, elles."
        ];
        return ppsPick(PPS_INTROS_10) + "\n" + ppsPick(forms);
      }

      function ppsResolveMatching(rawText) {
        const avoirTargets = { "ai":"je", "as":"tu", "a":"il/elle", "avons":"nous", "avez":"vous", "ont":"ils/elles" };
        const etreTargets = { "suis":"je", "es":"tu", "est":"il/elle", "sommes":"nous", "etes":"vous", "sont":"ils/elles" };
        const allerTargets = { "vais":"je", "vas":"tu", "va":"il/elle", "allons":"nous", "allez":"vous", "vont":"ils/elles" };
        const faireTargets = { "fais":"je/tu", "fait":"il/elle", "faisons":"nous", "faites":"vous", "font":"ils/elles" };
        const ppsSet = new Set(["j'","je","tu","il","elle","il/elle","il, elle","il et elle","nous","vous","ils","elles","ils/elles","ils, elles","ils et elles"]);

        function normTargetKey(lbl) {
          const n = ppsNorm(lbl).replace(/[.]+$/g, "").trim();
          if (n === "j'" || n === "je") return "je";
          if (n === "tu") return "tu";
          if (n === "il" || n === "elle" || /^il\s*[,/et]+\s*elle$/.test(n)) return "il/elle";
          if (n === "nous") return "nous";
          if (n === "vous") return "vous";
          if (n === "ils" || n === "elles" || /^ils\s*[,/et]+\s*elles$/.test(n)) return "ils/elles";
          const detected = ppsDetectPronounFromSubject(lbl);
          if (detected === "il" || detected === "elle") return "il/elle";
          if (detected === "ils" || detected === "elles") return "ils/elles";
          return detected || n;
        }

        function matchVerbToKey(rightItem, key) {
          const rn = ppsNorm(rightItem).replace(/^[.\s•·\-:]+|[.\s•·\-:]+$/g, "");
          if (!rn) return false;
          if (avoirTargets[rn] && avoirTargets[rn] === key) return true;
          if (etreTargets[rn] && etreTargets[rn] === key) return true;
          if (allerTargets[rn] && allerTargets[rn] === key) return true;
          if (faireTargets[rn]) {
            if (faireTargets[rn] === key) return true;
            if (faireTargets[rn] === "je/tu" && (key === "je" || key === "tu")) return true;
          }
          // Verbes courants / 1er groupe
          const testPron = key === "il/elle" ? "il" : key === "ils/elles" ? "ils" : key;
          const conj = ppsConjugatePresent(rn, testPron);
          if (conj && ppsNorm(conj) === rn) return true;
          return false;
        }

        function cleanToken(t) {
          return String(t || "")
            .replace(/^\s*[-•✦*·0-9.)]+\s*/, "")
            .replace(/^[.\s•·_]+/, "")
            .replace(/[\s•·_]+$/, "")
            .replace(/(?!^j'$)([.])+\s*$/i, "")
            .trim();
        }

        // Retirer la consigne au début (ex: "relie par des fleches: Nous. . ai") SANS supprimer la 1re paire !
        const rawLines = String(rawText || "").split(/\r?\n/);
        const cleanedLines = [];
        for (let i = 0; i < rawLines.length; i++) {
          let line = rawLines[i].trim();
          if (!line) continue;
          const lNorm = ppsNorm(line);
          if (i === 0 && /(relie|relier|reli|flech|associe|asocie|correspond)/.test(lNorm)) {
            const cIdx = line.indexOf(":");
            if (cIdx !== -1) {
              line = line.slice(cIdx + 1).trim();
            } else {
              // Pas de ':' : si la ligne contient juste la consigne, on la saute
              continue;
            }
          } else if (/^(relie|relier|reli|flech|associe|asocie|correspond)\b/.test(lNorm) && line.indexOf(":") !== -1) {
            line = line.slice(line.indexOf(":") + 1).trim();
          } else if (/^(relie|relier|reli|flech|associe|asocie|correspond)\b/.test(lNorm) && !/(\.\s*\.|…|•\s*•|\s{2,}|\/|;|\|)/.test(line)) {
            continue;
          }
          if (line) cleanedLines.push(line);
        }

        const items = [];
        cleanedLines.forEach(function(line) {
          // Découpe sur points de liaison (". .", "...", "…"), puces ("• •"), slash, point-virgule, pipe ou virgule
          const parts = line
            .split(/(?:\s*\.\s*\.+\s*|\s*…+\s*|\s*•\s*•+\s*|\s*·\s*·+\s*|\s*[\/;|]\s*|\s*-\s*-\s*|\t+|\s{2,}|,(?!\s*(?:elle|elles)\b))/)
            .map(cleanToken)
            .filter(Boolean);
          parts.forEach(function(p) {
            // Cas rare : deux mots collés comme "Nous ai" sans séparateur
            if (parts.length === 1 && /^[a-zÀ-ÿ']+\s+[a-zÀ-ÿ']+$/i.test(p)) {
              const ws = p.split(/\s+/);
              const w0 = ppsNorm(ws[0]);
              const w1 = ppsNorm(ws[1]);
              if (ppsSet.has(w0) && (avoirTargets[w1] || etreTargets[w1] || allerTargets[w1] || faireTargets[w1] || ppsSet.has(w1))) {
                items.push(cleanToken(ws[0]));
                items.push(cleanToken(ws[1]));
                return;
              }
            }
            items.push(p);
          });
        });

        const lefts = [];
        const rights = [];
        items.forEach(function(it) {
          const n = ppsNorm(it).replace(/[.]+$/g, "").trim();
          if (!n) return;
          if (avoirTargets[n] || etreTargets[n] || allerTargets[n] || faireTargets[n]) {
            rights.push(it);
          } else if (ppsSet.has(n)) {
            lefts.push(it);
          } else {
            // Peut être un sujet nominal (ex: "Jean", "Toi et moi") ou un verbe conjugué
            const asVerb = ppsConjugatePresent(n, "il") || ppsConjugatePresent(n, "nous") || ppsConjugatePresent(n, "vous");
            if (asVerb && /(ons|ez|ent|ais|ait|ai|as|es|est|ont|sont)$/.test(n) && !/^(les|des|mes|tes|ses|nos|vos|leurs)$/.test(n)) {
              rights.push(it);
            } else {
              lefts.push(it);
            }
          }
        });

        const arrow = ppsPick(["➔", "→", "———>", "=>"]);
        const pairs = [];
        const usedRight = new Set();

        if (lefts.length && rights.length) {
          // D'abord correspondances exactes avec priorisation avoir/être/aller/faire
          lefts.forEach(function(l) {
            const key = normTargetKey(l);
            let matchIdx = -1;
            for (let ri = 0; ri < rights.length; ri++) {
              if (usedRight.has(ri)) continue;
              if (matchVerbToKey(rights[ri], key)) {
                matchIdx = ri;
                break;
              }
            }
            if (matchIdx === -1) {
              // Autorise réutilisation si deux PPS partagent la même forme (ex: Il et Elle -> a)
              for (let ri = 0; ri < rights.length; ri++) {
                if (matchVerbToKey(rights[ri], key)) {
                  matchIdx = ri;
                  break;
                }
              }
            }
            if (matchIdx !== -1) {
              usedRight.add(matchIdx);
              pairs.push(l + " " + arrow + " " + rights[matchIdx]);
            }
          });
        } else if (lefts.length) {
          // Cas nom/groupe -> PPS (ex: Marc -> Il, Marie et Anna -> Elles, Toi et moi -> Nous)
          lefts.forEach(function(l) {
            const p = ppsDetectPronounFromSubject(l);
            if (p && !ppsSet.has(ppsNorm(l))) pairs.push(l + " " + arrow + " " + ppsCapitalize(p));
          });
        }

        if (!pairs.length) {
          return ppsPick(PPS_INTROS_10) + "\nVoici un exemple pour relier par des flèches :\n" +
            "• J' " + arrow + " ai\n• Tu " + arrow + " as\n• Il / Elle " + arrow + " a\n• Nous " + arrow + " avons\n• Vous " + arrow + " avez\n• Ils / Elles " + arrow + " ont\n" +
            "Envoie tes mots ou pronoms à relier et je trace les flèches pour toi !";
        }
        return ppsPick(PPS_INTROS_10) + "\n" + pairs.map(function(p, i) {
          return (Math.random() < 0.5 ? "✦ " : (i + 1) + ") ") + p;
        }).join("\n");
      }

      function buildPpsAvoirReply(rawQuery) {
        const q = String(rawQuery || "").trim();
        if (!q) return null;
        const norm = ppsNorm(q);

        // VII — Conjuguer le verbe entre parenthèses
        if (/\([a-z\s'àâéèêîôùûç]+\)/i.test(q)) {
          const lines = q.split(/\r?\n|;/).map(function(x){ return x.trim(); }).filter(function(x){
            return /\([^)]+\)/.test(x);
          });
          if (lines.length) {
            const out = [];
            lines.forEach(function(line){
              const m = line.match(/^(.*?)\(([^)]+)\)(.*)$/);
              if (!m) return;
              const before = m[1].replace(/^(?:.*?\b(?:conjugue[zr]?|conjugu\w*|conjugh\w*|mets|accorde|complete|écris|ecris)\b[^:]*:\s*)/i, "").trim();
              const verbInf = m[2].trim();
              const after = m[3].trim();
              const pron = ppsDetectPronounFromSubject(before);
              if (!pron) return;
              const conj = ppsConjugatePresent(verbInf, pron);
              if (!conj) return;
              let subjOut = before;
              if (/^(j'|je)$/i.test(ppsNorm(before)) && /^[aeiouyh]/.test(ppsNorm(conj))) subjOut = "J'";
              else if (/^j'$/i.test(ppsNorm(before)) && !/^[aeiouyh]/.test(ppsNorm(conj))) subjOut = "Je";
              const sep = /'$/.test(subjOut) ? "" : " ";
              const fixed = ppsCapitalize(subjOut) + sep + conj + (after ? " " + after : "");
              out.push(ppsFormatLine(line.trim(), fixed.replace(/\s+\./g, "."), "conj"));
            });
            if (out.length) {
              return out.length === 1 ? out[0] : (ppsPick(PPS_INTROS_10) + "\n" + out.map(function(r, i){ return (i + 1) + ". " + r; }).join("\n"));
            }
          }
        }

        // VIII — Relier par des flèches les PPS
        if (/\b(relie|relier|reli|flech\w*|associe\w*|asocie\w*|correspond\w*)\b/.test(norm) &&
            (/\b(pps|ppss|pronom|pronoms|sujet|sujets|je|j'|tu|il|elle|nous|vous|ils|elles|moi|toi|ai|as|avons|avez|ont|suis|es|est|sommes|etes|sont|vais|vas|va|allons|allez|vont)\b/.test(norm) || q.indexOf(":") !== -1 || q.indexOf("\n") !== -1)) {
          return ppsResolveMatching(q);
        }

        // VI-2 Plan 6 SPÉCIAL — N personnes sujets / N PPS du singulier / N PPS du pluriel
        const asksPpsList = /\b(pps|ppss|pronom|pronoms|personne|personnes)\b/.test(norm) && /\b(sujet|sujets|pps|ppss)\b/.test(norm);
        const asksGive = /\b(donne|donnes|donner|cite|cites|citez|citer|cit|ecris|liste|nomme|quels|quelles)\b/.test(norm);
        if (asksPpsList && asksGive) {
          const allPps = ["je","tu","il","elle","nous","vous","ils","elles"];
          const singPps = ["je","tu","il","elle"];
          const plurPps = ["nous","vous","ils","elles"];
          const n = ppsExtractCount(q.toLowerCase());
          const isSing = /\bsingul/.test(norm);
          const isPlur = /\bplur/.test(norm);
          if (isSing) {
            if (n && n > 0) {
              const take = Math.min(n, singPps.length);
              const extra = n > singPps.length ? "\nℹ️ Il existe seulement 4 PPS au singulier : je, tu, il, elle." : "";
              return ppsPick(PPS_INTROS_10) + " " + singPps.slice(0, take).join(", ") + "." + extra;
            }
            return ppsPick(PPS_INTROS_10) + " les PPS au singulier sont : " + singPps.join(", ") + ".";
          }
          if (isPlur) {
            if (n && n > 0) {
              const take = Math.min(n, plurPps.length);
              const extra = n > plurPps.length ? "\nℹ️ Il existe seulement 4 PPS au pluriel : nous, vous, ils, elles." : "";
              return ppsPick(PPS_INTROS_10) + " " + plurPps.slice(0, take).join(", ") + "." + extra;
            }
            return ppsPick(PPS_INTROS_10) + " les PPS au pluriel sont : " + plurPps.join(", ") + ".";
          }
          if (n && n > 0) {
            const take = Math.min(n, allPps.length);
            const extra = n > allPps.length ? "\nℹ️ Il existe seulement 8 PPS au total : je, tu, il, elle, nous, vous, ils, elles." : "";
            return ppsPick(PPS_INTROS_10) + " " + allPps.slice(0, take).join(", ") + "." + extra;
          }
          return ppsBuildCiteAllReply();
        }

        // VI-2 — Conjuguer le verbe avoir au temps présent
        if (/\b(avoir|avr)\b/.test(norm) && /\b(present|presen|prsent|temp|temps|conjug|conjugh|conjugu)\b/.test(norm)) {
          return ppsBuildAvoirFullReply();
        }

        // VII — Consigne seule sans parenthèses
        if (/\b(conjug|conjugh|conjugu)\b/.test(norm) && /\b(verbe|verb|phrase|phase|parenthes|paranthes)\b/.test(norm)) {
          return ppsPick(PPS_INTROS_10) + "\nEnvoie ta phrase avec le verbe entre parenthèses, par exemple :\n• Tu (avoir) le paludisme. → Tu as le paludisme.\n• Vous (avoir) une voiture. → Vous avez une voiture.";
        }

        // I, II, III, IV, VI-1 & IX (mixtes illimités) — Remplacer par des PPS
        const isReplaceIntent = /\b(remplac\w*|remplc\w*|remplase\w*|renplac\w*|mets|met|chang\w*|transform\w*|complet\w*|choisi\w*|corrig\w*)\b/.test(norm);
        const mentionsPpsTarget = /\b(pps|ppss|pronom|pronoms|je|tu|il|elle|nous|vous|ils|elles|singul|plur)\b/.test(norm) || /\b(j|t|nou|vou|ell)\b/.test(norm);
        if (isReplaceIntent && mentionsPpsTarget) {
          let headerPart = q;
          let bodyPart = "";
          const colonIdx = q.indexOf(":");
          if (colonIdx !== -1) {
            headerPart = q.slice(0, colonIdx);
            bodyPart = q.slice(colonIdx + 1).trim();
          } else {
            const ls = q.split(/\r?\n/).map(function(x){ return x.trim(); }).filter(Boolean);
            if (ls.length > 1) {
              headerPart = ls[0];
              bodyPart = ls.slice(1).join("\n");
            }
          }

          const hNorm = ppsNorm(headerPart);
          const allowed = [];
          const ppsTokens = [
            ["elles", /\belles\b/],
            ["ils", /\bils\b/],
            ["elle", /\belle\b|\bel\b/],
            ["il", /\bil\b/],
            ["nous", /\bnous\b|\bnou\b/],
            ["vous", /\bvous\b|\bvou\b/],
            ["tu", /\btu\b|\bt\b/],
            ["je", /\bje\b|\bj'\b|\bj\b/]
          ];
          ppsTokens.forEach(function(pair){
            if (pair[1].test(hNorm) && allowed.indexOf(pair[0]) === -1) allowed.push(pair[0]);
          });
          if (/\bsingul/.test(hNorm) && !allowed.length) allowed.push("je","tu","il","elle");
          if (/\bplur/.test(hNorm) && !allowed.length) allowed.push("nous","vous","ils","elles");

          if (!bodyPart) {
            const listLabel = allowed.length ? allowed.join(", ") : "je, tu, il, elle, nous, vous, ils, elles";
            return ppsPick(PPS_INTROS_10) + "\nEnvoie une ou plusieurs phrases à remplacer par : " + listLabel + ".\nExemple : Toi manges du pain. → Tu manges du pain.";
          }

          const sentenceLines = bodyPart.split(/\r?\n|;/).map(function(x){ return x.trim(); }).filter(Boolean);
          const results = [];
          sentenceLines.forEach(function(line){
            const r = ppsReplaceSentence(line, allowed.length ? allowed : null);
            if (r) results.push(ppsFormatLine(r.orig, r.result, "pps"));
          });

          if (results.length === 1) return results[0];
          if (results.length > 1) {
            const hdr = allowed.length ? " (choix : " + allowed.join(", ") + ")" : "";
            return ppsPick(PPS_INTROS_10) + hdr + "\n" + results.map(function(r, i){ return (i + 1) + ". " + r; }).join("\n");
          }
        }

        // V — Citer les PPS (même court / faute de frappe)
        if (/^(cit|cite|citez|citer|donne|liste|quels?\s+sont)\b/.test(norm) && /\b(pps|ppss)\b/.test(norm)) {
          return ppsBuildCiteAllReply();
        }

        return null;
      }
      // ===== FIN MODULE v64 PPS / AVOIR =====

      function answerQuery(rawQuery, shouldSpeak) {
        const q = String(rawQuery || "").trim() || "Bonjour ! Explique cette page VerjoOnlyElevenProgram";
        const isItIeYTask = isItIeYCompletionExercise(q);
        const careReply = isItIeYTask ? null : leaSupportiveCareReply(q, selectedLang);
        if (careReply) {
          pushContextTurn("user", q);
          pushContextTurn("assistant", careReply);
          currentReplyText = careReply;
          streamLeaReply(careReply);
          leaPersistentSave();
          if (spokenStatus) spokenStatus.textContent = LANG_CFG[selectedLang].label + " · Conversation & Mémoire (" + conversationHistory.length + " msg)";
          if (shouldSpeak) speakCurrentReply();
          return;
        }
        const taughtNow = LeaBrainEngine.updateMemoryFacts(q, memoryFacts);
        pushContextTurn("user", q);
        const normQForIntent = LeaBrainEngine.normalizeStr(q);
        const ppsAvoirReply = isItIeYTask ? null : buildPpsAvoirReply(q);
        const executionReply = isItIeYTask ? null : leaExecutionReply(q);
        const grammarReply = isItIeYTask ? null : leaGrammarReply(q, selectedLang);
        const alphabetReply = isItIeYTask ? null : buildAlphabetCountReply(q, selectedLang);
        const arithmeticReply = isItIeYTask ? null : (buildDivisionReply(q, selectedLang) || buildMultiplicationReply(q, selectedLang) || buildSubtractionReply(q, selectedLang) || buildAdditionReply(q, selectedLang));
        const countRequested = isItIeYTask ? null : leaRequestedCount(q);
        const asksExamplesIntent = /exemple|citez|citer|donne|liste|propose|montre/.test(normQForIntent);
        const examplesReply = (!isItIeYTask && ((countRequested && asksExamplesIntent) || /exemple|citez|citer|donne.*exemple/.test(normQForIntent))) ? leaExampleReply(q) : null;
        const ownReply = isItIeYTask ? null : leaOwnAnswer(q, selectedLang);
        const immediateReply = isItIeYTask ? null : (ppsAvoirReply || executionReply || arithmeticReply || grammarReply || alphabetReply || examplesReply || ownReply);
        if (immediateReply) {
          const localizedReply = leaTranslateReply(immediateReply, selectedLang);
          pushContextTurn("assistant", localizedReply);
          currentReplyText = localizedReply;
          streamLeaReply(localizedReply);
          leaPersistentSave();
          if (spokenStatus) spokenStatus.textContent = LANG_CFG[selectedLang].label + " · Conversation & Mémoire (" + conversationHistory.length + " msg)";
          if (shouldSpeak) speakCurrentReply();
          return;
        }
        const shortFollowUp = /^(pourquoi|comment|et alors|ensuite|continue|explique|plus|et ca|et cela|what about it|why|how|continue please|y despues|por que|y eso|ahoana|dia ahoana)\??$/i.test(LeaBrainEngine.normalizeStr(q));
        let engineQuery = q;
        if (shortFollowUp) {
          const previousUser = conversationHistory.slice(0,-1).reverse().find(function(x){return x.role === "user";});
          if (previousUser) engineQuery = q + " (contexte de la question précédente : " + previousUser.text.slice(0,180) + ")";
        }
        const mainZoneEl = document.getElementById("verjo-curriculum-main") || document.getElementById("app");
        const pageTxt = mainZoneEl ? (mainZoneEl.innerText || "").replace(/← Revenir[\s\S]*/,"").replace(/\s+/g," ").trim() : "";
        const res = LeaBrainEngine.buildDailyOrCurriculumReply({
          rawQuery: engineQuery,
          selectedLang: selectedLang,
          selectedDur: selectedDur,
          conversationHistory: conversationHistory,
          leaLongHistory: leaLongHistory,
          memoryFacts: memoryFacts,
          programIndex: PROGRAM_INDEX,
          currentPageText: pageTxt,
          lexicon: LEXICON,
          taughtNow: taughtNow
        });
        pushContextTurn("assistant", res.text);

        if (kwLinksBox) {
          if (res.links && res.links.length) {
            kwLinksBox.innerHTML = res.links.map(function(item) {
              const hrefVal = item.route;
              return '<a class="lea-kw-link" href="' + hrefVal + '">📖 ' + item.title + ' →</a>';
            }).join("");
            kwLinksBox.style.display = "flex";
          } else {
            kwLinksBox.style.display = "none";
          }
        }

        currentReplyText = res.text;
        leaPersistentSave();
        if (spokenStatus) {
          spokenStatus.textContent = LANG_CFG[selectedLang].label + " · Conversation & Mémoire (" + conversationHistory.length + " msg)";
        }
        streamLeaReply(res.text, function() {
          if (shouldSpeak) speakCurrentReply();
        });
      }

      window.__leaOnRouteChange = function(route) {
        const rl = document.getElementById("lea-route-label");
        if (rl) {
          const entry = PROGRAM_INDEX.find(function(p) { return p.route === route; });
          rl.textContent = (entry && entry.title ? entry.title : route) + " · Conversation quotidienne & Mémoire de contexte";
        }
      };

      document.querySelectorAll("#lea-lang-grid .lea-chip-btn").forEach(function(b) {
        b.addEventListener("click", function() {
          selectedLang = b.getAttribute("data-lang") || "fr";
          document.querySelectorAll("#lea-lang-grid .lea-chip-btn").forEach(function(x) { x.classList.remove("active-lang"); });
          b.classList.add("active-lang");
          setLeaSubtitle(currentReplyText || "");
          if (spokenStatus) spokenStatus.textContent = LANG_CFG[selectedLang].label + " · Conversation & Mémoire (" + conversationHistory.length + " msg)";
          leaPersistentSave();
        });
      });

      const form = document.getElementById("lea-msg-form");
      const leaInput = document.getElementById("lea-msg-input");
      if (leaInput) {
        leaInput.addEventListener("input", function() {
          this.style.height = "44px";
          this.style.height = Math.min(this.scrollHeight, 160) + "px";
        });
        leaInput.addEventListener("keydown", function(ev) {
          if ((ev.ctrlKey || ev.metaKey) && ev.key === "Enter") {
            ev.preventDefault();
            if (form && form.requestSubmit) form.requestSubmit();
            else if (form) form.dispatchEvent(new Event("submit", {bubbles:true, cancelable:true}));
          }
        });
      }
      if (form) {
        form.addEventListener("submit", function(ev) {
          ev.preventDefault();
          const inp = document.getElementById("lea-msg-input");
          if (inp && inp.value.trim()) {
            const val = inp.value;
            inp.value = "";
            inp.style.height = "44px";
            answerQuery(val, true);
          }
        });
      }


      const historySearchBtn = document.getElementById("lea-history-search-btn");
      const historySearchInput = document.getElementById("lea-history-search");
      if (historySearchBtn && historySearchInput) historySearchBtn.addEventListener("click", function(){ leaShowMemoryResult(LeaBrainEngine.leaSearchHistory(historySearchInput.value, leaLongHistory)); });
      if (historySearchInput) historySearchInput.addEventListener("keydown", function(ev){ if(ev.key === "Enter"){ ev.preventDefault(); leaShowMemoryResult(LeaBrainEngine.leaSearchHistory(historySearchInput.value, leaLongHistory)); } });
      const summaryBtn = document.getElementById("lea-history-summary-btn");
      if (summaryBtn) summaryBtn.addEventListener("click", function(){ leaShowMemoryResult(LeaBrainEngine.leaBuildHistorySummary(selectedLang, memoryFacts, leaLongHistory)); });
      const showMemoryBtn = document.getElementById("lea-memory-show-btn");
      if (showMemoryBtn) showMemoryBtn.addEventListener("click", function(){ leaShowMemoryResult(LeaBrainEngine.leaDescribeMemory(memoryFacts, leaLongHistory)); });
      const clearMemoryBtn = document.getElementById("lea-memory-clear-btn");
      if (clearMemoryBtn) clearMemoryBtn.addEventListener("click", function(){
        const msg = {fr:"Effacer la mémoire locale et l'historique sauvegardé sur cet appareil ?",en:"Clear local memory and saved history on this device?",es:"¿Borrar la memoria local y el historial guardado en este dispositivo?",zh:"要清除此设备上的本地记忆和历史记录吗？",mg:"Fafao ve ny fahatsiarovana sy ny tantara voatahiry amin'ity fitaovana ity?"}[selectedLang];
        if (window.confirm(msg)) {
          memoryFacts = LeaBrainEngine.createInitialMemoryFacts();
          conversationHistory = []; leaLongHistory = []; totalContextTokens = 0; currentReplyText = "";
          try { localStorage.removeItem("verjo_lea_memory_v4"); localStorage.removeItem("verjo_lea_memory_v3"); } catch(e) {}
          renderThread(); renderTextWithHighlight(null); setLeaSubtitle(""); leaShowMemoryResult("Mémoire locale effacée.");
        }
      });

      const explainPageBtn = document.getElementById("lea-btn-explain-page");
      if (explainPageBtn) explainPageBtn.addEventListener("click", function() { answerQuery("Explique cette page VerjoOnlyElevenProgram", true); });
      if (speakBtn) speakBtn.addEventListener("click", speakCurrentReply);
      if (stopBtn) stopBtn.addEventListener("click", stopLeaSpeech);
      if (pauseBtn) pauseBtn.addEventListener("click", function() {
        if ("speechSynthesis" in window) {
          if (window.speechSynthesis.paused) window.speechSynthesis.resume();
          else window.speechSynthesis.pause();
        }
      });

      const micBtn = document.getElementById("lea-mic-btn");
      const micNote = document.getElementById("lea-mic-note");
      if (micBtn) {
        micBtn.addEventListener("click", function() {
          const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
          if (!SR) {
            if (micNote) { micNote.style.display = "block"; micNote.textContent = "Reconnaissance vocale native indisponible hors-ligne : tape ta question ci-dessus."; }
            return;
          }
          stopLeaSpeech();
          const rec = new SR();
          rec.lang = LANG_CFG[selectedLang].rec;
          if (faceWrap) faceWrap.classList.add("is-listening");
          micBtn.classList.add("is-listening");
          rec.onresult = function(ev) {
            const tr = ev.results && ev.results[0] && ev.results[0][0] ? ev.results[0][0].transcript : "";
            if (tr) answerQuery(tr, true);
          };
          rec.onend = function() {
            if (faceWrap) faceWrap.classList.remove("is-listening");
            micBtn.classList.remove("is-listening");
          };
          rec.start();
        });
      }

      leaPersistentLoad();
      document.querySelectorAll("#lea-lang-grid .lea-chip-btn").forEach(function(b){
        const active=b.getAttribute("data-lang")===selectedLang;
        b.classList.toggle("active-lang",active);
      });
      renderThread();
      if (conversationHistory.length) {
        const lastAssistant = conversationHistory.slice().reverse().find(function(x){return x.role === "assistant";});
        currentReplyText = lastAssistant ? lastAssistant.text : "";
        renderTextWithHighlight(null);
        setLeaSubtitle(currentReplyText);
      } else {
        answerQuery("Bonjour ! Explique cette page VerjoOnlyElevenProgram", false);
      }
  })();
  </script>
</body>
</html>
"""
_VERJO_INDEX_CACHE = None
_VERJO_INDEX_BUILDING = False

def _get_verjo_program_index_json():
    """Construit automatiquement l'index complet des 163 routes de VerjoOnlyElevenProgram (100% hors-ligne)."""
    global _VERJO_INDEX_CACHE, _VERJO_INDEX_BUILDING
    if _VERJO_INDEX_CACHE is not None:
        return _VERJO_INDEX_CACHE
    if _VERJO_INDEX_BUILDING:
        return "[]"
    _VERJO_INDEX_BUILDING = True
    import html as _html_mod
    import json as _json_mod
    import re as _re_mod
    entries = []
    skip_routes = {"/favicon.ico", "/google6de0069661b79218.html", "/sw.js", "/manifest.json", "/icon.svg", "/pa-alert.wav"}
    try:
        routes_to_index = []
        for rule in app.url_map.iter_rules():
            r_str = str(rule.rule)
            if "<" in r_str or r_str in skip_routes or r_str.endswith((".js", ".png", ".pdf")):
                continue
            routes_to_index.append(r_str)
        if "BOSCHER_CONTENUS" in globals():
            for bk in BOSCHER_CONTENUS.keys():
                routes_to_index.append(f"/methode-boscher/{bk}")

        with app.test_client() as client:
            for r_str in routes_to_index:
                try:
                    resp = client.get(r_str)
                    raw_html = resp.get_data(as_text=True)
                    m_main = _re_mod.search(r'<main id="verjo-curriculum-main">([\s\S]*?)</main>', raw_html, _re_mod.IGNORECASE)
                    body_html = m_main.group(1) if m_main else raw_html
                    m_title = _re_mod.search(r'<div class="titre-lecon"[^>]*>([\s\S]*?)</div>|<h1[^>]*class="titre-principal"[^>]*>([\s\S]*?)</h1>', body_html, _re_mod.IGNORECASE)
                    title = ""
                    if m_title:
                        title = _re_mod.sub(r"<[^>]+>", " ", (m_title.group(1) or m_title.group(2) or "")).strip()
                    clean = _re_mod.sub(r"<script[\s\S]*?</script>|<style[\s\S]*?</style>|<svg[\s\S]*?</svg>|<[^>]+>", " ", body_html, flags=_re_mod.IGNORECASE)
                    clean = _re_mod.sub(r"\s+", " ", _html_mod.unescape(clean)).strip()
                    entries.append({"route": r_str, "title": title or r_str, "text": clean[:900]})
                except Exception:
                    pass
    except Exception:
        pass
    finally:
        _VERJO_INDEX_BUILDING = False
    _VERJO_INDEX_CACHE = _json_mod.dumps(entries, ensure_ascii=False)
    return _VERJO_INDEX_CACHE

def afficher(corps_html):
    # Le repère de trimestre est réservé aux boutons de sélection situés
    # à l'intérieur des menus Leçons/Exercices de Français et Mathématiques.
    # Les boutons principaux « Leçons » et « Exercices », ainsi que les autres
    # matières, restent strictement inchangés.
    chemin = request.path or ""
    # Les menus de catégories /francais/exercices et /mathematiques/lecons
    # restent sans repère. Celui-ci est réservé aux sous-menus intérieurs.
    est_francais = (
        chemin.startswith("/francais/lecons/")
        or chemin.startswith("/francais/exercices/")
    )
    est_mathematiques = (
        chemin.startswith("/mathematiques/lecons/")
        or chemin.startswith("/mathematiques/exercices/")
    )
    if est_francais or est_mathematiques:
        import re
        libelle = "Leçon du 1er trimestre" if "/lecons" in chemin else "Exercice du 1er trimestre"
        def marquer_bouton(match):
            tag = match.group(0)
            classe = re.search(r'class=(\"|\')([^\"\']*)\1', tag)
            if not classe or "btn-option" not in classe.group(2).split() or "data-url=" not in tag:
                return tag
            classes = classe.group(2)
            if "btn-trimestre-interieur" not in classes.split():
                nouvelles = classes + " btn-trimestre-interieur"
                tag = tag[:classe.start(2)] + nouvelles + tag[classe.end(2):]
            if "data-trimestre-label=" not in tag:
                tag = tag[:-1] + " data-trimestre-label=\"" + libelle + "\">"
            return tag
        corps_html = re.sub(r'<button\b[^>]*>', marquer_bouton, corps_html, flags=re.IGNORECASE)
    return render_template_string(BASE_TEMPLATE, contenu=corps_html, verjo_index_json=_get_verjo_program_index_json())

# =============================================================================
# 1ÈRE INTERFACE : ACCUEIL ET SÉLECTION DE MATIÈRE
# =============================================================================
@app.route("/")
def page_choix():
    html = """
        <div class="cadre-menu">
            <h1 class="titre-principal" id="titre-principal-choix">
                Programme en 11 eme
                <span class="sous-titre-selection" id="sous-titre-choix">Choisissez une matière</span>
            </h1>

            <button type="button" class="btn-bleu btn-option-choix" data-nom="Francais">Français</button>
            <button type="button" class="btn-bleu btn-option-choix" data-nom="Mathematiques">Mathématiques</button>
            <button type="button" class="btn-bleu btn-option-choix" data-nom="Cours">Cours</button>
            <button type="button" class="btn-bleu btn-option-choix" data-nom="Dessin">Dessin</button>
            <button type="button" class="btn-bleu btn-option-choix" data-nom="Anglais">Anglais</button>
            <button type="button" class="btn-bleu btn-option-choix" data-nom="Methode boscher">Méthode boscher</button>
            <button type="button" class="btn-bleu btn-option-choix" data-nom="Lecons de chose">Leçons de chose</button>

            <button type="button" id="btn-valider-matiere" class="btn-choose">
                <span>➜ Choose</span>
            </button>
        </div>

        <script>
            let matiereChoisie = "Francais";
            const boutons = document.querySelectorAll('.btn-option-choix');
            const titrePrincipal = document.getElementById('titre-principal-choix');
            const sousTitre = document.getElementById('sous-titre-choix');
            const btnValider = document.getElementById('btn-valider-matiere');

            boutons[0].classList.add('selected');
            sousTitre.textContent = boutons[0].textContent;

            boutons.forEach(btn => {
                btn.addEventListener('click', () => {
                    boutons.forEach(b => b.classList.remove('selected'));
                    btn.classList.add('selected');
                    matiereChoisie = btn.getAttribute('data-nom');
                    sousTitre.textContent = btn.textContent;
                });
            });

            btnValider.addEventListener('click', () => {
                window.location.href = "/chargement?matiere=" + encodeURIComponent(matiereChoisie);
            });
        </script>
    """
    return afficher(html)

# =============================================================================
# 2ÈME INTERFACE : CHARGEMENT ANIMÉ
# =============================================================================
@app.route("/chargement")
def page_chargement():
    matiere = request.args.get("matiere", "Francais")
    
    if matiere == "Dessin":
        destination = "/dessin"
    elif matiere == "Cours":
        destination = "/cours"
    elif matiere == "Methode boscher":
        destination = "/methode-boscher"
    elif matiere == "Lecons de chose":
        destination = "/lecons-de-chose"
    elif matiere == "Anglais":
        destination = "/anglais"
    else:
        destination = f"/programme?matiere={matiere}"

    html = f"""
        <div style="text-align:center; padding: 20px 10px;">
            <h1 class="titre-principal">Programme en 11 eme</h1>
            <div style="font-size:24px; font-weight:bold; color:#2B8A3E; margin:12px 0;">
                {matiere}
            </div>

            <div class="loader-ring">
                <div></div><div></div><div></div><div></div>
            </div>

            <div style="font-size:19px; font-weight:bold; color:#3A0CA3; margin-top:14px;">
                Chargement en cours...
            </div>
        </div>

        <script>
            setTimeout(() => {{
                window.location.href = "{destination}";
            }}, 1500);
        </script>
    """
    return afficher(html)

# =============================================================================
# 3ÈME INTERFACE : PAGE PROGRAMME
# =============================================================================
@app.route("/programme")
def page_programme():
    matiere = request.args.get("matiere", "Francais")
    matiere_affiche = "Français" if matiere == "Francais" else "Mathématiques"
    prefixe = "/francais" if matiere == "Francais" else "/mathematiques"

    html = f"""
        <div class="cadre-menu" style="text-align:center;">
            <h1 class="titre-principal">
                {matiere_affiche}<br>
                <span class="sous-titre-selection">Leçons ou Exercices</span>
            </h1>

            <div style="background:rgba(255,255,255,0.7); border-radius:14px; padding:12px; margin-bottom:18px; color:#222; font-size:18px; font-weight:bold; border:2px dashed #80DEEA;">
                Matière choisie : <span style="color:#0D47A1;">{matiere_affiche}</span><br>
                <span style="font-size:15px; color:#555;">Sélectionnez Leçons ou Exercices.</span>
            </div>

            <a href="{prefixe}/lecons" class="btn-corail">Leçons</a>
            <a href="{prefixe}/exercices" class="btn-corail">Exercices</a>

            <a href="/" class="btn-choose">
                <span>← Retour au choix</span>
            </a>
        </div>
    """
    return afficher(html)

@app.route("/anglais")
def page_anglais():
    html = """
        <div class="cadre-menu">
            <h1 class="titre-principal" id="titre-anglais">
                Anglais — 11ème<br>
                <span class="sous-titre-selection" id="sous-titre-anglais">Choisissez une leçon</span>
            </h1>

            <button type="button" class="btn-rose btn-option" data-url="/anglais/greeting-1" data-titre="Greeting page 1">Greeting page 1</button>
            <button type="button" class="btn-rose btn-option" data-url="/anglais/greeting-2" data-titre="Greeting page 2">Greeting page 2</button>
            <button type="button" class="btn-rose btn-option" data-url="/anglais/greeting-3" data-titre="Greeting page 3">Greeting page 3</button>

            <button type="button" id="btn-valider" class="btn-choose">➜ Choose</button>
            <a href="/" class="btn-retour">← Revenir au choix</a>
        </div>

        <script>
            let urlChoisie = "/anglais/greeting-1";
            const boutons = document.querySelectorAll('.btn-option');
            const sousTitre = document.getElementById('sous-titre-anglais');
            const btnValider = document.getElementById('btn-valider');

            boutons[0].classList.add('selected');
            sousTitre.textContent = boutons[0].getAttribute('data-titre');

            boutons.forEach(b => {
                b.addEventListener('click', () => {
                    boutons.forEach(x => x.classList.remove('selected'));
                    b.classList.add('selected');
                    urlChoisie = b.getAttribute('data-url');
                    sousTitre.textContent = b.getAttribute('data-titre');
                });
            });

            btnValider.addEventListener('click', () => {
                window.location.href = urlChoisie;
            });
        </script>
    """
    return afficher(html)

@app.route("/anglais/greeting-1")
def page_anglais_greeting_1():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Thursday 01st October 2026</span>
            <div class="titre-lecon">🇬🇧 Greeting <span style="font-size:15px; color:#475569; font-weight:bold;">[grit ɪŋ]</span></div>
        </div>

        <div class="cadre-contenu" style="background:#FFFFFF;">
            <div style="display:flex; flex-wrap:wrap; gap:14px; align-items:center; justify-content:space-between;">
                <div style="flex:1; min-width:240px;">
                    <p style="font-size:16px; font-weight:800; color:#0284C7; text-decoration:underline; margin-bottom:6px;">Dialogue :</p>
                    <p style="font-weight:800; color:#DB2777; text-decoration:underline; margin-bottom:4px;">Le matin</p>
                    <div style="font-size:14px; line-height:1.75; margin-bottom:10px;">
                        <b style="color:#64748B;">The teacher :</b> Good morning everybody<br>
                        <b style="color:#64748B;">The class :</b> Good morning <b style="color:#0284C7;">teacher</b><br>
                        <b style="color:#64748B;">The teacher :</b> How are you?<br>
                        <b style="color:#64748B;">The class :</b> I am very well, thank you
                    </div>

                    <p style="font-weight:800; color:#DB2777; text-decoration:underline; margin-bottom:4px;">A la sortie</p>
                    <div style="font-size:14px; line-height:1.75; margin-bottom:10px;">
                        <b style="color:#64748B;">The teacher :</b> good bye everybody<br>
                        <b style="color:#64748B;">The class :</b> good bye <b style="color:#0284C7;">teacher</b>
                    </div>

                    <p style="font-weight:800; color:#DB2777; text-decoration:underline; margin-bottom:4px;">L'après midi</p>
                    <div style="font-size:14px; line-height:1.75;">
                        <b style="color:#64748B;">The teacher :</b> Good afternoon everybody<br>
                        <b style="color:#64748B;">The class :</b> Good afternoon <b style="color:#0284C7;">teacher</b>
                    </div>
                </div>

                <div style="flex:0 0 220px; margin:0 auto; text-align:center; background:#F8FAFC; border:2px solid #CBD5E1; border-radius:14px; padding:10px;">
                    <svg viewBox="0 0 230 165" style="width:100%; max-width:220px; display:block; margin:auto;">
                        <rect x="8" y="8" width="214" height="148" rx="10" fill="#FFFBEB" stroke="#CBD5E1" stroke-width="2"/>
                        <rect x="22" y="66" width="52" height="22" rx="3" fill="#D97706" stroke="#92400E" stroke-width="1.5"/>
                        <circle cx="38" cy="54" r="10" fill="#FDE68A" stroke="#92400E" stroke-width="1.5"/>
                        <path d="M28,50 Q38,40 48,50" fill="#F472B6" stroke="#9D174D" stroke-width="1.5"/>
                        <rect x="64" y="48" width="52" height="22" rx="3" fill="#D97706" stroke="#92400E" stroke-width="1.5"/>
                        <circle cx="80" cy="36" r="10" fill="#FDE68A" stroke="#92400E" stroke-width="1.5"/>
                        <path d="M71,32 Q80,22 89,32" fill="#FACC15" stroke="#CA8A04" stroke-width="1.5"/>
                        <rect x="104" y="34" width="50" height="22" rx="3" fill="#D97706" stroke="#92400E" stroke-width="1.5"/>
                        <circle cx="120" cy="24" r="10" fill="#FDE68A" stroke="#92400E" stroke-width="1.5"/>
                        <path d="M111,20 Q120,10 129,20" fill="#EF4444" stroke="#B91C1C" stroke-width="1.5"/>
                        <circle cx="182" cy="52" r="13" fill="#FDE68A" stroke="#78350F" stroke-width="1.5"/>
                        <path d="M178,39 Q198,40 198,74 Q190,74 188,58 Z" fill="#1E293B"/>
                        <path d="M168,66 L192,66 L202,126 L160,126 Z" fill="#7DD3FC" stroke="#0284C7" stroke-width="2"/>
                        <line x1="168" y1="74" x2="144" y2="86" stroke="#FDE68A" stroke-width="5" stroke-linecap="round"/>
                        <line x1="160" y1="108" x2="128" y2="132" stroke="#334155" stroke-width="1.8"/>
                        <polygon points="160,108 153,110 156,115" fill="#334155"/>
                        <text x="118" y="148" font-size="13" font-weight="bold" fill="#0284C7" text-anchor="middle">teacher</text>
                    </svg>
                </div>
            </div>
        </div>

        <div class="cadre-contenu" style="background:#F8FAFC;">
            <p style="font-size:16px; font-weight:800; color:#15803D; text-decoration:underline; margin-bottom:6px;">Expressions</p>
            <p style="font-size:14px; font-weight:bold; color:#475569; margin-bottom:8px;">Comment dire bonjour en Anglais?</p>
            <div style="font-size:15px; line-height:2;">
                ✦ <b style="color:#DB2777;">Le matin</b> &nbsp;➔&nbsp; <b>good morning</b><br>
                ✦ <b style="color:#DB2777;">L'après midi</b> &nbsp;➔&nbsp; <b>good afternoon</b><br>
                ✦ <b style="color:#DB2777;">Pour dire au revoir</b> &nbsp;➔&nbsp; <b>good bye</b><br>
                ✦ What color is the sun? &nbsp;➔&nbsp; <b style="color:#CA8A04;">The sun is yellow</b><br>
                ✦ What color is the moon? &nbsp;➔&nbsp; <b style="color:#CA8A04;">The moon is yellow</b>
            </div>
        </div>

        <div class="cadre-contenu" style="background:#FFFBEB;">
            <p style="font-size:16px; font-weight:800; color:#15803D; text-decoration:underline; margin-bottom:4px;">Vocabularies</p>
            <p style="font-size:15px; font-weight:bold; color:#1E293B; margin-bottom:10px;">What is this?</p>
            <div style="display:grid; grid-template-columns:1fr 1fr; gap:12px; text-align:center;">
                <div style="background:#FFFFFF; border:2px solid #FDE047; border-radius:14px; padding:12px;">
                    <svg viewBox="0 0 110 110" style="width:92px; height:92px; margin:auto; display:block;">
                        <polygon points="55,6 62,24 48,24" fill="#FACC15" stroke="#64748B" stroke-width="1.2"/>
                        <polygon points="55,104 62,86 48,86" fill="#FACC15" stroke="#64748B" stroke-width="1.2"/>
                        <polygon points="6,55 24,48 24,62" fill="#FACC15" stroke="#64748B" stroke-width="1.2"/>
                        <polygon points="104,55 86,48 86,62" fill="#FACC15" stroke="#64748B" stroke-width="1.2"/>
                        <polygon points="20,20 38,26 26,38" fill="#FACC15" stroke="#64748B" stroke-width="1.2"/>
                        <polygon points="90,20 72,26 84,38" fill="#FACC15" stroke="#64748B" stroke-width="1.2"/>
                        <polygon points="20,90 38,84 26,72" fill="#FACC15" stroke="#64748B" stroke-width="1.2"/>
                        <polygon points="90,90 72,84 84,72" fill="#FACC15" stroke="#64748B" stroke-width="1.2"/>
                        <circle cx="55" cy="55" r="24" fill="#FACC15" stroke="#475569" stroke-width="2"/>
                    </svg>
                    <p style="font-size:15px; font-weight:bold; color:#1E293B; margin-top:6px;">This is <u style="color:#DB2777;">the sun</u></p>
                    <p style="font-size:13px; color:#64748B; font-style:italic;">[sun]</p>
                </div>
                <div style="background:#FFFFFF; border:2px solid #FDE047; border-radius:14px; padding:12px;">
                    <svg viewBox="0 0 110 110" style="width:92px; height:92px; margin:auto; display:block;">
                        <path d="M68,20 A34,34 0 1,0 68,90 A24,30 0 1,1 68,20 Z" fill="#FACC15" stroke="#475569" stroke-width="2"/>
                    </svg>
                    <p style="font-size:15px; font-weight:bold; color:#1E293B; margin-top:6px;">this is <u style="color:#DB2777;">the moon</u></p>
                    <p style="font-size:13px; color:#64748B; font-style:italic;">[moon]</p>
                </div>
            </div>
        </div>

        <div style="text-align:center;">
            <a href="/anglais" class="btn-retour">← Revenir au menu Anglais</a>
        </div>
    """
    return afficher(html)

@app.route("/anglais/greeting-2")
def page_anglais_greeting_2():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Friday 09th October 2026</span>
            <div class="titre-lecon">✏️ English Exercises — Greeting page 2</div>
        </div>

        <div class="cadre-contenu" style="background:#FFFFFF;">
            <p style="font-size:16px; font-weight:800; color:#0D47A1; margin-bottom:4px;">1) <u>Relie avec la bonne réponse</u></p>
            <p style="font-size:14px; font-weight:bold; color:#475569; margin-bottom:10px;">Comment dire bonjour et au revoir en Anglais?</p>

            <div style="background:#F8FAFC; border:2px solid #80DEEA; border-radius:14px; padding:12px; margin-bottom:16px; text-align:center; overflow-x:auto;">
                <svg viewBox="0 0 420 185" style="width:100%; max-width:420px; margin:auto; display:block;">
                    <defs>
                        <marker id="arrow-eng" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto">
                            <path d="M0,0 L0,6 L7,3 z" fill="#475569"/>
                        </marker>
                    </defs>
                    <text x="12" y="36" font-size="14" font-weight="bold" fill="#DB2777">Bonjour l'après midi</text>
                    <circle cx="162" cy="31" r="6" fill="#22C55E"/>
                    <text x="12" y="96" font-size="14" font-weight="bold" fill="#475569">Bonjour le matin</text>
                    <circle cx="162" cy="91" r="6" fill="#64748B"/>
                    <text x="12" y="156" font-size="14" font-weight="bold" fill="#475569">Au revoir</text>
                    <circle cx="162" cy="151" r="6" fill="#EF4444"/>

                    <ellipse cx="322" cy="31" rx="78" ry="20" fill="#93C5FD" stroke="#60A5FA" stroke-width="2"/>
                    <text x="322" y="36" font-size="14" font-weight="bold" fill="#1E3A8A" text-anchor="middle">Good morning</text>

                    <ellipse cx="332" cy="91" rx="74" ry="20" fill="#93C5FD" stroke="#60A5FA" stroke-width="2"/>
                    <text x="332" y="96" font-size="14" font-weight="bold" fill="#1E3A8A" text-anchor="middle">Good bye</text>

                    <ellipse cx="322" cy="151" rx="78" ry="20" fill="#93C5FD" stroke="#60A5FA" stroke-width="2"/>
                    <text x="322" y="156" font-size="14" font-weight="bold" fill="#1E3A8A" text-anchor="middle">Good afternoon</text>

                    <line x1="168" y1="35" x2="246" y2="144" stroke="#475569" stroke-width="2.5" marker-end="url(#arrow-eng)"/>
                    <line x1="168" y1="88" x2="244" y2="35" stroke="#475569" stroke-width="2.5" marker-end="url(#arrow-eng)"/>
                    <line x1="168" y1="148" x2="256" y2="95" stroke="#475569" stroke-width="2.5" marker-end="url(#arrow-eng)"/>
                </svg>
            </div>

            <p style="font-size:16px; font-weight:800; color:#0D47A1; margin-bottom:10px;">2) <u>Entoure <span style="color:#DB2777;">the moon</span> et barre <span style="color:#EA580C;">the sun</span></u></p>
            <div style="display:grid; grid-template-columns:repeat(3, 1fr); gap:12px; background:#FFFDF7; border:2px solid #FDE68A; border-radius:14px; padding:14px; text-align:center;">
                <div>
                    <svg viewBox="0 0 100 100" style="width:82px; height:82px; margin:auto; display:block;">
                        <circle cx="50" cy="50" r="20" fill="#FACC15" stroke="#64748B" stroke-width="2"/>
                        <polygon points="50,10 55,24 45,24" fill="#FFF" stroke="#64748B" stroke-width="1.2"/>
                        <polygon points="50,90 55,76 45,76" fill="#FFF" stroke="#64748B" stroke-width="1.2"/>
                        <polygon points="10,50 24,45 24,55" fill="#FFF" stroke="#64748B" stroke-width="1.2"/>
                        <polygon points="90,50 76,45 76,55" fill="#FFF" stroke="#64748B" stroke-width="1.2"/>
                        <line x1="16" y1="84" x2="84" y2="16" stroke="#DC2626" stroke-width="4" stroke-linecap="round"/>
                    </svg>
                    <span style="font-size:12px; font-weight:bold; color:#DC2626;">✗ sun barré</span>
                </div>
                <div>
                    <svg viewBox="0 0 100 100" style="width:82px; height:82px; margin:auto; display:block;">
                        <circle cx="50" cy="50" r="40" fill="none" stroke="#16A34A" stroke-width="3.5"/>
                        <path d="M58,22 A24,24 0 1,0 58,78 A18,22 0 1,1 58,22 Z" fill="#FACC15" stroke="#64748B" stroke-width="2"/>
                    </svg>
                    <span style="font-size:12px; font-weight:bold; color:#16A34A;">✓ moon entourée</span>
                </div>
                <div>
                    <svg viewBox="0 0 100 100" style="width:82px; height:82px; margin:auto; display:block;">
                        <circle cx="50" cy="50" r="20" fill="#FACC15" stroke="#64748B" stroke-width="2"/>
                        <polygon points="50,10 55,24 45,24" fill="#FFF" stroke="#64748B" stroke-width="1.2"/>
                        <polygon points="50,90 55,76 45,76" fill="#FFF" stroke="#64748B" stroke-width="1.2"/>
                        <polygon points="10,50 24,45 24,55" fill="#FFF" stroke="#64748B" stroke-width="1.2"/>
                        <polygon points="90,50 76,45 76,55" fill="#FFF" stroke="#64748B" stroke-width="1.2"/>
                        <line x1="16" y1="84" x2="84" y2="16" stroke="#DC2626" stroke-width="4" stroke-linecap="round"/>
                    </svg>
                    <span style="font-size:12px; font-weight:bold; color:#DC2626;">✗ sun barré</span>
                </div>
                <div>
                    <svg viewBox="0 0 100 100" style="width:82px; height:82px; margin:auto; display:block;">
                        <circle cx="50" cy="50" r="40" fill="none" stroke="#16A34A" stroke-width="3.5"/>
                        <path d="M58,22 A24,24 0 1,0 58,78 A18,22 0 1,1 58,22 Z" fill="#FACC15" stroke="#64748B" stroke-width="2"/>
                    </svg>
                    <span style="font-size:12px; font-weight:bold; color:#16A34A;">✓ moon entourée</span>
                </div>
                <div>
                    <svg viewBox="0 0 100 100" style="width:82px; height:82px; margin:auto; display:block;">
                        <circle cx="50" cy="50" r="20" fill="#FACC15" stroke="#64748B" stroke-width="2"/>
                        <polygon points="50,10 55,24 45,24" fill="#FFF" stroke="#64748B" stroke-width="1.2"/>
                        <polygon points="50,90 55,76 45,76" fill="#FFF" stroke="#64748B" stroke-width="1.2"/>
                        <polygon points="10,50 24,45 24,55" fill="#FFF" stroke="#64748B" stroke-width="1.2"/>
                        <polygon points="90,50 76,45 76,55" fill="#FFF" stroke="#64748B" stroke-width="1.2"/>
                        <line x1="16" y1="84" x2="84" y2="16" stroke="#DC2626" stroke-width="4" stroke-linecap="round"/>
                    </svg>
                    <span style="font-size:12px; font-weight:bold; color:#DC2626;">✗ sun barré</span>
                </div>
                <div>
                    <svg viewBox="0 0 100 100" style="width:82px; height:82px; margin:auto; display:block;">
                        <circle cx="50" cy="50" r="40" fill="none" stroke="#16A34A" stroke-width="3.5"/>
                        <path d="M58,22 A24,24 0 1,0 58,78 A18,22 0 1,1 58,22 Z" fill="#FACC15" stroke="#64748B" stroke-width="2"/>
                    </svg>
                    <span style="font-size:12px; font-weight:bold; color:#16A34A;">✓ moon entourée</span>
                </div>
            </div>
        </div>

        <div style="text-align:center;">
            <a href="/anglais" class="btn-retour">← Revenir au menu Anglais</a>
        </div>
    """
    return afficher(html)

@app.route("/anglais/greeting-3")
def page_anglais_greeting_3():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Friday 27th November 2026</span>
            <div class="titre-lecon">✏️ English Exercises — Greeting page 3</div>
        </div>

        <div class="cadre-contenu" style="background:#FFFFFF;">
            <p style="font-size:16px; font-weight:800; color:#0D47A1; margin-bottom:10px;">1) <u>Entoure ceux qui sont <span style="color:#CA8A04;">yellow</span></u></p>
            <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(110px, 1fr)); gap:10px; background:#F8FAFC; border:2px solid #80DEEA; border-radius:14px; padding:12px; text-align:center; margin-bottom:16px;">
                <div>
                    <svg viewBox="0 0 80 80" style="width:66px; height:66px; margin:auto; display:block;">
                        <circle cx="40" cy="40" r="35" fill="none" stroke="#16A34A" stroke-width="3"/>
                        <path d="M40,22 C26,22 22,36 25,52 C28,62 36,64 40,60 C44,64 52,62 55,52 C58,36 54,22 40,22 Z" fill="#FACC15" stroke="#CA8A04" stroke-width="1.8"/>
                        <path d="M40,22 Q43,14 48,14" fill="none" stroke="#16A34A" stroke-width="2.5"/>
                    </svg>
                    <span style="font-size:11px; font-weight:bold; color:#16A34A;">✓ pomme yellow</span>
                </div>
                <div>
                    <svg viewBox="0 0 80 80" style="width:66px; height:66px; margin:auto; display:block;">
                        <rect x="26" y="18" width="28" height="24" fill="#92400E" stroke="#451A03" stroke-width="1.8"/>
                        <rect x="24" y="42" width="32" height="6" fill="#B45309"/>
                        <line x1="27" y1="48" x2="27" y2="66" stroke="#78350F" stroke-width="3"/>
                        <line x1="53" y1="48" x2="53" y2="66" stroke="#78350F" stroke-width="3"/>
                    </svg>
                    <span style="font-size:11px; color:#64748B;">chaise (brown)</span>
                </div>
                <div>
                    <svg viewBox="0 0 80 80" style="width:66px; height:66px; margin:auto; display:block;">
                        <circle cx="40" cy="40" r="35" fill="none" stroke="#16A34A" stroke-width="3"/>
                        <path d="M24,54 Q46,54 58,24 Q42,36 24,54 Z" fill="#FACC15" stroke="#CA8A04" stroke-width="2"/>
                    </svg>
                    <span style="font-size:11px; font-weight:bold; color:#16A34A;">✓ banane yellow</span>
                </div>
                <div>
                    <svg viewBox="0 0 80 80" style="width:66px; height:66px; margin:auto; display:block;">
                        <rect x="14" y="38" width="52" height="18" rx="6" fill="#94A3B8" stroke="#475569" stroke-width="1.8"/>
                        <path d="M24,38 L32,24 L50,24 L56,38 Z" fill="#CBD5E1" stroke="#475569" stroke-width="1.8"/>
                        <circle cx="26" cy="58" r="6" fill="#334155"/><circle cx="54" cy="58" r="6" fill="#334155"/>
                    </svg>
                    <span style="font-size:11px; color:#64748B;">voiture (grey)</span>
                </div>
                <div>
                    <svg viewBox="0 0 80 80" style="width:66px; height:66px; margin:auto; display:block;">
                        <polygon points="14,32 28,40 14,48" fill="#EF4444"/><polygon points="66,32 52,40 66,48" fill="#EF4444"/>
                        <circle cx="40" cy="40" r="14" fill="#FFFFFF" stroke="#DC2626" stroke-width="2.5"/>
                        <rect x="33" y="27" width="14" height="26" fill="#EF4444"/>
                    </svg>
                    <span style="font-size:11px; color:#64748B;">bonbon (red)</span>
                </div>
                <div>
                    <svg viewBox="0 0 80 80" style="width:66px; height:66px; margin:auto; display:block;">
                        <rect x="22" y="22" width="36" height="40" rx="8" fill="#92400E" stroke="#451A03" stroke-width="2"/>
                        <rect x="28" y="42" width="24" height="14" rx="4" fill="#B45309"/>
                    </svg>
                    <span style="font-size:11px; color:#64748B;">cartable (brown)</span>
                </div>
                <div>
                    <svg viewBox="0 0 80 80" style="width:66px; height:66px; margin:auto; display:block;">
                        <line x1="40" y1="64" x2="40" y2="30" stroke="#78350F" stroke-width="5"/>
                        <path d="M40,30 Q20,20 14,34 M40,30 Q60,20 66,34 M40,30 Q28,12 40,14 M40,30 Q52,12 40,14" fill="none" stroke="#22C55E" stroke-width="4" stroke-linecap="round"/>
                    </svg>
                    <span style="font-size:11px; color:#64748B;">palmier (green)</span>
                </div>
                <div>
                    <svg viewBox="0 0 80 80" style="width:66px; height:66px; margin:auto; display:block;">
                        <rect x="22" y="22" width="36" height="40" rx="8" fill="#4338CA" stroke="#312E81" stroke-width="2"/>
                        <rect x="28" y="42" width="24" height="14" rx="4" fill="#6366F1"/>
                    </svg>
                    <span style="font-size:11px; color:#64748B;">cartable (blue)</span>
                </div>
                <div>
                    <svg viewBox="0 0 80 80" style="width:66px; height:66px; margin:auto; display:block;">
                        <circle cx="40" cy="40" r="35" fill="none" stroke="#16A34A" stroke-width="3"/>
                        <circle cx="40" cy="40" r="16" fill="#FACC15" stroke="#CA8A04" stroke-width="2"/>
                        <polygon points="40,12 44,22 36,22" fill="#FDE047"/><polygon points="40,68 44,58 36,58" fill="#FDE047"/>
                        <polygon points="12,40 22,36 22,44" fill="#FDE047"/><polygon points="68,40 58,36 58,44" fill="#FDE047"/>
                    </svg>
                    <span style="font-size:11px; font-weight:bold; color:#16A34A;">✓ sun yellow</span>
                </div>
                <div>
                    <svg viewBox="0 0 80 80" style="width:66px; height:66px; margin:auto; display:block;">
                        <path d="M18,48 Q18,24 44,24 Q62,24 62,48 Z" fill="#EF4444" stroke="#B91C1C" stroke-width="2"/>
                        <path d="M18,48 L6,52 Q16,58 38,50 Z" fill="#DC2626"/>
                    </svg>
                    <span style="font-size:11px; color:#64748B;">casquette (red)</span>
                </div>
                <div>
                    <svg viewBox="0 0 80 80" style="width:66px; height:66px; margin:auto; display:block;">
                        <circle cx="40" cy="40" r="35" fill="none" stroke="#16A34A" stroke-width="3"/>
                        <circle cx="40" cy="40" r="24" fill="#FACC15" stroke="#CA8A04" stroke-width="2"/>
                        <circle cx="40" cy="40" r="16" fill="#FDE047" stroke="#EAB308" stroke-width="1.5"/>
                        <circle cx="40" cy="20" r="3" fill="#EF4444"/><circle cx="40" cy="60" r="3" fill="#EF4444"/>
                        <circle cx="20" cy="40" r="3" fill="#EF4444"/><circle cx="60" cy="40" r="3" fill="#EF4444"/>
                    </svg>
                    <span style="font-size:11px; font-weight:bold; color:#16A34A;">✓ rond yellow</span>
                </div>
                <div>
                    <svg viewBox="0 0 80 80" style="width:66px; height:66px; margin:auto; display:block;">
                        <circle cx="40" cy="40" r="35" fill="none" stroke="#16A34A" stroke-width="3"/>
                        <path d="M48,18 A20,20 0 1,0 48,62 A15,18 0 1,1 48,18 Z" fill="#FACC15" stroke="#CA8A04" stroke-width="2"/>
                    </svg>
                    <span style="font-size:11px; font-weight:bold; color:#16A34A;">✓ moon yellow</span>
                </div>
            </div>

            <p style="font-size:16px; font-weight:800; color:#0D47A1; margin-bottom:10px;">2) <u>Souligne la bonne réponse</u> : dès qu'on arrive en classe, on dit</p>
            <div style="display:grid; grid-template-columns:1fr 1fr; gap:12px;">
                <div style="background:#FFF1F2; border:2px solid #FDA4AF; border-radius:12px; padding:12px; line-height:2;">
                    <p style="font-weight:800; color:#DB2777; text-decoration:underline; margin-bottom:4px;">Le matin</p>
                    <span style="color:#64748B;">Good bye teacher</span><br>
                    <span style="color:#64748B;">Good afternoon teacher</span><br>
                    <span style="color:#64748B;">Good morning teacher</span><br>
                    <span style="color:#64748B;">Good bye everybody</span><br>
                    <b style="color:#16A34A; text-decoration:underline;">Good morning everybody</b> ✓
                </div>
                <div style="background:#FFF1F2; border:2px solid #FDA4AF; border-radius:12px; padding:12px; line-height:2;">
                    <p style="font-weight:800; color:#DB2777; text-decoration:underline; margin-bottom:4px;">L'après midi</p>
                    <span style="color:#64748B;">Good bye teacher</span><br>
                    <b style="color:#16A34A; text-decoration:underline;">Good afternoon teacher</b> ✓<br>
                    <span style="color:#64748B;">Good morning teacher</span><br>
                    <span style="color:#64748B;">Good bye everybody</span><br>
                    <span style="color:#64748B;">Good morning everybody</span>
                </div>
            </div>
        </div>

        <div style="text-align:center;">
            <a href="/anglais" class="btn-retour">← Revenir au menu Anglais</a>
        </div>
    """
    return afficher(html)

# =============================================================================
# ATELIER DESSIN
# =============================================================================
@app.route("/dessin")
def page_dessin():
    html = """
        <div class="cadre-menu">
            <h1 class="titre-principal" id="titre-dessin">
                Dessin<br>
                <span class="sous-titre-selection" id="sous-titre-dessin">Choisissez un dessin à réaliser</span>
            </h1>

            <button type="button" class="btn-rose btn-option" data-url="/dessin/carotte" data-titre="1- Carotte">1- Carotte</button>
            <button type="button" class="btn-rose btn-option" data-url="/dessin/cartable" data-titre="2- Cartable">2- Cartable</button>
            <button type="button" class="btn-rose btn-option" data-url="/dessin/fille" data-titre="3- Fille">3- Fille</button>
            <button type="button" class="btn-rose btn-option" data-url="/dessin/crayon" data-titre="4- Crayon">4- Crayon</button>
            <button type="button" class="btn-rose btn-option" data-url="/dessin/princesse" data-titre="5- Princesse">5- Princesse</button>
            <button type="button" class="btn-rose btn-option" data-url="/dessin/fraise" data-titre="6- Fraise">6- Fraise</button>
            <button type="button" class="btn-rose btn-option" data-url="/dessin/panda" data-titre="7- Panda">7- Panda</button>
            <button type="button" class="btn-rose btn-option" data-url="/dessin/gomme" data-titre="8-Gomme">8-Gomme</button>

            <button type="button" id="btn-valider" class="btn-choose">➜ Choose</button>
            <a href="/" class="btn-retour">← Revenir au choix</a>
        </div>

        <script>
            let urlChoisie = "/dessin/carotte";
            const boutons = document.querySelectorAll('.btn-option');
            const sousTitre = document.getElementById('sous-titre-dessin');
            const btnValider = document.getElementById('btn-valider');

            boutons[0].classList.add('selected');
            sousTitre.textContent = boutons[0].getAttribute('data-titre');

            boutons.forEach(b => {
                b.addEventListener('click', () => {
                    boutons.forEach(x => x.classList.remove('selected'));
                    b.classList.add('selected');
                    urlChoisie = b.getAttribute('data-url');
                    sousTitre.textContent = b.getAttribute('data-titre');
                });
            });

            btnValider.addEventListener('click', () => {
                window.location.href = urlChoisie;
            });
        </script>
    """
    return afficher(html)

@app.route("/dessin/carotte")
def page_dessin_carotte():
    bloc_carotte_pdf = rendre_bloc_pdf("carot.pdf", "🥕 Modèle PDF : carot.pdf", "#EA580C", ["carot.pdf", "Carot.pdf"])
    html = f"""
        <div style="text-align:center; margin-bottom:12px;">
            <span class="badge-date" style="background:#EA580C;">🥕 Atelier Dessin : Comment dessiner une Carotte</span>
        </div>
        
        <div class="dessin-wrapper">
            <div class="ruban-cote"><span>✏️</span><span>⭐</span><span>🎨</span><span>🥕</span><span>✨</span></div>
            <div class="dessin-contenu">
                {bloc_carotte_pdf}
                
                <div style="background:#FFFAF0; border:2px solid #FDBA74; border-radius:12px; padding:14px; margin-top:12px;">
                    <p style="font-size:18px; font-weight:900; color:#EA580C; text-align:center; margin-bottom:10px;">✨ Les Étapes pour réussir la Carotte ✨</p>
                    <div style="background:#FFFFFF; border:2px solid #FED7AA; border-radius:10px; padding:10px; margin-bottom:10px;">
                        <b style="color:#C2410C;">• Étape 1 :</b> Tracer la forme conique allongée (ovale pointu vers le bas) qui forme le corps de la carotte.
                    </div>
                    <div style="background:#FFFFFF; border:2px solid #FED7AA; border-radius:10px; padding:10px; margin-bottom:10px;">
                        <b style="color:#C2410C;">• Étape 2 :</b> Ajouter de petits traits horizontaux légèrement incurvés le long du corps pour donner du relief.
                    </div>
                    <div style="background:#FFFFFF; border:2px solid #FED7AA; border-radius:10px; padding:10px; margin-bottom:10px;">
                        <b style="color:#15803D;">• Étape 3 :</b> Dessiner les fanes (les feuilles au sommet) avec 3 ou 4 bosses arrondies.
                    </div>
                    <div style="background:#ECFDF5; border:2px dashed #10B981; border-radius:10px; padding:10px;">
                        <b style="color:#047857;">• Finition :</b> Colorier le corps en bel orange et le feuillage en vert tendre ou foncé !
                    </div>
                </div>
            </div>
            <div class="ruban-cote"><span>🌸</span><span>🖍️</span><span>🥕</span><span>📐</span><span>⭐</span></div>
        </div>

        <div style="text-align:center;">
            <a href="/dessin" class="btn-retour">← Revenir au choix du Dessin</a>
        </div>
    """
    return afficher(html)

@app.route("/dessin/cartable")
def page_dessin_cartable():
    bloc_cartable_pdf = rendre_bloc_pdf("school bag.pdf", "🎒 Modèle PDF : school bag.pdf", "#FF2E93", ["school bag.pdf", "school_bag.pdf", "School bag.pdf"])
    html = f"""
        <div style="text-align:center; margin-bottom:12px;">
            <span class="badge-date" style="background:#FF2E93;">🎒 Atelier Dessin : Comment dessiner un Cartable Mignon</span>
        </div>
        
        <div class="dessin-wrapper">
            <div class="ruban-cote"><span>🎒</span><span>⭐</span><span>🎨</span><span>🖍️</span><span>✨</span></div>
            <div class="dessin-contenu" style="border-color:#FF2E93;">
                {bloc_cartable_pdf}

                <div style="background:#FFF5F7; border:2px solid #F472B6; border-radius:14px; padding:14px;">
                    <p style="font-size:18px; font-weight:900; color:#DB2777; text-align:center; margin-bottom:4px;">
                        🎒 How to Draw a Cute School Backpack — 6 Easy Steps!
                    </p>
                    <p style="text-align:center; font-size:13px; color:#6B7280; font-weight:bold; margin-bottom:12px;">
                        Suivez ces 6 étapes pas à pas avec votre crayon et amusez-vous !
                    </p>
                    <div style="display:grid; grid-template-columns:1fr 1fr; gap:10px;">
                        <div style="background:#FFFFFF; border:2px solid #80DEEA; border-radius:10px; padding:10px;">
                            <b style="color:#0284C7;">Step 1 • Draw the Main Body</b><br>
                            Tracer un grand rectangle aux coins bien arrondis pour former le corps du cartable.
                        </div>
                        <div style="background:#FFFFFF; border:2px solid #80DEEA; border-radius:10px; padding:10px;">
                            <b style="color:#0284C7;">Step 2 • Add the Flap</b><br>
                            Ajouter le rabat supérieur avec une ligne courbée en haut du sac (curved flap on top).
                        </div>
                        <div style="background:#FFFFFF; border:2px solid #80DEEA; border-radius:10px; padding:10px;">
                            <b style="color:#0284C7;">Step 3 • Draw the Side Pockets</b><br>
                            Dessiner les deux petites poches latérales de chaque côté pour ranger les gourdes.
                        </div>
                        <div style="background:#FFFFFF; border:2px solid #80DEEA; border-radius:10px; padding:10px;">
                            <b style="color:#0284C7;">Step 4 • Add the Straps</b><br>
                            Tracer les deux jolies bretelles pour les épaules.
                        </div>
                        <div style="background:#FFFFFF; border:2px solid #80DEEA; border-radius:10px; padding:10px;">
                            <b style="color:#0284C7;">Step 5 • Draw Details</b><br>
                            Dessiner la fermeture éclair, la poche avant, et les détails mignons (étoiles ⭐, coeur 💖).
                        </div>
                        <div style="background:#FFFFFF; border:2px solid #80DEEA; border-radius:10px; padding:10px;">
                            <b style="color:#D81B60;">Step 6 • Add a Cute Face!</b><br>
                            Ajouter les yeux kawaii brillants, de jolis cils, des pommettes roses et un grand sourire !
                        </div>
                    </div>
                </div>
            </div>
            <div class="ruban-cote"><span>🌸</span><span>✂️</span><span>🎒</span><span>🌟</span><span>⭐</span></div>
        </div>

        <div style="text-align:center;">
            <a href="/dessin" class="btn-retour">← Revenir au choix du Dessin</a>
        </div>
    """
    return afficher(html)

@app.route("/dessin/fille")
def page_dessin_fille():
    bloc_etapes_pdf = rendre_bloc_pdf("Etape d'une fille.pdf", "📘 Étapes : Etape d'une fille.pdf", "#9333EA", ["Etape d'une fille.pdf", "Etape_d_une_fille.pdf", "etape d'une fille.pdf"])
    bloc_fille_pdf = rendre_bloc_pdf("Fille.pdf", "🖍️ Dessin : Fille.pdf", "#DB2777", ["Fille.pdf", "fille.pdf"])

    html = f"""
        <div style="text-align:center; margin-bottom:12px;">
            <span class="badge-date" style="background:#9333EA;">👧 Atelier Dessin : Dessiner une Petite Fille Exploratrice</span>
        </div>

        <div class="dessin-wrapper">
            <div class="ruban-cote"><span>👧</span><span>⭐</span><span>🎨</span><span>🖍️</span><span>✨</span></div>
            <div class="dessin-contenu" style="border-color:#9333EA;">
                <p style="font-size:16px; font-weight:800; color:#7E22CE; margin-bottom:8px;">📘 Étapes : Etape d'une fille.pdf</p>
                {bloc_etapes_pdf}

                <p style="font-size:16px; font-weight:800; color:#DB2777; margin-top:12px; margin-bottom:8px;">🖍️ Dessin : Fille.pdf</p>
                {bloc_fille_pdf}

                <div style="background:#FAF5FF; border:2px solid #C084FC; border-radius:14px; padding:14px; margin-top:12px;">
                    <p style="font-size:18px; font-weight:900; color:#7E22CE; text-align:center; margin-bottom:4px;">
                        👧 Dessiner une petite fille exploratrice — 6 étapes
                    </p>
                    <p style="text-align:center; font-size:13px; color:#6B7280; font-weight:bold; margin-bottom:12px;">
                        À toi de jouer ! Tu peux reproduire chaque étape pas à pas 😊
                    </p>
                    <div style="display:grid; grid-template-columns:1fr 1fr; gap:10px;">
                        <div style="background:#FFFFFF; border:2px solid #80DEEA; border-radius:10px; padding:10px;">
                            <b style="color:#0284C7;">Étape 1 :</b><br>
                            Tête ronde.
                        </div>
                        <div style="background:#FFFFFF; border:2px solid #80DEEA; border-radius:10px; padding:10px;">
                            <b style="color:#0284C7;">Étape 2 :</b><br>
                            Cheveux avec frange.
                        </div>
                        <div style="background:#FFFFFF; border:2px solid #80DEEA; border-radius:10px; padding:10px;">
                            <b style="color:#0284C7;">Étape 3 :</b><br>
                            Grands yeux, nez et bouche qui sourit.
                        </div>
                        <div style="background:#FFFFFF; border:2px solid #80DEEA; border-radius:10px; padding:10px;">
                            <b style="color:#0284C7;">Étape 4 :</b><br>
                            Corps avec t-shirt rose.
                        </div>
                        <div style="background:#FFFFFF; border:2px solid #80DEEA; border-radius:10px; padding:10px;">
                            <b style="color:#0284C7;">Étape 5 :</b><br>
                            Bras, jambes et petit sac à dos violet.
                        </div>
                        <div style="background:#FFFFFF; border:2px solid #80DEEA; border-radius:10px; padding:10px;">
                            <b style="color:#D81B60;">Étape 6 :</b><br>
                            Version coloriée finale !
                        </div>
                    </div>
                </div>
            </div>
            <div class="ruban-cote"><span>🌸</span><span>🎒</span><span>👧</span><span>🌟</span><span>⭐</span></div>
        </div>

        <div style="text-align:center;">
            <a href="/dessin" class="btn-retour">← Revenir au choix du Dessin</a>
        </div>
    """
    return afficher(html)

@app.route("/dessin/crayon")
def page_dessin_crayon():
    bloc_etapes_pdf = rendre_bloc_pdf("crayon.pdf", "📘 Étapes : crayon.pdf", "#0284C7", ["crayon.pdf", "Crayon.pdf"])
    bloc_crayon_pdf = rendre_bloc_pdf("crayon1.pdf", "🖍️ Dessin : crayon1.pdf", "#D97706", ["crayon1.pdf", "Crayon1.pdf"])

    html = f"""
        <div style="text-align:center; margin-bottom:12px;">
            <span class="badge-date" style="background:#0284C7;">✏️ Atelier Dessin : Comment dessiner un Crayon Kawaii</span>
        </div>

        <div class="dessin-wrapper">
            <div class="ruban-cote"><span>✏️</span><span>⭐</span><span>🎨</span><span>🖍️</span><span>✨</span></div>
            <div class="dessin-contenu" style="border-color:#0284C7;">
                <p style="font-size:16px; font-weight:800; color:#0369A1; margin-bottom:8px;">📘 Étapes : crayon.pdf</p>
                {bloc_etapes_pdf}

                <p style="font-size:16px; font-weight:800; color:#D97706; margin-top:12px; margin-bottom:8px;">🖍️ Dessin : crayon1.pdf</p>
                {bloc_crayon_pdf}

                <div style="background:#F0F9FF; border:2px solid #38BDF8; border-radius:14px; padding:14px; margin-top:12px;">
                    <p style="font-size:18px; font-weight:900; color:#0284C7; text-align:center; margin-bottom:4px;">
                        ✏️ How to Draw a Cute Kawaii Pencil — 6 Easy Steps!
                    </p>
                    <p style="text-align:center; font-size:13px; color:#6B7280; font-weight:bold; margin-bottom:12px;">
                        Il te faut : crayon • papier • gomme — Suis ces 6 étapes faciles pas à pas !
                    </p>
                    <div style="display:grid; grid-template-columns:1fr 1fr; gap:10px;">
                        <div style="background:#FFFFFF; border:2px solid #80DEEA; border-radius:10px; padding:10px;">
                            <b style="color:#0284C7;">Étape 1 • Draw the pencil body :</b><br>
                            Tracer un grand rectangle allongé aux coins arrondis pour le corps du crayon.
                        </div>
                        <div style="background:#FFFFFF; border:2px solid #80DEEA; border-radius:10px; padding:10px;">
                            <b style="color:#0284C7;">Étape 2 • Add the pencil tip :</b><br>
                            Ajouter un triangle en bas pour la pointe en bois, la petite mine et les traits du corps.
                        </div>
                        <div style="background:#FFFFFF; border:2px solid #80DEEA; border-radius:10px; padding:10px;">
                            <b style="color:#0284C7;">Étape 3 • Draw the metal band :</b><br>
                            Dessiner une petite bande près du sommet pour la bague métallique (virole).
                        </div>
                        <div style="background:#FFFFFF; border:2px solid #80DEEA; border-radius:10px; padding:10px;">
                            <b style="color:#0284C7;">Étape 4 • Add the eraser on top :</b><br>
                            Dessiner une gomme bien arrondie juste au-dessus de la bague.
                        </div>
                        <div style="background:#FFFFFF; border:2px solid #80DEEA; border-radius:10px; padding:10px;">
                            <b style="color:#0284C7;">Étape 5 • Draw the cute kawaii face :</b><br>
                            Ajouter deux grands yeux brillants, des joues roses et un joli sourire !
                        </div>
                        <div style="background:#FFFFFF; border:2px solid #80DEEA; border-radius:10px; padding:10px;">
                            <b style="color:#D81B60;">Étape 6 • Add details &amp; finish! :</b><br>
                            Ajouter des rayures, de petites vagues au col, ombrer légèrement et dessiner des étoiles ✨ !
                        </div>
                    </div>
                </div>
            </div>
            <div class="ruban-cote"><span>🌸</span><span>📐</span><span>✏️</span><span>🌟</span><span>⭐</span></div>
        </div>

        <div style="text-align:center;">
            <a href="/dessin" class="btn-retour">← Revenir au choix du Dessin</a>
        </div>
    """
    return afficher(html)

@app.route("/dessin/princesse")
def page_dessin_princesse():
    bloc_etapes_pdf = rendre_bloc_pdf("princesse.pdf", "📘 Étapes : princesse.pdf", "#EC4899", ["princesse.pdf", "Princesse.pdf"])
    bloc_princesse_pdf = rendre_bloc_pdf("princesse1.pdf", "🖍️ Dessin : princesse1.pdf", "#7E22CE", ["princesse1.pdf", "Princesse1.pdf"])

    html = f"""
        <div style="text-align:center; margin-bottom:12px;">
            <span class="badge-date" style="background:#EC4899;">👑 Atelier Dessin : Comment dessiner une Princesse</span>
        </div>

        <div class="dessin-wrapper">
            <div class="ruban-cote"><span>👑</span><span>⭐</span><span>🎨</span><span>💖</span><span>✨</span></div>
            <div class="dessin-contenu" style="border-color:#EC4899;">
                <p style="font-size:16px; font-weight:800; color:#DB2777; margin-bottom:8px;">📘 Étapes : princesse.pdf</p>
                {bloc_etapes_pdf}

                <p style="font-size:16px; font-weight:800; color:#7E22CE; margin-top:12px; margin-bottom:8px;">🖍️ Dessin : princesse1.pdf</p>
                {bloc_princesse_pdf}

                <div style="background:#FDF2F8; border:2px solid #F472B6; border-radius:14px; padding:14px; margin-top:12px;">
                    <p style="font-size:18px; font-weight:900; color:#DB2777; text-align:center; margin-bottom:4px;">
                        👑 How to Draw a Princess — 11 Easy Steps
                    </p>
                    <p style="text-align:center; font-size:13px; color:#6B7280; font-weight:bold; margin-bottom:12px;">
                        Astuce : Utilise un crayon léger au début, puis repasse et colorie ta princesse !
                    </p>
                    <div style="display:grid; grid-template-columns:1fr 1fr; gap:10px;">
                        <div style="background:#FFFFFF; border:2px solid #FBCFE8; border-radius:10px; padding:10px;">
                            <b style="color:#DB2777;">Étape 1 • Tête :</b><br>
                            Tracer un cercle pour la tête (Draw a circle for the head).
                        </div>
                        <div style="background:#FFFFFF; border:2px solid #FBCFE8; border-radius:10px; padding:10px;">
                            <b style="color:#DB2777;">Étape 2 • Robe :</b><br>
                            Tracer la ligne centrale du corps et la forme triangulaire évasée de la robe.
                        </div>
                        <div style="background:#FFFFFF; border:2px solid #FBCFE8; border-radius:10px; padding:10px;">
                            <b style="color:#DB2777;">Étape 3 • Épaules &amp; taille :</b><br>
                            Esquisser les épaules, les manches bouffantes, la taille et les bras.
                        </div>
                        <div style="background:#FFFFFF; border:2px solid #FBCFE8; border-radius:10px; padding:10px;">
                            <b style="color:#DB2777;">Étape 4 • Couronne :</b><br>
                            Ajouter la couronne à pointes au sommet de la tête.
                        </div>
                        <div style="background:#FFFFFF; border:2px solid #FBCFE8; border-radius:10px; padding:10px;">
                            <b style="color:#DB2777;">Étape 5 • Contour cheveux :</b><br>
                            Tracer le contour de la chevelure autour du visage et sous la couronne.
                        </div>
                        <div style="background:#FFFFFF; border:2px solid #FBCFE8; border-radius:10px; padding:10px;">
                            <b style="color:#DB2777;">Étape 6 • Cheveux longs :</b><br>
                            Dessiner les longs cheveux ondulés sur les épaules et finir les bras et mains.
                        </div>
                        <div style="background:#FFFFFF; border:2px solid #FBCFE8; border-radius:10px; padding:10px;">
                            <b style="color:#DB2777;">Étape 7 • Visage :</b><br>
                            Ajouter les grands yeux avec cils, le nez, le joli sourire et les boucles d'oreilles.
                        </div>
                        <div style="background:#FFFFFF; border:2px solid #FBCFE8; border-radius:10px; padding:10px;">
                            <b style="color:#DB2777;">Étape 8 • Détails de la robe :</b><br>
                            Dessiner le corsage festonné, la ceinture et les plis ondulés en bas de la jupe.
                        </div>
                        <div style="background:#FFFFFF; border:2px solid #FBCFE8; border-radius:10px; padding:10px;">
                            <b style="color:#7E22CE;">Étape 9 • Joyaux &amp; mèches :</b><br>
                            Ajouter les perles et le joyau violet sur la couronne, la boucle et les mèches.
                        </div>
                        <div style="background:#FFFFFF; border:2px solid #FBCFE8; border-radius:10px; padding:10px;">
                            <b style="color:#D81B60;">Étape 10 • Coloriage final :</b><br>
                            Colorier les cheveux en blond doré, la couronne dorée et la belle robe rose !
                        </div>
                    </div>
                </div>
            </div>
            <div class="ruban-cote"><span>🌸</span><span>💎</span><span>👑</span><span>🌟</span><span>⭐</span></div>
        </div>

        <div style="text-align:center;">
            <a href="/dessin" class="btn-retour">← Revenir au choix du Dessin</a>
        </div>
    """
    return afficher(html)

@app.route("/dessin/fraise")
def page_dessin_fraise():
    bloc_etapes_pdf = rendre_bloc_pdf("fraise1.pdf", "📘 Étapes : fraise1.pdf", "#E11D48", ["fraise1.pdf", "Fraise1.pdf", "fraise1_ce37244b.pdf"])
    bloc_fraise_pdf = rendre_bloc_pdf("fraise.pdf", "🍓 Dessin : fraise.pdf", "#16A34A", ["fraise.pdf", "Fraise.pdf", "fraise_8a13cc81.pdf"])

    html = f"""
        <div style="text-align:center; margin-bottom:12px;">
            <span class="badge-date" style="background:#E11D48;">🍓 Atelier Dessin : Comment dessiner une Fraise Kawaii</span>
        </div>

        <div class="dessin-wrapper">
            <div class="ruban-cote"><span>🍓</span><span>⭐</span><span>🎨</span><span>🔍</span><span>✨</span></div>
            <div class="dessin-contenu" style="border-color:#E11D48;">
                <p style="font-size:16px; font-weight:800; color:#E11D48; margin-bottom:8px;">📘 Étapes : fraise1.pdf</p>
                {bloc_etapes_pdf}

                <p style="font-size:16px; font-weight:800; color:#16A34A; margin-top:12px; margin-bottom:8px;">🍓 Dessin : fraise.pdf</p>
                {bloc_fraise_pdf}

                <div style="background:#FFF1F2; border:2px solid #FB7185; border-radius:14px; padding:14px; margin-top:12px;">
                    <p style="font-size:18px; font-weight:900; color:#E11D48; text-align:center; margin-bottom:4px;">
                        🍓 How to Draw a Cute Kawaii Strawberry — 6 Easy Steps!
                    </p>
                    <p style="text-align:center; font-size:13px; color:#6B7280; font-weight:bold; margin-bottom:12px;">
                        Suis ces 6 étapes faciles pas à pas pour dessiner ta fraise kawaii !
                    </p>
                    <div style="display:grid; grid-template-columns:1fr 1fr; gap:10px;">
                        <div style="background:#FFFFFF; border:2px solid #FECDD3; border-radius:10px; padding:10px;">
                            <b style="color:#E11D48;">Étape 1 • Forme de la fraise :</b><br>
                            Tracer une forme arrondie en cœur/goutte pointue vers le bas (Draw the strawberry shape).
                        </div>
                        <div style="background:#FFFFFF; border:2px solid #FECDD3; border-radius:10px; padding:10px;">
                            <b style="color:#16A34A;">Étape 2 • Feuilles :</b><br>
                            Ajouter 3 à 5 petites feuilles pointues au sommet (Add 3-5 small leaves on top).
                        </div>
                        <div style="background:#FFFFFF; border:2px solid #FECDD3; border-radius:10px; padding:10px;">
                            <b style="color:#16A34A;">Étape 3 • Tige :</b><br>
                            Dessiner une petite tige au-dessus des feuilles (Add a small stem on top).
                        </div>
                        <div style="background:#FFFFFF; border:2px solid #FECDD3; border-radius:10px; padding:10px;">
                            <b style="color:#E11D48;">Étape 4 • Visage souriant :</b><br>
                            Dessiner deux grands yeux ronds brillants et un joyeux sourire, entourés d'une loupe !
                        </div>
                        <div style="background:#FFFFFF; border:2px solid #FECDD3; border-radius:10px; padding:10px;">
                            <b style="color:#E11D48;">Étape 5 • Graines :</b><br>
                            Tracer de petites graines ovales partout sur la fraise (Draw small oval seeds).
                        </div>
                        <div style="background:#FFFFFF; border:2px solid #FECDD3; border-radius:10px; padding:10px;">
                            <b style="color:#DB2777;">Étape 6 • Joues roses &amp; finition :</b><br>
                            Ajouter les joues roses et colorier ta fraise en rouge et vert !
                        </div>
                    </div>
                </div>
            </div>
            <div class="ruban-cote"><span>🌸</span><span>🖍️</span><span>🍓</span><span>🌟</span><span>⭐</span></div>
        </div>

        <div style="text-align:center;">
            <a href="/dessin" class="btn-retour">← Revenir au choix du Dessin</a>
        </div>
    """
    return afficher(html)

@app.route("/dessin/panda")
def page_dessin_panda():
    bloc_etapes_pdf = rendre_bloc_pdf("panda1.pdf", "📘 Étapes : panda1.pdf", "#1E293B", ["panda1.pdf", "Panda1.pdf", "panda1_78633843.pdf"])
    bloc_panda_pdf = rendre_bloc_pdf("panda.pdf", "🐼 Dessin : panda.pdf", "#16A34A", ["panda.pdf", "Panda.pdf", "panda_fb09720f.pdf"])

    html = f"""
        <div style="text-align:center; margin-bottom:12px;">
            <span class="badge-date" style="background:#1E293B;">🐼 Atelier Dessin : Comment dessiner un Bébé Panda</span>
        </div>

        <div class="dessin-wrapper">
            <div class="ruban-cote"><span>🐼</span><span>⭐</span><span>🎨</span><span>🎋</span><span>✨</span></div>
            <div class="dessin-contenu" style="border-color:#1E293B;">
                <p style="font-size:16px; font-weight:800; color:#1E293B; margin-bottom:8px;">📘 Étapes : panda1.pdf</p>
                {bloc_etapes_pdf}

                <p style="font-size:16px; font-weight:800; color:#16A34A; margin-top:12px; margin-bottom:8px;">🐼 Dessin : panda.pdf</p>
                {bloc_panda_pdf}

                <div style="background:#F8FAFC; border:2px solid #94A3B8; border-radius:14px; padding:14px; margin-top:12px;">
                    <p style="font-size:18px; font-weight:900; color:#1E293B; text-align:center; margin-bottom:4px;">
                        🐼 How to Draw a Cute Baby Panda — 6 Easy Steps!
                    </p>
                    <p style="text-align:center; font-size:13px; color:#6B7280; font-weight:bold; margin-bottom:12px;">
                        Astuce : Garde tes traits légers au crayon au début, puis ajoute du bambou ou des feuilles !
                    </p>
                    <div style="display:grid; grid-template-columns:1fr 1fr; gap:10px;">
                        <div style="background:#FFFFFF; border:2px solid #CBD5E1; border-radius:10px; padding:10px;">
                            <b style="color:#0F172A;">Étape 1 • Tête ronde :</b><br>
                            Tracer un cercle pour la tête (Draw a circle for the head).
                        </div>
                        <div style="background:#FFFFFF; border:2px solid #CBD5E1; border-radius:10px; padding:10px;">
                            <b style="color:#0F172A;">Étape 2 • Oreilles :</b><br>
                            Ajouter deux oreilles arrondies en haut de la tête (Add two rounded ears on top).
                        </div>
                        <div style="background:#FFFFFF; border:2px solid #CBD5E1; border-radius:10px; padding:10px;">
                            <b style="color:#0F172A;">Étape 3 • Yeux, nez &amp; sourire :</b><br>
                            Dessiner les taches des yeux, le petit nez et le sourire (Draw eye patches, nose and smile).
                        </div>
                        <div style="background:#FFFFFF; border:2px solid #CBD5E1; border-radius:10px; padding:10px;">
                            <b style="color:#0F172A;">Étape 4 • Corps arrondi :</b><br>
                            Tracer le corps arrondi sous la tête (Draw the rounded body below the head).
                        </div>
                        <div style="background:#FFFFFF; border:2px solid #CBD5E1; border-radius:10px; padding:10px;">
                            <b style="color:#0F172A;">Étape 5 • Bras, jambes &amp; pattes :</b><br>
                            Ajouter les bras, les jambes et les pattes, puis colorier les oreilles et les taches des yeux.
                        </div>
                        <div style="background:#FFFFFF; border:2px solid #CBD5E1; border-radius:10px; padding:10px;">
                            <b style="color:#16A34A;">Étape 6 • Détails &amp; finition :</b><br>
                            Ajouter les petites joues, les coussinets et les ombres au crayon. Ton bébé panda est prêt !
                        </div>
                    </div>
                </div>
            </div>
            <div class="ruban-cote"><span>🌸</span><span>✏️</span><span>🐼</span><span>🎋</span><span>⭐</span></div>
        </div>

        <div style="text-align:center;">
            <a href="/dessin" class="btn-retour">← Revenir au choix du Dessin</a>
        </div>
    """
    return afficher(html)


@app.route("/dessin/gomme")
def page_dessin_gomme():
    bloc_etapes_pdf = rendre_bloc_pdf("Gomme1.pdf", "📘 Étapes : Gomme1.pdf", "#0284C7", ["Gomme1.pdf", "gomme1.pdf", "Gomme1_82122170.pdf"])
    bloc_gomme_pdf = rendre_bloc_pdf("Gomme.pdf", "🧽 Dessin : Gomme.pdf", "#EC4899", ["Gomme.pdf", "gomme.pdf", "Gomme_af0824dc.pdf"])

    html = f"""
        <div style="text-align:center; margin-bottom:12px;">
            <span class="badge-date" style="background:#0EA5E9;">🧽 Atelier Dessin : Comment dessiner une Gomme Kawaii</span>
        </div>

        <div class="dessin-wrapper">
            <div class="ruban-cote"><span>🧽</span><span>⭐</span><span>🎨</span><span>✏️</span><span>✨</span></div>
            <div class="dessin-contenu" style="border-color:#0EA5E9;">
                <p style="font-size:16px; font-weight:800; color:#0284C7; margin-bottom:8px;">📘 Étapes : Gomme1.pdf</p>
                {bloc_etapes_pdf}

                <p style="font-size:16px; font-weight:800; color:#DB2777; margin-top:12px; margin-bottom:8px;">🧽 Dessin : Gomme.pdf</p>
                {bloc_gomme_pdf}

                <div style="background:#F0F9FF;border:2px dashed #38BDF8;border-radius:12px;padding:12px;margin:12px 0;text-align:center;">
                    <svg viewBox="0 0 260 175" style="width:100%;max-width:250px;margin:auto;display:block;">
                        <rect x="52" y="28" width="156" height="120" rx="30" fill="#FFF1F2" stroke="#334155" stroke-width="3.5"/>
                        <path d="M52 54 Q130 34 208 54 L208 72 Q130 52 52 72 Z" fill="#BAE6FD" stroke="#334155" stroke-width="3"/>
                        <path d="M58 63 Q130 44 202 63" fill="none" stroke="#0284C7" stroke-width="2" stroke-dasharray="5,4"/>
                        <circle cx="92" cy="96" r="11" fill="#1E293B"/><circle cx="96" cy="91" r="3.5" fill="#FFFFFF"/>
                        <circle cx="168" cy="96" r="11" fill="#1E293B"/><circle cx="172" cy="91" r="3.5" fill="#FFFFFF"/>
                        <ellipse cx="74" cy="112" rx="8" ry="4.5" fill="#FDA4AF" opacity="0.8"/>
                        <ellipse cx="186" cy="112" rx="8" ry="4.5" fill="#FDA4AF" opacity="0.8"/>
                        <path d="M114 114 Q130 132 146 114" fill="none" stroke="#1E293B" stroke-width="3" stroke-linecap="round"/>
                    </svg>
                </div>

                <div style="background:#F0F9FF; border:2px solid #38BDF8; border-radius:14px; padding:14px; margin-top:12px;">
                    <p style="font-size:18px; font-weight:900; color:#0284C7; text-align:center; margin-bottom:4px;">
                        🧽 How to Draw a Cute Kawaii Eraser — 6 Easy Steps!
                    </p>
                    <p style="text-align:center; font-size:13px; color:#6B7280; font-weight:bold; margin-bottom:12px;">
                        Astuce : Utilise des traits légers au crayon d’abord, puis repasse. Garde les formes simples et arrondies !
                    </p>
                    <div style="display:grid; grid-template-columns:1fr 1fr; gap:10px;">
                        <div style="background:#FFFFFF; border:2px solid #BAE6FD; border-radius:10px; padding:10px;">
                            <b style="color:#0284C7;">Étape 1 • Forme de la gomme :</b><br>
                            Tracer un rectangle aux coins doux et arrondis (Draw a rounded rectangle with soft corners).
                        </div>
                        <div style="background:#FFFFFF; border:2px solid #BAE6FD; border-radius:10px; padding:10px;">
                            <b style="color:#0284C7;">Étape 2 • Étui en papier :</b><br>
                            Ajouter une bande autour du haut de la gomme pour l’étui (Draw a band around the top).
                        </div>
                        <div style="background:#FFFFFF; border:2px solid #BAE6FD; border-radius:10px; padding:10px;">
                            <b style="color:#0284C7;">Étape 3 • Détails de l’étui :</b><br>
                            Ajouter les lignes obliques et de pliage sur l’étui (Add fold lines on the wrapper).
                        </div>
                        <div style="background:#FFFFFF; border:2px solid #BAE6FD; border-radius:10px; padding:10px;">
                            <b style="color:#0284C7;">Étape 4 • Visage ZOOM :</b><br>
                            Dessiner deux grands yeux ronds et un joli sourire courbé (Draw two eyes and curved smile).
                        </div>
                        <div style="background:#FFFFFF; border:2px solid #BAE6FD; border-radius:10px; padding:10px;">
                            <b style="color:#0284C7;">Étape 5 • Détails mignons ZOOM :</b><br>
                            Ajouter les joues roses ovales et les petits reflets blancs dans les yeux.
                        </div>
                        <div style="background:#FFFFFF; border:2px solid #BAE6FD; border-radius:10px; padding:10px;">
                            <b style="color:#DB2777;">Étape 6 • Texture &amp; finition ZOOM :</b><br>
                            Ajouter de légers traits d’ombrage et repasser proprement le contour. Ta gomme kawaii est prête !
                        </div>
                    </div>
                </div>
            </div>
            <div class="ruban-cote"><span>🌸</span><span>🖍️</span><span>🧽</span><span>📐</span><span>⭐</span></div>
        </div>

        <div style="text-align:center;">
            <a href="/dessin" class="btn-retour">← Revenir au choix du Dessin</a>
        </div>
    """
    return afficher(html)

# =============================================================================
# SECTION COURS (AVEC AJOUT DU BOUTON 46 - 14)
# =============================================================================
@app.route("/cours")
def page_cours():
    html = """
        <div class="cadre-menu">
            <h1 class="titre-principal" id="titre-cours">
                Cours<br>
                <span class="sous-titre-selection" id="sous-titre-cours">Choisissez une leçon</span>
            </h1>

            <button type="button" class="btn-rose btn-option" data-url="/cours/pose-et-effectue" data-titre="1-Pose et effectue">1-Pose et effectue</button>
            <button type="button" class="btn-rose btn-option" data-url="/cours/decompose" data-titre="1-Décompose">1-Décompose</button>
            <button type="button" class="btn-rose btn-option" data-url="/cours/46-14" data-titre="46 - 14">46 - 14</button>
            <button type="button" class="btn-rose btn-option" data-url="/cours/conjugue" data-titre="1-Conjugue">1-Conjugue</button>
            <button type="button" class="btn-rose btn-option" data-url="/cours/on-conjugue-avoir" data-titre="On conjugue le verbe avoir au temps présent">On conjugue le verbe avoir au temps présent</button>

            <button type="button" id="btn-valider" class="btn-choose">➜ Choose</button>
            <a href="/" class="btn-retour">← Revenir au choix</a>
        </div>

        <script>
            let urlChoisie = "/cours/pose-et-effectue";
            const boutons = document.querySelectorAll('.btn-option');
            const sousTitre = document.getElementById('sous-titre-cours');
            const btnValider = document.getElementById('btn-valider');

            boutons[0].classList.add('selected');
            sousTitre.textContent = boutons[0].getAttribute('data-titre');

            boutons.forEach(b => {
                b.addEventListener('click', () => {
                    boutons.forEach(x => x.classList.remove('selected'));
                    b.classList.add('selected');
                    urlChoisie = b.getAttribute('data-url');
                    sousTitre.textContent = b.getAttribute('data-titre');
                });
            });

            btnValider.addEventListener('click', () => {
                window.location.href = urlChoisie;
            });
        </script>
    """
    return afficher(html)

@app.route("/cours/pose-et-effectue")
def page_cours_pose_effectue():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Mercredi 07 Octobre 2026</span>
            <div class="titre-lecon">📖 Arithmétique : 1- Pose et effectue</div>
        </div>

        <table class="table-calc">
            <tr>
                <td>
                    <span style="color:#0D47A1;">15 + 13 = 28</span><br><br>
                    &nbsp;&nbsp;1 5<br>
                    + 1 3<br>
                    -------<br>
                    &nbsp;&nbsp;2 8
                </td>
                <td>
                    <span style="color:#0D47A1;">36 + 32 = 68</span><br><br>
                    &nbsp;&nbsp;3 6<br>
                    + 3 2<br>
                    -------<br>
                    &nbsp;&nbsp;6 8
                </td>
                <td>
                    <span style="color:#0D47A1;">40 + 55 = 95</span><br><br>
                    &nbsp;&nbsp;4 0<br>
                    + 5 5<br>
                    -------<br>
                    &nbsp;&nbsp;9 5
                </td>
            </tr>
        </table>

        <div style="font-size:16px; font-weight:800; color:#2E7D32; margin-top:15px; margin-bottom:8px;">
            ✍️ 3- Écris en lettres :
        </div>
        <div style="background:#FFFFFF; border:2px dashed #4CAF50; border-radius:12px; padding:12px; font-size:14px; font-weight:bold; color:#1B5E20; line-height:2;">
            ✦ <b>2</b> = deux &nbsp;&nbsp;&nbsp;&nbsp;|&nbsp;&nbsp;&nbsp;&nbsp; ✦ <b>5</b> = cinq &nbsp;&nbsp;&nbsp;&nbsp;|&nbsp;&nbsp;&nbsp;&nbsp; ✦ <b>10</b> = dix<br>
            ✦ <b>0</b> = zéro &nbsp;&nbsp;&nbsp;&nbsp;|&nbsp;&nbsp;&nbsp;&nbsp; ✦ <b>7</b> = sept
        </div>

        <div style="text-align:center;">
            <a href="/cours" class="btn-retour">← Revenir aux Cours</a>
        </div>
    """
    return afficher(html)

@app.route("/cours/decompose")
def page_cours_decompose():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Mercredi 14 Octobre 2026</span>
            <div class="titre-lecon">📖 Arithmétique : 1- Décompose & Compose</div>
        </div>

        <p style="font-size:15px; font-weight:bold; color:#0D47A1; margin-top:10px; margin-bottom:6px;">1) Décompose :</p>
        <div style="background:#FFFFFF; border:2px solid #80DEEA; border-radius:12px; padding:12px; font-size:14px; font-weight:bold; color:#333333; line-height:2.2;">
            ✦ 24 = <b style="color:#D81B60;">2 d 4 u</b><br>
            ✦ 15 = <b style="color:#D81B60;">1 d 5 u</b><br>
            ✦ 3 &nbsp;= <b style="color:#D81B60;">3 u</b><br>
            ✦ 56 = <b style="color:#D81B60;">5 d 6 u</b><br>
            ✦ 78 = <b style="color:#D81B60;">7 d 8 u</b><br>
            ✦ 49 = <b style="color:#D81B60;">4 d 9 u</b>
        </div>

        <table class="table-calc" style="margin-top:12px;">
            <tr>
                <td>
                    <span style="color:#C2185B;">46 + 36 = 82</span><br><br>
                    &nbsp;&nbsp;4 6<br>
                    + 3 6<br>
                    -------<br>
                    &nbsp;&nbsp;8 2
                </td>
                <td>
                    <span style="color:#C2185B;">17 + 4 = 21</span><br><br>
                    &nbsp;&nbsp;1 7<br>
                    + &nbsp;&nbsp;4<br>
                    -------<br>
                    &nbsp;&nbsp;2 1
                </td>
                <td>
                    <span style="color:#C2185B;">22 + 19 = 41</span><br><br>
                    &nbsp;&nbsp;2 2<br>
                    + 1 9<br>
                    -------<br>
                    &nbsp;&nbsp;4 1
                </td>
            </tr>
        </table>

        <p style="font-size:15px; font-weight:bold; color:#1B5E20; margin-top:14px; margin-bottom:6px;">2) Compose :</p>
        <div style="background:#E8F5E9; border:2px dashed #4CAF50; border-radius:12px; padding:12px; font-size:14px; font-weight:bold; color:#1B5E20; line-height:2.2;">
            ✦ 3 d 5 u = <b style="color:#0D47A1;">35</b><br>
            ✦ 5 u &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;= <b style="color:#0D47A1;">5</b><br>
            ✦ 2 d 8 u = <b style="color:#0D47A1;">28</b><br>
            ✦ 9 u &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;= <b style="color:#0D47A1;">9</b><br>
            ✦ 7 d 2 u = <b style="color:#0D47A1;">72</b>
        </div>

        <p style="font-size:14px; font-weight:bold; color:#E65100; margin-top:14px; margin-bottom:6px;">✍️ Écriture :</p>
        <div style="background:#FFF9C4; border-radius:12px; padding:12px; font-size:14px; font-style:italic; color:#4E342E; line-height:2;">
            • Maman va au marché.<br>
            • Marius plante une fleur.
        </div>

        <div style="text-align:center;">
            <a href="/cours" class="btn-retour">← Revenir aux Cours</a>
        </div>
    """
    return afficher(html)

@app.route("/cours/46-14")
def page_cours_46_14():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Mercredi 11 Novembre 2026</span>
            <div class="titre-lecon">📖 Arithmétique : Soustractions (46 - 14)</div>
        </div>

        <div class="cahier-seyes">
            <table class="table-calc">
                <tr>
                    <td>
                        <span style="color:#0D47A1;">46 - 14 = 32</span><br><br>
                        &nbsp;&nbsp;4 6<br>
                        - 1 4<br>
                        -------<br>
                        &nbsp;&nbsp;3 2
                    </td>
                    <td>
                        <span style="color:#0D47A1;">99 - 55 = 44</span><br><br>
                        &nbsp;&nbsp;9 9<br>
                        - 5 5<br>
                        -------<br>
                        &nbsp;&nbsp;4 4
                    </td>
                </tr>
                <tr>
                    <td>
                        <span style="color:#0D47A1;">118 - 13 = 105</span><br><br>
                        &nbsp;&nbsp;1 1 8<br>
                        - &nbsp;&nbsp;1 3<br>
                        -------<br>
                        &nbsp;&nbsp;1 0 5
                    </td>
                    <td>
                        <span style="color:#0D47A1;">117 - 12 = 105</span><br><br>
                        &nbsp;&nbsp;1 1 7<br>
                        - &nbsp;&nbsp;1 2<br>
                        -------<br>
                        &nbsp;&nbsp;1 0 5
                    </td>
                </tr>
                <tr>
                    <td>
                        <span style="color:#0D47A1;">63 - 23 = 40</span><br><br>
                        &nbsp;&nbsp;6 3<br>
                        - 2 3<br>
                        -------<br>
                        &nbsp;&nbsp;4 0
                    </td>
                    <td>
                        <span style="color:#0D47A1;">32 - 21 = 11</span><br><br>
                        &nbsp;&nbsp;3 2<br>
                        - 2 1<br>
                        -------<br>
                        &nbsp;&nbsp;1 1
                    </td>
                </tr>
                <tr>
                    <td colspan="2">
                        <span style="color:#0D47A1;">77 - 67 = 10</span><br><br>
                        &nbsp;&nbsp;7 7<br>
                        - 6 7<br>
                        -------<br>
                        &nbsp;&nbsp;1 0
                    </td>
                </tr>
            </table>
        </div>

        <div style="text-align:center;">
            <a href="/cours" class="btn-retour">← Revenir aux Cours</a>
        </div>
    """
    return afficher(html)

@app.route("/cours/conjugue")
def page_cours_conjugue():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Mercredi 18 Novembre 2026</span>
            <div class="titre-lecon">📖 Cours : 1-Conjugue (Conjugaison &amp; Arithmétique)</div>
        </div>

        <div class="cahier-seyes">
            <div class="cahier-ligne-texte" style="color:#D90429; text-decoration:underline;">1) Conjugue le verbe « avoir » au temps présent :</div>
            <div style="font-size:15px; line-height:2.1; font-weight:bold; color:#1E3A8A; margin-bottom:16px;">
                ✦ <b style="color:#0D47A1;">J'</b> <span style="color:#16A34A;">ai</span><br>
                ✦ <b style="color:#0D47A1;">Tu</b> <span style="color:#16A34A;">as</span><br>
                ✦ <b style="color:#0D47A1;">Il, Elle</b> <span style="color:#16A34A;">a</span><br>
                ✦ <b style="color:#0D47A1;">Nous</b> <span style="color:#16A34A;">avons</span><br>
                ✦ <b style="color:#0D47A1;">Vous</b> <span style="color:#16A34A;">avez</span><br>
                ✦ <b style="color:#0D47A1;">Ils, Elles</b> <span style="color:#16A34A;">ont</span>
            </div>

            <div class="cahier-ligne-texte" style="color:#D90429; text-decoration:underline;">2) Conjugue le verbe (...) au temps présent :</div>
            <div style="background:#F0F9FF; border:2px dashed #0284C7; border-radius:12px; padding:12px; font-size:15px; line-height:2.1; margin-bottom:16px;">
                ✦ Nous (avoir) des jolies voitures.<br>
                &nbsp;&nbsp;&nbsp;➔ <b>Nous <span style="color:#16A34A;">avons</span> des jolies voitures.</b><br>
                ✦ Tu (avoir) un terrain de sport.<br>
                &nbsp;&nbsp;&nbsp;➔ <b>Tu <span style="color:#16A34A;">as</span> un terrain de sport.</b><br>
                ✦ Il (avoir) un canard.<br>
                &nbsp;&nbsp;&nbsp;➔ <b>Il <span style="color:#16A34A;">a</span> un canard.</b>
            </div>

            <div class="cahier-ligne-texte" style="color:#D90429; text-decoration:underline;">3) Pose et effectue :</div>
            <table class="table-calc">
                <tr>
                    <td>
                        <span style="color:#0D47A1;">54 - 18 = 36</span><br><br>
                        &nbsp;&nbsp;5 <span style="color:#DC2626; font-size:12px; vertical-align:super;">1</span>4<br>
                        - 1<sub><span style="color:#DC2626;">1</span></sub> 8<br>
                        -------<br>
                        &nbsp;&nbsp;<span style="color:#16A34A;">3 6</span>
                    </td>
                    <td>
                        <span style="color:#0D47A1;">92 - 46 = 46</span><br><br>
                        &nbsp;&nbsp;9 <span style="color:#DC2626; font-size:12px; vertical-align:super;">1</span>2<br>
                        - 4<sub><span style="color:#DC2626;">1</span></sub> 6<br>
                        -------<br>
                        &nbsp;&nbsp;<span style="color:#16A34A;">4 6</span>
                    </td>
                    <td>
                        <span style="color:#0D47A1;">115 - 67 = 48</span><br><br>
                        &nbsp;&nbsp;1 <span style="color:#DC2626; font-size:12px; vertical-align:super;">1</span>1 <span style="color:#DC2626; font-size:12px; vertical-align:super;">1</span>5<br>
                        - <sub><span style="color:#DC2626;">1</span></sub> 6<sub><span style="color:#DC2626;">1</span></sub> 7<br>
                        ---------<br>
                        &nbsp;&nbsp;&nbsp;&nbsp;<span style="color:#16A34A;">4 8</span>
                    </td>
                </tr>
            </table>
        </div>

        <div style="text-align:center;">
            <a href="/cours" class="btn-retour">← Revenir aux Cours</a>
        </div>
    """
    return afficher(html)

@app.route("/cours/on-conjugue-avoir")
def page_cours_on_conjugue_avoir():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Mercredi 02 Décembre 2026</span>
            <div class="titre-lecon">📖 Cours : On conjugue le verbe avoir au temps présent</div>
        </div>

        <div class="cahier-seyes">
            <div class="cahier-ligne-texte" style="color:#D90429; text-decoration:underline; margin-bottom:10px;">
                1) On conjugue le verbe « avoir » au temps présent :
            </div>
            <div style="background:#F8FAFC; border:2px solid #80DEEA; border-radius:12px; padding:14px; font-size:16px; line-height:2.15; font-weight:bold; color:#1E3A8A; margin-bottom:18px;">
                ✦ <b style="color:#0D47A1;">J'</b> <span style="color:#16A34A;">ai</span><br>
                ✦ <b style="color:#0D47A1;">Tu</b> <span style="color:#16A34A;">as</span><br>
                ✦ <b style="color:#0D47A1;">Il</b> <span style="color:#16A34A;">a</span><br>
                ✦ <b style="color:#0D47A1;">Elle</b> <span style="color:#16A34A;">a</span><br>
                ✦ <b style="color:#0D47A1;">Vous</b> <span style="color:#16A34A;">avez</span><br>
                ✦ <b style="color:#0D47A1;">Nous</b> <span style="color:#16A34A;">avons</span><br>
                ✦ <b style="color:#0D47A1;">Elles</b> <span style="color:#16A34A;">ont</span><br>
                ✦ <b style="color:#0D47A1;">Ils</b> <span style="color:#16A34A;">ont</span>
            </div>

            <div class="cahier-ligne-texte" style="color:#D90429; text-decoration:underline; margin-bottom:10px;">
                2) Remplace les mots soulignés par la PPS qui convient :
            </div>
            <div style="background:#F0F9FF; border:2px dashed #0284C7; border-radius:12px; padding:14px; font-size:15px; line-height:2.1; color:#1E3A8A; font-weight:bold; margin-bottom:18px;">
                • <u style="color:#D90429;">Moi</u> suis malade<br>
                &nbsp;&nbsp;&nbsp;➔ <b style="color:#16A34A;">Je</b><br><br>
                • <u style="color:#D90429;">Marc</u> a vu un vieillard.<br>
                &nbsp;&nbsp;&nbsp;➔ <b style="color:#16A34A;">Il</b><br><br>
                • <u style="color:#D90429;">Toi</u> donnes un peu de ta part<br>
                &nbsp;&nbsp;&nbsp;➔ <b style="color:#16A34A;">Tu</b><br><br>
                • <u style="color:#D90429;">Lucie</u> a du mal à regarder<br>
                &nbsp;&nbsp;&nbsp;➔ <b style="color:#16A34A;">Elle</b>
            </div>

            <div class="cahier-ligne-texte" style="color:#D90429; text-decoration:underline; margin-bottom:10px;">
                3) Relie par des flèches :
            </div>
            <div style="background:#FFFFFF; border:2px solid #80DEEA; border-radius:12px; padding:12px; text-align:center; overflow-x:auto;">
                <svg viewBox="0 0 320 150" style="width:100%; max-width:320px; margin:auto; display:block;">
                    <defs>
                        <marker id="arrow-cours-avoir" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto">
                            <path d="M0,0 L0,6 L7,3 z" fill="#0284C7"/>
                        </marker>
                    </defs>
                    <text x="22" y="32" font-size="16" font-weight="bold" fill="#1E3A8A">Tu</text>
                    <circle cx="96" cy="27" r="4.5" fill="#1E3A8A"/>

                    <text x="22" y="78" font-size="16" font-weight="bold" fill="#1E3A8A">Nous</text>
                    <circle cx="96" cy="73" r="4.5" fill="#1E3A8A"/>

                    <text x="22" y="124" font-size="16" font-weight="bold" fill="#1E3A8A">Ils</text>
                    <circle cx="96" cy="119" r="4.5" fill="#1E3A8A"/>

                    <circle cx="212" cy="27" r="4.5" fill="#16A34A"/>
                    <text x="228" y="32" font-size="16" font-weight="bold" fill="#15803D">avons</text>

                    <circle cx="212" cy="73" r="4.5" fill="#16A34A"/>
                    <text x="228" y="78" font-size="16" font-weight="bold" fill="#15803D">ont</text>

                    <circle cx="212" cy="119" r="4.5" fill="#16A34A"/>
                    <text x="228" y="124" font-size="16" font-weight="bold" fill="#15803D">as</text>

                    <!-- Tu -> as -->
                    <line x1="101" y1="30" x2="206" y2="115" stroke="#0284C7" stroke-width="2.5" marker-end="url(#arrow-cours-avoir)"/>
                    <!-- Nous -> avons -->
                    <line x1="101" y1="70" x2="206" y2="30" stroke="#0284C7" stroke-width="2.5" marker-end="url(#arrow-cours-avoir)"/>
                    <!-- Ils -> ont -->
                    <line x1="101" y1="116" x2="206" y2="76" stroke="#0284C7" stroke-width="2.5" marker-end="url(#arrow-cours-avoir)"/>
                </svg>
            </div>
        </div>

        <div style="text-align:center;">
            <a href="/cours" class="btn-retour">← Revenir aux Cours</a>
        </div>
    """
    return afficher(html)

# =============================================================================
# SECTION MÉTHODE BOSCHER
# =============================================================================
BOSCHER_LECONS = [
    ("i - u", "iu"), ("o - a", "oa"), ("e", "e"), ("p", "p"), ("t", "t"),
    ("r", "r"), ("n", "n"), ("m", "m"), ("l", "l"), ("c", "c"),
    ("d", "d"), ("v", "v"), ("s", "s"), ("b", "b"), ("f", "f"),
    ("j", "j"), ("g", "g"), ("ch", "ch"), ("ou", "ou"), ("on", "on"),
    ("oi", "oi"), ("an", "an"), ("in", "in"), ("br", "br"), ("fr", "fr"),
    ("bl", "bl"), ("cl", "cl"), ("ar", "ar"), ("al", "al")
]

@app.route("/methode-boscher")
def page_methode_boscher():
    boutons_html = "".join([
        f'<button type="button" class="btn-rose btn-option" data-url="/methode-boscher/{code}" data-titre="{label}">{label}</button>'
        for label, code in BOSCHER_LECONS
    ])
    html = f"""
        <div class="cadre-menu">
            <h1 class="titre-principal" id="titre-boscher">
                Méthode Boscher<br>
                <span class="sous-titre-selection" id="sous-titre-boscher">Choisissez une leçon</span>
            </h1>

            <div class="scroll-vertical">
                {boutons_html}
            </div>

            <button type="button" id="btn-valider" class="btn-choose">➜ Choose</button>
            <a href="/" class="btn-retour">← Revenir au choix</a>
        </div>

        <script>
            let urlChoisie = "/methode-boscher/iu";
            const boutons = document.querySelectorAll('.btn-option');
            const sousTitre = document.getElementById('sous-titre-boscher');
            const btnValider = document.getElementById('btn-valider');

            boutons[0].classList.add('selected');
            sousTitre.textContent = boutons[0].getAttribute('data-titre');

            boutons.forEach(b => {{
                b.addEventListener('click', () => {{
                    boutons.forEach(x => x.classList.remove('selected'));
                    b.classList.add('selected');
                    urlChoisie = b.getAttribute('data-url');
                    sousTitre.textContent = b.getAttribute('data-titre');
                }});
            }});

            btnValider.addEventListener('click', () => {{
                window.location.href = urlChoisie;
            }});
        </script>
    """
    return afficher(html)

BOSCHER_CONTENUS = {
    "iu": """
        <p><span class="badge-date" style="background:#0284C7;">Méthode Boscher</span></p>
        <p style="font-size:22px; font-weight:900; color:#D90429; margin-top:8px;">La rue à midi.</p>
        <p style="font-size:32px; font-weight:900; color:#E11D48; letter-spacing:8px; text-align:center;">i &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; u</p>
        <div class="cadre-contenu" style="font-size:18px; font-weight:bold; color:#0F172A; line-height:2.4; letter-spacing:3px; text-align:center;">
            i &nbsp;&nbsp;&nbsp; u &nbsp;&nbsp;&nbsp; i &nbsp;&nbsp;&nbsp; i &nbsp;&nbsp;&nbsp; u &nbsp;&nbsp;&nbsp; u &nbsp;&nbsp;&nbsp; i &nbsp;&nbsp;&nbsp; u<br>
            u &nbsp;&nbsp;&nbsp; i &nbsp;&nbsp;&nbsp; u &nbsp;&nbsp;&nbsp; u &nbsp;&nbsp;&nbsp; i &nbsp;&nbsp;&nbsp; i &nbsp;&nbsp;&nbsp; u &nbsp;&nbsp;&nbsp; i
        </div>
        <p style="font-size:16px; font-weight:bold; color:#2563EB; margin-top:14px;">✍️ Écriture et chiffres :</p>
        <div style="background:#F0F9FF; border:2px dashed #0284C7; border-radius:12px; padding:12px; font-size:15px; font-weight:bold; color:#0369A1; line-height:2.2; text-align:center;">
            1 &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; 2 &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; 1 &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; 2 &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; 1 &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; 2 &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; 1 &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; 2<br>
            ✦ 1 hibou &nbsp;&nbsp;|&nbsp;&nbsp; ✦ 2 hirondelles &nbsp;&nbsp;|&nbsp;&nbsp; ✦ la lune
        </div>
    """,
    "oa": """
        <p><span class="badge-date" style="background:#0284C7;">Méthode Boscher</span></p>
        <p style="font-size:22px; font-weight:900; color:#D90429; margin-top:8px;">La fête de noël.</p>
        <p style="font-size:32px; font-weight:900; color:#E11D48; letter-spacing:8px; text-align:center;">o &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; a</p>
        <div class="cadre-contenu" style="font-size:18px; font-weight:bold; color:#0F172A; line-height:2.4; letter-spacing:3px; text-align:center;">
            u &nbsp;&nbsp;&nbsp; 0 &nbsp;&nbsp;&nbsp; a &nbsp;&nbsp;&nbsp; i &nbsp;&nbsp;&nbsp; o &nbsp;&nbsp;&nbsp; u &nbsp;&nbsp;&nbsp; a &nbsp;&nbsp;&nbsp; 0<br>
            a &nbsp;&nbsp;&nbsp; u &nbsp;&nbsp;&nbsp; 0 &nbsp;&nbsp;&nbsp; a &nbsp;&nbsp;&nbsp; i &nbsp;&nbsp;&nbsp; a &nbsp;&nbsp;&nbsp; 0 &nbsp;&nbsp;&nbsp; i
        </div>
        <p style="font-size:16px; font-weight:bold; color:#16A34A; margin-top:14px;">🫒 Illustrations & Vocabulaire :</p>
        <div style="background:#F0FDF4; border:2px dashed #16A34A; border-radius:12px; padding:12px; font-size:15px; font-weight:bold; color:#15803D; line-height:2.2; text-align:center;">
            ✦ 2 olives &nbsp;&nbsp;|&nbsp;&nbsp; ✦ 1 avion &nbsp;&nbsp;|&nbsp;&nbsp; ✦ 1 âne &nbsp;&nbsp;|&nbsp;&nbsp; des abricots<br>
            1 + 1 = 2 &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;|&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; 2 - 1 = 1
        </div>
    """,
    "e": """
        <p><span class="badge-date" style="background:#0284C7;">Méthode Boscher</span></p>
        <p style="font-size:22px; font-weight:900; color:#D90429; margin-top:8px;">Le déjeuner de bébé.</p>
        <p style="font-size:28px; font-weight:900; color:#E11D48; letter-spacing:6px; text-align:center;">e &nbsp;&nbsp;&nbsp; é &nbsp;&nbsp;&nbsp; è &nbsp;&nbsp;&nbsp; ê</p>
        <div class="cadre-contenu" style="font-size:18px; font-weight:bold; color:#0F172A; line-height:2.4; letter-spacing:3px; text-align:center;">
            è &nbsp;&nbsp;&nbsp; e &nbsp;&nbsp;&nbsp; é &nbsp;&nbsp;&nbsp; ê &nbsp;&nbsp;&nbsp; é &nbsp;&nbsp;&nbsp; è &nbsp;&nbsp;&nbsp; e &nbsp;&nbsp;&nbsp; ê<br>
            é &nbsp;&nbsp;&nbsp; i &nbsp;&nbsp;&nbsp; ê &nbsp;&nbsp;&nbsp; a &nbsp;&nbsp;&nbsp; è &nbsp;&nbsp;&nbsp; 0 &nbsp;&nbsp;&nbsp; u &nbsp;&nbsp;&nbsp; e<br>
            a &nbsp;&nbsp;&nbsp; è &nbsp;&nbsp;&nbsp; 0 &nbsp;&nbsp;&nbsp; e &nbsp;&nbsp;&nbsp; u &nbsp;&nbsp;&nbsp; é &nbsp;&nbsp;&nbsp; i &nbsp;&nbsp;&nbsp; a
        </div>
        <p style="font-size:16px; font-weight:bold; color:#D97706; margin-top:14px;">🍒 Objets et Calculs :</p>
        <div style="background:#FFFBEB; border:2px dashed #D97706; border-radius:12px; padding:12px; font-size:14px; font-weight:bold; color:#B45309; line-height:2.2; text-align:center;">
            ✦ 1 échelle &nbsp;—&nbsp; 1 bêche &nbsp;—&nbsp; des pêches &nbsp;—&nbsp; des cerises<br>
            ✦ 1 + 1 + 1 = 3 &nbsp;&nbsp;&nbsp;|&nbsp;&nbsp;&nbsp; 3 - 1 = 2 &nbsp;&nbsp;&nbsp;|&nbsp;&nbsp;&nbsp; 3 - 2 = 1
        </div>
    """,
    "p": """
        <p><span class="badge-date" style="background:#0284C7;">Méthode Boscher</span></p>
        <p style="font-size:22px; font-weight:900; color:#D90429; margin-top:8px;">La poule appelle ses petits.</p>
        <p style="font-size:32px; font-weight:900; color:#E11D48; text-align:center;">p = p</p>
        <div class="cadre-contenu" style="font-size:17px; font-weight:bold; color:#0F172A; line-height:2.4; text-align:center;">
            pi . pu . po . pa . pe . pé . pè . pê .<br>
            po . pê . pu . pe . pi . pè . pa . pé .<br>
            <span style="color:#D81B60;">pa pa . pi pe . é pi . pi e .</span>
        </div>
        <p style="font-size:16px; font-weight:bold; color:#7C3AED; margin-top:14px;">🌾 Mots et Calculs :</p>
        <div style="background:#F5F3FF; border:2px dashed #7C3AED; border-radius:12px; padding:12px; font-size:14px; font-weight:bold; color:#5B21B6; line-height:2.2; text-align:center;">
            ✦ pipe &nbsp;—&nbsp; papa &nbsp;—&nbsp; épi &nbsp;—&nbsp; pie &nbsp;—&nbsp; poussins<br>
            ✦ 3 + 1 = 4 &nbsp;&nbsp;|&nbsp;&nbsp; 2 + 2 = 4 &nbsp;&nbsp;|&nbsp;&nbsp; 1 + 3 = 4 &nbsp;&nbsp;|&nbsp;&nbsp; 4 - 1 = 3
        </div>
    """,
    "t": """
        <p><span class="badge-date" style="background:#0284C7;">Méthode Boscher</span></p>
        <p style="font-size:22px; font-weight:900; color:#D90429; margin-top:8px;">Toto a été têtu.</p>
        <p style="font-size:32px; font-weight:900; color:#E11D48; text-align:center;">t = t</p>
        <div class="cadre-contenu" style="font-size:16px; font-weight:bold; color:#0F172A; line-height:2.4; text-align:center;">
            ta . té . ti . te . tu . tè . to . tê .<br>
            to to . tê tu . to mate . tu té . é tu i . tué .<br>
            pa la te . pé té . ta pe . pe ti te . pâ te . é ta pe .<br>
            <span style="color:#2563EB;">to to a é té tê tu . pa pa a ta pé to to .</span>
        </div>
        <p style="font-size:16px; font-weight:bold; color:#DC2626; margin-top:14px;">🔨 Mots :</p>
        <div style="background:#FEF2F2; border:2px dashed #DC2626; border-radius:12px; padding:12px; font-size:14px; font-weight:bold; color:#991B1B; line-height:2; text-align:center;">
            la tête . toto . têtu . tomate . étui .<br>
            papa tape à la petite pipe.
        </div>
    """,
    "r": """
        <p><span class="badge-date" style="background:#0284C7;">Méthode Boscher</span></p>
        <p style="font-size:22px; font-weight:900; color:#D90429; margin-top:8px;">Le chat ronronne devant le rôti.</p>
        <p style="font-size:32px; font-weight:900; color:#E11D48; text-align:center;">r = r</p>
        <div class="cadre-contenu" style="font-size:16px; font-weight:bold; color:#0F172A; line-height:2.4; text-align:center;">
            rê . ra . ré . ru . re . ri . rè . ro .<br>
            ra tiè re . ti re . ra re . ra ta . ra tu re . rue .<br>
            pé re . râ pe . pâ tu re . pa ri . pi re . rô ti .<br>
            <span style="color:#059669;">pa pa a ti ré , a ra té , re ti re ra .</span>
        </div>
        <p style="font-size:16px; font-weight:bold; color:#D97706; margin-top:14px;">🧀 Vocabulaire & Phrase :</p>
        <div style="background:#FFFBEB; border:2px dashed #D97706; border-radius:12px; padding:12px; font-size:14px; font-weight:bold; color:#B45309; line-height:2.2; text-align:center;">
            ✦ râpe &nbsp;—&nbsp; rôti &nbsp;—&nbsp; souris &nbsp;—&nbsp; rats &nbsp;—&nbsp; ratière<br>
            ✦ <i>père a réparé la petite ratière.</i><br>
            5 = 00000 &nbsp;|&nbsp; 5 = 000 + 00 &nbsp;|&nbsp; 4 + 1 = 5 &nbsp;|&nbsp; 3 + 2 = 5
        </div>
    """,
    "n": """
        <p><span class="badge-date" style="background:#0284C7;">Méthode Boscher</span></p>
        <p style="font-size:22px; font-weight:900; color:#D90429; margin-top:8px;">René cherche des nids.</p>
        <p style="font-size:32px; font-weight:900; color:#E11D48; text-align:center;">n = n</p>
        <div class="cadre-contenu" style="font-size:16px; font-weight:bold; color:#0F172A; line-height:2.4; text-align:center;">
            ni . né . na . nè . no . nê . nu . ne .<br>
            ni na . u ne . te nu . pu ni . â ne . u ne no te .<br>
            u ne é pi ne . u ne té ti ne . u ne na ri ne .<br>
            <span style="color:#2563EB;">re né a é té re te nu , pa pa a pu ni re né .</span>
        </div>
        <p style="font-size:16px; font-weight:bold; color:#16A34A; margin-top:14px;">🪺 Vocabulaire & Phrase :</p>
        <div style="background:#F0FDF4; border:2px dashed #16A34A; border-radius:12px; padding:12px; font-size:14px; font-weight:bold; color:#15803D; line-height:2.2; text-align:center;">
            ✦ un nid &nbsp;—&nbsp; une tétine &nbsp;—&nbsp; une niche &nbsp;—&nbsp; une noix<br>
            ✦ <i>nina . note . rené . tétine . une épine .</i><br>
            ✦ <i>irène ira nu-tête . rené a été puni .</i>
        </div>
    """,
    "m": """
        <p><span class="badge-date" style="background:#0284C7;">Méthode Boscher</span></p>
        <p style="font-size:22px; font-weight:900; color:#D90429; margin-top:8px;">Rémi et Maria partagent une pomme.</p>
        <p style="font-size:32px; font-weight:900; color:#E11D48; text-align:center;">m = m</p>
        <div class="cadre-contenu" style="font-size:16px; font-weight:bold; color:#0F172A; line-height:2.4; text-align:center;">
            mé . me . mu . mo . mê . mi . mè . ma .<br>
            mi mi . ma ria . ma mè re . une ma re . une mi ne .<br>
            a mi . nu mé ro . une to ma te . une mi nu te .<br>
            <span style="color:#C026D3;">ré mi a pa ti né , re né a i mi té ré mi .</span>
        </div>
        <p style="font-size:16px; font-weight:bold; color:#E11D48; margin-top:14px;">🍎 Lecture courante & Calculs :</p>
        <div style="background:#FFF1F2; border:2px dashed #E11D48; border-radius:12px; padding:12px; font-size:14px; font-weight:bold; color:#9F1239; line-height:2.2; text-align:center;">
            ✦ <i>ma mère a ramené petite maria.</i><br>
            ✦ une mare &nbsp;—&nbsp; une tomate &nbsp;—&nbsp; une minute &nbsp;—&nbsp; les pommes<br>
            6 - 1 = 5 &nbsp;&nbsp;|&nbsp;&nbsp; 6 - 2 = 4 &nbsp;&nbsp;|&nbsp;&nbsp; 6 - 3 = 3 &nbsp;&nbsp;|&nbsp;&nbsp; 6 - 4 = 2
        </div>
    """,
    "l": """
        <p><span class="badge-date" style="background:#0284C7;">Méthode Boscher</span></p>
        <p style="font-size:22px; font-weight:900; color:#D90429; margin-top:8px;">Émile soigne les lapins.</p>
        <p style="font-size:32px; font-weight:900; color:#E11D48; text-align:center;">l = l</p>
        <div class="cadre-contenu" style="font-size:16px; font-weight:bold; color:#0F172A; line-height:2.4; text-align:center;">
            lê . la . le . lé . li . lè . lo . lu .<br>
            é mi le . la lu ne . le lo to . la la me . la li me .<br>
            la pe lo te . la tu li pe . la pa ro le . la pi le .<br>
            <span style="color:#0284C7;">a li ne ô te ra le rô ti , la to ma te , le pâ té .</span>
        </div>
        <p style="font-size:16px; font-weight:bold; color:#2563EB; margin-top:14px;">✍️ Écriture et phrase :</p>
        <div style="background:#EFF6FF; border:2px dashed #2563EB; border-radius:12px; padding:12px; font-size:14px; font-weight:bold; color:#1E40AF; line-height:2.2; text-align:center;">
            ✦ <i>la lime . le loto . une pelote . la parole .</i><br>
            ✦ <i>amélie, retire ta pèlerine .</i>
        </div>
        <p style="font-size:16px; font-weight:bold; color:#16A34A; margin-top:14px;">🐰 Vocabulaire & Calculs :</p>
        <div style="background:#F0FDF4; border:2px dashed #16A34A; border-radius:12px; padding:12px; font-size:14px; font-weight:bold; color:#15803D; line-height:2.2; text-align:center;">
            ✦ lièvre &nbsp;—&nbsp; le loto &nbsp;—&nbsp; une pile &nbsp;—&nbsp; une lime &nbsp;—&nbsp; tulipes<br>
            ✦ 6 - 1 = 5 &nbsp;&nbsp;|&nbsp;&nbsp; 6 - 4 = 2 &nbsp;&nbsp;|&nbsp;&nbsp; 3 + 3 = 6 &nbsp;&nbsp;|&nbsp;&nbsp; 6 - 2 = 4
        </div>
    """,
    "c": """
        <p><span class="badge-date" style="background:#0284C7;">Méthode Boscher</span></p>
        <p style="font-size:22px; font-weight:900; color:#D90429; margin-top:8px;">Le coq est le roi de la basse-cour.</p>
        <p style="font-size:32px; font-weight:900; color:#E11D48; text-align:center;">c = c</p>
        <div class="cadre-contenu" style="font-size:16px; font-weight:bold; color:#0F172A; line-height:2.4; text-align:center;">
            cu . co . ca .<br>
            co co ri co . l'é cu me . la ca pi ta le . la ca ne .<br>
            l'é co le . la ca po te . la co lè re . le ma ca ro ni .<br>
            <span style="color:#D81B60;">ni co le a u ne pe ti te ca pe li ne .</span>
        </div>
        <p style="font-size:16px; font-weight:bold; color:#D97706; margin-top:14px;">✍️ Écriture et phrase :</p>
        <div style="background:#FFFBEB; border:2px dashed #D97706; border-radius:12px; padding:12px; font-size:14px; font-weight:bold; color:#B45309; line-height:2.2; text-align:center;">
            ✦ <i>cocorico . le côté . la capote . le macaroni .</i><br>
            ✦ <i>émile a été poli à l'école .</i>
        </div>
        <p style="font-size:16px; font-weight:bold; color:#DC2626; margin-top:14px;">🥕 Vocabulaire & Calculs :</p>
        <div style="background:#FEF2F2; border:2px dashed #DC2626; border-radius:12px; padding:12px; font-size:14px; font-weight:bold; color:#991B1B; line-height:2.2; text-align:center;">
            ✦ macaroni &nbsp;—&nbsp; la cape &nbsp;—&nbsp; carottes &nbsp;—&nbsp; canards<br>
            ✦ 7 = 5 + 2 &nbsp;&nbsp;|&nbsp;&nbsp; 7 = 3 + 4 &nbsp;&nbsp;|&nbsp;&nbsp; 3 + 4 = 7 &nbsp;&nbsp;|&nbsp;&nbsp; 1 + 6 = 7
        </div>
    """,
    "d": """
        <p><span class="badge-date" style="background:#0284C7;">Méthode Boscher</span></p>
        <p style="font-size:22px; font-weight:900; color:#D90429; margin-top:8px;">Dédé est malade.</p>
        <p style="font-size:32px; font-weight:900; color:#E11D48; text-align:center;">d = d</p>
        <div class="cadre-contenu" style="font-size:16px; font-weight:bold; color:#0F172A; line-height:2.4; text-align:center;">
            da . dê . de . du . dè . do . di . dé .<br>
            le do do de dé dé . le ma la de . le re mè de .<br>
            u ne da me . le ca ma ra de . le do mi no .<br>
            la mo de . la pé da le . le mo dè le . le dé po té .<br>
            <span style="color:#7C3AED;">ma da me dî ne ra à mi di de pâ té , de rô ti .</span>
        </div>
        <p style="font-size:16px; font-weight:bold; color:#7C3AED; margin-top:14px;">✍️ Écriture et phrase :</p>
        <div style="background:#F5F3FF; border:2px dashed #7C3AED; border-radius:12px; padding:12px; font-size:14px; font-weight:bold; color:#5B21B6; line-height:2.2; text-align:center;">
            ✦ <i>la dame . une pédale . le camarade .</i><br>
            ✦ <i>adèle a copié le modèle de nicole .</i>
        </div>
        <p style="font-size:16px; font-weight:bold; color:#16A34A; margin-top:14px;">🎲 Vocabulaire & Calculs :</p>
        <div style="background:#F0FDF4; border:2px dashed #16A34A; border-radius:12px; padding:12px; font-size:14px; font-weight:bold; color:#15803D; line-height:2.2; text-align:center;">
            ✦ dé &nbsp;—&nbsp; le dodo &nbsp;—&nbsp; damier &nbsp;—&nbsp; domino &nbsp;—&nbsp; radis<br>
            ✦ 7 = 2 + 2 + 2 + 1 &nbsp;&nbsp;|&nbsp;&nbsp; 7 = 3 + 3 + 1 &nbsp;&nbsp;|&nbsp;&nbsp; 7 = 6 + 1
        </div>
    """,
    "v": """
        <p><span class="badge-date" style="background:#0284C7;">Méthode Boscher</span></p>
        <p style="font-size:22px; font-weight:900; color:#D90429; margin-top:8px;">L'avion va vite.</p>
        <p style="font-size:32px; font-weight:900; color:#E11D48; text-align:center;">v = v</p>
        <div class="cadre-contenu" style="font-size:16px; font-weight:bold; color:#0F172A; line-height:2.4; text-align:center;">
            vo . vé . vê . va . vu . ve . vi . vè .<br>
            la lo co mo ti ve . le na vi re . la vé ri té .<br>
            de vi ne . la ve . a va le . dé vo ré . vê tu . vi dé .<br>
            l'a va re . le pa vé . le rê ve . u ne vi pè re .<br>
            <span style="color:#0284C7;">la pi e vo le . é ve li ne va vi te à la ca ve .</span>
        </div>
        <p style="font-size:16px; font-weight:bold; color:#0369A1; margin-top:14px;">✍️ Écriture et phrase :</p>
        <div style="background:#F0F9FF; border:2px dashed #0284C7; border-radius:12px; padding:12px; font-size:14px; font-weight:bold; color:#075985; line-height:2.2; text-align:center;">
            ✦ <i>la vérité . vide la cuve . le navire va vite .</i><br>
            ✦ <i>éva a vu une vipère à côté d'adèle .</i>
        </div>
        <p style="font-size:16px; font-weight:bold; color:#D97706; margin-top:14px;">🚢 Vocabulaire & Calculs :</p>
        <div style="background:#FFFBEB; border:2px dashed #D97706; border-radius:12px; padding:12px; font-size:14px; font-weight:bold; color:#B45309; line-height:2.2; text-align:center;">
            ✦ navire à vapeur &nbsp;—&nbsp; vipère &nbsp;—&nbsp; cuve &nbsp;—&nbsp; avion &nbsp;—&nbsp; navets &nbsp;—&nbsp; voiles<br>
            ✦ 8 = 2 + 2 + 2 + 2 &nbsp;&nbsp;|&nbsp;&nbsp; 8 = 4 + 4 &nbsp;&nbsp;|&nbsp;&nbsp; 6 + 2 = 8 &nbsp;&nbsp;|&nbsp;&nbsp; 5 + 3 = 8
        </div>
    """,
    "s": """
        <p><span class="badge-date" style="background:#0284C7;">Méthode Boscher</span></p>
        <p style="font-size:22px; font-weight:900; color:#D90429; margin-top:8px;">Le semeur.</p>
        <p style="font-size:32px; font-weight:900; color:#E11D48; text-align:center;">s = s</p>
        <div class="cadre-contenu" style="font-size:16px; font-weight:bold; color:#0F172A; line-height:2.4; text-align:center;">
            su . sé . so . sê . si . sa . se . sè .<br>
            si mo ne . sè me . si do ni e . sa me di . sè ve .<br>
            la sè ve . le so li de . la se ri ne . la sa va te .<br>
            la sa li è re . de la sa li ve . de la sa la de .<br>
            <span style="color:#16A34A;">si mo ne a sa li sa ca pe . sa mè re la la ve ra .</span>
        </div>
        <p style="font-size:16px; font-weight:bold; color:#15803D; margin-top:14px;">✍️ Écriture et phrase :</p>
        <div style="background:#F0FDF4; border:2px dashed #16A34A; border-radius:12px; padding:12px; font-size:14px; font-weight:bold; color:#14532D; line-height:2.2; text-align:center;">
            ✦ <i>la dame arrive . la soupe de la salade .</i><br>
            ✦ <i>sidonie sèmera de la salade .</i>
        </div>
        <p style="font-size:16px; font-weight:bold; color:#E11D48; margin-top:14px;">🌱 Vocabulaire :</p>
        <div style="background:#FFF1F2; border:2px dashed #E11D48; border-radius:12px; padding:12px; font-size:14px; font-weight:bold; color:#9F1239; line-height:2.2; text-align:center;">
            ✦ le semeur &nbsp;—&nbsp; la salade &nbsp;—&nbsp; la terrine &nbsp;—&nbsp; la savate<br>
            ✦ 8 = 4 + 4 &nbsp;&nbsp;|&nbsp;&nbsp; 8 = 5 + 3 &nbsp;&nbsp;|&nbsp;&nbsp; 8 = 6 + 2 &nbsp;&nbsp;|&nbsp;&nbsp; 8 = 7 + 1
        </div>
    """,
    "b": """
        <p><span class="badge-date" style="background:#0284C7;">Méthode Boscher</span></p>
        <p style="font-size:22px; font-weight:900; color:#D90429; margin-top:8px;">La cabane du sabotier.</p>
        <p style="font-size:32px; font-weight:900; color:#E11D48; text-align:center;">b = b</p>
        <div class="cadre-contenu" style="font-size:16px; font-weight:bold; color:#0F172A; line-height:2.4; text-align:center;">
            bè . ba . be . bo . bê . bi . bé . bu .<br>
            la sa bo tiè re . du bo bo . la bê te . la ro be . le tu be .<br>
            u ne ca ra bi ne . u ne ca bi ne . de la bi è re .<br>
            lé a dé vi de la bo bi ne . bé bé a sa li sa ro be .<br>
            <span style="color:#9333EA;">le pè re d'é va bâ ti ra u ne ca ba ne so li de .</span>
        </div>
        <p style="font-size:16px; font-weight:bold; color:#7E22CE; margin-top:14px;">✍️ Écriture et phrase :</p>
        <div style="background:#FAF5FF; border:2px dashed #9333EA; border-radius:12px; padding:12px; font-size:14px; font-weight:bold; color:#581C87; line-height:2.2; text-align:center;">
            ✦ <i>bête . cabane . sabotière . lave la robe .</i><br>
            ✦ <i>adèle dévidera la bobine .</i>
        </div>
        <p style="font-size:16px; font-weight:bold; color:#C2410C; margin-top:14px;">🪵 Vocabulaire & Calculs :</p>
        <div style="background:#FFF7ED; border:2px dashed #EA580C; border-radius:12px; padding:12px; font-size:14px; font-weight:bold; color:#9A3412; line-height:2.2; text-align:center;">
            ✦ cabane &nbsp;—&nbsp; bobine &nbsp;—&nbsp; 9 sabots &nbsp;—&nbsp; bûchette &nbsp;—&nbsp; carabine<br>
            ✦ 9 = 2 + 2 + 2 + 2 + 1 &nbsp;&nbsp;|&nbsp;&nbsp; 9 = 4 + 4 + 1 &nbsp;&nbsp;|&nbsp;&nbsp; 9 = 8 + 1 &nbsp;&nbsp;|&nbsp;&nbsp; 9 = 6 + 3
        </div>
    """,
    "f": """
        <p><span class="badge-date" style="background:#0284C7;">Méthode Boscher</span></p>
        <p style="font-size:22px; font-weight:900; color:#D90429; margin-top:8px;">Éva fera du café.</p>
        <p style="font-size:32px; font-weight:900; color:#E11D48; text-align:center;">f = f</p>
        <div class="cadre-contenu" style="font-size:16px; font-weight:bold; color:#0F172A; line-height:2.4; text-align:center;">
            fu . fé . fo . fe . fê . fi . fa . fè .<br>
            ca fe tiè re . ca lo ri fè re . ca ra fe . fa mi ne .<br>
            u ne fè ve . u ne fê te . de la fa ri ne . fi ni .<br>
            la ca ba ne fu me . la lo co mo ti ve fi le vi te .<br>
            <span style="color:#D90429;">é va fe ra du ca fé . sa mè re fe ra du ba ba .</span>
        </div>
        <p style="font-size:16px; font-weight:bold; color:#B91C1C; margin-top:14px;">✍️ Écriture et phrase :</p>
        <div style="background:#FEF2F2; border:2px dashed #DC2626; border-radius:12px; padding:12px; font-size:14px; font-weight:bold; color:#991B1B; line-height:2.2; text-align:center;">
            ✦ <i>farine . fève . café . une carafe de bière .</i><br>
            ✦ <i>liliane sera à la fête de papa samedi .</i>
        </div>
        <p style="font-size:16px; font-weight:bold; color:#047857; margin-top:14px;">☕ Vocabulaire & Calculs :</p>
        <div style="background:#ECFDF5; border:2px dashed #059669; border-radius:12px; padding:12px; font-size:14px; font-weight:bold; color:#065F46; line-height:2.2; text-align:center;">
            ✦ le café &nbsp;—&nbsp; la carafe &nbsp;—&nbsp; les fèves &nbsp;—&nbsp; la farine<br>
            ✦ 9 = 10 - 1 &nbsp;&nbsp;|&nbsp;&nbsp; 10 - 9 = 1 &nbsp;&nbsp;|&nbsp;&nbsp; 9 - 3 = 6 &nbsp;&nbsp;|&nbsp;&nbsp; 9 - 6 = 3
        </div>
    """,
    "j": """
        <p><span class="badge-date" style="background:#0284C7;">Méthode Boscher</span></p>
        <p style="font-size:22px; font-weight:900; color:#D90429; margin-top:8px;">La joie au jour de l'an.</p>
        <p style="font-size:32px; font-weight:900; color:#E11D48; text-align:center;">j = j</p>
        <div class="cadre-contenu" style="font-size:16px; font-weight:bold; color:#0F172A; line-height:2.4; text-align:center;">
            jo . jé . ju . je . ja . jè . ji . jê .<br>
            u ne jo li e ju pe . bé bé ca jo le sa mè re .<br>
            je rê ve . je me lè ve . je me la ve . je dî ne .<br>
            je sè me . je fu me . je vi de la ca ra fe .<br>
            <span style="color:#0284C7;">ja ni ne fe ra u ne jo li e ro be à si mo ne .</span>
        </div>
        <p style="font-size:16px; font-weight:bold; color:#1D4ED8; margin-top:14px;">✍️ Écriture et phrase :</p>
        <div style="background:#EFF6FF; border:2px dashed #2563EB; border-radius:12px; padding:12px; font-size:14px; font-weight:bold; color:#1E40AF; line-height:2.2; text-align:center;">
            ✦ <i>je rêve . je me lave . je dîne . je cajole .</i><br>
            ✦ <i>julia a déjà réparé la robe de sa mère .</i>
        </div>
        <p style="font-size:16px; font-weight:bold; color:#B45309; margin-top:14px;">🧸 Vocabulaire & Calculs :</p>
        <div style="background:#FFFBEB; border:2px dashed #D97706; border-radius:12px; padding:12px; font-size:14px; font-weight:bold; color:#78350F; line-height:2.2; text-align:center;">
            ✦ la jupe &nbsp;—&nbsp; des jouets &nbsp;—&nbsp; des jetons &nbsp;—&nbsp; 10 jacinthes<br>
            ✦ 10 = 2 + 2 + 2 + 2 + 2 &nbsp;&nbsp;|&nbsp;&nbsp; 10 = 5 + 5 &nbsp;&nbsp;|&nbsp;&nbsp; 10 = 8 + 2 &nbsp;&nbsp;|&nbsp;&nbsp; 10 = 7 + 3
        </div>
    """,
    "g": """
        <p><span class="badge-date" style="background:#0284C7;">Méthode Boscher</span></p>
        <p style="font-size:22px; font-weight:900; color:#D90429; margin-top:8px;">Le marché aux légumes.</p>
        <p style="font-size:32px; font-weight:900; color:#E11D48; text-align:center;">g = g</p>
        <div class="cadre-contenu" style="font-size:16px; font-weight:bold; color:#0F172A; line-height:2.4; text-align:center;">
            ga . go . gu .<br>
            le lé gu me . la ga re . la ri go le . l'é ga li té .<br>
            u ne ré ga la de . u ne ga le rie . é ga ré . gâ té .<br>
            u ne fi gu re . du ma la ga . la ga le . je fa go te .<br>
            <span style="color:#2563EB;">la bê te de jé rô me ga lo pe vi te .</span>
        </div>
        <p style="font-size:16px; font-weight:bold; color:#16A34A; margin-top:14px;">✍️ Écriture et phrase :</p>
        <div style="background:#F0FDF4; border:2px dashed #16A34A; border-radius:12px; padding:12px; font-size:14px; font-weight:bold; color:#15803D; line-height:2.2; text-align:center;">
            ✦ <i>gare . galopade . une gamine . je fagote .</i><br>
            ✦ <i>émile se lavera la figure, ira à l'école .</i>
        </div>
        <p style="font-size:16px; font-weight:bold; color:#D97706; margin-top:14px;">🥕 Vocabulaire & Calculs :</p>
        <div style="background:#FFFBEB; border:2px dashed #D97706; border-radius:12px; padding:12px; font-size:14px; font-weight:bold; color:#B45309; line-height:2.2; text-align:center;">
            ✦ légumes &nbsp;—&nbsp; la gare &nbsp;—&nbsp; la galerie &nbsp;—&nbsp; la gourde<br>
            ✦ 10 - 5 = 5 &nbsp;&nbsp;|&nbsp;&nbsp; 10 - 4 = 6 &nbsp;&nbsp;|&nbsp;&nbsp; 10 - 3 = 7 &nbsp;&nbsp;|&nbsp;&nbsp; 10 - 2 = 8
        </div>
    """,
    "ch": """
        <p><span class="badge-date" style="background:#0284C7;">Méthode Boscher</span></p>
        <p style="font-size:22px; font-weight:900; color:#D90429; margin-top:8px;">Le cheval tire la charrue.</p>
        <p style="font-size:32px; font-weight:900; color:#E11D48; text-align:center;">ch = ch</p>
        <div class="cadre-contenu" style="font-size:16px; font-weight:bold; color:#0F172A; line-height:2.4; text-align:center;">
            cha . chi . che . chê . cho . chè . chu .<br>
            u ne bû che . de chê ne . la ga lo che . la chi ca ne .<br>
            la va che . le fi chu . le châ le . la che ve lu re .<br>
            je che mi ne . je bê che . je pê che . je me fâ che .<br>
            <span style="color:#C026D3;">mi che li ne a dé chi ré la po che de sa ro be .</span>
        </div>
        <p style="font-size:16px; font-weight:bold; color:#9333EA; margin-top:14px;">✍️ Écriture et phrase :</p>
        <div style="background:#FAF5FF; border:2px dashed #9333EA; border-radius:12px; padding:12px; font-size:14px; font-weight:bold; color:#6B21A8; line-height:2.2; text-align:center;">
            ✦ <i>je pèle une pêche . je fagote du chêne .</i><br>
            ✦ <i>la gamine a égaré le fichu de sa mère .</i>
        </div>
        <p style="font-size:16px; font-weight:bold; color:#DC2626; margin-top:14px;">🐴 Vocabulaire & Calculs :</p>
        <div style="background:#FEF2F2; border:2px dashed #DC2626; border-radius:12px; padding:12px; font-size:14px; font-weight:bold; color:#991B1B; line-height:2.2; text-align:center;">
            ✦ cheval &nbsp;—&nbsp; charrue &nbsp;—&nbsp; chat &nbsp;—&nbsp; ruche &nbsp;—&nbsp; 10 châtaignes<br>
            ✦ 9 + 1 = 10 &nbsp;&nbsp;|&nbsp;&nbsp; 8 + 2 = 10 &nbsp;&nbsp;|&nbsp;&nbsp; 7 + 3 = 10 &nbsp;&nbsp;|&nbsp;&nbsp; 6 + 4 = 10
        </div>
    """,
    "ou": """
        <p><span class="badge-date" style="background:#0284C7;">Méthode Boscher</span></p>
        <p style="font-size:22px; font-weight:900; color:#D90429; margin-top:8px;">La soupe aux choux.</p>
        <p style="font-size:32px; font-weight:900; color:#E11D48; text-align:center;">ou = ou</p>
        <div class="cadre-contenu" style="font-size:15px; font-weight:bold; color:#0F172A; line-height:2.4; text-align:center;">
            cou . sou . fou . chou . pou . vou . gou .<br>
            la sou piè re . la bou che . le cou de . le bi jou .<br>
            la sou cou pe . la cha lou pe . la cou tu re . la dou ve .<br>
            un fi lou . un mou le . u ne rou te . un jou jou . un sou .<br>
            la cu ve cou le . la pou le cou ve . la bou le rou le .<br>
            <span style="color:#059669;">ju le cou pe un chou , le cou cou a va lé u ne mou che .</span>
        </div>
        <p style="font-size:16px; font-weight:bold; color:#047857; margin-top:14px;">✍️ Écriture et phrase :</p>
        <div style="background:#ECFDF5; border:2px dashed #059669; border-radius:12px; padding:12px; font-size:14px; font-weight:bold; color:#065F46; line-height:2.2; text-align:center;">
            ✦ <i>la poule . une douve . une boule . un coucou .</i><br>
            ✦ <i>éliane achète un joujou , je débouche la carafe .</i><br>
            ✦ <i>ma mère coupera un chou , fera de la soupe .</i>
        </div>
        <p style="font-size:16px; font-weight:bold; color:#D97706; margin-top:14px;">🥬 Vocabulaire & Calculs :</p>
        <div style="background:#FFFBEB; border:2px dashed #D97706; border-radius:12px; padding:12px; font-size:14px; font-weight:bold; color:#B45309; line-height:2.2; text-align:center;">
            ✦ chou &nbsp;—&nbsp; soupe &nbsp;—&nbsp; marmite &nbsp;—&nbsp; toupie &nbsp;—&nbsp; 10 boules<br>
            ✦ 10 - 1 = 9 &nbsp;&nbsp;|&nbsp;&nbsp; 10 - 2 = 8 &nbsp;&nbsp;|&nbsp;&nbsp; 10 - 3 = 7 &nbsp;&nbsp;|&nbsp;&nbsp; 10 - 4 = 6
        </div>
    """,
    "on": """
        <p><span class="badge-date" style="background:#0284C7;">Méthode Boscher</span></p>
        <p style="font-size:22px; font-weight:900; color:#D90429; margin-top:8px;">Léon achète du bonbon.</p>
        <p style="font-size:32px; font-weight:900; color:#E11D48; text-align:center;">on = on</p>
        <div class="cadre-contenu" style="font-size:15px; font-weight:bold; color:#0F172A; line-height:2.4; text-align:center;">
            bon . mon . ton . son . ron . lon . gon .<br>
            con fi tu re . bâ ton . co ton . con te . ga lon . ron de .<br>
            mon ca pu chon . ton pe lo ton . un bon ja pon .<br>
            un bou ton . un gou jon . un mou ton . un bou chon .<br>
            <span style="color:#D90429;">lé on a du bon bon . é cou te le son du vi o lon .</span><br>
            <span style="color:#2563EB;">si mon a ton du son jo li mou ton .</span>
        </div>
        <p style="font-size:16px; font-weight:bold; color:#B91C1C; margin-top:14px;">✍️ Écriture et phrase :</p>
        <div style="background:#FEF2F2; border:2px dashed #DC2626; border-radius:12px; padding:12px; font-size:14px; font-weight:bold; color:#991B1B; line-height:2.2; text-align:center;">
            ✦ <i>le savon . la confiture . un bouchon . le canon .</i><br>
            ✦ <i>léon a goûté le melon . déroule ton peloton .</i><br>
            ✦ <i>léontine a déchiré le galon de son jupon .</i>
        </div>
        <p style="font-size:16px; font-weight:bold; color:#1E3A8A; margin-top:14px;">🍬 Vocabulaire & Nombres pairs :</p>
        <div style="background:#EFF6FF; border:2px dashed #2563EB; border-radius:12px; padding:12px; font-size:14px; font-weight:bold; color:#1E40AF; line-height:2.2; text-align:center;">
            ✦ un mouton &nbsp;—&nbsp; un violon &nbsp;—&nbsp; un melon &nbsp;—&nbsp; des boutons<br>
            ✦ 0 + 2 = 2 &nbsp;&nbsp;|&nbsp;&nbsp; 2 + 2 = 4 &nbsp;&nbsp;|&nbsp;&nbsp; 4 + 2 = 6 &nbsp;&nbsp;|&nbsp;&nbsp; 6 + 2 = 8 &nbsp;&nbsp;|&nbsp;&nbsp; 8 + 2 = 10
        </div>
    """,
    "oi": """
        <p><span class="badge-date" style="background:#0284C7;">Méthode Boscher</span></p>
        <p style="font-size:22px; font-weight:900; color:#D90429; margin-top:8px;">Toinon garde ses oies.</p>
        <p style="font-size:32px; font-weight:900; color:#E11D48; text-align:center;">oi = oi</p>
        <div class="cadre-contenu" style="font-size:15px; font-weight:bold; color:#0F172A; line-height:2.4; text-align:center;">
            voi . toi . boi . moi . foi . poi . noi . joi .<br>
            voi la . u ne voi tu re . u ne é toi le . hor re .<br>
            de l'a voi ne . u ne é cu moi re . u ne pi voi ne .<br>
            u ne poi re . un con voi . la boî te . la mé moi re .<br>
            la cha lou pe à voi le . u ne fi gu re tou te noi re .<br>
            <span style="color:#0284C7;">toi non a chè te ra un cou pon de toi le à la foi re .</span>
        </div>
        <p style="font-size:16px; font-weight:bold; color:#0369A1; margin-top:14px;">✍️ Écriture et phrase :</p>
        <div style="background:#F0F9FF; border:2px dashed #0284C7; border-radius:12px; padding:12px; font-size:14px; font-weight:bold; color:#075985; line-height:2.2; text-align:center;">
            ✦ <i>la mémoire . une foire . la voiture . une boîte .</i><br>
            ✦ <i>voilà du bonbon . simon a semé de l'avoine .</i><br>
            ✦ <i>toinon coupera la toile , léa fera la couette .</i>
        </div>
        <p style="font-size:16px; font-weight:bold; color:#D97706; margin-top:14px;">🦆 Vocabulaire & Nombres impairs :</p>
        <div style="background:#FFFBEB; border:2px dashed #D97706; border-radius:12px; padding:12px; font-size:14px; font-weight:bold; color:#B45309; line-height:2.2; text-align:center;">
            ✦ oie &nbsp;—&nbsp; passoire &nbsp;—&nbsp; voile &nbsp;—&nbsp; armoire &nbsp;—&nbsp; pivoine<br>
            ✦ 1 . 3 . 5 . 7 . 9 &nbsp;&nbsp;|&nbsp;&nbsp; 1 + 2 = 3 &nbsp;&nbsp;|&nbsp;&nbsp; 3 + 2 = 5 &nbsp;&nbsp;|&nbsp;&nbsp; 5 + 2 = 7 &nbsp;&nbsp;|&nbsp;&nbsp; 7 + 2 = 9
        </div>
    """,
    "an": """
        <p><span class="badge-date" style="background:#0284C7;">Méthode Boscher</span></p>
        <p style="font-size:22px; font-weight:900; color:#D90429; margin-top:8px;">Entrez dans la danse.</p>
        <p style="font-size:32px; font-weight:900; color:#E11D48; text-align:center;">an = an</p>
        <div class="cadre-contenu" style="font-size:15px; font-weight:bold; color:#0F172A; line-height:2.4; text-align:center;">
            pan . gan . man . chan . ban . can . dan .<br>
            u ne chan son . u ne man da ri ne . ma man . ma tan te .<br>
            la san té . u ne a man de . la man che . la fan fa re .<br>
            un ru ban . mon pan ta lon . un ou ra gan . an toi ne .<br>
            fan chon la ve la ban de de toi le , je cou pe la poi re .<br>
            <span style="color:#D81B60;">jean dan se ra di man che à la fê te du can ton .</span>
        </div>
        <p style="font-size:16px; font-weight:bold; color:#C026D3; margin-top:14px;">✍️ Écriture et phrase :</p>
        <div style="background:#FAF5FF; border:2px dashed #A855F7; border-radius:12px; padding:12px; font-size:14px; font-weight:bold; color:#7E22CE; line-height:2.2; text-align:center;">
            ✦ <i>la danse . une chanson . un ouragan . ma tante .</i><br>
            ✦ <i>la méchante boude . voilà la soupe fumante .</i><br>
            ✦ <i>antoine a déchiré son joli pantalon de coton .</i>
        </div>
        <p style="font-size:16px; font-weight:bold; color:#16A34A; margin-top:14px;">🍊 Vocabulaire & Moitiés :</p>
        <div style="background:#F0FDF4; border:2px dashed #16A34A; border-radius:12px; padding:12px; font-size:14px; font-weight:bold; color:#15803D; line-height:2.2; text-align:center;">
            ✦ un banc &nbsp;—&nbsp; mandarine &nbsp;—&nbsp; un ruban &nbsp;—&nbsp; anse &nbsp;—&nbsp; amandes<br>
            ✦ moitié de 2 = 1 &nbsp;&nbsp;|&nbsp;&nbsp; de 4 = 2 &nbsp;&nbsp;|&nbsp;&nbsp; de 6 = 3 &nbsp;&nbsp;|&nbsp;&nbsp; de 8 = 4 &nbsp;&nbsp;|&nbsp;&nbsp; de 10 = 5
        </div>
    """,
    "in": """
        <p><span class="badge-date" style="background:#0284C7;">Méthode Boscher</span></p>
        <p style="font-size:22px; font-weight:900; color:#D90429; margin-top:8px;">Le poteau indicateur.</p>
        <p style="font-size:32px; font-weight:900; color:#E11D48; text-align:center;">in = in</p>
        <div class="cadre-contenu" style="font-size:15px; font-weight:bold; color:#0F172A; line-height:2.4; text-align:center;">
            vin . lin . pin . fin . tin . rin . min . din .<br>
            le sa pin . le che min . le ga min . le ma rin . ma lin .<br>
            un la pin . un din don . u ne din de . le ca le pin .<br>
            la pin ta de . du bou din . le pé pin . un pan tin . du lin .<br>
            u ne re din go te noi re . an to nin fe ra du bon vin .<br>
            <span style="color:#2563EB;">le pin son chan te de bon ma tin à cô té du mou lin .</span>
        </div>
        <p style="font-size:16px; font-weight:bold; color:#1D4ED8; margin-top:14px;">✍️ Écriture et phrase :</p>
        <div style="background:#EFF6FF; border:2px dashed #2563EB; border-radius:12px; padding:12px; font-size:14px; font-weight:bold; color:#1E40AF; line-height:2.2; text-align:center;">
            ✦ <i>un calepin . du boudin . un sapin . le chemin .</i><br>
            ✦ <i>le gamin fera le pantin . le pépin de la poire .</i><br>
            ✦ <i>mon lapin a dévoré toute l'avoine de ma tante .</i>
        </div>
        <p style="font-size:16px; font-weight:bold; color:#16A34A; margin-top:14px;">🌲 Vocabulaire & Calculs :</p>
        <div style="background:#F0FDF4; border:2px dashed #16A34A; border-radius:12px; padding:12px; font-size:14px; font-weight:bold; color:#15803D; line-height:2.2; text-align:center;">
            ✦ un sapin &nbsp;—&nbsp; un dindon &nbsp;—&nbsp; 3 pintades &nbsp;—&nbsp; le moulin<br>
            ✦ 1 + 3 = 4 &nbsp;&nbsp;|&nbsp;&nbsp; 4 + 3 = 7 &nbsp;&nbsp;|&nbsp;&nbsp; 7 + 3 = 10 &nbsp;&nbsp;|&nbsp;&nbsp; 9 - 3 = 6 &nbsp;&nbsp;|&nbsp;&nbsp; 6 - 3 = 3
        </div>
    """,
    "br": """
        <p><span class="badge-date" style="background:#0284C7;">Méthode Boscher</span></p>
        <p style="font-size:13px; color:#64748B; font-weight:bold; margin:4px 0; text-align:center;">in. oi. eu. un. on. an. ou.</p>
        <p style="font-size:22px; font-weight:900; color:#D90429; margin:6px 0; text-align:center;">la chèvre broute.</p>
        <p style="font-size:30px; font-weight:900; color:#E11D48; margin:4px 0; text-align:center;">br. &nbsp; pr. &nbsp; dr. &nbsp; vr.</p>
        
        <div class="cadre-contenu" style="font-size:15px; font-weight:bold; color:#0F172A; line-height:2.2; text-align:center;">
            <span style="color:#C026D3; font-size:17px;">pro. vre. bran. droi. vri. pru. dré.</span><br><br>
            lè vre. fou dre. pro me na de. brû lu re. pro fon de.<br>
            pou dre. li è vre. bro che. bra vou re. a droi te.<br>
            la pro pre té. un ca dre. u ne cou leu vre. je bro de.<br>
            u ne bran che de sa pin. ta fi gu re se ra pro pre.<br>
            an dré, prê te-moi un li vre, la chè vre brou te le pré.<br>
            ma man a pré pa ré un bon pâ té de li è vre.
        </div>

        <p style="font-size:16px; font-weight:bold; color:#0D47A1; margin-top:12px;">✍️ Écriture courante (cursive) :</p>
        <div style="background:#F0F9FF; border:2px dashed #0284C7; border-radius:12px; padding:12px; font-size:14px; font-style:italic; font-weight:bold; color:#0369A1; line-height:2.1; text-align:left;">
            un lièvre. une prune. la foudre. je brode.<br>
            maman achète du poivre. voilà la broche.<br>
            andré a vu une couleuvre à la promenade.
        </div>

        <p style="font-size:16px; font-weight:bold; color:#16A34A; margin-top:12px;">🖼️ Objets & Calculs :</p>
        <div style="background:#F0FDF4; border:2px dashed #16A34A; border-radius:12px; padding:12px; font-size:13px; font-weight:bold; color:#15803D; line-height:2;">
            ✦ un cadre &nbsp;|&nbsp; ✦ une couleuvre &nbsp;|&nbsp; ✦ des prunes<br>
            <b>11 = 10 + 1</b><br>
            11 = 9 + 2 &nbsp;&nbsp;|&nbsp;&nbsp; 11 = 8 + 3 &nbsp;&nbsp;|&nbsp;&nbsp; 3 + 8 = 11 &nbsp;&nbsp;|&nbsp;&nbsp; 1 + 10 = 11
        </div>
    """,
    "fr": """
        <p><span class="badge-date" style="background:#0284C7;">Méthode Boscher</span></p>
        <p style="font-size:13px; color:#64748B; font-weight:bold; margin:4px 0; text-align:center;">eu. vr. un. ou. pr. oi. br. on. dr. an. on.</p>
        <p style="font-size:22px; font-weight:900; color:#D90429; margin:6px 0; text-align:center;">sous la grêle.</p>
        <p style="font-size:30px; font-weight:900; color:#E11D48; margin:4px 0; text-align:center;">fr. &nbsp; tr. &nbsp; cr. &nbsp; gr.</p>
        
        <div class="cadre-contenu" style="font-size:15px; font-weight:bold; color:#0F172A; line-height:2.2; text-align:center;">
            <span style="color:#C026D3; font-size:17px;">croi. tre. grin. frè. tran. gré. crin.</span><br><br>
            la grê le. un a bri. du cha grin. un li tre. un fri pon.<br>
            vi tre. sou fre. é cri tu re. cru che. gran di. dé grin go lé.<br>
            tran che. fri tu re. gri ve. fre lon. croû ton. su cre. croî tre.<br>
            la fou dre gron de. mon frè re é cri ra à no tre tan te.<br>
            je bro de seu le u ne cra va te. ou vre la fe nê tre.<br>
            vo tre ca ma ra de a sa li la gra vu re de son li vre.
        </div>

        <p style="font-size:16px; font-weight:bold; color:#991B1B; margin-top:12px;">✍️ Écriture courante (cursive) :</p>
        <div style="background:#FEF2F2; border:2px dashed #DC2626; border-radius:12px; padding:12px; font-size:14px; font-style:italic; font-weight:bold; color:#991B1B; line-height:2.1; text-align:left;">
            la friture. du pétrole. un croûton. de la grêle.<br>
            votre jeune frère a du chagrin. la cravate brune.<br>
            la montre de votre neveu a un joli cadran.
        </div>
    """,
    "bl": """
        <p><span class="badge-date" style="background:#0284C7;">Méthode Boscher</span></p>
        <p style="font-size:13px; color:#64748B; font-weight:bold; margin:4px 0; text-align:center;">in. eu. an. tr. gr. in. oi. dr. pr. on. ou. br.</p>
        <p style="font-size:22px; font-weight:900; color:#D90429; margin:6px 0; text-align:center;">andré joue de la flûte.</p>
        <p style="font-size:30px; font-weight:900; color:#E11D48; margin:4px 0; text-align:center;">bl. &nbsp; pl. &nbsp; fl.</p>
        
        <div class="cadre-contenu" style="font-size:15px; font-weight:bold; color:#0F172A; line-height:2.2; text-align:center;">
            <span style="color:#C026D3; font-size:17px;">pla. blé. fleu. bli. plan. flo. plu. flé.</span><br><br>
            plan che. meu ble. éta bli. ta ble. flû te. plu me.<br>
            trè fle. fla con. pla ta ne. o bli gai toi re. blon de. flé tri.<br>
            un fleu ve. u ne fa ble. je pleu re. je plan te un pin.<br>
            le feu ron fle. du sa ble fin. la plan te fleu ri ra.<br>
            la meu niè re mou dra le blé. de la dou blu re blan che.<br>
            flo ra a trou vé son pro blè me seu le. bra vo flo ra.
        </div>
    """,
    "cl": """
        <p><span class="badge-date" style="background:#0284C7;">Méthode Boscher</span></p>
        <p style="font-size:13px; color:#64748B; font-weight:bold; margin:4px 0; text-align:center;">fr. un. tr. pl. on. an. bl. oi. eu. fr. ou. in.</p>
        <p style="font-size:22px; font-weight:900; color:#D90429; margin:6px 0; text-align:center;">la demeure de mon oncle.</p>
        <p style="font-size:30px; font-weight:900; color:#E11D48; margin:4px 0; text-align:center;">cl. &nbsp; gl.</p>
        
        <div class="cadre-contenu" style="font-size:15px; font-weight:bold; color:#0F172A; line-height:2.2; text-align:center;">
            <span style="color:#C026D3; font-size:17px;">glan. clé. glou. clo. gloi. cla. cloi.</span><br><br>
            clô tu re. é glan ti ne. bou cle. on gle. ré cla mé.<br>
            gloi re. glo be. clé ma ti te. trin gle. cla po té. clo re.<br>
            un clou. l'é pin gle. le glou ton. la clo che. je gla ne.<br>
            le glou glou du fla con. mon on cle a un é ta bli.<br>
            la voi le du na vi re se gon fle. la fou dre é cla te.<br>
            la clé ma ti te cou vre la clô tu re du jar din.
        </div>
    """,
    "ar": """
        <p><span class="badge-date" style="background:#0284C7;">Méthode Boscher</span></p>
        <p style="font-size:13px; color:#64748B; font-weight:bold; margin:4px 0; text-align:center;">oi. fl. an. vr. pl. in. cr. el. eu. bl. on. dr.</p>
        <p style="font-size:22px; font-weight:900; color:#D90429; margin:6px 0; text-align:center;">le fleuve déborde.</p>
        <p style="font-size:30px; font-weight:900; color:#E11D48; margin:4px 0; text-align:center;">ar. &nbsp; or. &nbsp; ir. &nbsp; ur.</p>
        
        <div class="cadre-contenu" style="font-size:15px; font-weight:bold; color:#0F172A; line-height:2.2; text-align:center;">
            <span style="color:#C026D3; font-size:17px;">char. cor. gar. por. sur. bor. vrir.</span><br><br>
            jar din. ar bre. por te. bor du re. cor ne. ou vrir. sor tir.<br>
            mar ché. mar mi te. sar di ne. char don. é cor ché. bar bu.<br>
            la cor de. du char bon. u ne ar moi re. dor mir. mor dre.<br>
            mar ti ne re gar de sur la por te. mé dor te mor dra.<br>
            le fleu ve a dé bor dé sur le jar din plan té.<br>
            por te la mou tar de, le su cre, la crè me sur la ta ble.
        </div>
    """,
    "al": """
        <p><span class="badge-date" style="background:#0284C7;">Méthode Boscher</span></p>
        <p style="font-size:13px; color:#64748B; font-weight:bold; margin:4px 0; text-align:center;">vr. ir. in. cl. or. an. gr. un. ur. bl. ar. eu.</p>
        <p style="font-size:22px; font-weight:900; color:#D90429; margin:6px 0; text-align:center;">le maréchal ferre le cheval.</p>
        <p style="font-size:30px; font-weight:900; color:#E11D48; margin:4px 0; text-align:center;">al. &nbsp; il. &nbsp; ol. &nbsp; ul.</p>
        
        <div class="cadre-contenu" style="font-size:15px; font-weight:bold; color:#0F172A; line-height:2.2; text-align:center;">
            <span style="color:#C026D3; font-size:17px;">bal. col. fil. bol. mal. vol. nul. val.</span><br><br>
            a ni mal. bo cal. cal cul. a vril. ré col te. cou til.<br>
            car na val. ca nal. in sul te. bru tal. ma ti nal. un bal.<br>
            un vol can. un gril. u ne cul bu te. un bol. je val se.<br>
            jean bri de son che val. mon lo cal se ra a gré a ble.<br>
            clo til de boi ra un bol de crè me. j'a chè ve mon cal cul.<br>
            le ma ré chal cou pe la cor ne du che val.
        </div>
    """,
    "en": """
        <p><span class="badge-date" style="background:#0284C7;">Méthode Boscher</span></p>
        <p style="font-size:22px; font-weight:900; color:#D90429; margin-top:8px;">Le vent souffle.</p>
        <p style="font-size:32px; font-weight:900; color:#E11D48; text-align:center;">en = en</p>

        <div class="cadre-contenu" style="font-size:16px; font-weight:bold; color:#0F172A; line-height:2.4; text-align:center;">
            pen . gen . men . chen . ben . ten . ren .<br>
            le ven t . la den te . un ser pen t . la gen tian e .<br>
            une cen taine . un quen ouille . la tor ren te .<br>
            <span style="color:#2563EB;">le ven t souf fle for t sur le gran d sa pin .</span>
        </div>
    """
}

@app.route("/methode-boscher/<lecon>")
def page_lecon_boscher(lecon):
    corps = BOSCHER_CONTENUS.get(lecon, "<p>Leçon introuvable</p>")
    html = f"""
        <div style="text-align:center;">
            {corps}
        </div>
        <div style="text-align:center; margin-top:16px;">
            <a href="/methode-boscher" class="btn-retour">← Revenir à la Méthode Boscher</a>
        </div>
    """
    return afficher(html)

# =============================================================================
# SECTION LEÇONS DE CHOSE
# =============================================================================
@app.route("/lecons-de-chose")
def page_lecons_de_chose():
    html = """
        <div class="cadre-menu">
            <h1 class="titre-principal" id="titre-chose">
                Leçons de chose<br>
                <span class="sous-titre-selection" id="sous-titre-chose">Choisissez une leçon</span>
            </h1>

            <button type="button" class="btn-rose btn-option" data-url="/lecons-de-chose/nagent" data-titre="LES ANIMAUX QUI NAGENT.">LES ANIMAUX QUI NAGENT.</button>
            <button type="button" class="btn-rose btn-option" data-url="/lecons-de-chose/volent" data-titre="LES ANIMAUX QUI VOLENT.">LES ANIMAUX QUI VOLENT.</button>
            <button type="button" class="btn-rose btn-option" data-url="/lecons-de-chose/marchent" data-titre="LES ANIMAUX QUI MARCHENT.">LES ANIMAUX QUI  MARCHENT.</button>
            <button type="button" class="btn-rose btn-option" data-url="/lecons-de-chose/rampent" data-titre="LES ANIMAUX QUI RAMPENT.">LES ANIMAUX QUI RAMPENT.</button>
            <button type="button" class="btn-rose btn-option" data-url="/lecons-de-chose/sautent" data-titre="LES ANIMAUX QUI SAUTENT">LES ANIMAUX QUI SAUTENT</button>

            <button type="button" id="btn-valider" class="btn-choose">➜ Choose</button>
            <a href="/" class="btn-retour">← Revenir au choix</a>
        </div>

        <script>
            let urlChoisie = "/lecons-de-chose/nagent";
            const boutons = document.querySelectorAll('.btn-option');
            const sousTitre = document.getElementById('sous-titre-chose');
            const btnValider = document.getElementById('btn-valider');

            boutons[0].classList.add('selected');
            sousTitre.textContent = boutons[0].getAttribute('data-titre');

            boutons.forEach(b => {
                b.addEventListener('click', () => {
                    boutons.forEach(x => x.classList.remove('selected'));
                    b.classList.add('selected');
                    urlChoisie = b.getAttribute('data-url');
                    sousTitre.textContent = b.getAttribute('data-titre');
                });
            });

            btnValider.addEventListener('click', () => {
                window.location.href = urlChoisie;
            });
        </script>
    """
    return afficher(html)

@app.route("/lecons-de-chose/nagent")
def page_chose_nagent():
    html = """
        <div style="text-align:center;">
            <span class="badge-date" style="background:#0284C7;">📅 Mercredi 01 Octobre 2026</span>
            <div class="titre-lecon" style="color:#D90429;">LES ANIMAUX QUI NAGENT</div>
        </div>

        <div style="background:#E0F2FE; border-left:5px solid #0284C7; border-radius:10px; padding:12px; font-size:14px; line-height:2; color:#0369A1; margin-bottom:14px;">
            ✦ <b>Définition :</b> Les animaux qui nagent sont des animaux qui se déplacent dans l'eau. Ils utilisent généralement leurs <b>nageoires</b> ou leurs <b>pattes palmées</b> pour nager et se déplacer.
        </div>

        <p style="font-size:16px; font-weight:800; color:#0D47A1; margin-bottom:8px;">🐟 Les animaux qui nagent :</p>
        <div style="background:#FFFFFF; border:3px solid #80DEEA; border-radius:14px; padding:14px; font-size:15px; font-weight:bold; color:#0F172A; line-height:2.4;">
            ✦ <b style="color:#0284C7;">le poisson</b> &nbsp;&nbsp;|&nbsp;&nbsp; ✦ <b style="color:#0284C7;">le dauphin</b><br>
            ✦ <b style="color:#0284C7;">le requin</b> &nbsp;&nbsp;&nbsp;&nbsp;|&nbsp;&nbsp; ✦ <b style="color:#0284C7;">le phoque</b><br>
            ✦ <b style="color:#0284C7;">le crabe</b> &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;|&nbsp;&nbsp; ✦ <b style="color:#0284C7;">l'anguille</b><br>
            ✦ <b style="color:#0284C7;">la tortue de mer</b> &nbsp;&nbsp;|&nbsp;&nbsp; ✦ <b style="color:#0284C7;">la baleine</b><br>
            ✦ <b style="color:#0284C7;">le crocodile</b> (dans l'eau) &nbsp;&nbsp;|&nbsp;&nbsp; ✦ <b style="color:#0284C7;">le canard</b>
        </div>

        <div style="text-align:center;">
            <a href="/lecons-de-chose" class="btn-retour">← Revenir aux Leçons de chose</a>
        </div>
    """
    return afficher(html)

@app.route("/lecons-de-chose/volent")
def page_chose_volent():
    html = """
        <div style="text-align:center;">
            <span class="badge-date" style="background:#0284C7;">📅 Vendredi 03 Octobre 2026</span>
            <div class="titre-lecon" style="color:#D90429;">LES ANIMAUX QUI VOLENT</div>
        </div>

        <div style="background:#FEF3C7; border-left:5px solid #F59E0B; border-radius:10px; padding:12px; font-size:14px; line-height:2; color:#92400E; margin-bottom:14px;">
            ✦ <b>Définition :</b> Les animaux qui volent sont des animaux qui ont des <b>ailes</b> pour se déplacer dans l'air.
        </div>

        <p style="font-size:16px; font-weight:800; color:#B45309; margin-bottom:8px;">🦅 1. Les oiseaux et mammifères volants :</p>
        <div style="background:#FFFFFF; border:3px solid #80DEEA; border-radius:14px; padding:12px; font-size:15px; font-weight:bold; color:#0F172A; line-height:2.3;">
            ✦ <b style="color:#EA580C;">le pigeon</b> &nbsp;&nbsp;|&nbsp;&nbsp; ✦ <b style="color:#EA580C;">l'aigle</b><br>
            ✦ <b style="color:#EA580C;">l'hirondelle</b> &nbsp;&nbsp;|&nbsp;&nbsp; ✦ <b style="color:#EA580C;">la chauve-souris</b><br>
            ✦ <b style="color:#EA580C;">le perroquet</b> &nbsp;&nbsp;|&nbsp;&nbsp; ✦ <b style="color:#EA580C;">le canard sauvage</b>
        </div>

        <p style="font-size:16px; font-weight:800; color:#15803D; margin-top:14px; margin-bottom:8px;">🦋 2. Les insectes volants :</p>
        <div style="background:#F0FDF4; border:2px dashed #16A34A; border-radius:12px; padding:12px; font-size:14px; font-weight:bold; color:#166534; line-height:2.2;">
            ✦ <b>le papillon</b> &nbsp;—&nbsp; ✦ <b>l'abeille</b> &nbsp;—&nbsp; ✦ <b>la mouche</b><br>
            ✦ <b>la libellule</b> &nbsp;—&nbsp; ✦ <b>la coccinelle</b> &nbsp;—&nbsp; ✦ <b>le moustique</b> &nbsp;—&nbsp; ✦ <b>la sauterelle</b>
        </div>

        <div style="text-align:center;">
            <a href="/lecons-de-chose" class="btn-retour">← Revenir aux Leçons de chose</a>
        </div>
    """
    return afficher(html)

@app.route("/lecons-de-chose/marchent")
def page_chose_marchent():
    html = """
        <div style="text-align:center;">
            <span class="badge-date" style="background:#0284C7;">📅 Mercredi 01 Octobre 2026</span>
            <div class="titre-lecon" style="color:#D90429;">LES ANIMAUX QUI MARCHENT</div>
        </div>

        <div style="background:#F3E8FF; border-left:5px solid #9333EA; border-radius:10px; padding:12px; font-size:14px; line-height:2; color:#6B21A8; margin-bottom:14px;">
            ✦ <b>Définition :</b> Les animaux qui marchent sont des animaux terrestres qui se déplacent sur la terre ferme à l'aide de leurs <b>pattes</b> (2 pattes ou 4 pattes).
        </div>

        <p style="font-size:16px; font-weight:800; color:#7E22CE; margin-bottom:8px;">🐾 Les animaux qui marchent :</p>
        <div style="background:#FFFFFF; border:3px solid #80DEEA; border-radius:14px; padding:14px; font-size:14px; font-weight:bold; color:#0F172A; line-height:2.4;">
            ✦ <b style="color:#7C3AED;">le chat</b> &nbsp;&nbsp;|&nbsp;&nbsp; ✦ <b style="color:#7C3AED;">le chien</b> &nbsp;&nbsp;|&nbsp;&nbsp; ✦ <b style="color:#7C3AED;">la chèvre</b><br>
            ✦ <b style="color:#7C3AED;">le lion</b> &nbsp;&nbsp;|&nbsp;&nbsp; ✦ <b style="color:#7C3AED;">le tigre</b> &nbsp;&nbsp;|&nbsp;&nbsp; ✦ <b style="color:#7C3AED;">le léopard</b><br>
            ✦ <b style="color:#7C3AED;">le cheval</b> &nbsp;&nbsp;|&nbsp;&nbsp; ✦ <b style="color:#7C3AED;">le dromadaire</b> &nbsp;&nbsp;|&nbsp;&nbsp; ✦ <b style="color:#7C3AED;">le zèbre</b><br>
            ✦ <b style="color:#7C3AED;">l'éléphant</b> &nbsp;&nbsp;|&nbsp;&nbsp; ✦ <b style="color:#7C3AED;">la girafe</b> &nbsp;&nbsp;|&nbsp;&nbsp; ✦ <b style="color:#7C3AED;">le cerf</b>
        </div>

        <div style="text-align:center;">
            <a href="/lecons-de-chose" class="btn-retour">← Revenir aux Leçons de chose</a>
        </div>
    """
    return afficher(html)

@app.route("/lecons-de-chose/rampent")
def page_chose_rampent():
    html = """
        <div style="text-align:center;">
            <span class="badge-date" style="background:#0284C7;">📅 Mercredi 10 Octobre 2026</span>
            <div class="titre-lecon" style="color:#D90429;">LES ANIMAUX QUI RAMPENT</div>
        </div>

        <div style="background:#ECFDF5; border-left:5px solid #059669; border-radius:10px; padding:12px; font-size:14px; line-height:2; color:#065F46; margin-bottom:14px;">
            ✦ <b>Définition :</b> Les animaux qui rampent sont des animaux qui n'ont pas de pattes ou qui ont de très petites pattes, et qui utilisent leur <b>ventre</b> pour avancer et se déplacer.
        </div>

        <p style="font-size:16px; font-weight:800; color:#047857; margin-bottom:8px;">🐍 Les animaux qui rampent :</p>
        <div style="background:#FFFFFF; border:3px solid #80DEEA; border-radius:14px; padding:14px; font-size:15px; font-weight:bold; color:#0F172A; line-height:2.4;">
            ✦ <b style="color:#059669;">le serpent</b> &nbsp;&nbsp;|&nbsp;&nbsp; ✦ <b style="color:#059669;">le ver de terre</b><br>
            ✦ <b style="color:#059669;">l'escargot</b> &nbsp;&nbsp;|&nbsp;&nbsp; ✦ <b style="color:#059669;">la chenille</b><br>
            ✦ <b style="color:#059669;">le lézard</b> &nbsp;&nbsp;&nbsp;&nbsp;|&nbsp;&nbsp; ✦ <b style="color:#059669;">la tortue</b>
        </div>

        <div style="text-align:center;">
            <a href="/lecons-de-chose" class="btn-retour">← Revenir aux Leçons de chose</a>
        </div>
    """
    return afficher(html)

@app.route("/lecons-de-chose/sautent")
def page_chose_sautent():
    html = """
        <div style="text-align:center;">
            <span class="badge-date" style="background:#0284C7;">📅 Semaine du Vendredi 20 Novembre 2026</span>
            <div class="titre-lecon" style="color:#D90429;">LES ANIMAUX QUI SAUTENT</div>
        </div>

        <div style="background:#FEF3C7; border-left:5px solid #D97706; border-radius:10px; padding:12px; font-size:14px; line-height:2; color:#92400E; margin-bottom:14px;">
            ✦ <b>Définition :</b> Les animaux qui <b>sautent</b> sont des animaux qui ont des <b>pattes ou des ailes</b>, mais ils se déplacent en sautant.
        </div>

        <p style="font-size:16px; font-weight:800; color:#0D47A1; margin-bottom:8px;">🦘 Exemples d'animaux qui sautent :</p>
        <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(150px, 1fr)); gap:10px; margin-bottom:16px;">
            <div style="background:#ECFDF5; border:2px solid #10B981; border-radius:12px; padding:10px; text-align:center; font-weight:bold; color:#065F46;">
                <div style="font-size:28px;">🐸</div>
                La grenouille
            </div>
            <div style="background:#FFF7ED; border:2px solid #F97316; border-radius:12px; padding:10px; text-align:center; font-weight:bold; color:#9A3412;">
                <div style="font-size:28px;">🦘</div>
                le kangourou
            </div>
            <div style="background:#FEF2F2; border:2px solid #F43F5E; border-radius:12px; padding:10px; text-align:center; font-weight:bold; color:#9F1239;">
                <div style="font-size:28px;">🐇</div>
                le lapin
            </div>
            <div style="background:#F0F9FF; border:2px solid #0284C7; border-radius:12px; padding:10px; text-align:center; font-weight:bold; color:#075985;">
                <div style="font-size:28px;">🦗</div>
                Le grillon
            </div>
            <div style="background:#F7FEE7; border:2px solid #65A30D; border-radius:12px; padding:10px; text-align:center; font-weight:bold; color:#3F6212;">
                <div style="font-size:28px;">🦗</div>
                le criquet
            </div>
            <div style="background:#FAF5FF; border:2px solid #9333EA; border-radius:12px; padding:10px; text-align:center; font-weight:bold; color:#6B21A8;">
                <div style="font-size:28px;">🪲</div>
                la puce
            </div>
        </div>

        <p style="font-size:15px; font-weight:800; color:#7E22CE; margin-bottom:8px;">🖍️ Colorie les animaux qui marchent et écris leurs noms en bas :</p>
        <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(150px, 1fr)); gap:10px; background:#FFFFFF; border:3px solid #80DEEA; border-radius:14px; padding:12px; margin-bottom:16px;">
            <div style="background:#FEF9C3; border:2px solid #EAB308; border-radius:10px; padding:10px; text-align:center;">
                <div style="font-size:26px;">🦆</div>
                <b style="color:#15803D;">le canard</b><br><span style="font-size:11px; color:#65A30D;">✓ Colorié (marche)</span>
            </div>
            <div style="background:#F3E8FF; border:2px solid #A855F7; border-radius:10px; padding:10px; text-align:center;">
                <div style="font-size:26px;">🪲</div>
                <b style="color:#7E22CE;">la mante</b><br><span style="font-size:11px; color:#9333EA;">✓ Coloriée (marche)</span>
            </div>
            <div style="background:#FFEDD5; border:2px solid #F97316; border-radius:10px; padding:10px; text-align:center;">
                <div style="font-size:26px;">🐪</div>
                <b style="color:#C2410C;">le chameau</b><br><span style="font-size:11px; color:#EA580C;">✓ Colorié (marche)</span>
            </div>
            <div style="background:#E2E8F0; border:2px solid #475569; border-radius:10px; padding:10px; text-align:center;">
                <div style="font-size:26px;">🐄</div>
                <b style="color:#1E293B;">la vache</b><br><span style="font-size:11px; color:#475569;">✓ Coloriée (marche)</span>
            </div>
            <div style="background:#F8FAFC; border:2px dashed #CBD5E1; border-radius:10px; padding:10px; text-align:center; color:#64748B;">
                <div style="font-size:26px;">🦈</div>
                le requin<br><span style="font-size:11px;">(nage — non colorié)</span>
            </div>
            <div style="background:#F8FAFC; border:2px dashed #CBD5E1; border-radius:10px; padding:10px; text-align:center; color:#64748B;">
                <div style="font-size:26px;">🐢</div>
                la tortue<br><span style="font-size:11px;">(non coloriée)</span>
            </div>
        </div>

        <div style="text-align:center;">
            <a href="/lecons-de-chose" class="btn-retour">← Revenir aux Leçons de chose</a>
        </div>
    """
    return afficher(html)

# =============================================================================
# FRANÇAIS - MENUS
# =============================================================================
@app.route("/francais/lecons")
def page_francais_lecons():
    html = """
        <div class="cadre-menu">
            <h1 class="titre-principal" id="titre-fr-lecons">
                Français — Leçons<br>
                <span class="sous-titre-selection" id="sous-titre-fr-lecons">Choisissez une matière</span>
            </h1>

            <button type="button" class="btn-rose btn-option" data-url="/francais/lecons/orthographe" data-titre="Orthographe">Orthographe</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/lecons/conjugaison" data-titre="Conjugaison">Conjugaison</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/lecons/grammaire" data-titre="Grammaire">Grammaire</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/lecons/vocabulaire" data-titre="Vocabulaire">Vocabulaire</button>

            <button type="button" id="btn-valider" class="btn-choose">➜ Choose</button>
            <a href="/programme?matiere=Francais" class="btn-retour">← Revenir</a>
        </div>

        <script>
            let urlChoisie = "/francais/lecons/orthographe";
            const boutons = document.querySelectorAll('.btn-option');
            const sousTitre = document.getElementById('sous-titre-fr-lecons');
            const btnValider = document.getElementById('btn-valider');

            boutons[0].classList.add('selected');
            sousTitre.textContent = boutons[0].getAttribute('data-titre');

            boutons.forEach(b => {
                b.addEventListener('click', () => {
                    boutons.forEach(x => x.classList.remove('selected'));
                    b.classList.add('selected');
                    urlChoisie = b.getAttribute('data-url');
                    sousTitre.textContent = b.getAttribute('data-titre');
                });
            });

            btnValider.addEventListener('click', () => {
                window.location.href = urlChoisie;
            });
        </script>
    """
    return afficher(html)

@app.route("/francais/exercices")
def page_francais_exercices():
    html = """
        <div class="cadre-menu">
            <h1 class="titre-principal" id="titre-fr-exercices">
                Français — Exercices<br>
                <span class="sous-titre-selection" id="sous-titre-fr-exercices">Choisissez une option</span>
            </h1>

            <button type="button" class="btn-rose btn-option" data-url="/francais/exercices/orthographe" data-titre="Orthographe">Orthographe</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/exercices/conjugaison" data-titre="Conjugaison">Conjugaison</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/exercices/grammaire" data-titre="Grammaire">Grammaire</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/exercices/vocabulaire" data-titre="Vocabulaire">Vocabulaire</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/exercices/dictee" data-titre="Dictée préparée">Dictée préparée</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/exercices/ecriture-copie" data-titre="Ecriture et copie">Ecriture et copie</button>

            <button type="button" id="btn-valider" class="btn-choose">➜ Choose</button>
            <a href="/programme?matiere=Francais" class="btn-retour">← Revenir</a>
        </div>

        <script>
            let urlChoisie = "/francais/exercices/orthographe";
            const boutons = document.querySelectorAll('.btn-option');
            const sousTitre = document.getElementById('sous-titre-fr-exercices');
            const btnValider = document.getElementById('btn-valider');

            boutons[0].classList.add('selected');
            sousTitre.textContent = boutons[0].getAttribute('data-titre');

            boutons.forEach(b => {
                b.addEventListener('click', () => {
                    boutons.forEach(x => x.classList.remove('selected'));
                    b.classList.add('selected');
                    urlChoisie = b.getAttribute('data-url');
                    sousTitre.textContent = b.getAttribute('data-titre');
                });
            });

            btnValider.addEventListener('click', () => {
                window.location.href = urlChoisie;
            });
        </script>
    """
    return afficher(html)

# =============================================================================
# FRANÇAIS - LEÇONS D'ORTHOGRAPHE (AVEC LA SUITE DU SON AR DANS LA MÊME LEÇON)
# =============================================================================
@app.route("/francais/lecons/orthographe")
def page_lecons_orthographe():
    html = """
        <div class="cadre-menu">
            <h1 class="titre-principal" id="titre-ortho">
                Leçons d'Orthographe<br>
                <span class="sous-titre-selection" id="sous-titre-ortho">Choisissez une leçon</span>
            </h1>

            <button type="button" class="btn-rose btn-option" data-url="/francais/lecons/orthographe/son-i" data-titre='Le son "i".'>Le son "i".</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/lecons/orthographe/son-e" data-titre='Le son "e".'>Le son "e".</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/lecons/orthographe/son-ar" data-titre="Le son ar">Le son ar</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/lecons/orthographe/son-or" data-titre="Le son or">Le son or</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/lecons/orthographe/articles-definis" data-titre="Les articles définis">Les articles définis</button>

            <button type="button" id="btn-valider" class="btn-choose">➜ Choose</button>
            <a href="/francais/lecons" class="btn-retour">← Revenir aux leçons de Français</a>
        </div>

        <script>
            let urlChoisie = "/francais/lecons/orthographe/son-i";
            const boutons = document.querySelectorAll('.btn-option');
            const sousTitre = document.getElementById('sous-titre-ortho');
            const btnValider = document.getElementById('btn-valider');

            boutons[0].classList.add('selected');
            sousTitre.textContent = boutons[0].getAttribute('data-titre');

            boutons.forEach(b => {
                b.addEventListener('click', () => {
                    boutons.forEach(x => x.classList.remove('selected'));
                    b.classList.add('selected');
                    urlChoisie = b.getAttribute('data-url');
                    sousTitre.textContent = b.getAttribute('data-titre');
                });
            });

            btnValider.addEventListener('click', () => {
                window.location.href = urlChoisie;
            });
        </script>
    """
    return afficher(html)

@app.route("/francais/lecons/orthographe/son-i")
def page_lecon_ortho_son_i():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Jeudi 17 Septembre 2026</span>
            <div class="titre-lecon">📖 Orthographe : Le son « i »</div>
        </div>
        <div class="cadre-contenu">
            ✦ <b>i :</b> une amie &nbsp;—&nbsp; une épicerie &nbsp;—&nbsp; la pluie &nbsp;—&nbsp; la chemise<br>
            ✦ <b>y :</b> <b style="color:#0D47A1;">Lyon</b> &nbsp;—&nbsp; le <b style="color:#0D47A1;">paddy</b> &nbsp;—&nbsp; la <b style="color:#0D47A1;">pyramide</b> &nbsp;—&nbsp; le <b style="color:#0D47A1;">pyjama</b><br>
            ✦ <b>it :</b> le <b style="color:#D81B60;">lit</b> &nbsp;—&nbsp; un hab<b style="color:#D81B60;">it</b> &nbsp;—&nbsp; la nu<b style="color:#D81B60;">it</b> &nbsp;—&nbsp; le fru<b style="color:#D81B60;">it</b><br>
            ✦ <b>ie :</b> la v<b style="color:#1B5E20;">ie</b> &nbsp;—&nbsp; Mar<b style="color:#1B5E20;">ie</b> &nbsp;—&nbsp; le paraplu<b style="color:#1B5E20;">ie</b><br>
            ✦ <b>î :</b> une <b style="color:#E65100;">île</b> &nbsp;—&nbsp; une ab<b style="color:#E65100;">î</b>me<br>
            ✦ <b>is :</b> la sour<b style="color:#6A1B9A;">is</b> &nbsp;—&nbsp; Par<b style="color:#6A1B9A;">is</b> &nbsp;—&nbsp; un tap<b style="color:#6A1B9A;">is</b><br>
            ✦ <b>id :</b> le n<b style="color:#00838F;">id</b> &nbsp;&nbsp;|&nbsp;&nbsp; ✦ <b>iz :</b> le r<b style="color:#00838F;">iz</b><br>
            ✦ <b>h (muet) :</b> un <b style="color:#C2185B;">hibou</b> &nbsp;—&nbsp; l'<b style="color:#C2185B;">hirondelle</b>
        </div>
        <div style="background:#E1F5FE; border-radius:12px; padding:10px; font-size:14px; color:#0D47A1; font-weight:bold;">
            💡 <b>Règle :</b> Le son « i » peut s'écrire simplement <i>i</i> ou <i>y</i>, mais aussi avec des lettres muettes finales comme <i>it, is, id, iz, ie</i> !
        </div>
        <div style="text-align:center;">
            <a href="/francais/lecons/orthographe" class="btn-retour">← Revenir aux Leçons d'Orthographe</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/lecons/orthographe/son-e")
def page_lecon_ortho_son_e():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Lundi 12 Octobre 2026</span>
            <div class="titre-lecon">📖 Orthographe : Le son « e »</div>
        </div>
        <div class="cadre-contenu">
            ✦ <b>e :</b> l<b style="color:#0D47A1;">e</b> m<b style="color:#0D47A1;">e</b>nu &nbsp;—&nbsp; la capitain<b style="color:#0D47A1;">e</b> &nbsp;—&nbsp; p<b style="color:#0D47A1;">e</b>tit<b style="color:#0D47A1;">e</b> prom<b style="color:#0D47A1;">e</b>nad<b style="color:#0D47A1;">e</b><br>
            ✦ <b>eu :</b> le j<b style="color:#D81B60;">eu</b> &nbsp;—&nbsp; nev<b style="color:#D81B60;">eu</b> &nbsp;—&nbsp; av<b style="color:#D81B60;">eu</b>gle &nbsp;—&nbsp; fl<b style="color:#D81B60;">eu</b>ve &nbsp;—&nbsp; je pl<b style="color:#D81B60;">eu</b>re<br>
            ✦ <b>oeu :</b> un <b style="color:#1B5E20;">oeu</b>f &nbsp;—&nbsp; un b<b style="color:#1B5E20;">oeu</b>f &nbsp;—&nbsp; le n<b style="color:#1B5E20;">oeu</b>d &nbsp;—&nbsp; une s<b style="color:#1B5E20;">oeu</b>r &nbsp;—&nbsp; un c<b style="color:#1B5E20;">oeu</b>r<br>
            ✦ <b>oei :</b> un <b style="color:#E65100;">oei</b>l
        </div>
        <div style="background:#FFF9C4; border-radius:12px; padding:10px; font-size:14px; color:#E65100; font-weight:bold;">
            🔍 <b>Remarque :</b> Les graphies <i>eu</i> et <i>oeu</i> se prononcent de façon semblable comme dans le jeu, la soeur et le noeud !
        </div>
        <div style="text-align:center;">
            <a href="/francais/lecons/orthographe" class="btn-retour">← Revenir aux Leçons d'Orthographe</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/lecons/orthographe/son-ar")
def page_lecon_ortho_son_ar():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Mardi 27 Octobre 2026</span>
            <div class="titre-lecon">📖 Le son « ar »</div>
        </div>
        <div class="cadre-contenu">
            ✦ <b style="color:#D90429; font-size:17px;">ar :</b> &nbsp;&nbsp;la <b style="color:#0D47A1;">carte</b> &nbsp;—&nbsp; un <b style="color:#0D47A1;">armoire</b><br><br>
            ✦ ✦ <b style="color:#16A34A; font-size:17px;">are :</b> &nbsp;&nbsp;la <b style="color:#047857;">mare</b> &nbsp;—&nbsp; un <b style="color:#047857;">arc</b> &nbsp;—&nbsp; la <b style="color:#047857;">tare</b>.
        </div>

        <div style="background:#F0FDF4; border:2px dashed #16A34A; border-radius:12px; padding:12px; font-size:14px; color:#15803D; font-weight:bold; margin-bottom:16px;">
            💡 <b>Mots à retenir :</b><br>
            • <i>la carte</i> &nbsp;|&nbsp; • <i>une armoire</i><br>
            • <i>la mare</i> &nbsp;|&nbsp; • <i>un arc</i> &nbsp;|&nbsp; • <i>la tare</i>
        </div>

        <!-- SUITE DE LA LEÇON ISSUE DU CAHIER DU PDF (ard - ans/ars - art) -->
        <div class="cahier-seyes" style="margin-top:16px;">
            <p style="font-size:18px; font-weight:900; color:#E11D48; text-align:center; margin-bottom:12px;">
                ✦ Suite de la leçon : ard — ans / ars — art ✦
            </p>

            <div style="margin-bottom:12px;">
                <b style="color:#D90429; font-size:16px;">ard :</b>
                <span class="cahier-ligne-texte" style="color:#1E3A8A; display:inline;">
                    le jardin &nbsp;—&nbsp; le canard &nbsp;—&nbsp; un achard &nbsp;—&nbsp; le vieillard &nbsp;—&nbsp; sardine &nbsp;—&nbsp; la moutarde.
                </span>
            </div>

            <div style="margin-bottom:12px;">
                <b style="color:#D90429; font-size:16px;">ars / ans :</b>
                <span class="cahier-ligne-texte" style="color:#1E3A8A; display:inline;">
                    le jars.
                </span>
            </div>

            <div>
                <b style="color:#D90429; font-size:16px;">art :</b>
                <span class="cahier-ligne-texte" style="color:#1E3A8A; display:inline;">
                    la part &nbsp;—&nbsp; la carte &nbsp;—&nbsp; le cartable &nbsp;—&nbsp; article &nbsp;—&nbsp; une partie.
                </span>
            </div>
        </div>

        <div style="text-align:center;">
            <a href="/francais/lecons/orthographe" class="btn-retour">← Revenir aux Leçons d'Orthographe</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/lecons/orthographe/son-or")
def page_lecon_ortho_son_or():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Lundi 16 Novembre 2026</span>
            <div class="titre-lecon">📖 Orthographe : Le son « or »</div>
        </div>

        <div class="cahier-seyes">
            <div style="border:2px solid #4361EE; border-radius:10px; padding:8px 14px; background:#F0F4FF; text-align:center; margin-bottom:14px;">
                <b style="color:#D90429; font-size:18px;">Le son « or »</b><br>
                <span style="color:#DC2626; font-weight:bold; font-size:15px;">ors — ort — ord</span>
            </div>

            <div style="margin-bottom:14px; line-height:2.1;">
                ✦ <b style="color:#15803D; font-size:16px;">ors :</b>
                <span style="color:#1E3A8A; font-weight:bold;">
                    deh<b style="color:#D90429;">ors</b> &nbsp;—&nbsp; le h<b style="color:#D90429;">ors</b> d'oeuvre &nbsp;—&nbsp; h<b style="color:#D90429;">ors</b>
                </span>
            </div>

            <div style="margin-bottom:14px; line-height:2.1;">
                ✦ <b style="color:#15803D; font-size:16px;">ort :</b>
                <span style="color:#1E3A8A; font-weight:bold;">
                    le transp<b style="color:#D90429;">ort</b> &nbsp;—&nbsp; le p<b style="color:#D90429;">ort</b> &nbsp;—&nbsp; un ress<b style="color:#D90429;">ort</b> &nbsp;—&nbsp; le passep<b style="color:#D90429;">ort</b> &nbsp;—&nbsp; le sp<b style="color:#D90429;">ort</b> &nbsp;—&nbsp; t<b style="color:#D90429;">ort</b>
                </span>
            </div>

            <div style="line-height:2.1;">
                ✦ <b style="color:#15803D; font-size:16px;">ord :</b>
                <span style="color:#1E3A8A; font-weight:bold;">
                    le rec<b style="color:#D90429;">ord</b> &nbsp;—&nbsp; le b<b style="color:#D90429;">ord</b> &nbsp;—&nbsp; N<b style="color:#D90429;">ord</b> &nbsp;—&nbsp; d'acc<b style="color:#D90429;">ord</b>
                </span>
            </div>
        </div>

        <div class="cahier-seyes" style="margin-top:14px;">
            <div style="border:2px solid #4361EE; border-radius:10px; padding:8px 14px; background:#F0F4FF; text-align:center; margin-bottom:14px;">
                <b style="color:#D90429; font-size:18px;">Suite, Le son « or »</b> <span style="color:#1E3A8A; font-weight:bold; font-size:14px;">(Lundi 1)</span><br>
                <span style="color:#DC2626; font-weight:bold; font-size:15px;">or — ore — orps</span>
            </div>

            <div style="margin-bottom:12px; line-height:2.1;">
                ✦ <b style="color:#D90429; font-size:16px;">or :</b>
                <span style="color:#1E3A8A; font-weight:bold;">
                    Méd<b style="color:#D90429;">or</b> &nbsp;—&nbsp; le déc<b style="color:#D90429;">or</b> &nbsp;—&nbsp; la déc<b style="color:#D90429;">or</b>ation
                </span>
            </div>

            <div style="margin-bottom:12px; line-height:2.1;">
                ✦ <b style="color:#D90429; font-size:16px;">ore :</b>
                <span style="color:#1E3A8A; font-weight:bold;">
                    le sc<b style="color:#D90429;">ore</b> &nbsp;—&nbsp; le sémaph<b style="color:#D90429;">ore</b>.
                </span>
            </div>

            <div style="line-height:2.1;">
                ✦ <b style="color:#D90429; font-size:16px;">orps :</b>
                <span style="color:#1E3A8A; font-weight:bold;">
                    le c<b style="color:#D90429;">orps</b>.
                </span>
            </div>
        </div>

        <div style="text-align:center;">
            <a href="/francais/lecons/orthographe" class="btn-retour">← Revenir aux Leçons d'Orthographe</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/lecons/orthographe/articles-definis")
def page_lecon_ortho_articles_definis():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Mardi 17 Novembre 2026</span>
            <div class="titre-lecon">📖 Orthographe : Les articles définis</div>
        </div>

        <div class="cahier-seyes">
            <div style="border:2px solid #D90429; border-radius:10px; padding:8px 14px; background:#FFF1F2; text-align:center; margin-bottom:14px;">
                <b style="color:#D90429; font-size:18px;">Les articles définis</b>
            </div>

            <div style="margin-bottom:14px; font-size:15px; line-height:2.1;">
                ✦ <b style="color:#D90429; font-size:17px;">le :</b> s'emploie devant un nom <b style="color:#0D47A1;">masculin singulier</b>
                <i>(une seule chose, une seule personne, un seul animal)</i>.
            </div>

            <div style="margin-bottom:14px; font-size:15px; line-height:2.1;">
                ✦ <b style="color:#D90429; font-size:17px;">la :</b> s'emploie devant un nom <b style="color:#15803D;">féminin singulier</b>.
            </div>

            <div style="background:#FEF9C3; border-left:4px solid #CA8A04; padding:8px 12px; border-radius:8px; font-weight:bold; color:#854D0E; margin-bottom:14px;">
                💡 singulier ➔ seul.
            </div>

            <div style="font-size:15px; line-height:2.1;">
                ✦ <b style="color:#D90429; font-size:17px;">l' :</b> s'emploie devant un nom <b style="color:#D90429;">masculin ou féminin</b> qui commence par une <b style="color:#0D47A1;">voyelle</b>.
            </div>
        </div>

        <div style="text-align:center;">
            <a href="/francais/lecons/orthographe" class="btn-retour">← Revenir aux Leçons d'Orthographe</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/lecons/conjugaison")
def page_lecons_conjugaison():
    html = """
        <div class="cadre-menu">
            <h1 class="titre-principal" id="titre-conj">
                Leçons de Conjugaison<br>
                <span class="sous-titre-selection" id="sous-titre-conj">Choisissez une leçon</span>
            </h1>

            <button type="button" class="btn-rose btn-option" data-url="/francais/lecons/conjugaison/singulier" data-titre="Les pronoms personnels sujets au singuliers">Les pronoms personnels sujets au singuliers</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/lecons/conjugaison/pluriel" data-titre="Les PPS aux pluriels">Les PPS aux pluriels</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/lecons/conjugaison/verbe-avoir" data-titre="Verbe avoir au temps présent">Verbe avoir au temps présent</button>

            <button type="button" id="btn-valider" class="btn-choose">➜ Choose</button>
            <a href="/francais/lecons" class="btn-retour">← Revenir aux leçons de Français</a>
        </div>

        <script>
            let urlChoisie = "/francais/lecons/conjugaison/singulier";
            const boutons = document.querySelectorAll('.btn-option');
            const sousTitre = document.getElementById('sous-titre-conj');
            const btnValider = document.getElementById('btn-valider');

            boutons[0].classList.add('selected');
            sousTitre.textContent = boutons[0].getAttribute('data-titre');

            boutons.forEach(b => {
                b.addEventListener('click', () => {
                    boutons.forEach(x => x.classList.remove('selected'));
                    b.classList.add('selected');
                    urlChoisie = b.getAttribute('data-url');
                    sousTitre.textContent = b.getAttribute('data-titre');
                });
            });

            btnValider.addEventListener('click', () => {
                window.location.href = urlChoisie;
            });
        </script>
    """
    return afficher(html)

@app.route("/francais/lecons/conjugaison/singulier")
def page_lecon_conj_singulier():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Lundi 21 Septembre 2026</span>
            <div class="titre-lecon">📖 Les Pronoms Personnels Sujets au Singulier</div>
        </div>
        <div class="cadre-contenu">
            ✦ <b style="color:#0D47A1;">Je</b> dessine une fleur.<br>
            ✦ <b style="color:#0D47A1;">Tu</b> marches doucement.<br>
            <div style="background:#E8F5E9; border-left:4px solid #2E7D32; padding:6px 10px; margin:8px 0; font-size:14px;">
                ➔ <b>Je</b> et <b>Tu</b> sont des pronoms personnels sujets toujours employés pour <u>une seule personne</u>.
            </div>
            ✦ Allah est gentil. ➔ <b style="color:#D81B60;">Il</b> est gentil.<br>
            ✦ Le coq chante. ➔ <b style="color:#D81B60;">Il</b> chante.<br>
            ✦ Fatou prend le livre. ➔ <b style="color:#D81B60;">Elle</b> prend le livre.<br>
            <div style="background:#FFF3E0; border-left:4px solid #E65100; padding:6px 10px; margin:8px 0; font-size:14px;">
                ➔ On emploie <b>Il</b> ou <b>Elle</b> quand on parle d'une autre personne, d'un animal ou d'une chose.
            </div>
        </div>
        <table border="1" cellpadding="8" style="width:100%; border-collapse:collapse; text-align:center; background:#fff; font-size:14px; border-color:#80DEEA;">
            <tr style="background:#B3E5FC; font-weight:bold; color:#0D47A1;"><td>Pronom</td><td>Personne</td></tr>
            <tr><td><b>Je</b></td><td>1ère personne du singulier</td></tr>
            <tr><td><b>Tu</b></td><td>2ème personne du singulier</td></tr>
            <tr><td><b>Il / Elle</b></td><td>3ème personne du singulier</td></tr>
        </table>
        <div style="text-align:center;">
            <a href="/francais/lecons/conjugaison" class="btn-retour">← Revenir aux Leçons de Conjugaison</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/lecons/conjugaison/pluriel")
def page_lecon_conj_pluriel():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Mercredi 14 Octobre 2026</span>
            <div class="titre-lecon">📖 Les Pronoms Personnels Sujets aux Pluriels</div>
        </div>
        <div class="cadre-contenu">
            Les pronoms personnels sujets au pluriel sont :<br>
            ✦ <b style="color:#0D47A1;">Nous</b> (1ère personne du pluriel)<br>
            ✦ <b style="color:#0D47A1;">Vous</b> (2ème personne du pluriel)<br>
            ✦ <b style="color:#D81B60;">Ils</b> (3ème personne du pluriel masculin)<br>
            ✦ <b style="color:#D81B60;">Elles</b> (3ème personne du pluriel féminin)
        </div>
        <div style="background:#E8F5E9; border-radius:12px; padding:12px; font-size:14px; color:#1B5E20; font-weight:bold; line-height:2;">
            ✦ On emploie <b style="color:#D81B60;">Ils</b> quand il s'agit de 2 ou plusieurs garçons, personnes masculines ou animaux.<br>
            <i>Exemple :</i> Luc et Paul vont à l'école. ➔ <b style="color:#0D47A1;">Ils</b> vont à l'école.<br><br>
            ✦ On emploie <b style="color:#D81B60;">Elles</b> quand il s'agit de 2 ou plusieurs filles, personnes féminines ou animaux.<br>
            <i>Exemple :</i> Amina et Marie jouent. ➔ <b style="color:#0D47A1;">Elles</b> jouent.
        </div>
        <div style="text-align:center;">
            <a href="/francais/lecons/conjugaison" class="btn-retour">← Revenir aux Leçons de Conjugaison</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/lecons/conjugaison/verbe-avoir")
def page_lecon_conj_verbe_avoir():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Mercredi 18 Novembre 2026</span>
            <div class="titre-lecon">📖 Conjugaison : Verbe « avoir » au temps présent</div>
        </div>

        <div class="cahier-seyes">
            <div style="border:2px solid #D90429; border-radius:10px; padding:8px 14px; background:#FFF1F2; text-align:center; margin-bottom:14px;">
                <b style="color:#D90429; font-size:18px;">Verbe « avoir » au temps présent</b>
            </div>

            <div style="font-size:16px; line-height:2.2; font-weight:bold; color:#1E3A8A; margin-bottom:14px;">
                ✦ <b style="color:#0D47A1;">J'</b> <span style="color:#16A34A;">ai</span><br>
                ✦ <b style="color:#0D47A1;">Tu</b> <span style="color:#16A34A;">as</span><br>
                ✦ <b style="color:#0D47A1;">Il, elle</b> <span style="color:#16A34A;">a</span><br>
                ✦ <b style="color:#0D47A1;">Nous</b> <span style="color:#16A34A;">avons</span><br>
                ✦ <b style="color:#0D47A1;">Vous</b> <span style="color:#16A34A;">avez</span><br>
                ✦ <b style="color:#0D47A1;">Ils, elles</b> <span style="color:#16A34A;">ont</span>
            </div>

            <div style="background:#E8F5E9; border-left:4px solid #16A34A; border-radius:8px; padding:10px 12px; font-weight:bold; color:#166534;">
                💡 <b>Règle :</b> On emploie le verbe « <span style="color:#D90429;">avoir</span> » quand on possède quelque chose.
            </div>
        </div>

        <div style="text-align:center;">
            <a href="/francais/lecons/conjugaison" class="btn-retour">← Revenir aux Leçons de Conjugaison</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/lecons/grammaire")
def page_lecons_grammaire():
    html = """
        <div class="cadre-menu">
            <h1 class="titre-principal" id="titre-gramm">
                Leçons de Grammaire<br>
                <span class="sous-titre-selection" id="sous-titre-gramm">Choisissez une leçon</span>
            </h1>

            <button type="button" class="btn-rose btn-option" data-url="/francais/lecons/grammaire/26-lettres" data-titre="Les 26 lettres de l'alphabet francais">Les 26 lettres de l'alphabet francais</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/lecons/grammaire/syllabes" data-titre="Les syllabes">Les syllabes</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/lecons/grammaire/noms" data-titre="les noms">les noms</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/lecons/grammaire/jardin" data-titre="Le jardin">Le jardin</button>

            <button type="button" id="btn-valider" class="btn-choose">➜ Choose</button>
            <a href="/francais/lecons" class="btn-retour">← Revenir aux leçons de Français</a>
        </div>

        <script>
            let urlChoisie = "/francais/lecons/grammaire/26-lettres";
            const boutons = document.querySelectorAll('.btn-option');
            const sousTitre = document.getElementById('sous-titre-gramm');
            const btnValider = document.getElementById('btn-valider');

            boutons[0].classList.add('selected');
            sousTitre.textContent = boutons[0].getAttribute('data-titre');

            boutons.forEach(b => {
                b.addEventListener('click', () => {
                    boutons.forEach(x => x.classList.remove('selected'));
                    b.classList.add('selected');
                    urlChoisie = b.getAttribute('data-url');
                    sousTitre.textContent = b.getAttribute('data-titre');
                });
            });

            btnValider.addEventListener('click', () => {
                window.location.href = urlChoisie;
            });
        </script>
    """
    return afficher(html)

@app.route("/francais/lecons/grammaire/26-lettres")
def page_lecon_gramm_26_lettres():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Lundi 21 Septembre 2026</span>
            <div class="titre-lecon">📖 Les 26 Lettres de l'Alphabet Français</div>
        </div>
        <div class="cadre-contenu" style="text-align:center; font-size:16px;">
            <b style="color:#0D47A1; letter-spacing:1px;">a - b - c - d - e - f - g - h - i - j - k - l - m<br>
            n - o - p - q - r - s - t - u - v - w - x - y - z</b>
        </div>
        <div style="background:#E1F5FE; border-radius:12px; padding:12px; font-size:14px; line-height:2;">
            ✦ Dans l'alphabet français, il y a exactement <b style="color:#D81B60;">26 lettres</b>.<br>
            ✦ Il y a <b style="color:#1B5E20;">6 voyelles :</b> <b>a - e - i - o - u - y</b>.<br>
            ✦ Il y a <b style="color:#0D47A1;">20 consonnes :</b> <b>b - c - d - f - g - h - j - k - l - m - n - p - q - r - s - t - v - w - x - z</b>.
        </div>
        <div style="text-align:center;">
            <a href="/francais/lecons/grammaire" class="btn-retour">← Revenir aux Leçons de Grammaire</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/lecons/grammaire/syllabes")
def page_lecon_gramm_syllabes():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Mercredi 07 Octobre 2026</span>
            <div class="titre-lecon">📖 Les Syllabes</div>
        </div>
        <div class="cadre-contenu">
            ✦ Une <b>syllabe</b> est une partie de mot que l'on prononce d'un seul coup de voix, contient une voyelle prononcée.<br>
            ✦ En frappant dans les mains, on peut compter et séparer les syllabes d'un mot.
        </div>
        <p style="font-weight:bold; color:#1B5E20; margin-bottom:8px;">Exemples de séparation et de comptage :</p>
        <div style="background:#FFF9C4; border-radius:12px; padding:12px; font-size:15px; line-height:2.2; font-weight:bold; color:#3E2723;">
            • pa - pa = <b>2 syllabes</b><br>
            • mou - le = <b>2 syllabes</b><br>
            • vil - la - ge = <b>3 syllabes</b><br>
            • ma - la - de = <b>3 syllabes</b><br>
            • pro - me - na - de = <b>4 syllabes</b><br>
            • py - ra - mi - de = <b>4 syllabes</b><br>
            • lo - co - mo - ti - ve = <b>5 syllabes</b>
        </div>
        <div style="text-align:center;">
            <a href="/francais/lecons/grammaire" class="btn-retour">← Revenir aux Leçons de Grammaire</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/lecons/grammaire/noms")
def page_lecon_gramm_noms():
    html = """
        <h1 class="titre-principal">📖 Grammaire : Les Noms</h1>
        <p style="font-size:15px; font-weight:bold; color:#0D47A1; margin-bottom:6px;">1) Qu'est-ce qu'un nom ?</p>
        <div class="cadre-contenu">
            Le nom est un mot qui sert à nommer une <b>personne</b>, un <b>animal</b> ou une <b>chose</b>.
        </div>
        <div style="background:#E8F5E9; border-radius:12px; padding:12px; font-size:14px; line-height:2.2;">
            ✦ <b style="color:#0D47A1;">Noms de personnes :</b> Marius, Claudette, le maître, maman, Jean, le bébé.<br>
            ✦ <b style="color:#2E7D32;">Noms d'animaux :</b> le chat, la crevette, le boeuf, le papillon, le mouton.<br>
            ✦ <b style="color:#D81B60;">Noms de choses :</b> le stylo, la gourde, le tableau, la table, la trousse.
        </div>

        <div style="margin-top:16px; background:#FEF2F2; border:3px solid #EF4444; border-radius:14px; padding:14px;">
            <div style="text-align:center; margin-bottom:10px;">
                <span style="background:#DC2626; color:#ffffff; font-size:13px; font-weight:bold; padding:4px 12px; border-radius:10px;">
                    📅 Mardi 27 Octobre 2026 — Suite les noms
                </span>
            </div>
            <p style="font-size:15px; font-weight:bold; color:#991B1B; margin-bottom:6px;">✨ Les noms propres :</p>
            <div style="background:#ffffff; border-radius:10px; padding:12px; font-size:14px; line-height:2.2; color:#1F2937;">
                ✦ <b>Un nom propre</b> commence toujours par une <b>lettre majuscule</b>.<br>
                ✦ Il appartient à :
                <ul style="margin:6px 0; padding-left:22px;">
                    <li><b>une seule personne</b> (ex : <i>Marius, Claudette</i>),</li>
                    <li><b>une seule chose</b>,</li>
                    <li><b>un quartier</b> (ex : <i>Mandroseza</i>),</li>
                    <li><b>un pays</b> (ex : <i>Madagascar, France</i>).</li>
                </ul>
            </div>
        </div>
        <div style="margin-top:16px; background:#ECFDF5; border:3px solid #10B981; border-radius:14px; padding:14px;">
            <div style="text-align:center; margin-bottom:10px;">
                <span style="background:#059669; color:#ffffff; font-size:13px; font-weight:bold; padding:4px 12px; border-radius:10px;">
                    📖 Suite : les noms
                </span>
            </div>
            <p style="font-size:15px; font-weight:bold; color:#065F46; margin-bottom:6px;">✨ Les noms communs :</p>
            <div style="background:#ffffff; border-radius:10px; padding:12px; font-size:14px; line-height:2.1; color:#1F2937;">
                ✦ <b>Un nom commun</b> c'est un nom qui commence par <b>une lettre minuscule</b> qui s'applique à tout le monde.<br>
                ✦ <b style="color:#0D47A1;">Exemple :</b> <span style="color:#1E3A8A; font-weight:bold;">papa - cartable - le coq.</span>
            </div>
        </div>
        <div style="text-align:center;">
            <a href="/francais/lecons/grammaire" class="btn-retour">← Revenir aux Leçons de Grammaire</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/lecons/grammaire/jardin")
def page_lecon_gramm_jardin():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Mardi 24 Novembre 2026</span>
            <div class="titre-lecon">📖 Grammaire : Le jardin</div>
        </div>

        <div class="cahier-seyes">
            <div style="border:2px solid #16A34A; border-radius:10px; padding:8px 14px; background:#F0FDF4; text-align:center; margin-bottom:14px;">
                <b style="color:#D90429; font-size:18px;">Le jardin</b>
            </div>
            <div style="font-size:15px; line-height:2.2; color:#1E3A8A; font-weight:bold;">
                <p style="margin-bottom:10px;">
                    Dans le jardin potager, il y a <b style="color:#D90429;">des légumes</b>, comme par exemple : la salade, la tomate, les brèdes.
                </p>
                <p style="margin-bottom:10px;">
                    La personne qui s'occupe du jardin s'appelle <b style="color:#D90429;">le jardinier</b>.
                </p>
                <p>
                    Les outils sont : la bêche, le râteau, l'arrosoir, le sécateur, la brouette.
                </p>
            </div>
        </div>

        <div style="text-align:center;">
            <a href="/francais/lecons/grammaire" class="btn-retour">← Revenir aux Leçons de Grammaire</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/lecons/vocabulaire")
def page_lecons_vocabulaire():
    html = """
        <div class="cadre-menu">
            <h1 class="titre-principal" id="titre-vocab">
                Leçons de Vocabulaire<br>
                <span class="sous-titre-selection" id="sous-titre-vocab">Choisissez une leçon</span>
            </h1>

            <button type="button" class="btn-rose btn-option" data-url="/francais/lecons/vocabulaire/corps" data-titre="La propreté du corps">La propreté du corps</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/lecons/vocabulaire/environnement" data-titre="La propreté de l'environnement">La propreté de l'environnement</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/lecons/vocabulaire/ecole" data-titre="L'école">L'école</button>

            <button type="button" id="btn-valider" class="btn-choose">➜ Choose</button>
            <a href="/francais/lecons" class="btn-retour">← Revenir aux leçons de Français</a>
        </div>

        <script>
            let urlChoisie = "/francais/lecons/vocabulaire/corps";
            const boutons = document.querySelectorAll('.btn-option');
            const sousTitre = document.getElementById('sous-titre-vocab');
            const btnValider = document.getElementById('btn-valider');

            boutons[0].classList.add('selected');
            sousTitre.textContent = boutons[0].getAttribute('data-titre');

            boutons.forEach(b => {
                b.addEventListener('click', () => {
                    boutons.forEach(x => x.classList.remove('selected'));
                    b.classList.add('selected');
                    urlChoisie = b.getAttribute('data-url');
                    sousTitre.textContent = b.getAttribute('data-titre');
                });
            });

            btnValider.addEventListener('click', () => {
                window.location.href = urlChoisie;
            });
        </script>
    """
    return afficher(html)

@app.route("/francais/lecons/vocabulaire/corps")
def page_lecon_vocab_corps():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Jeudi 01 Octobre 2026</span>
            <div class="titre-lecon">📖 Vocabulaire : La propreté du corps</div>
        </div>
        <div class="cadre-contenu">
            Pour être propre et en bonne santé :<br>
            ✦ On doit se <b>brosser les dents</b> après chaque repas.<br>
            ✦ On doit se <b>laver le visage</b> et les yeux chaque matin.<br>
            ✦ Pour entretenir le corps : couper ses <b>ongles</b>, laver les <b>pieds</b> et protéger la <b>peau</b>.
        </div>
        <p style="font-weight:bold; color:#0D47A1; margin-bottom:8px;">🚿 Comment prendre une douche ?</p>
        <div style="background:#E1F5FE; border-radius:12px; padding:12px; font-size:14px; line-height:2.1; color:#01579B;">
            1. On a besoin de <b>l'eau</b> et du <b>savon</b>.<br>
            2. On verse de l'eau sur le corps.<br>
            3. On savonne bien le corps.<br>
            4. On frotte bien le corps pour enlever toute la saleté.<br>
            5. On se lave les mains et on s'essuie avec une serviette propre.
        </div>
        <div style="text-align:center;">
            <a href="/francais/lecons/vocabulaire" class="btn-retour">← Revenir aux Leçons de Vocabulaire</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/lecons/vocabulaire/environnement")
def page_lecon_vocab_environnement():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Mardi 06 Octobre 2026</span>
            <div class="titre-lecon">📖 Vocabulaire : La propreté de l'environnement</div>
        </div>
        <div class="cadre-contenu">
            ✦ On <b>ne jette pas par terre</b> les ordures comme les bouts de papiers, les bouts de craie, les sachets.<br>
            ✦ <b>Il est interdit</b> de salir l'environnement.<br>
            ✦ Avant de prendre un sachet ou une boîte, on doit toujours se laver les mains.<br>
            ✦ L'élève est <b>responsable</b> de la propreté de sa classe et de sa cour.<br>
            ✦ Il faut <b>donner le bon exemple</b> à ses camarades en déposant les déchets dans la poubelle.
        </div>
        <div style="text-align:center;">
            <a href="/francais/lecons/vocabulaire" class="btn-retour">← Revenir aux Leçons de Vocabulaire</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/lecons/vocabulaire/ecole")
def page_lecon_vocab_ecole():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Mardi 20 Octobre 2026</span>
            <div class="titre-lecon">📖 Vocabulaire : L'école</div>
        </div>

        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">🏫 À l'école, on trouve :</p>
        <div style="background:#ffffff; border:2px solid #80DEEA; border-radius:12px; padding:10px; font-size:14px; line-height:2;">
            ✦ <b>La directrice</b><br>
            ✦ <b>Les maîtresses</b><br>
            ✦ <b>Les écoliers</b>
        </div>

        <p style="font-weight:bold; color:#1B5E20; margin-top:12px; margin-bottom:6px;">🪑 Les effets scolaires dans la classe :</p>
        <div style="background:#E8F5E9; border-radius:12px; padding:10px; font-size:14px; line-height:2;">
            Le tableau &nbsp;—&nbsp; la règle &nbsp;—&nbsp; les tables-bancs &nbsp;—&nbsp; la craie.
        </div>

        <p style="font-weight:bold; color:#D81B60; margin-top:12px; margin-bottom:6px;">🎒 Les fournitures scolaires de l'écolier :</p>
        <div style="background:#FFF3E0; border-radius:12px; padding:10px; font-size:14px; line-height:2;">
            Les cahiers &nbsp;—&nbsp; les stylos &nbsp;—&nbsp; les livres &nbsp;—&nbsp; le crayon &nbsp;—&nbsp; la gomme &nbsp;—&nbsp; la trousse &nbsp;—&nbsp; le taille-crayon &nbsp;—&nbsp; les feutres &nbsp;—&nbsp; les crayons de couleur &nbsp;—&nbsp; la paire de ciseaux.
        </div>

        <div style="margin-top:16px; background:#EFF6FF; border:3px solid #3B82F6; border-radius:14px; padding:14px;">
            <div style="text-align:center; margin-bottom:8px;">
                <span style="background:#1D4ED8; color:#ffffff; font-size:13px; font-weight:bold; padding:4px 12px; border-radius:10px;">
                    📅 Mardi 27 Octobre 2026 — Suite à l'école
                </span>
            </div>
            <div style="background:#ffffff; border-radius:10px; padding:12px; font-size:14px; line-height:2.2; color:#1E3A8A; font-weight:bold;">
                ✦ Notre école s'appelle : <span style="color:#D90429;">Mon enfance</span>.<br>
                ✦ Elle est dirigée par : <span style="color:#D90429;">Madame Razafindrazaza Marcelline</span>.<br>
                ✦ C'est une école <b>privée</b>.<br>
                ✦ Elle se trouve à : <span style="color:#047857;">Mandroseza</span>.<br>
                ✦ Les classes qui existent sont :
                <ul style="margin:6px 0; padding-left:24px; color:#111827;">
                    <li><span style="color:#7C3AED;">préscolaire</span>.</li>
                    <li><span style="color:#7C3AED;">primaire</span>.</li>
                </ul>
            </div>
        </div>
        <div style="text-align:center;">
            <a href="/francais/lecons/vocabulaire" class="btn-retour">← Revenir aux Leçons de Vocabulaire</a>
        </div>
    """
    return afficher(html)

# =============================================================================
# FRANÇAIS - EXERCICES (DICTÉES, ORTHOGRAPHE, CONJUGAISON, GRAMMAIRE)
# =============================================================================
@app.route("/francais/exercices/dictee")
def page_exercices_dictee():
    html = """
        <div class="cadre-menu">
            <h1 class="titre-principal" id="titre-ex-dictee">
                Dictée préparée<br>
                <span class="sous-titre-selection" id="sous-titre-ex-dictee">Choisissez une dictée</span>
            </h1>

            <button type="button" class="btn-rose btn-option" data-url="/francais/exercices/dictee/02-octobre" data-titre="1-Vendredi 02 Octobre (Je porte un pyjama bleu...)">1-Vendredi 02 Octobre (Je porte un pyjama bleu...)</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/exercices/dictee/09-octobre" data-titre="1-Vendredi 09 Octobre (Je plante un pin...)">1-Vendredi 09 Octobre (Je plante un pin...)</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/exercices/dictee/16-octobre" data-titre="1-Vendredi 16 Octobre (Il brosse seul les dents...)">1-Vendredi 16 Octobre (Il brosse seul les dents...)</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/exercices/dictee/22-octobre" data-titre="1-Jeudi 22 Octobre (La propreté est bon pour nous...)">1-Jeudi 22 Octobre (La propreté est bon pour nous...)</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/exercices/dictee/30-octobre" data-titre="1-Ils montrent la carte de l'étudiant.">1-Ils montrent la carte de l'étudiant.</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/exercices/dictee/13-novembre" data-titre="Elle prépare un bon achard">Elle prépare un bon achard</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/exercices/dictee/19-novembre" data-titre="1-Nous avons tort">1-Nous avons tort</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/exercices/dictee/27-novembre" data-titre="Tu as des légumes">Tu as des légumes</button>

            <button type="button" id="btn-valider" class="btn-choose">➜ Choose</button>
            <a href="/francais/exercices" class="btn-retour">← Revenir aux exercices de Français</a>
        </div>

        <script>
            let urlChoisie = "/francais/exercices/dictee/02-octobre";
            const boutons = document.querySelectorAll('.btn-option');
            const sousTitre = document.getElementById('sous-titre-ex-dictee');
            const btnValider = document.getElementById('btn-valider');

            boutons[0].classList.add('selected');
            sousTitre.textContent = boutons[0].getAttribute('data-titre');

            boutons.forEach(b => {
                b.addEventListener('click', () => {
                    boutons.forEach(x => x.classList.remove('selected'));
                    b.classList.add('selected');
                    urlChoisie = b.getAttribute('data-url');
                    sousTitre.textContent = b.getAttribute('data-titre');
                });
            });

            btnValider.addEventListener('click', () => {
                window.location.href = urlChoisie;
            });
        </script>
    """
    return afficher(html)

@app.route("/francais/exercices/dictee/02-octobre")
def page_ex_dictee_02_oct():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Vendredi 02 Octobre 2026</span>
            <div class="titre-lecon">✏️ Dictée préparée</div>
        </div>
        <div class="cadre-contenu" style="font-size:16px; line-height:2.4;">
            ✦ <b style="color:#0D47A1;">Je porte un pyjama bleu.</b><br>
            ✦ <b style="color:#0D47A1;">Tu mange le riz.</b><br>
            ✦ <b style="color:#0D47A1;">Marius coupe ses ongles vendredi.</b><br>
            ✦ <b style="color:#0D47A1;">Elle lave le visage de mon neveu.</b><br>
            ✦ <b style="color:#0D47A1;">Il est à Paris.</b>
        </div>
        <div style="text-align:center;">
            <a href="/francais/exercices/dictee" class="btn-retour">← Revenir aux Dictées préparées</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/exercices/dictee/09-octobre")
def page_ex_dictee_09_oct():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Vendredi 09 Octobre 2026</span>
            <div class="titre-lecon">✏️ Dictée préparée</div>
        </div>
        <div class="cadre-contenu" style="font-size:16px; line-height:2.4;">
            ✦ <b style="color:#0D47A1;">Je plante un pin.</b><br>
            ✦ <b style="color:#0D47A1;">Elle adore la propreté.</b><br>
            ✦ <b style="color:#0D47A1;">Tu porte un habit propre.</b><br>
            ✦ <b style="color:#0D47A1;">Maman regarde le prix du riz.</b><br>
            ✦ <b style="color:#0D47A1;">Il est sur l'île verte.</b>
        </div>
        <div style="text-align:center;">
            <a href="/francais/exercices/dictee" class="btn-retour">← Revenir aux Dictées préparées</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/exercices/dictee/16-octobre")
def page_ex_dictee_16_oct():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Vendredi 16 Octobre 2026</span>
            <div class="titre-lecon">✏️ Dictée préparée</div>
        </div>
        <div class="cadre-contenu" style="font-size:16px; line-height:2.4;">
            ✦ <b style="color:#0D47A1;">Il brosse seule les dents.</b><br>
            ✦ <b style="color:#0D47A1;">Nous gardons la salle propre.</b><br>
            ✦ <b style="color:#0D47A1;">Vous avez une jolie fleur dans le jardin.</b><br>
            ✦ <b style="color:#0D47A1;">Je suis dans la cour.</b><br>
            ✦ <b style="color:#0D47A1;">Élise adore Fanny.</b>
        </div>
        <div style="text-align:center;">
            <a href="/francais/exercices/dictee" class="btn-retour">← Revenir aux Dictées préparées</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/exercices/dictee/22-octobre")
def page_ex_dictee_22_oct():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Jeudi 22 Octobre 2026</span>
            <div class="titre-lecon">✏️ Dictée préparée</div>
        </div>
        <div class="cadre-contenu" style="font-size:16px; line-height:2.4;">
            ✦ <b style="color:#0D47A1;">La propreté est est bon pour nous.</b><br>
            ✦ <b style="color:#0D47A1;">Nous gardons la salle propre.</b><br>
            ✦ <b style="color:#0D47A1;">Médor te mordra.</b><br>
            ✦ <b style="color:#0D47A1;">Aline prépare le déjeuner.</b><br>
            ✦ <b style="color:#0D47A1;">Elles ont des jolis noeuds.</b>
        </div>
        <div style="text-align:center;">
            <a href="/francais/exercices/dictee" class="btn-retour">← Revenir aux Dictées préparées</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/exercices/dictee/30-octobre")
def page_ex_dictee_30_oct():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Vendredi 30 Octobre 2026</span>
            <div class="titre-lecon">✏️ Dictée préparée</div>
        </div>
        <div class="cadre-contenu" style="font-size:16px; line-height:2.4;">
            ✦ <b style="color:#0D47A1;">Ils montrent la carte de l'étudiant.</b><br>
            ✦ <b style="color:#0D47A1;">Une écolière surveille les élèves.</b><br>
            ✦ <b style="color:#0D47A1;">Nous cultivons un are de riz.</b><br>
            ✦ <b style="color:#0D47A1;">Le fleuve a débordé sur le jardin planté.</b><br>
            ✦ <b style="color:#0D47A1;">La clématite couvre la clôture du jardin.</b>
        </div>
        <div style="text-align:center;">
            <a href="/francais/exercices/dictee" class="btn-retour">← Revenir aux Dictées préparées</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/exercices/dictee/13-novembre")
def page_ex_dictee_13_nov():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Vendredi 13 Novembre 2026</span>
            <div class="titre-lecon">✏️ Dictée préparée</div>
        </div>
        <div class="cadre-contenu" style="font-size:16px; line-height:2.4;">
            ✦ <b style="color:#0D47A1;">Elle prépare un bon achard.</b><br>
            ✦ <b style="color:#0D47A1;">Nous avons trouvé un article.</b><br>
            ✦ <b style="color:#0D47A1;">La directrice est au bureau de écolières.</b><br>
            ✦ <b style="color:#0D47A1;">Ils ont trouvé ma soeur près du fleuve.</b><br>
            ✦ <b style="color:#0D47A1;">Le maréchal coupe corne du cheval.</b>
        </div>
        <div style="text-align:center;">
            <a href="/francais/exercices/dictee" class="btn-retour">← Revenir aux Dictées préparées</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/exercices/dictee/19-novembre")
def page_ex_dictee_19_nov():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Jeudi 19 Novembre 2026</span>
            <div class="titre-lecon">✏️ Dictée préparée — 1-Nous avons tort</div>
        </div>
        <div class="cadre-contenu" style="font-size:16px; line-height:2.4;">
            ✦ <b style="color:#0D47A1;">Nous avons tort.</b><br>
            ✦ <b style="color:#0D47A1;">Marc écrira son problème au tableau.</b><br>
            ✦ <b style="color:#0D47A1;">La directrice dirige notre école.</b><br>
            ✦ <b style="color:#0D47A1;">Vous avez le transport pour Paris.</b><br>
            ✦ <b style="color:#0D47A1;">J'ai trouvé un canard dehors.</b>
        </div>
        <div style="text-align:center;">
            <a href="/francais/exercices/dictee" class="btn-retour">← Revenir aux Dictées préparées</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/exercices/dictee/27-novembre")
def page_ex_dictee_27_nov():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Vendredi 27 Novembre 2026</span>
            <div class="titre-lecon">✏️ Dictée préparée — Tu as des légumes</div>
        </div>
        <div class="cadre-contenu" style="font-size:16px; line-height:2.4;">
            ✦ <b style="color:#0D47A1;">Tu as des légumes.</b><br>
            ✦ <b style="color:#0D47A1;">Elle a une bonne santé.</b><br>
            ✦ <b style="color:#0D47A1;">Le jeune Frédéric a trouvé du tabac sur la table.</b><br>
            ✦ <b style="color:#0D47A1;">Maman a préparé la crème.</b><br>
            ✦ <b style="color:#0D47A1;">Le jardinier s'occupe du jardin.</b>
        </div>
        <div style="text-align:center;">
            <a href="/francais/exercices/dictee" class="btn-retour">← Revenir aux Dictées préparées</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/exercices/orthographe")
def page_exercices_orthographe():
    html = """
        <div class="cadre-menu">
            <h1 class="titre-principal" id="titre-ex-ortho">
                Exercices d'Orthographe<br>
                <span class="sous-titre-selection" id="sous-titre-ex-ortho">Choisissez un exercice</span>
            </h1>

            <button type="button" class="btn-rose btn-option" data-url="/francais/exercices/orthographe/ie-y-it" data-titre="1-Complete par ie, y , it.">1-Complete par ie, y , it.</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/exercices/orthographe/is-id-iz" data-titre="1-Complete par is, id, iz.">1-Complete par is, id, iz.</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/exercices/orthographe/i-isc" data-titre="1-Complete par î , isc.">1-Complete par î , isc.</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/exercices/orthographe/e-eu" data-titre="1-Complete par e, eu.">1-Complete par e, eu.</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/exercices/orthographe/oeu-oei" data-titre="1-Complete par oeu, oei.">1-Complete par oeu, oei.</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/exercices/orthographe/dictee" data-titre="1-Dictée.">1-Dictée.</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/exercices/orthographe/ard-art" data-titre="1-ard,art">1-ard,art</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/exercices/orthographe/ors-ort" data-titre="1-ors,ort">1-ors,ort</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/exercices/orthographe/cherche-orps" data-titre="1-Cherche orps">1-Cherche orps</button>

            <button type="button" id="btn-valider" class="btn-choose">➜ Choose</button>
            <a href="/francais/exercices" class="btn-retour">← Revenir aux exercices de Français</a>
        </div>

        <script>
            let urlChoisie = "/francais/exercices/orthographe/ie-y-it";
            const boutons = document.querySelectorAll('.btn-option');
            const sousTitre = document.getElementById('sous-titre-ex-ortho');
            const btnValider = document.getElementById('btn-valider');

            boutons[0].classList.add('selected');
            sousTitre.textContent = boutons[0].getAttribute('data-titre');

            boutons.forEach(b => {
                b.addEventListener('click', () => {
                    boutons.forEach(x => x.classList.remove('selected'));
                    b.classList.add('selected');
                    urlChoisie = b.getAttribute('data-url');
                    sousTitre.textContent = b.getAttribute('data-titre');
                });
            });

            btnValider.addEventListener('click', () => {
                window.location.href = urlChoisie;
            });
        </script>
    """
    return afficher(html)

@app.route("/francais/exercices/orthographe/ie-y-it")
def page_ex_ortho_ie_y_it():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Mardi 22 Septembre 2026</span>
            <div class="titre-lecon">✏️ Orthographe — Exercices</div>
        </div>
        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">1) Il y a combien de lettres dans l'alphabet français ?</p>
        <div style="background:#E1F5FE; border-radius:10px; padding:10px; font-weight:bold; color:#1B5E20; margin-bottom:12px;">
            Il y a 26 lettres.
        </div>
        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">2) Complète par : ie , y , it :</p>
        <div style="background:#fff; border:2px solid #80DEEA; border-radius:10px; padding:12px; font-size:15px; line-height:2;">
            ✦ le l<b>it</b> &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;|&nbsp;&nbsp; le padd<b>y</b><br>
            ✦ Marie &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;|&nbsp;&nbsp; ✦ la nu<b>it</b> &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;|&nbsp;&nbsp; le st<b>y</b>lo<br>
            ✦ la v<b>ie</b> &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;|&nbsp;&nbsp; le paraplu<b>ie</b>
        </div>
        <div style="text-align:center;">
            <a href="/francais/exercices/orthographe" class="btn-retour">← Revenir aux exercices d'Orthographe</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/exercices/orthographe/is-id-iz")
def page_ex_ortho_is_id_iz():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Lundi 14 Septembre 2026</span>
            <div class="titre-lecon">✏️ Orthographe — Exercices</div>
        </div>
        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">1) Complète par : is , id , iz :</p>
        <div style="background:#fff; border:2px solid #80DEEA; border-radius:10px; padding:12px; font-size:15px; line-height:2; margin-bottom:12px;">
            ✦ le r<b>iz</b> &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;|&nbsp;&nbsp; le tap<b>is</b><br>
            ✦ une sour<b>is</b> &nbsp;|&nbsp;&nbsp; le n<b>id</b><br>
            ✦ le l<b>it</b>
        </div>
        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">2) Cherche 2 mots qui contiennent « is » :</p>
        <div style="background:#E1F5FE; border-radius:10px; padding:10px; font-weight:bold; color:#0D47A1;">
            ✦ tapis &nbsp;&nbsp;|&nbsp;&nbsp; ✦ souris
        </div>
        <div style="text-align:center;">
            <a href="/francais/exercices/orthographe" class="btn-retour">← Revenir aux exercices d'Orthographe</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/exercices/orthographe/i-isc")
def page_ex_ortho_i_isc():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Mardi 06 Octobre 2026</span>
            <div class="titre-lecon">✏️ Orthographe — Exercices</div>
        </div>
        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">1) Complète par : î , isc :</p>
        <div style="background:#fff; border:2px solid #80DEEA; border-radius:10px; padding:12px; font-size:15px; line-height:2; margin-bottom:12px;">
            ✦ l'<b>î</b>le &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;|&nbsp;&nbsp; une ab<b>î</b>me<br>
            ✦ la perdrix &nbsp;&nbsp;|&nbsp;&nbsp; le h<b>isc</b>
        </div>
        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">2) Donne 1 mot qui contient « h » :</p>
        <div style="background:#E1F5FE; border-radius:10px; padding:10px; font-weight:bold; color:#1B5E20;">
            ✦ hibou
        </div>
        <div style="text-align:center;">
            <a href="/francais/exercices/orthographe" class="btn-retour">← Revenir aux exercices d'Orthographe</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/exercices/orthographe/e-eu")
def page_ex_ortho_e_eu():
    html = """
        <div class="titre-lecon">✏️ Orthographe — Exercices</div>
        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">1) Complète par : e , eu :</p>
        <div style="background:#fff; border:2px solid #80DEEA; border-radius:10px; padding:12px; font-size:15px; line-height:2; margin-bottom:12px;">
            ✦ promenade &nbsp;|&nbsp; fl<b>eu</b>ve<br>
            ✦ petite &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;|&nbsp; le j<b>eu</b>
        </div>
        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">2) Cherche 2 mots qui contiennent « eu » :</p>
        <div style="background:#E1F5FE; border-radius:10px; padding:10px; font-weight:bold; color:#0D47A1;">
            ✦ le jeu &nbsp;&nbsp;|&nbsp;&nbsp; ✦ fleuve
        </div>
        <div style="text-align:center;">
            <a href="/francais/exercices/orthographe" class="btn-retour">← Revenir aux exercices d'Orthographe</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/exercices/orthographe/oeu-oei")
def page_ex_ortho_oeu_oei():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Mardi 15 Octobre 2026</span>
            <div class="titre-lecon">✏️ Orthographe — Exercices</div>
        </div>
        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">1) Complète par : oeu , oei :</p>
        <div style="background:#fff; border:2px solid #80DEEA; border-radius:10px; padding:12px; font-size:15px; line-height:2; margin-bottom:12px;">
            ✦ un n<b>oeu</b>d &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;|&nbsp;&nbsp; une s<b>oeu</b>r<br>
            ✦ l'<b>oei</b>l &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;|&nbsp;&nbsp; le b<b>oeu</b>f
        </div>
        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">2) Cherche 2 mots qui contiennent « oeu » :</p>
        <div style="background:#E1F5FE; border-radius:10px; padding:10px; font-weight:bold; color:#0D47A1;">
            ✦ boeuf &nbsp;&nbsp;|&nbsp;&nbsp; ✦ soeur
        </div>
        <div style="text-align:center;">
            <a href="/francais/exercices/orthographe" class="btn-retour">← Revenir aux exercices d'Orthographe</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/exercices/orthographe/dictee")
def page_ex_ortho_dictee_ar():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Mardi 27 Octobre 2026</span>
            <div class="titre-lecon">✏️ Orthographe — Dictée & Exercices</div>
        </div>

        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">1) Dictée :</p>
        <div style="background:#fff; border:2px solid #80DEEA; border-radius:10px; padding:10px; font-size:15px; font-weight:bold; color:#1E3A8A; margin-bottom:12px;">
            une armoire &nbsp;—&nbsp; un are &nbsp;—&nbsp; un mare &nbsp;—&nbsp; la carte
        </div>

        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">2) Complète par : are - ar :</p>
        <div style="background:#fff; border:2px solid #80DEEA; border-radius:10px; padding:10px; font-size:15px; line-height:2; margin-bottom:12px;">
            ✦ la t<b style="color:#D81B60;">are</b> &nbsp;&nbsp;&nbsp;&nbsp;|&nbsp;&nbsp; p<b style="color:#D81B60;">ar</b><br>
            ✦ un c<b style="color:#D81B60;">ar</b> &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;|&nbsp;&nbsp; la m<b style="color:#D81B60;">are</b>
        </div>

        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">3) Trouves 1 mot contenant « are » :</p>
        <div style="background:#E1F5FE; border-radius:10px; padding:8px; font-size:15px; font-weight:bold; color:#15803D; margin-bottom:12px;">
            ✦ la mare
        </div>

        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">4) Cherche 2 mots qui contient « ar » :</p>
        <div style="background:#E1F5FE; border-radius:10px; padding:8px; font-size:15px; font-weight:bold; color:#15803D;">
            ✦ par &nbsp;&nbsp;|&nbsp;&nbsp; ✦ car
        </div>
        <div style="text-align:center;">
            <a href="/francais/exercices/orthographe" class="btn-retour">← Revenir aux exercices d'Orthographe</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/exercices/orthographe/ard-art")
def page_ex_ortho_ard_art():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Mercredi 11 Novembre 2026</span>
            <div class="titre-lecon">✏️ Orthographe — 1-ard, art</div>
        </div>

        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">1) Complète par ard - art :</p>
        <div style="background:#fff; border:2px solid #80DEEA; border-radius:10px; padding:10px; font-size:15px; line-height:2; margin-bottom:12px;">
            ✦ le j<b style="color:#D81B60;">ard</b>in &nbsp;—&nbsp; la p<b style="color:#D81B60;">art</b> &nbsp;—&nbsp; l'<b style="color:#D81B60;">art</b>icle &nbsp;—&nbsp; vieill<b style="color:#D81B60;">ard</b>
        </div>

        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">2) Dictée des mots :</p>
        <div style="background:#fff; border:2px solid #80DEEA; border-radius:10px; padding:10px; font-size:15px; font-weight:bold; color:#1E3A8A; margin-bottom:12px;">
            un jars &nbsp;—&nbsp; un achard &nbsp;—&nbsp; l'article &nbsp;—&nbsp; un canard
        </div>

        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">3) Trouve 2 mots contenant « art » :</p>
        <div style="background:#E1F5FE; border-radius:10px; padding:8px; font-size:15px; font-weight:bold; color:#15803D; margin-bottom:12px;">
            ✦ part , l'article
        </div>

        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">4) Donne 2 mots qui contiennent « ard » :</p>
        <div style="background:#E1F5FE; border-radius:10px; padding:8px; font-size:15px; font-weight:bold; color:#15803D;">
            ✦ canard &nbsp;—&nbsp; jardin
        </div>

        <div style="text-align:center;">
            <a href="/francais/exercices/orthographe" class="btn-retour">← Revenir aux exercices d'Orthographe</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/exercices/orthographe/ors-ort")
def page_ex_ortho_ors_ort():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Lundi 16 Novembre 2026</span>
            <div class="titre-lecon">✏️ Orthographe — 1-ors, ort</div>
        </div>

        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">1) Complète par ors, ort :</p>
        <div style="background:#fff; border:2px solid #80DEEA; border-radius:10px; padding:10px; font-size:15px; line-height:2; margin-bottom:12px;">
            ✦ deh<b style="color:#D81B60;">ors</b> &nbsp;—&nbsp; le sp<b style="color:#D81B60;">ort</b> &nbsp;—&nbsp; h<b style="color:#D81B60;">ors</b> &nbsp;—&nbsp; transp<b style="color:#D81B60;">ort</b>
        </div>

        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">2) Trouves 2 mots qui contiennent « ord » :</p>
        <div style="background:#E1F5FE; border-radius:10px; padding:8px; font-size:15px; font-weight:bold; color:#15803D; margin-bottom:12px;">
            ✦ Nord &nbsp;—&nbsp; accord
        </div>

        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">3) Trouves 2 mots contenant « ors » :</p>
        <div style="background:#E1F5FE; border-radius:10px; padding:8px; font-size:15px; font-weight:bold; color:#15803D; margin-bottom:12px;">
            ✦ hors &nbsp;—&nbsp; dehors
        </div>

        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">4) Dictée des mots :</p>
        <div style="background:#fff; border:2px solid #80DEEA; border-radius:10px; padding:10px; font-size:15px; font-weight:bold; color:#1E3A8A;">
            Le bord &nbsp;—&nbsp; un sport &nbsp;—&nbsp; dehors &nbsp;—&nbsp; le record
        </div>

        <div style="text-align:center;">
            <a href="/francais/exercices/orthographe" class="btn-retour">← Revenir aux exercices d'Orthographe</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/exercices/orthographe/cherche-orps")
def page_ex_ortho_cherche_orps():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Mercredi 25 Novembre 2026</span>
            <div class="titre-lecon">✏️ Orthographe — 1-Cherche orps</div>
        </div>

        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">1) Cherche un mot qui contient « orps » :</p>
        <div style="background:#E1F5FE; border-radius:10px; padding:10px; font-size:15px; font-weight:bold; color:#15803D; margin-bottom:12px;">
            ✦ le corps.
        </div>

        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">2) Complète par : or, ore.</p>
        <div style="background:#fff; border:2px solid #80DEEA; border-radius:10px; padding:10px; font-size:15px; line-height:2; margin-bottom:12px;">
            ✦ le sc<b style="color:#D81B60;">ore</b> &nbsp;—&nbsp; Méd<b style="color:#D81B60;">or</b> &nbsp;—&nbsp; la déc<b style="color:#D81B60;">or</b>ation &nbsp;—&nbsp; le sémaph<b style="color:#D81B60;">ore</b>.
        </div>

        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">3) Dictée des mots :</p>
        <div style="background:#fff; border:2px solid #80DEEA; border-radius:10px; padding:10px; font-size:15px; font-weight:bold; color:#1E3A8A;">
            le corps &nbsp;—&nbsp; sémaphore &nbsp;—&nbsp; dehors &nbsp;—&nbsp; le score
        </div>

        <div style="text-align:center;">
            <a href="/francais/exercices/orthographe" class="btn-retour">← Revenir aux exercices d'Orthographe</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/exercices/conjugaison")
def page_exercices_conjugaison():
    html = """
        <div class="cadre-menu">
            <h1 class="titre-principal" id="titre-ex-conj">
                Exercices de Conjugaison<br>
                <span class="sous-titre-selection" id="sous-titre-ex-conj">Choisissez un exercice</span>
            </h1>

            <button type="button" class="btn-rose btn-option" data-url="/francais/exercices/conjugaison/je-tu" data-titre="1-Remplace par les pronoms personnels sujet je ou Tu...">1-Remplace par les pronoms personnels sujet je ou Tu...</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/exercices/conjugaison/il-elle" data-titre="1-Remplace les mots soulignés par Il ou Elle..">1-Remplace les mots soulignés par Il ou Elle..</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/exercices/conjugaison/singulier" data-titre="1-Remplace les mots soulignés par les PPS au sigulier.">1-Remplace les mots soulignés par les PPS au sigulier.</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/exercices/conjugaison/nous-vous" data-titre="1-Remplace par les PPS Nous, Vous">1-Remplace par les PPS Nous, Vous</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/exercices/conjugaison/pluriels" data-titre="1-Remplace par les mots soulignés par les PPS au pluriels">1-Remplace par les mots soulignés par les PPS au pluriels</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/exercices/conjugaison/remplace-soulignes" data-titre="1-Remplace les mots soulignés.">1-Remplace les mots soulignés.</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/exercices/conjugaison/pp-sujets" data-titre="1-PP Sujets">1-PP Sujets</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/exercices/conjugaison/verbe-avoir" data-titre="1-Verbe avoir">1-Verbe avoir</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/exercices/conjugaison/relie" data-titre="1-Relie">1-Relie</button>

            <button type="button" id="btn-valider" class="btn-choose">➜ Choose</button>
            <a href="/francais/exercices" class="btn-retour">← Revenir aux exercices de Français</a>
        </div>

        <script>
            let urlChoisie = "/francais/exercices/conjugaison/je-tu";
            const boutons = document.querySelectorAll('.btn-option');
            const sousTitre = document.getElementById('sous-titre-ex-conj');
            const btnValider = document.getElementById('btn-valider');

            boutons[0].classList.add('selected');
            sousTitre.textContent = boutons[0].getAttribute('data-titre');

            boutons.forEach(b => {
                b.addEventListener('click', () => {
                    boutons.forEach(x => x.classList.remove('selected'));
                    b.classList.add('selected');
                    urlChoisie = b.getAttribute('data-url');
                    sousTitre.textContent = b.getAttribute('data-titre');
                });
            });

            btnValider.addEventListener('click', () => {
                window.location.href = urlChoisie;
            });
        </script>
    """
    return afficher(html)

@app.route("/francais/exercices/conjugaison/je-tu")
def page_ex_conj_je_tu():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Jeudi 24 Septembre 2026</span>
            <div class="titre-lecon">✏️ Conjugaison — Exercices</div>
        </div>
        <p style="font-weight:bold; color:#0D47A1; margin-bottom:8px;">1) Remplace par « Je » ou « Tu » :</p>
        <div class="cadre-contenu" style="font-size:15px; line-height:2.2;">
            ✦ Moi joue dans la cour. ➔ <b style="color:#1B5E20;">Je</b> joue dans la cour.<br>
            ✦ Toi vas à l'école. ➔ <b style="color:#1B5E20;">Tu</b> vas à l'école.<br>
            ✦ Moi dessine un chapeau. ➔ <b style="color:#1B5E20;">Je</b> dessine un chapeau.<br>
            ✦ Toi as un stylo. ➔ <b style="color:#1B5E20;">Tu</b> as un stylo.
        </div>
        <div style="text-align:center;">
            <a href="/francais/exercices/conjugaison" class="btn-retour">← Revenir aux exercices de Conjugaison</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/exercices/conjugaison/il-elle")
def page_ex_conj_il_elle():
    html = """
        <div class="titre-lecon">✏️ Conjugaison — Exercices</div>
        <p style="font-weight:bold; color:#0D47A1; margin-bottom:8px;">1) Remplace les mots soulignés par « Il » ou « Elle » :</p>
        <div class="cadre-contenu" style="font-size:15px; line-height:2.2;">
            ✦ <u>René</u> continue son devoir. ➔ <b style="color:#1B5E20;">Il</b> continue son devoir.<br>
            ✦ <u>Julie</u> est malade. ➔ <b style="color:#1B5E20;">Elle</b> est malade.<br>
            ✦ <u>Ma tante</u> va au marché. ➔ <b style="color:#1B5E20;">Elle</b> va au marché.<br>
            ✦ <u>Mathis</u> est gentil. ➔ <b style="color:#1B5E20;">Il</b> est gentil.
        </div>
        <div style="text-align:center;">
            <a href="/francais/exercices/conjugaison" class="btn-retour">← Revenir aux exercices de Conjugaison</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/exercices/conjugaison/singulier")
def page_ex_conj_singulier():
    html = """
        <div class="titre-lecon">✏️ Conjugaison — Exercices</div>
        <p style="font-weight:bold; color:#0D47A1; margin-bottom:8px;">1) Remplace les mots soulignés par les PPS au singulier :</p>
        <div class="cadre-contenu" style="font-size:15px; line-height:2.2;">
            ✦ <u>Le garçon</u> mange du chocolat. ➔ <b style="color:#1B5E20;">Il</b> mange du chocolat.<br>
            ✦ <u>Amina</u> dort seule. ➔ <b style="color:#1B5E20;">Elle</b> dort seule.<br>
            ✦ <u>Max</u> joue au ballon. ➔ <b style="color:#1B5E20;">Il</b> joue au ballon.<br>
            ✦ <u>Mon frère</u> lit la leçon. ➔ <b style="color:#1B5E20;">Il</b> lit la leçon.
        </div>
        <div style="text-align:center;">
            <a href="/francais/exercices/conjugaison" class="btn-retour">← Revenir aux exercices de Conjugaison</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/exercices/conjugaison/nous-vous")
def page_ex_conj_nous_vous():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Jeudi 15 Octobre 2026</span>
            <div class="titre-lecon">✏️ Conjugaison — Exercices</div>
        </div>
        <p style="font-weight:bold; color:#0D47A1; margin-bottom:8px;">1) Remplace par les PPS « Nous » et « Vous » :</p>
        <div class="cadre-contenu" style="font-size:15px; line-height:2.2;">
            ✦ Toi et moi regardons la télévision. ➔ <b style="color:#1B5E20;">Nous</b> regardons la télévision.<br>
            ✦ Toi et mon maître allez à Rome. ➔ <b style="color:#1B5E20;">Vous</b> allez à Rome.<br>
            ✦ Moi et maman achetons un stylo. ➔ <b style="color:#1B5E20;">Nous</b> achetons un stylo.<br>
            ✦ Toi et Lucie avez un joli cartable. ➔ <b style="color:#1B5E20;">Vous</b> avez un joli cartable.
        </div>
        <div style="text-align:center;">
            <a href="/francais/exercices/conjugaison" class="btn-retour">← Revenir aux exercices de Conjugaison</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/exercices/conjugaison/pluriels")
def page_ex_conj_pluriels():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Mardi 20 Octobre 2026</span>
            <div class="titre-lecon">✏️ Conjugaison — Exercices</div>
        </div>
        <p style="font-weight:bold; color:#0D47A1; margin-bottom:8px;">1) Remplace par les PPS au pluriel :</p>
        <div class="cadre-contenu" style="font-size:15px; line-height:2.2;">
            ✦ <u>Toi et Marie</u> avez mal au coeur. ➔ <b style="color:#1B5E20;">Vous</b> avez mal au coeur.<br>
            ✦ <u>Moi et papa</u> adorons le thé. ➔ <b style="color:#1B5E20;">Nous</b> adorons le thé.<br>
            ✦ <u>Les filles</u> entrent dans la salle. ➔ <b style="color:#1B5E20;">Elles</b> entrent dans la salle.<br>
            ✦ <u>Mathieu et Jules</u> jouent à la corde. ➔ <b style="color:#1B5E20;">Ils</b> jouent à la corde.
        </div>
        <div style="text-align:center;">
            <a href="/francais/exercices/conjugaison" class="btn-retour">← Revenir aux exercices de Conjugaison</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/exercices/conjugaison/remplace-soulignes")
def page_ex_conj_remplace_soulignes():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Lundi 26 Octobre 2026</span>
            <div class="titre-lecon">✏️ Conjugaison — Exercices</div>
        </div>

        <p style="font-weight:bold; color:#0D47A1; margin-bottom:8px;">1) Remplace les mots soulignés par : Ils, Elles, Nous, Vous :</p>
        <div class="cadre-contenu" style="font-size:15px; line-height:2.3;">
            ✦ <u>Marie et Clara</u> étudient bien.<br>
            &nbsp;&nbsp;&nbsp;➔ <b style="color:#15803D;">Elles</b><br><br>
            ✦ <u>Jonathan et André</u> utilisent une moule.<br>
            &nbsp;&nbsp;&nbsp;➔ <b style="color:#15803D;">Ils</b><br><br>
            ✦ <u>Moi et Jean</u> assoyons près de la mare.<br>
            &nbsp;&nbsp;&nbsp;➔ <b style="color:#15803D;">Nous</b><br><br>
            ✦ <u>Toi et Victor</u> avez votre stylo.<br>
            &nbsp;&nbsp;&nbsp;➔ <b style="color:#15803D;">Vous</b><br><br>
            ✦ <u>Max et Maxime</u> montrent la carte.<br>
            &nbsp;&nbsp;&nbsp;➔ <b style="color:#15803D;">Ils</b>
        </div>

        <p style="font-weight:bold; color:#0D47A1; margin-top:12px; margin-bottom:8px;">2) Cite les PPS :</p>
        <div style="background:#F0FDF4; border:2px dashed #16A34A; border-radius:10px; padding:10px; font-size:15px; font-weight:bold; color:#166534;">
            - je, Tu, Il, Elle, Nous, Vous, Ils, Elles
        </div>

        <div style="text-align:center;">
            <a href="/francais/exercices/conjugaison" class="btn-retour">← Revenir aux exercices de Conjugaison</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/exercices/conjugaison/pp-sujets")
def page_ex_conj_pp_sujets():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Mardi 10 Novembre 2026</span>
            <div class="titre-lecon">✏️ Conjugaison — 1-PP Sujets</div>
        </div>

        <p style="font-weight:bold; color:#0D47A1; margin-bottom:8px;">1) Complète par les PPS aux pluriels :</p>
        <div class="cadre-contenu" style="font-size:15px; line-height:2.2;">
            ✦ Toi et Ilham bavardez trop en classe. ➔ <b style="color:#15803D;">Vous</b><br>
            ✦ Jean et papa vont au marché. ➔ <b style="color:#15803D;">Ils</b><br>
            ✦ Moi et ma soeur avons acheté un cartable. ➔ <b style="color:#15803D;">Nous</b><br>
            ✦ Les filles préparent un achard. ➔ <b style="color:#15803D;">Elles</b>
        </div>

        <p style="font-weight:bold; color:#0D47A1; margin-top:12px; margin-bottom:8px;">2) Complète par les PPS aux singuliers :</p>
        <div class="cadre-contenu" style="font-size:15px; line-height:2.2;">
            ✦ Moi suis malade. ➔ <b style="color:#15803D;">Je</b><br>
            ✦ Marc a vu un vieillard. ➔ <b style="color:#15803D;">Il</b><br>
            ✦ Toi donnes un peu de ta part. ➔ <b style="color:#15803D;">Tu</b><br>
            ✦ Lucie a du mal à regarder. ➔ <b style="color:#15803D;">Elle</b>
        </div>

        <div style="text-align:center;">
            <a href="/francais/exercices/conjugaison" class="btn-retour">← Revenir aux exercices de Conjugaison</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/exercices/conjugaison/verbe-avoir")
def page_ex_conj_verbe_avoir():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Mercredi 18 Novembre 2026</span>
            <div class="titre-lecon">✏️ Conjugaison — 1-Verbe avoir</div>
        </div>

        <p style="font-weight:bold; color:#0D47A1; margin-bottom:8px;">1) Conjugue le verbe « avoir » au temps présent :</p>
        <div class="cahier-seyes">
            <div style="font-size:16px; line-height:2.2; font-weight:bold; color:#1E3A8A;">
                ✦ <b style="color:#0D47A1;">j'</b> <span style="color:#16A34A;">ai</span><br>
                ✦ <b style="color:#0D47A1;">Tu</b> <span style="color:#16A34A;">as</span><br>
                ✦ <b style="color:#0D47A1;">Il, Elle</b> <span style="color:#16A34A;">a</span><br>
                ✦ <b style="color:#0D47A1;">Nous</b> <span style="color:#16A34A;">avons</span><br>
                ✦ <b style="color:#0D47A1;">Vous</b> <span style="color:#16A34A;">avez</span><br>
                ✦ <b style="color:#0D47A1;">Ils</b> <span style="color:#16A34A;">ont</span>, <b style="color:#0D47A1;">elles</b> <span style="color:#16A34A;">ont</span>
            </div>
        </div>

        <div style="text-align:center;">
            <a href="/francais/exercices/conjugaison" class="btn-retour">← Revenir aux exercices de Conjugaison</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/exercices/conjugaison/relie")
def page_ex_conj_relie():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Lundi 23 Novembre 2026</span>
            <div class="titre-lecon">✏️ Conjugaison — 1-Relie</div>
        </div>

        <div class="cahier-seyes">
            <div class="cahier-ligne-texte">1) Relie par des flèches :</div>
            <div style="background:#FFFFFF; border:2px solid #80DEEA; border-radius:12px; padding:12px; margin-bottom:16px; text-align:center; overflow-x:auto;">
                <svg viewBox="0 0 300 135" style="width:100%; max-width:300px; margin:auto; display:block;">
                    <defs>
                        <marker id="arrow-conj" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto">
                            <path d="M0,0 L0,6 L7,3 z" fill="#0284C7"/>
                        </marker>
                    </defs>
                    <text x="20" y="28" font-size="15" font-weight="bold" fill="#1E3A8A">J'</text>
                    <circle cx="95" cy="23" r="4" fill="#D90429"/>
                    <text x="20" y="70" font-size="15" font-weight="bold" fill="#1E3A8A">Elle</text>
                    <circle cx="95" cy="65" r="4" fill="#D90429"/>
                    <text x="20" y="112" font-size="15" font-weight="bold" fill="#1E3A8A">Tu</text>
                    <circle cx="95" cy="107" r="4" fill="#D90429"/>

                    <circle cx="205" cy="23" r="4" fill="#16A34A"/>
                    <text x="220" y="28" font-size="15" font-weight="bold" fill="#15803D">a</text>
                    <circle cx="205" cy="65" r="4" fill="#16A34A"/>
                    <text x="220" y="70" font-size="15" font-weight="bold" fill="#15803D">ai</text>
                    <circle cx="205" cy="107" r="4" fill="#16A34A"/>
                    <text x="220" y="112" font-size="15" font-weight="bold" fill="#15803D">as</text>

                    <line x1="99" y1="25" x2="199" y2="63" stroke="#0284C7" stroke-width="2.5" marker-end="url(#arrow-conj)"/>
                    <line x1="99" y1="63" x2="199" y2="25" stroke="#0284C7" stroke-width="2.5" marker-end="url(#arrow-conj)"/>
                    <line x1="99" y1="107" x2="199" y2="107" stroke="#0284C7" stroke-width="2.5" marker-end="url(#arrow-conj)"/>
                </svg>
            </div>

            <div class="cahier-ligne-texte">2) Conjugue le verbe dans ces phrases :</div>
            <div style="font-size:15px; line-height:2.1; color:#1E3A8A; font-weight:bold;">
                • Jean (avoir) mal aux yeux.<br>
                &nbsp;&nbsp;➔ Jean <b style="color:#16A34A; text-decoration:underline;">a</b> mal aux yeux.<br><br>
                • Ils (avoir) des cartables.<br>
                &nbsp;&nbsp;➔ Ils <b style="color:#16A34A; text-decoration:underline;">ont</b> des cartables.<br><br>
                • Nous (avoir) une jolie devoir.<br>
                &nbsp;&nbsp;➔ Nous <b style="color:#16A34A; text-decoration:underline;">avons</b> une jolie devoir.<br><br>
                • Toi et mon frère (avoir) le même record.<br>
                &nbsp;&nbsp;➔ Toi et mon frère <b style="color:#16A34A; text-decoration:underline;">avez</b> le même record.
            </div>
        </div>

        <div style="text-align:center;">
            <a href="/francais/exercices/conjugaison" class="btn-retour">← Revenir aux exercices de Conjugaison</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/exercices/grammaire")
def page_exercices_grammaire():
    html = """
        <div class="cadre-menu">
            <h1 class="titre-principal" id="titre-ex-gramm">
                Exercices de Grammaire<br>
                <span class="sous-titre-selection" id="sous-titre-ex-gramm">Choisissez un exercice</span>
            </h1>

            <button type="button" class="btn-rose btn-option" data-url="/francais/exercices/grammaire/26-lettres" data-titre="1-Quels sont les 26 lettres de l'alphabet..">1-Quels sont les 26 lettres de l'alphabet..</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/exercices/grammaire/voyelles" data-titre="1-Combien y a t-il de voyelles...">1-Combien y a t-il de voyelles...</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/exercices/grammaire/separe-syllabes" data-titre="1-Sépare les syllabes et donne ses nombres..">1-Sépare les syllabes et donne ses nombres..</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/exercices/grammaire/compte-syllabes" data-titre="1-Compte et sépare les syllabes..">1-Compte et sépare les syllabes..</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/exercices/grammaire/animal-chose-pers" data-titre="1-Complète par  animal-chose-personne..">1-Complète par  animal-chose-personne..</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/exercices/grammaire/souligne-bonne-rep" data-titre="1-Souligne la bonne réponse.">1-Souligne la bonne réponse.</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/exercices/grammaire/minuscule-majuscule" data-titre="1-Miniscule ou majuscule">1-Miniscule ou majuscule</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/exercices/grammaire/le-et-la" data-titre="1-le et la">1-le et la</button>
            <button type="button" class="btn-rose btn-option" data-url="/francais/exercices/grammaire/le-les" data-titre="1-Complète par le,les">1-Complète par le,les</button>

            <button type="button" id="btn-valider" class="btn-choose">➜ Choose</button>
            <a href="/francais/exercices" class="btn-retour">← Revenir aux exercices de Français</a>
        </div>

        <script>
            let urlChoisie = "/francais/exercices/grammaire/26-lettres";
            const boutons = document.querySelectorAll('.btn-option');
            const sousTitre = document.getElementById('sous-titre-ex-gramm');
            const btnValider = document.getElementById('btn-valider');

            boutons[0].classList.add('selected');
            sousTitre.textContent = boutons[0].getAttribute('data-titre');

            boutons.forEach(b => {
                b.addEventListener('click', () => {
                    boutons.forEach(x => x.classList.remove('selected'));
                    b.classList.add('selected');
                    urlChoisie = b.getAttribute('data-url');
                    sousTitre.textContent = b.getAttribute('data-titre');
                });
            });

            btnValider.addEventListener('click', () => {
                window.location.href = urlChoisie;
            });
        </script>
    """
    return afficher(html)

@app.route("/francais/exercices/grammaire/26-lettres")
def page_ex_gramm_26_lettres():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Lundi 21 Septembre 2026</span>
            <div class="titre-lecon">✏️ Grammaire — Exercices</div>
        </div>
        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">1) Quels sont les 26 lettres de l'alphabet français ?</p>
        <div style="background:#fff; border:2px solid #80DEEA; border-radius:10px; padding:12px; font-size:15px; line-height:2; margin-bottom:12px;">
            <b style="color:#D81B60;">a - b - c - d - e - f - g - h - i - j - k - l - m - n - o - p - q - r - s - t - u - v - w - x - y - z</b>
        </div>
        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">2) Il y a combien de lettres dans l'alphabet français ?</p>
        <div style="background:#E1F5FE; border-radius:10px; padding:10px; font-size:15px; font-weight:bold; color:#1B5E20;">
            Il y a 26 lettres.
        </div>
        <div style="text-align:center;">
            <a href="/francais/exercices/grammaire" class="btn-retour">← Revenir aux exercices de Grammaire</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/exercices/grammaire/voyelles")
def page_ex_gramm_voyelles():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Mardi 29 Septembre 2026</span>
            <div class="titre-lecon">✏️ Grammaire — Voyelles et Consonnes</div>
        </div>
        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">1) Combien y a-t-il de voyelles ?</p>
        <div style="background:#E1F5FE; border-radius:10px; padding:10px; font-size:15px; font-weight:bold; color:#1B5E20; margin-bottom:12px;">
            Il y a 6 voyelles. (a - e - i - u - y - o)
        </div>
        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">2) Combien de consonnes y a-t-il ?</p>
        <div style="background:#E1F5FE; border-radius:10px; padding:10px; font-size:15px; font-weight:bold; color:#1B5E20;">
            Il y a 20 consonnes.
        </div>
        <div style="text-align:center;">
            <a href="/francais/exercices/grammaire" class="btn-retour">← Revenir aux exercices de Grammaire</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/exercices/grammaire/separe-syllabes")
def page_ex_gramm_separe_syllabes():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Mercredi 07 Octobre 2026</span>
            <div class="titre-lecon">✏️ Grammaire — Exercices</div>
        </div>
        <p style="font-weight:bold; color:#0D47A1; margin-bottom:8px;">1) Sépare les syllabes et donne ses nombres :</p>
        <div class="cadre-contenu" style="font-size:15px; line-height:2.2;">
            ✦ papa = <b style="color:#1B5E20;">pa - pa</b> = 2 syllabes<br>
            ✦ camarade = <b style="color:#1B5E20;">ca - ma - ra - de</b> = 4 syllabes<br>
            ✦ village = <b style="color:#1B5E20;">vi - lla - ge</b> = 3 syllabes<br>
            ✦ locomotive = <b style="color:#1B5E20;">lo - co - mo - ti - ve</b> = 5 syllabes<br>
            ✦ promenade = <b style="color:#1B5E20;">pro - me - na - de</b> = 4 syllabes
        </div>
        <div style="text-align:center;">
            <a href="/francais/exercices/grammaire" class="btn-retour">← Revenir aux exercices de Grammaire</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/exercices/grammaire/compte-syllabes")
def page_ex_gramm_compte_syllabes():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Lundi 12 Octobre 2026</span>
            <div class="titre-lecon">✏️ Grammaire — Exercices</div>
        </div>
        <p style="font-weight:bold; color:#0D47A1; margin-bottom:8px;">1) Compte et sépare les syllabes :</p>
        <div class="cadre-contenu" style="font-size:15px; line-height:2.2;">
            ✦ chaloupe = <b style="color:#1B5E20;">cha - lou - pe</b> = 3 syllabes<br>
            ✦ moule = <b style="color:#1B5E20;">mou - le</b> = 2 syllabes<br>
            ✦ couture = <b style="color:#1B5E20;">cou - tu - re</b> = 3 syllabes<br>
            ✦ chicane = <b style="color:#1B5E20;">chi - ca - ne</b> = 3 syllabes<br>
            ✦ pyramide = <b style="color:#1B5E20;">py - ra - mi - de</b> = 4 syllabes
        </div>
        <div style="text-align:center;">
            <a href="/francais/exercices/grammaire" class="btn-retour">← Revenir aux exercices de Grammaire</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/exercices/grammaire/animal-chose-pers")
def page_ex_gramm_animal_chose_pers():
    html = """
        <div class="titre-lecon">✏️ Grammaire — Exercices</div>
        <p style="font-weight:bold; color:#0D47A1; margin-bottom:8px;">1) Complète par : animal — chose — personne :</p>
        <div class="cadre-contenu" style="font-size:15px; line-height:2.2;">
            ✦ Le stylo est un nom d'<b style="color:#1B5E20;">une chose</b>.<br>
            ✦ Marius est un nom d'<b style="color:#1B5E20;">une personne</b>.<br>
            ✦ Le chat est un nom d'<b style="color:#1B5E20;">un animal</b>.<br>
            ✦ La crevette est un nom d'<b style="color:#1B5E20;">un animal</b>.<br>
            ✦ Le tableau est un nom d'<b style="color:#1B5E20;">une chose</b>.
        </div>
        <div style="text-align:center;">
            <a href="/francais/exercices/grammaire" class="btn-retour">← Revenir aux exercices de Grammaire</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/exercices/grammaire/souligne-bonne-rep")
def page_ex_gramm_souligne_bonne_rep():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Mercredi 28 Octobre 2026</span>
            <div class="titre-lecon">✏️ Grammaire — Souligne la bonne réponse</div>
        </div>

        <p style="font-weight:bold; color:#0D47A1; margin-bottom:8px;">1) Soulignes la bonne réponse :</p>
        <div class="cadre-contenu" style="font-size:15px; line-height:2.4;">
            • Les noms propres commencent par :<br>
            &nbsp;&nbsp;&nbsp;&nbsp;- une lettre minuscule<br>
            &nbsp;&nbsp;&nbsp;&nbsp;- <b style="color:#15803D; text-decoration:underline;">une lettre majuscule</b> ✓<br><br>
            • Maman est un nom qui appartient à :<br>
            &nbsp;&nbsp;&nbsp;&nbsp;- <b style="color:#15803D; text-decoration:underline;">tout le monde</b> ✓<br>
            &nbsp;&nbsp;&nbsp;&nbsp;- une seule personne
        </div>

        <p style="font-weight:bold; color:#0D47A1; margin-top:12px; margin-bottom:8px;">2) Entoures les intrus :</p>
        <div style="background:#EFF6FF; border:2px dashed #3B82F6; border-radius:10px; padding:12px; font-size:15px; line-height:2.2; margin-bottom:8px;">
            Paris &nbsp;—&nbsp; <span style="border:2px solid #DC2626; border-radius:8px; padding:2px 6px; color:#DC2626; font-weight:bold;">Marie</span> &nbsp;—&nbsp; Mandroseza &nbsp;—&nbsp; <span style="border:2px solid #DC2626; border-radius:8px; padding:2px 6px; color:#DC2626; font-weight:bold;">Madagascar</span> &nbsp;—&nbsp; Milou &nbsp;—&nbsp; Babi
        </div>
        <div style="background:#EFF6FF; border:2px dashed #3B82F6; border-radius:10px; padding:12px; font-size:15px; line-height:2.2;">
            Yvon &nbsp;—&nbsp; <span style="border:2px solid #DC2626; border-radius:8px; padding:2px 6px; color:#DC2626; font-weight:bold;">Capeline</span> &nbsp;—&nbsp; Luca &nbsp;—&nbsp; <span style="border:2px solid #DC2626; border-radius:8px; padding:2px 6px; color:#DC2626; font-weight:bold;">Max</span> &nbsp;—&nbsp; Rose &nbsp;—&nbsp; une Tulipe
        </div>

        <p style="font-weight:bold; color:#0D47A1; margin-top:12px; margin-bottom:8px;">3) Donnes 4 noms propres :</p>
        <div style="background:#F0FDF4; border:2px dashed #16A34A; border-radius:10px; padding:10px; font-size:15px; font-weight:bold; color:#166534;">
            ✦ Bady &nbsp;|&nbsp; ✦ Paris &nbsp;|&nbsp; ✦ Diego &nbsp;|&nbsp; ✦ Tamatave
        </div>

        <div style="text-align:center;">
            <a href="/francais/exercices/grammaire" class="btn-retour">← Revenir aux exercices de Grammaire</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/exercices/grammaire/minuscule-majuscule")
def page_ex_gramm_min_maj():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Jeudi 12 Novembre 2026</span>
            <div class="titre-lecon">✏️ Grammaire — 1-Miniscule ou majuscule</div>
        </div>

        <p style="font-weight:bold; color:#0D47A1; margin-bottom:8px;">1) Complètez par majuscule ou minuscule :</p>
        <div class="cadre-contenu" style="font-size:15px; line-height:2.2;">
            ✦ Le nom commun commence par une lettre <b style="color:#15803D;">minuscule</b>.<br>
            ✦ Le nom propre commence par une lettre <b style="color:#15803D;">majuscule</b>.
        </div>

        <p style="font-weight:bold; color:#0D47A1; margin-top:12px; margin-bottom:8px;">2) Vrai ou faux :</p>
        <div class="cadre-contenu" style="font-size:15px; line-height:2.2;">
            ✦ Papa est un nom propre. ➔ <b style="color:#DC2626;">Faux</b><br>
            ✦ Marie est un nom propre. ➔ <b style="color:#15803D;">Vrai</b><br>
            ✦ voiture est un nom commun. ➔ <b style="color:#15803D;">Vrai</b><br>
            ✦ Luc est un nom commun. ➔ <b style="color:#DC2626;">Faux</b>
        </div>

        <p style="font-weight:bold; color:#0D47A1; margin-top:12px; margin-bottom:8px;">3) Cherche 2 noms communs :</p>
        <div style="background:#F0FDF4; border:2px dashed #16A34A; border-radius:10px; padding:10px; font-size:15px; font-weight:bold; color:#166534;">
            ✦ papa &nbsp;—&nbsp; ✦ cartable
        </div>

        <div style="text-align:center;">
            <a href="/francais/exercices/grammaire" class="btn-retour">← Revenir aux exercices de Grammaire</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/exercices/grammaire/le-et-la")
def page_ex_gramm_le_et_la():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Mardi 17 Novembre 2026</span>
            <div class="titre-lecon">✏️ Grammaire — 1-le et la</div>
        </div>

        <p style="font-weight:bold; color:#0D47A1; margin-bottom:8px;">1) Complète par le, la :</p>
        <div class="cadre-contenu" style="font-size:15px; line-height:2.2;">
            ✦ <b style="color:#D81B60;">la</b> voiture &nbsp;—&nbsp; <b style="color:#0D47A1;">le</b> passeport &nbsp;—&nbsp; <b style="color:#D81B60;">la</b> salle<br>
            ✦ <b style="color:#0D47A1;">le</b> garçon &nbsp;—&nbsp; <b style="color:#D81B60;">la</b> robe &nbsp;—&nbsp; <b style="color:#0D47A1;">le</b> sport<br>
            ✦ <b style="color:#D81B60;">la</b> fille &nbsp;—&nbsp; <b style="color:#0D47A1;">le</b> stylo.
        </div>

        <p style="font-weight:bold; color:#0D47A1; margin-top:12px; margin-bottom:8px;">2) Complète par l', les :</p>
        <div class="cadre-contenu" style="font-size:15px; line-height:2.2;">
            ✦ <b style="color:#15803D;">l'</b> article &nbsp;—&nbsp; <b style="color:#7C3AED;">les</b> étoiles &nbsp;—&nbsp; <b style="color:#15803D;">l'</b> armoire<br>
            ✦ <b style="color:#7C3AED;">les</b> écoliers &nbsp;—&nbsp; <b style="color:#15803D;">l'</b> école &nbsp;—&nbsp; <b style="color:#7C3AED;">les</b> élèves<br>
            ✦ <b style="color:#15803D;">l'</b> achard &nbsp;—&nbsp; <b style="color:#7C3AED;">les</b> enfants
        </div>

        <div style="text-align:center;">
            <a href="/francais/exercices/grammaire" class="btn-retour">← Revenir aux exercices de Grammaire</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/exercices/grammaire/le-les")
def page_ex_gramm_le_les():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Lundi 23 Novembre 2026</span>
            <div class="titre-lecon">✏️ Grammaire — 1-Complète par le,les</div>
        </div>

        <p style="font-weight:bold; color:#0D47A1; margin-bottom:8px;">1) Complète par le, les :</p>
        <div class="cadre-contenu" style="font-size:15px; line-height:2.2;">
            ✦ <b style="color:#0D47A1;">le</b> boeuf &nbsp;—&nbsp; <b style="color:#0D47A1;">le</b> bonbon &nbsp;—&nbsp; <b style="color:#7C3AED;">les</b> enfants &nbsp;—&nbsp; <b style="color:#7C3AED;">les</b> écoliers<br>
            ✦ <b style="color:#0D47A1;">le</b> cahier &nbsp;—&nbsp; <b style="color:#7C3AED;">les</b> légumes &nbsp;—&nbsp; <b style="color:#0D47A1;">le</b> crayon &nbsp;—&nbsp; <b style="color:#7C3AED;">les</b> étudiants.
        </div>

        <p style="font-weight:bold; color:#0D47A1; margin-top:12px; margin-bottom:8px;">2) Complète par la, l' :</p>
        <div class="cadre-contenu" style="font-size:15px; line-height:2.2;">
            ✦ <b style="color:#15803D;">l'</b> animal &nbsp;—&nbsp; <b style="color:#D81B60;">la</b> directrice &nbsp;—&nbsp; <b style="color:#D81B60;">la</b> maîtresse<br>
            ✦ <b style="color:#15803D;">l'</b> épine &nbsp;—&nbsp; <b style="color:#D81B60;">la</b> radio &nbsp;—&nbsp; <b style="color:#D81B60;">la</b> fois<br>
            ✦ <b style="color:#15803D;">l'</b> ombre &nbsp;—&nbsp; <b style="color:#15803D;">l'</b> étagère.
        </div>

        <div style="text-align:center;">
            <a href="/francais/exercices/grammaire" class="btn-retour">← Revenir aux exercices de Grammaire</a>
        </div>
    """
    return afficher(html)

# =============================================================================
# FRANÇAIS - EXERCICES : VOCABULAIRE & ÉCRITURE ET COPIE
# =============================================================================
@app.route("/francais/exercices/vocabulaire")
def page_exercices_vocabulaire():
    html = """
        <div class="cadre-menu">
            <h1 class="titre-principal" id="titre-ex-vocab">
                Exercices de Vocabulaire<br>
                <span class="sous-titre-selection" id="sous-titre-ex-vocab">Choisissez un exercice</span>
            </h1>

            <button type="button" class="btn-rose btn-option" data-url="/francais/exercices/vocabulaire/on-relie" data-titre="1-On relie">1-On relie</button>

            <button type="button" id="btn-valider" class="btn-choose">➜ Choose</button>
            <a href="/francais/exercices" class="btn-retour">← Revenir aux exercices de Français</a>
        </div>

        <script>
            let urlChoisie = "/francais/exercices/vocabulaire/on-relie";
            const boutons = document.querySelectorAll('.btn-option');
            const sousTitre = document.getElementById('sous-titre-ex-vocab');
            const btnValider = document.getElementById('btn-valider');

            boutons[0].classList.add('selected');
            sousTitre.textContent = boutons[0].getAttribute('data-titre');

            boutons.forEach(b => {
                b.addEventListener('click', () => {
                    boutons.forEach(x => x.classList.remove('selected'));
                    b.classList.add('selected');
                    urlChoisie = b.getAttribute('data-url');
                    sousTitre.textContent = b.getAttribute('data-titre');
                });
            });

            btnValider.addEventListener('click', () => {
                window.location.href = urlChoisie;
            });
        </script>
    """
    return afficher(html)

@app.route("/francais/exercices/vocabulaire/on-relie")
def page_ex_vocab_on_relie():
    html = """
        <div style="text-align:center;">
            <div class="titre-lecon">✏️ Vocabulaire — 1-On relie</div>
        </div>

        <p style="font-weight:bold; color:#0D47A1; margin-bottom:8px;">1) Relie par des flèches :</p>
        <div class="cadre-contenu" style="display:flex; justify-content:center; align-items:center; gap:16px; flex-wrap:wrap;">
            <div style="display:flex; flex-direction:column; gap:26px; font-weight:bold; color:#1E3A8A; font-size:15px;">
                <div>Les élèves filles</div>
                <div>Les élèves garçons</div>
            </div>
            <svg width="110" height="75" style="overflow:visible;">
                <circle cx="8" cy="14" r="4" fill="#1E3A8A"/>
                <circle cx="8" cy="60" r="4" fill="#1E3A8A"/>
                <circle cx="102" cy="14" r="4" fill="#15803D"/>
                <circle cx="102" cy="60" r="4" fill="#15803D"/>
                <line x1="8" y1="14" x2="102" y2="60" stroke="#D81B60" stroke-width="2.5"/>
                <line x1="8" y1="60" x2="102" y2="14" stroke="#0284C7" stroke-width="2.5"/>
            </svg>
            <div style="display:flex; flex-direction:column; gap:26px; font-weight:bold; color:#15803D; font-size:15px;">
                <div>écoliers</div>
                <div>écolières</div>
            </div>
        </div>

        <p style="font-weight:bold; color:#0D47A1; margin-top:12px; margin-bottom:8px;">2) Complètez par directrice ou la maîtresse :</p>
        <div class="cadre-contenu" style="font-size:15px; line-height:2.2;">
            ✦ La personne qui enseigne s'appelle <b style="color:#15803D;">la maîtresse</b>.<br>
            ✦ La personne qui dirige notre école est <b style="color:#15803D;">la directrice</b>.
        </div>

        <p style="font-weight:bold; color:#0D47A1; margin-top:12px; margin-bottom:8px;">3) Donnez 2 fournitures scolaires :</p>
        <div style="background:#F0FDF4; border:2px dashed #16A34A; border-radius:10px; padding:10px; font-size:15px; font-weight:bold; color:#166534;">
            ✦ stylo , trousse
        </div>

        <div style="text-align:center;">
            <a href="/francais/exercices/vocabulaire" class="btn-retour">← Revenir aux exercices de Vocabulaire</a>
        </div>
    """
    return afficher(html)

@app.route("/francais/exercices/ecriture-copie")
def page_exercices_ecriture_copie():
    html = """
        <div class="cadre-menu">
            <h1 class="titre-principal" id="titre-ex-ecriture">
                Ecriture et copie<br>
                <span class="sous-titre-selection" id="sous-titre-ex-ecriture">Choisissez un texte</span>
            </h1>

            <button type="button" class="btn-rose btn-option" data-url="/francais/exercices/ecriture-copie/sel" data-titre="sel">sel</button>

            <button type="button" id="btn-valider" class="btn-choose">➜ Choose</button>
            <a href="/francais/exercices" class="btn-retour">← Revenir aux exercices de Français</a>
        </div>

        <script>
            let urlChoisie = "/francais/exercices/ecriture-copie/sel";
            const boutons = document.querySelectorAll('.btn-option');
            const sousTitre = document.getElementById('sous-titre-ex-ecriture');
            const btnValider = document.getElementById('btn-valider');

            boutons[0].classList.add('selected');
            sousTitre.textContent = boutons[0].getAttribute('data-titre');

            boutons.forEach(b => {
                b.addEventListener('click', () => {
                    boutons.forEach(x => x.classList.remove('selected'));
                    b.classList.add('selected');
                    urlChoisie = b.getAttribute('data-url');
                    sousTitre.textContent = b.getAttribute('data-titre');
                });
            });

            btnValider.addEventListener('click', () => {
                window.location.href = urlChoisie;
            });
        </script>
    """
    return afficher(html)

@app.route("/francais/exercices/ecriture-copie/sel")
def page_ex_ecriture_sel():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Lundi 09 Novembre 2026</span>
            <div class="titre-lecon">✍️ Ecriture et copie — Le sel</div>
        </div>

        <div class="cahier-seyes">
            <div class="cahier-ligne-texte" style="color:#D90429; font-size:18px; text-decoration:underline; margin-bottom:14px;">
                Le sel
            </div>
            <div class="cahier-ligne-texte" style="line-height:2.4; font-size:16px;">
                On retire le sel de l'eau de la mer, qui est salée.<br>
                Pour cela on fait venir l'eau dans les bassins.<br>
                L'air et le soleil font évaporer cette eau ; ce qui reste est du sel.<br>
                On trouve aussi du sel dans la terre, où il est en masses solides.
            </div>
        </div>

        <div style="text-align:center;">
            <a href="/francais/exercices/ecriture-copie" class="btn-retour">← Revenir à Ecriture et copie</a>
        </div>
    """
    return afficher(html)

# =============================================================================
# MATHÉMATIQUES - MENUS PRINCIPAUX
# =============================================================================
@app.route("/mathematiques/lecons")
def page_mathematiques_lecons():
    html = """
        <div class="cadre-menu">
            <h1 class="titre-principal" id="titre-math-lecons">
                Mathématiques — Leçons<br>
                <span class="sous-titre-selection" id="sous-titre-math-lecons">Choisissez une leçon</span>
            </h1>

            <button type="button" class="btn-rose btn-option" data-url="/mathematiques/lecons/arithmetique" data-titre="Arithmétiques">Arithmétiques</button>
            <button type="button" class="btn-rose btn-option" data-url="/mathematiques/lecons/geometrie" data-titre="Géométrie">Géométrie</button>
            <button type="button" class="btn-rose btn-option" data-url="/mathematiques/lecons/metrique" data-titre="Systeme métrique">Systeme métrique</button>

            <button type="button" id="btn-valider" class="btn-choose">➜ Choose</button>
            <a href="/programme?matiere=Mathematiques" class="btn-retour">← Revenir</a>
        </div>

        <script>
            let urlChoisie = "/mathematiques/lecons/arithmetique";
            const boutons = document.querySelectorAll('.btn-option');
            const sousTitre = document.getElementById('sous-titre-math-lecons');
            const btnValider = document.getElementById('btn-valider');

            boutons[0].classList.add('selected');
            sousTitre.textContent = boutons[0].getAttribute('data-titre');

            boutons.forEach(b => {
                b.addEventListener('click', () => {
                    boutons.forEach(x => x.classList.remove('selected'));
                    b.classList.add('selected');
                    urlChoisie = b.getAttribute('data-url');
                    sousTitre.textContent = b.getAttribute('data-titre');
                });
            });

            btnValider.addEventListener('click', () => {
                window.location.href = urlChoisie;
            });
        </script>
    """
    return afficher(html)

@app.route("/mathematiques/exercices")
def page_mathematiques_exercices():
    html = """
        <div class="cadre-menu">
            <h1 class="titre-principal" id="titre-math-ex">
                Exercices de Mathématiques<br>
                <span class="sous-titre-selection" id="sous-titre-math-ex">Choisissez une option</span>
            </h1>

            <button type="button" class="btn-rose btn-option" data-url="/mathematiques/exercices/arithmetique" data-titre="Arithmétiques">Arithmétiques</button>
            <button type="button" class="btn-rose btn-option" data-url="/mathematiques/exercices/geometrie" data-titre="Géométrie">Géométrie</button>
            <button type="button" class="btn-rose btn-option" data-url="/mathematiques/exercices/metrique" data-titre="Systeme métrique">Systeme métrique</button>

            <button type="button" id="btn-valider" class="btn-choose">➜ Choose</button>
            <a href="/programme?matiere=Mathematiques" class="btn-retour">← Revenir</a>
        </div>

        <script>
            let urlChoisie = "/mathematiques/exercices/arithmetique";
            const boutons = document.querySelectorAll('.btn-option');
            const sousTitre = document.getElementById('sous-titre-math-ex');
            const btnValider = document.getElementById('btn-valider');

            boutons[0].classList.add('selected');
            sousTitre.textContent = boutons[0].getAttribute('data-titre');

            boutons.forEach(b => {
                b.addEventListener('click', () => {
                    boutons.forEach(x => x.classList.remove('selected'));
                    b.classList.add('selected');
                    urlChoisie = b.getAttribute('data-url');
                    sousTitre.textContent = b.getAttribute('data-titre');
                });
            });

            btnValider.addEventListener('click', () => {
                window.location.href = urlChoisie;
            });
        </script>
    """
    return afficher(html)

# =============================================================================
# ARITHMÉTIQUE - LEÇONS (AVEC AJOUT "LA SOUSTRACTION SANS RETENUE")
# =============================================================================
@app.route("/mathematiques/lecons/arithmetique")
def page_arithmetique():
    html = """
        <div class="cadre-menu">
            <h1 class="titre-principal" id="titre-arith">
                Arithmétique<br>
                <span class="sous-titre-selection" id="sous-titre-arith">Choisissez une leçon</span>
            </h1>

            <button type="button" class="btn-rose btn-option" data-url="/mathematiques/lecons/arithmetique/comptage-10" data-titre="Comptage de 1 en 1 de 0 à 10">Comptage de 1 en 1 de 0 à 10</button>
            <button type="button" class="btn-rose btn-option" data-url="/mathematiques/lecons/arithmetique/comptage-49" data-titre="Comptage de 1 en 1 de 0 à 49">Comptage de 1 en 1 de 0 à 49</button>
            <button type="button" class="btn-rose btn-option" data-url="/mathematiques/lecons/arithmetique/addition-sans" data-titre="Addition sans retenue">Addition sans retenue</button>
            <button type="button" class="btn-rose btn-option" data-url="/mathematiques/lecons/arithmetique/addition-avec" data-titre="Addition avec retenue">Addition avec retenue</button>
            <button type="button" class="btn-rose btn-option" data-url="/mathematiques/lecons/arithmetique/comptage-119" data-titre="Comptage de 1 en 1 de 80 à 119">Comptage de 1 en 1 de 80 à 119</button>
            <button type="button" class="btn-rose btn-option" data-url="/mathematiques/lecons/arithmetique/soustraction-sans" data-titre="La soustraction sans retenue">La soustraction sans retenue</button>
            <button type="button" class="btn-rose btn-option" data-url="/mathematiques/lecons/arithmetique/soustraction-avec" data-titre="Soustraction avec retenue">Soustraction avec retenue</button>

            <button type="button" id="btn-valider" class="btn-choose">➜ Choose</button>
            <a href="/mathematiques/lecons" class="btn-retour">← Revenir aux leçons de Mathématiques</a>
        </div>

        <script>
            let urlChoisie = "/mathematiques/lecons/arithmetique/comptage-10";
            const boutons = document.querySelectorAll('.btn-option');
            const sousTitre = document.getElementById('sous-titre-arith');
            const btnValider = document.getElementById('btn-valider');

            boutons[0].classList.add('selected');
            sousTitre.textContent = boutons[0].getAttribute('data-titre');

            boutons.forEach(b => {
                b.addEventListener('click', () => {
                    boutons.forEach(x => x.classList.remove('selected'));
                    b.classList.add('selected');
                    urlChoisie = b.getAttribute('data-url');
                    sousTitre.textContent = b.getAttribute('data-titre');
                });
            });

            btnValider.addEventListener('click', () => {
                window.location.href = urlChoisie;
            });
        </script>
    """
    return afficher(html)

@app.route("/mathematiques/lecons/arithmetique/soustraction-sans")
def page_lecon_soustraction_sans():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Lundi 09 Novembre 2026</span>
            <div class="titre-lecon">📖 Soustraction sans retenue</div>
        </div>

        <div class="cahier-seyes">
            <div class="cahier-ligne-texte" style="color:#D90429; font-size:18px; text-decoration:underline; margin-bottom:14px;">
                Soustraction sans retenue
            </div>

            <div class="cahier-ligne-texte" style="line-height:2.2; font-size:16px;">
                On fait la <b>soustraction</b> quand on enlève, quand on ôte, quand on cherche le reste, quand on donne quelque chose à quelqu'un.
            </div>

            <div style="background:#FFF3E0; border-left:5px solid #F97316; border-radius:10px; padding:12px; margin:14px 0; font-size:16px; font-weight:bold; color:#C2410C;">
                ✦ Soustraction veut dire « <span style="color:#DC2626;">ôter</span> ».
            </div>

            <div class="cahier-ligne-texte" style="margin-top:16px;">
                ✦ Le signe de soustraction c'est : <b style="color:#D90429; font-size:20px;">-</b>
            </div>

            <div class="cahier-ligne-texte" style="margin-top:16px; color:#1E3A8A;">
                <u>Le mécanisme :</u>
            </div>

            <div style="display:flex; justify-content:center; gap:30px; align-items:center; margin-top:10px; flex-wrap:wrap;">
                <div style="background:#F0F9FF; border:2px dashed #0284C7; border-radius:12px; padding:14px 24px; font-size:18px; font-weight:bold; color:#0369A1;">
                    9 - 3 = 6
                </div>

                <div style="background:#FFFFFF; border:2px solid #80DEEA; border-radius:12px; padding:14px 28px; font-family:'Courier New', Courier, monospace; font-size:22px; font-weight:bold; text-align:right;">
                    &nbsp;&nbsp;9<br>
                    - 3<br>
                    ---<br>
                    &nbsp;&nbsp;6
                </div>
            </div>
        </div>

        <div style="text-align:center;">
            <a href="/mathematiques/lecons/arithmetique" class="btn-retour">← Revenir aux leçons d'Arithmétique</a>
        </div>
    """
    return afficher(html)

@app.route("/mathematiques/lecons/arithmetique/comptage-10")
def page_lecon_comptage_10():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Jeudi 17 Septembre 2026</span>
            <div class="titre-lecon">✨ Comptage de 1 en 1 de 0 à 10 ✨</div>
        </div>
        <div style="background-color:#E8F5E9; border:2px dashed #4CAF50; border-radius:14px; padding:16px; font-size:16px; font-weight:bold; color:#2E7D32; text-align:center;">
            0 ➔ 1 ➔ 2 ➔ 3 ➔ 4 ➔ 5 ➔ 6 ➔ 7 ➔ 8 ➔ 9 ➔ 10
        </div>
        <div style="text-align:center;">
            <a href="/mathematiques/lecons/arithmetique" class="btn-retour">← Revenir aux leçons d'Arithmétique</a>
        </div>
    """
    return afficher(html)

@app.route("/mathematiques/lecons/arithmetique/comptage-49")
def page_lecon_comptage_49():
    chiffres_49 = " ➔ ".join(str(i) for i in range(50))
    chiffres_79 = " - ".join(str(i) for i in range(50, 80))
    html = f"""
        <div style="text-align:center;">
            <span class="badge-date">📅 Lundi 28 Septembre 2026</span>
            <div class="titre-lecon">✨ Comptage de 1 en 1 de 0 à 49 ✨</div>
        </div>
        <div style="background-color:#E8F5E9; border:2px dashed #4CAF50; border-radius:12px; padding:12px; line-height:2; font-size:13px; color:#2E7D32; text-align:center;">
            {chiffres_49}
        </div>
        <p style="font-size:15px; font-weight:800; color:#FF2E93; margin-top:16px; margin-bottom:8px; text-align:center;">✍️ Écriture littérale de 0 à 10</p>
        <div style="background:#fff; border:2px solid #80DEEA; border-radius:10px; padding:10px; font-size:14px; font-weight:bold; color:#5D4037; text-align:center;">
            0=zéro | 1=un | 2=deux | 3=trois | 4=quatre | 5=cinq | 6=six | 7=sept | 8=huit | 9=neuf | 10=dix
        </div>

        <div style="margin-top:16px; background:#F0F9FF; border:3px solid #0284C7; border-radius:14px; padding:14px; text-align:center;">
            <div style="margin-bottom:8px;">
                <span style="background:#0284C7; color:#ffffff; font-size:13px; font-weight:bold; padding:4px 12px; border-radius:10px;">
                    📅 Lundi 12 Octobre 2026 — Suite de la leçon
                </span>
            </div>
            <p style="font-size:15px; font-weight:800; color:#0369A1; margin-bottom:8px;">✨ Comptage de 1 en 1 de 50 à 79 ✨</p>
            <div style="background:#ffffff; border-radius:10px; padding:12px; font-size:14px; font-weight:bold; color:#0F172A; line-height:2;">
                {chiffres_79}
            </div>
        </div>
        <div style="text-align:center;">
            <a href="/mathematiques/lecons/arithmetique" class="btn-retour">← Revenir aux leçons d'Arithmétique</a>
        </div>
    """
    return afficher(html)

@app.route("/mathematiques/lecons/arithmetique/comptage-119")
def page_lecon_comptage_119():
    chiffres_119 = " - ".join(str(i) for i in range(80, 120))
    html = f"""
        <div style="text-align:center;">
            <span class="badge-date">📅 Lundi 26 Octobre 2026</span>
            <div class="titre-lecon">✨ Comptage de 1 en 1 de 80 à 119 ✨</div>
        </div>

        <div style="background-color:#FFFFFF; border:3px solid #80DEEA; border-radius:14px; padding:14px; line-height:2.2; font-size:14px; font-weight:bold; color:#0F172A; text-align:center;">
            {chiffres_119}
        </div>

        <p style="font-size:15px; font-weight:800; color:#16A34A; margin-top:16px; margin-bottom:8px; text-align:center;">📊 Tableau de numération (110) :</p>
        <table border="2" cellpadding="8" cellspacing="0" style="width:65%; margin:auto; border-collapse:collapse; text-align:center; font-size:16px; font-weight:bold; background:#fff; border-color:#0284C7;">
            <tr style="background:#E0F2FE; color:#0369A1;">
                <td width="33%">c</td>
                <td width="33%">d</td>
                <td width="33%">u</td>
            </tr>
            <tr style="color:#D90429; font-size:18px;">
                <td>1</td>
                <td>1</td>
                <td>0</td>
            </tr>
        </table>
        <p style="font-size:13px; font-weight:bold; color:#0369A1; margin-top:8px; text-align:center;">110 = 1 centaine, 1 dizaine, 0 unité</p>

        <div style="text-align:center;">
            <a href="/mathematiques/lecons/arithmetique" class="btn-retour">← Revenir aux leçons d'Arithmétique</a>
        </div>
    """
    return afficher(html)

@app.route("/mathematiques/lecons/arithmetique/addition-sans")
def page_lecon_addition_sans():
    return redirect("/mathematiques/lecons/arithmetique")

    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Lundi 05 Octobre 2026</span>
            <div class="titre-lecon">Addition Sans Retenue</div>
        </div>
        <div style="background-color:#E8F5E9; border-left:5px solid #2E7D32; padding:12px; border-radius:8px; font-size:14px; margin-bottom:12px;">
            <b>Règle :</b> Le signe de l'addition est le <b style="color:#1B5E20; font-size:16px;">+</b>
        </div>
        <div style="background-color:#B3E5FC; border-radius:12px; padding:14px; font-family:monospace; font-size:17px; font-weight:bold; color:#1A237E; text-align:center;">
            5 + 3 = 8 &nbsp;&nbsp;|&nbsp;&nbsp; 13 + 5 = 18 &nbsp;&nbsp;|&nbsp;&nbsp; 31 + 16 = 47
        </div>
        <div style="text-align:center;">
            <a href="/mathematiques/lecons/arithmetique" class="btn-retour">← Revenir aux leçons d'Arithmétique</a>
        </div>
    """
    return afficher(html)

@app.route("/mathematiques/lecons/arithmetique/addition-avec")
def page_lecon_addition_avec():
    return redirect("/mathematiques/lecons/arithmetique")

    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Mercredi 21 Octobre 2026</span>
            <div class="titre-lecon">Addition Avec Retenue</div>
        </div>
        <div style="background-color:#E1BEE7; border-radius:12px; padding:14px; font-family:monospace; font-size:17px; font-weight:bold; color:#4A148C; text-align:center;">
            26 + 37 = 63 &nbsp;&nbsp;|&nbsp;&nbsp; 15 + 26 = 41
        </div>
        <div style="text-align:center;">
            <a href="/mathematiques/lecons/arithmetique" class="btn-retour">← Revenir aux leçons d'Arithmétique</a>
        </div>
    """
    return afficher(html)

@app.route("/mathematiques/lecons/arithmetique/soustraction-avec")
def page_lecon_soustraction_avec():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Jeudi 19 Novembre 2026</span>
            <div class="titre-lecon">📖 Soustraction avec retenue</div>
        </div>

        <div class="cahier-seyes">
            <div class="cahier-ligne-texte" style="color:#D90429; font-size:18px; text-decoration:underline; margin-bottom:14px;">
                Soustraction avec retenue
            </div>

            <div style="display:flex; justify-content:center; gap:30px; align-items:center; margin-top:10px; flex-wrap:wrap;">
                <div style="background:#F0F9FF; border:2px dashed #0284C7; border-radius:12px; padding:14px 24px; font-size:20px; font-weight:bold; color:#0369A1;">
                    55 - 29 = <span style="color:#16A34A;">26</span>
                </div>

                <div style="background:#FFFFFF; border:2px solid #80DEEA; border-radius:12px; padding:14px 28px; font-family:'Courier New', Courier, monospace; font-size:22px; font-weight:bold; text-align:right;">
                    &nbsp;&nbsp;5 <span style="color:#DC2626; font-size:13px; vertical-align:super;">1</span>5<br>
                    - 2<sub><span style="color:#DC2626; font-size:13px;">1</span></sub> 9<br>
                    -------<br>
                    &nbsp;&nbsp;<span style="color:#16A34A;">2 6</span>
                </div>
            </div>

            <div style="background:#FFF3E0; border-left:5px solid #F97316; border-radius:10px; padding:12px; margin-top:16px; font-size:14px; font-weight:bold; color:#C2410C; line-height:1.8;">
                💡 <b>Mécanisme :</b><br>
                • Unités : <b>5 - 9</b> est impossible ➔ on ajoute 1 dizaine (<b style="color:#DC2626;">15 - 9 = 6</b>).<br>
                • Dizaines : on reporte la retenue <b style="color:#DC2626;">1</b> sur le 2 (<b style="color:#DC2626;">2 + 1 = 3</b>) ➔ <b>5 - 3 = 2</b>.
            </div>
        </div>

        <div style="text-align:center;">
            <a href="/mathematiques/lecons/arithmetique" class="btn-retour">← Revenir aux leçons d'Arithmétique</a>
        </div>
    """
    return afficher(html)

@app.route("/mathematiques/lecons/geometrie")
def page_geometrie():
    html = """
        <div class="cadre-menu">
            <h1 class="titre-principal" id="titre-geo">
                Géométrie<br>
                <span class="sous-titre-selection" id="sous-titre-geo">Choisissez une leçon</span>
            </h1>

            <button type="button" class="btn-rose btn-option" data-url="/mathematiques/lecons/geometrie/point" data-titre="Les points">Les points</button>
            <button type="button" class="btn-rose btn-option" data-url="/mathematiques/lecons/geometrie/lignes" data-titre="Les lignes">Les lignes</button>

            <button type="button" id="btn-valider" class="btn-choose">➜ Choose</button>
            <a href="/mathematiques/lecons" class="btn-retour">← Revenir</a>
        </div>

        <script>
            let urlChoisie = "/mathematiques/lecons/geometrie/point";
            const boutons = document.querySelectorAll('.btn-option');
            const sousTitre = document.getElementById('sous-titre-geo');
            const btnValider = document.getElementById('btn-valider');

            boutons[0].classList.add('selected');
            sousTitre.textContent = boutons[0].getAttribute('data-titre');

            boutons.forEach(b => {
                b.addEventListener('click', () => {
                    boutons.forEach(x => x.classList.remove('selected'));
                    b.classList.add('selected');
                    urlChoisie = b.getAttribute('data-url');
                    sousTitre.textContent = b.getAttribute('data-titre');
                });
            });

            btnValider.addEventListener('click', () => {
                window.location.href = urlChoisie;
            });
        </script>
    """
    return afficher(html)

@app.route("/mathematiques/lecons/geometrie/point")
def page_lecon_point():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Jeudi 17 Septembre 2026</span>
            <div class="titre-lecon">Le Point</div>
        </div>
        <div style="background-color:#E8F5E9; border-left:5px solid #1B5E20; padding:14px; border-radius:8px; font-size:15px; color:#1B5E20; margin-bottom:20px;">
            ✦ Un point est une figure géométrique sans dimension (on ne peut pas mesurer).
        </div>
        <p style="text-align:center; font-size:28px; color:#D81B60; font-weight:bold;">● Point A</p>
        <div style="text-align:center;">
            <a href="/mathematiques/lecons/geometrie" class="btn-retour">← Revenir à la Géométrie</a>
        </div>
    """
    return afficher(html)

@app.route("/mathematiques/lecons/geometrie/lignes")
def page_lecon_lignes():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Jeudi 13 Octobre 2026</span>
            <div class="titre-lecon">📖 Géométrie — Les 5 sortes de lignes</div>
        </div>

        <div class="cahier-seyes">
            <div class="cahier-ligne-texte">Il y a 5 sortes de lignes :</div>
            
            <div style="margin-bottom:22px;">
                <p style="color:#1E3A8A; font-weight:bold; margin-bottom:6px;">1. Ligne droite horizontale</p>
                <svg width="240" height="30"><line x1="20" y1="15" x2="220" y2="15" stroke="#0284C7" stroke-width="3"/></svg>
            </div>

            <div style="margin-bottom:22px;">
                <p style="color:#1E3A8A; font-weight:bold; margin-bottom:6px;">2. Ligne droite verticale</p>
                <svg width="240" height="70"><line x1="60" y1="5" x2="60" y2="65" stroke="#0284C7" stroke-width="3"/></svg>
            </div>

            <div style="margin-bottom:22px;">
                <p style="color:#1E3A8A; font-weight:bold; margin-bottom:6px;">3. Ligne droite oblique</p>
                <svg width="240" height="50"><line x1="20" y1="40" x2="160" y2="10" stroke="#0284C7" stroke-width="3"/></svg>
            </div>

            <div style="margin-bottom:22px;">
                <p style="color:#1E3A8A; font-weight:bold; margin-bottom:6px;">4. Ligne brisée</p>
                <svg width="240" height="40"><polyline points="20,30 50,10 80,30 110,10 140,30" fill="none" stroke="#0284C7" stroke-width="3"/></svg>
            </div>

            <div style="margin-bottom:22px;">
                <p style="color:#1E3A8A; font-weight:bold; margin-bottom:6px;">5. Ligne courbe</p>
                <svg width="240" height="40"><path d="M 20 20 Q 60 0 100 25 T 180 20" fill="none" stroke="#0284C7" stroke-width="3"/></svg>
            </div>

            <!-- SUITE DE LA LEÇON GÉOMÉTRIE : LES LIGNES (PERPENDICULAIRES & PARALLÈLES) -->
            <div style="margin-top:26px; padding-top:18px; border-top:2px dashed #80DEEA;">
                <div style="text-align:center; margin-bottom:16px;">
                    <div style="display:inline-block; border:2.5px solid #1E3A8A; background:#FFFDF7; padding:8px 18px; border-radius:6px; color:#D90429; font-weight:800; font-size:16px; line-height:1.4;">
                        Suite de la leçon Géométrie :<br>les lignes
                    </div>
                </div>

                <div style="margin-bottom:22px;">
                    <p style="color:#1E3A8A; font-weight:bold; font-size:15px; line-height:1.7; margin-bottom:10px;">
                        Une ligne <span style="color:#D90429;">perpendiculaire</span>, c'est deux lignes qui se croisent.
                    </p>
                    <div style="display:flex; flex-wrap:wrap; gap:20px; align-items:center; justify-content:flex-start;">
                        <svg width="160" height="100" viewBox="0 0 160 100">
                            <line x1="20" y1="18" x2="140" y2="18" stroke="#1E293B" stroke-width="3" stroke-linecap="round"/>
                            <line x1="80" y1="18" x2="80" y2="90" stroke="#1E293B" stroke-width="3" stroke-linecap="round"/>
                            <polyline points="80,30 92,30 92,18" fill="none" stroke="#D90429" stroke-width="2"/>
                        </svg>
                        <svg width="140" height="100" viewBox="0 0 140 100">
                            <line x1="26" y1="12" x2="26" y2="90" stroke="#1E293B" stroke-width="3" stroke-linecap="round"/>
                            <line x1="26" y1="52" x2="122" y2="52" stroke="#1E293B" stroke-width="3" stroke-linecap="round"/>
                            <polyline points="26,40 38,40 38,52" fill="none" stroke="#D90429" stroke-width="2"/>
                        </svg>
                    </div>
                </div>

                <div style="margin-bottom:10px;">
                    <p style="color:#1E3A8A; font-weight:bold; font-size:15px; line-height:1.7; margin-bottom:10px;">
                        Les 2 lignes à la même distance et même direction, ce sont des lignes <span style="color:#D90429; font-weight:800;">parallèles</span>.
                    </p>
                    <div style="display:flex; flex-wrap:wrap; gap:26px; align-items:center; justify-content:flex-start;">
                        <svg width="145" height="90" viewBox="0 0 145 90">
                            <line x1="20" y1="28" x2="125" y2="28" stroke="#1E293B" stroke-width="3" stroke-linecap="round"/>
                            <line x1="20" y1="62" x2="125" y2="62" stroke="#1E293B" stroke-width="3" stroke-linecap="round"/>
                        </svg>
                        <svg width="110" height="95" viewBox="0 0 110 95">
                            <line x1="34" y1="12" x2="34" y2="82" stroke="#1E293B" stroke-width="3" stroke-linecap="round"/>
                            <line x1="76" y1="12" x2="76" y2="82" stroke="#1E293B" stroke-width="3" stroke-linecap="round"/>
                        </svg>
                    </div>
                </div>
            </div>
        </div>

        <div style="text-align:center;">
            <a href="/mathematiques/lecons/geometrie" class="btn-retour">← Revenir à la Géométrie</a>
        </div>
    """
    return afficher(html)

@app.route("/mathematiques/lecons/metrique")
def page_metrique():
    html = """
        <div class="cadre-menu">
            <h1 class="titre-principal" id="titre-met">
                Système métrique<br>
                <span class="sous-titre-selection" id="sous-titre-met">Choisissez une leçon</span>
            </h1>

            <button type="button" class="btn-rose btn-option" data-url="/mathematiques/lecons/metrique/regle" data-titre="Mesurer avec un règle graduée">Mesurer avec un règle graduée</button>
            <button type="button" class="btn-rose btn-option" data-url="/mathematiques/lecons/metrique/segment" data-titre="Mesurer un segment">Mesurer un segment</button>
            <button type="button" class="btn-rose btn-option" data-url="/mathematiques/lecons/metrique/unite-longueur" data-titre="Unité principale de mesure de longueur">Unité principale de mesure de longueur</button>

            <button type="button" id="btn-valider" class="btn-choose">➜ Choose</button>
            <a href="/mathematiques/lecons" class="btn-retour">← Revenir</a>
        </div>

        <script>
            let urlChoisie = "/mathematiques/lecons/metrique/regle";
            const boutons = document.querySelectorAll('.btn-option');
            const sousTitre = document.getElementById('sous-titre-met');
            const btnValider = document.getElementById('btn-valider');

            boutons[0].classList.add('selected');
            sousTitre.textContent = boutons[0].getAttribute('data-titre');

            boutons.forEach(b => {
                b.addEventListener('click', () => {
                    boutons.forEach(x => x.classList.remove('selected'));
                    b.classList.add('selected');
                    urlChoisie = b.getAttribute('data-url');
                    sousTitre.textContent = b.getAttribute('data-titre');
                });
            });

            btnValider.addEventListener('click', () => {
                window.location.href = urlChoisie;
            });
        </script>
    """
    return afficher(html)

@app.route("/mathematiques/lecons/metrique/regle")
def page_lecon_regle():
    lignes_graduations = ""
    for i in range(9):
        gx = 10 + i * 35
        lignes_graduations += f'<line x1="{gx}" y1="10" x2="{gx}" y2="24" stroke="#854D0E" stroke-width="1.5"/>'
        lignes_graduations += f'<text x="{gx - 4}" y="38" font-size="11" font-weight="bold" fill="#854D0E">{i}</text>'
        if i < 8:
            for mm in range(1, 10):
                mx = gx + mm * 3.5
                hmm = 18 if mm == 5 else 15
                lignes_graduations += f'<line x1="{mx}" y1="10" x2="{mx}" y2="{hmm}" stroke="#854D0E" stroke-width="1"/>'

    html = f"""
        <div style="text-align:center;">
            <span class="badge-date">📅 Mardi 23 Septembre 2026</span>
            <div class="titre-lecon">📏 Système métrique — Mesurer avec une règle graduée</div>
        </div>

        <div class="cahier-seyes">
            <div class="cahier-ligne-texte">1. Poser le 0 de la règle sur le point de départ.</div>
            <div class="cahier-ligne-texte">2. Marquer la graduation voulue (ex: 4 cm) et relier.</div>

            <svg width="340" height="130" style="margin-top:10px;">
                <rect x="10" y="10" width="300" height="45" rx="6" fill="#FEF08A" stroke="#CA8A04" stroke-width="2"/>
                {lignes_graduations}
                <line x1="10" y1="85" x2="150" y2="85" stroke="#DC2626" stroke-width="3"/>
                <line x1="10" y1="78" x2="10" y2="92" stroke="#DC2626" stroke-width="3"/>
                <line x1="150" y1="78" x2="150" y2="92" stroke="#DC2626" stroke-width="3"/>
                <text x="65" y="108" font-size="13" font-weight="bold" fill="#DC2626">4 cm</text>
            </svg>
        </div>

        <div style="text-align:center;">
            <a href="/mathematiques/lecons/metrique" class="btn-retour">← Revenir au Système métrique</a>
        </div>
    """
    return afficher(html)

@app.route("/mathematiques/lecons/metrique/segment")
def page_lecon_segment():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Jeudi 08 Octobre 2026</span>
            <div class="titre-lecon">📖 Système métrique — Mesurer un segment</div>
        </div>

        <div class="cahier-seyes">
            <div class="cahier-ligne-texte">✦ Le segment est une ligne limitée qui a un début et une fin :</div>
            <svg width="300" height="50">
                <line x1="30" y1="25" x2="210" y2="25" stroke="#0F172A" stroke-width="3"/>
                <line x1="30" y1="15" x2="30" y2="35" stroke="#0F172A" stroke-width="3"/>
                <line x1="210" y1="15" x2="210" y2="35" stroke="#0F172A" stroke-width="3"/>
                <text x="12" y="30" font-size="14" font-weight="bold" fill="#DC2626">A</text>
                <text x="220" y="30" font-size="14" font-weight="bold" fill="#DC2626">B</text>
                <text x="80" y="15" font-size="12" font-weight="bold" fill="#047857">Segment [AB]</text>
            </svg>

            <div class="cahier-ligne-texte" style="margin-top:20px;">✦ La demi-droite est limitée d'un seul côté par son origine :</div>
            <svg width="300" height="50">
                <line x1="30" y1="25" x2="210" y2="25" stroke="#0F172A" stroke-width="3"/>
                <line x1="30" y1="15" x2="30" y2="35" stroke="#0F172A" stroke-width="3"/>
                <polyline points="200,20 210,25 200,30" fill="none" stroke="#0F172A" stroke-width="3"/>
                <text x="12" y="30" font-size="14" font-weight="bold" fill="#DC2626">A</text>
                <text x="75" y="15" font-size="12" font-weight="bold" fill="#047857">Demi-droite [Ax)</text>
            </svg>

            <div class="cahier-ligne-texte" style="margin-top:20px;">✦ La droite n'a pas de limites :</div>
            <svg width="300" height="50">
                <line x1="10" y1="25" x2="230" y2="25" stroke="#0F172A" stroke-width="3" stroke-dasharray="6,4"/>
                <text x="90" y="15" font-size="12" font-weight="bold" fill="#047857">Droite (d)</text>
            </svg>
        </div>

        <div style="text-align:center;">
            <a href="/mathematiques/lecons/metrique" class="btn-retour">← Revenir au Système métrique</a>
        </div>
    """
    return afficher(html)

@app.route("/mathematiques/lecons/metrique/unite-longueur")
def page_lecon_metrique_unite_longueur():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Jeudi 12 Novembre 2026</span>
            <div class="titre-lecon">📏 Unité principale de mesure de longueur (m)</div>
        </div>

        <div class="cahier-seyes">
            <div style="border:2px solid #0284C7; border-radius:10px; padding:10px 14px; background:#F0F9FF; margin-bottom:14px; text-align:center;">
                <b style="color:#DC2626; font-size:17px;">Unité principale de mesure de longueur (m)</b>
            </div>

            <div class="cahier-ligne-texte" style="color:#DC2626; font-weight:bold; text-decoration:underline; margin-bottom:8px;">
                Les différentes sortes de mètre :
            </div>
            <div style="font-size:15px; line-height:2; padding-left:10px; margin-bottom:14px;">
                - mètre ruban<br>
                - mètre roulant<br>
                - mètre pliant<br>
                - mètre rigide plat<br>
                - mètre rigide
            </div>

            <div style="background:#FEFCE8; border-left:4px solid #CA8A04; padding:10px 12px; border-radius:6px; font-size:15px; line-height:1.8; margin-bottom:14px;">
                <b>Pour mesurer la longueur de quelque chose ou de quelqu'un, on se sert d'un mètre.</b>
            </div>

            <div style="font-size:15px; line-height:2.1;">
                ✦ <b style="color:#DC2626;">Le mètre ruban</b> est employé par <b style="color:#1E3A8A;">le tailleur et la couturière</b>.<br>
                ✦ <b style="color:#DC2626;">Le mètre roulant</b> est employé par <b style="color:#1E3A8A;">le maçon</b>.<br>
                ✦ <b style="color:#DC2626;">Le mètre pliant</b> est employé par <b style="color:#1E3A8A;">le menuisier</b>.<br>
                ✦ <b style="color:#DC2626;">Le mètre rigide plat</b> est employé par <b style="color:#1E3A8A;">l'école</b>.<br>
                ✦ <b style="color:#DC2626;">Le mètre rigide</b> est employé par <b style="color:#1E3A8A;">le marchand d'étoffe</b>.
            </div>
        </div>

        <div style="text-align:center;">
            <a href="/mathematiques/lecons/metrique" class="btn-retour">← Revenir au Système métrique</a>
        </div>
    """
    return afficher(html)

# =============================================================================
# EXERCICES DE MATHÉMATIQUES (ARITHMÉTIQUE, GÉOMÉTRIE, MÉTRIQUE)
# =============================================================================
@app.route("/mathematiques/exercices/arithmetique")
def page_exercices_arithmetique():
    html = """
        <div class="cadre-menu">
            <h1 class="titre-principal" id="titre-ex-arith">
                Exercices d'Arithmétique<br>
                <span class="sous-titre-selection" id="sous-titre-ex-arith">Choisissez un exercice</span>
            </h1>

            <button type="button" class="btn-rose btn-option" data-url="/mathematiques/exercices/arithmetique/comptage-10" data-titre="1-Compte de 1 en 1 de 0 à 10.">1-Compte de 1 en 1 de 0 à 10.</button>
            <button type="button" class="btn-rose btn-option" data-url="/mathematiques/exercices/arithmetique/comptage-49" data-titre="1-Compte de 1 en 1 de 30 à 49.">1-Compte de 1 en 1 de 30 à 49.</button>
            <button type="button" class="btn-rose btn-option" data-url="/mathematiques/exercices/arithmetique/ecris-lettres" data-titre="1-Ecris en lettres.">1-Ecris en lettres.</button>
            <button type="button" class="btn-rose btn-option" data-url="/mathematiques/exercices/arithmetique/comptage-75" data-titre="1-Compte de 1 en 1 de 55 à 75.">1-Compte de 1 en 1 de 55 à 75.</button>
            <button type="button" class="btn-rose btn-option" data-url="/mathematiques/exercices/arithmetique/pose-effectue" data-titre="1-Pose et effectue.">1-Pose et effectue.</button>
            <button type="button" class="btn-rose btn-option" data-url="/mathematiques/exercices/arithmetique/ecris" data-titre="1-Ecris">1-Ecris</button>
            <button type="button" class="btn-rose btn-option" data-url="/mathematiques/exercices/arithmetique/on-pose-effectue" data-titre="1-On pose et effectue">1-On pose et effectue</button>
            <button type="button" class="btn-rose btn-option" data-url="/mathematiques/exercices/arithmetique/lettres" data-titre="1-Lettres">1-Lettres</button>
            <button type="button" class="btn-rose btn-option" data-url="/mathematiques/exercices/arithmetique/arithmetiques" data-titre="1-Arithmétiques">1-Arithmétiques</button>

            <button type="button" id="btn-valider" class="btn-choose">➜ Choose</button>
            <a href="/mathematiques/exercices" class="btn-retour">← Revenir</a>
        </div>

        <script>
            let urlChoisie = "/mathematiques/exercices/arithmetique/comptage-10";
            const boutons = document.querySelectorAll('.btn-option');
            const sousTitre = document.getElementById('sous-titre-ex-arith');
            const btnValider = document.getElementById('btn-valider');

            boutons[0].classList.add('selected');
            sousTitre.textContent = boutons[0].getAttribute('data-titre');

            boutons.forEach(b => {
                b.addEventListener('click', () => {
                    boutons.forEach(x => x.classList.remove('selected'));
                    b.classList.add('selected');
                    urlChoisie = b.getAttribute('data-url');
                    sousTitre.textContent = b.getAttribute('data-titre');
                });
            });

            btnValider.addEventListener('click', () => {
                window.location.href = urlChoisie;
            });
        </script>
    """
    return afficher(html)

@app.route("/mathematiques/exercices/arithmetique/comptage-10")
def page_ex_comptage_10():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Lundi 21 Septembre 2026</span>
            <div class="titre-lecon">✏️ Arithmétiques — Exercices</div>
        </div>
        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">1) Compte de 1 en 1 de 0 à 10 :</p>
        <div style="background:#fff; border:2px solid #80DEEA; border-radius:10px; padding:10px; text-align:center; font-size:15px; margin-bottom:12px;">
            0 - 1 - 2 - 3 - 4 - 5 - 6 - 7 - 8 - 9 - 10
        </div>
        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">2) Complète les pointillés :</p>
        <div style="background:#fff; border:2px solid #80DEEA; border-radius:10px; padding:10px; text-align:center; font-size:15px; margin-bottom:12px;">
            2 - 3 - 4 - 5 - 6 - 7 - <b style="color:red;">. . .</b> - 9 - 10
        </div>
        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">3) Dictée :</p>
        <div style="background:#fff; border:2px solid #80DEEA; border-radius:10px; padding:10px; color:#D81B60; font-weight:bold; text-align:center; font-size:15px;">
            9 - 2 - 10 - 3 - 8
        </div>
        <div style="text-align:center;">
            <a href="/mathematiques/exercices/arithmetique" class="btn-retour">← Revenir aux exercices d'Arithmétique</a>
        </div>
    """
    return afficher(html)

@app.route("/mathematiques/exercices/arithmetique/comptage-49")
def page_ex_comptage_49():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Mardi 29 Septembre 2026</span>
            <div class="titre-lecon">✏️ Arithmétique — Exercices</div>
        </div>
        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">1) Compte de 1 en 1 de 30 à 49 :</p>
        <div style="background:#fff; border:2px solid #80DEEA; border-radius:10px; padding:10px; line-height:2; text-align:center; font-size:15px; margin-bottom:12px;">
            30 - 31 - 32 - 33 - 34 - 35 - 36 - 37 - 38<br>39 - 40 - 41 - 42 - 43 - 44 - 45 - 46 - 47<br>48 - 49
        </div>
        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">2) Écrire en lettre :</p>
        <div style="background:#fff; border:2px solid #80DEEA; border-radius:10px; padding:10px; font-size:15px; margin-bottom:12px;">
            1 = un &nbsp;&nbsp;|&nbsp;&nbsp; 5 = cinq<br>0 = zéro &nbsp;|&nbsp;&nbsp; 2 = deux
        </div>
        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">3) Dictée :</p>
        <div style="background:#fff; border:2px solid #80DEEA; border-radius:10px; padding:10px; color:#D81B60; font-weight:bold; text-align:center; font-size:15px;">
            42 - 18 - 30 - 5 - 44 - 25 - 3
        </div>
        <div style="text-align:center;">
            <a href="/mathematiques/exercices/arithmetique" class="btn-retour">← Revenir aux exercices d'Arithmétique</a>
        </div>
    """
    return afficher(html)

@app.route("/mathematiques/exercices/arithmetique/ecris-lettres")
def page_ex_ecris_lettres():
    html = """
        <div class="titre-lecon">✏️ Arithmétique — Écris en lettres</div>
        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">1) Écris en lettres :</p>
        <div style="background:#fff; border:2px solid #80DEEA; border-radius:10px; padding:10px; font-size:15px; line-height:2; margin-bottom:12px;">
            10 = dix &nbsp;&nbsp;|&nbsp;&nbsp; 8 = huit<br>2 = deux &nbsp;|&nbsp;&nbsp; 6 = six<br>5 = cinq
        </div>
        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">2) Pose et effectue :</p>
        <div style="background:#E1F5FE; border-radius:10px; padding:10px; font-family:monospace; font-size:16px; font-weight:bold; text-align:center;">
            7 + 2 = 9 &nbsp;&nbsp;|&nbsp;&nbsp; 23 + 15 = 38<br>11 + 8 = 19 &nbsp;|&nbsp;&nbsp; 34 + 14 = 48
        </div>
        <div style="text-align:center;">
            <a href="/mathematiques/exercices/arithmetique" class="btn-retour">← Revenir aux exercices d'Arithmétique</a>
        </div>
    """
    return afficher(html)

@app.route("/mathematiques/exercices/arithmetique/comptage-75")
def page_ex_comptage_75():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Lundi 12 Octobre 2026</span>
            <div class="titre-lecon">✏️ Arithmétique — Exercices</div>
        </div>
        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">1) Compte de 1 en 1 de 55 à 75 :</p>
        <div style="background:#fff; border:2px solid #80DEEA; border-radius:10px; padding:10px; line-height:2; text-align:center; font-size:14px; margin-bottom:12px;">
            55 - 56 - 57 - 58 - 59 - 60 - 61 - 62 - 63 - 64<br>65 - 66 - 67 - 68 - 69 - 70 - 71 - 72 - 73 - 74 - 75
        </div>
        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">2) Décompose :</p>
        <div style="background:#fff; border:2px solid #80DEEA; border-radius:10px; padding:10px; color:#B71C1C; font-weight:bold; font-size:15px; margin-bottom:12px;">
            24 = 2 d 4 u &nbsp;&nbsp;|&nbsp;&nbsp; 67 = 6 d 7 u<br>3 = 3 u &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;|&nbsp;&nbsp; 15 = 1 d 5 u
        </div>
        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">3) Pose et effectue :</p>
        <div style="background:#E1F5FE; border-radius:10px; padding:10px; font-family:monospace; font-size:16px; font-weight:bold; text-align:center;">
            46 + 23 = 69 &nbsp;|&nbsp; 23 + 2 = 25<br>50 + 49 = 99 &nbsp;|&nbsp; 18 + 21 = 39
        </div>
        <div style="text-align:center;">
            <a href="/mathematiques/exercices/arithmetique" class="btn-retour">← Revenir aux exercices d'Arithmétique</a>
        </div>
    """
    return afficher(html)

@app.route("/mathematiques/exercices/arithmetique/pose-effectue")
def page_ex_pose_effectue():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Mercredi 21 Octobre 2026</span>
            <div class="titre-lecon">✏️ Arithmétique — Pose et Effectue (Avec retenue)</div>
        </div>
        <div style="background:#E1F5FE; border-radius:10px; padding:12px; font-family:monospace; font-size:16px; font-weight:bold; text-align:center; margin-bottom:12px;">
            54 + 16 = 70 &nbsp;|&nbsp; 28 + 35 = 63<br>46 + 26 = 72 &nbsp;|&nbsp; 12 + 5 = 17<br>36 + 28 = 64 &nbsp;|&nbsp; 33 + 15 = 48
        </div>
        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">2) Décompose :</p>
        <div style="background:#fff; border:2px solid #80DEEA; border-radius:10px; padding:10px; color:#B71C1C; font-weight:bold; font-size:15px;">
            57 = 5 d 7 u &nbsp;&nbsp;|&nbsp;&nbsp; 8 = 8 u &nbsp;&nbsp;|&nbsp;&nbsp; 62 = 6 d 2 u
        </div>
        <div style="text-align:center;">
            <a href="/mathematiques/exercices/arithmetique" class="btn-retour">← Revenir aux exercices d'Arithmétique</a>
        </div>
    """
    return afficher(html)

@app.route("/mathematiques/exercices/arithmetique/ecris")
def page_ex_arith_ecris():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Lundi 26 Octobre 2026</span>
            <div class="titre-lecon">✏️ Arithmétique — Écris & Décompose</div>
        </div>

        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">1) Écris en lettres :</p>
        <div style="background:#fff; border:2px solid #80DEEA; border-radius:10px; padding:10px; font-size:15px; font-weight:bold; line-height:2.2; margin-bottom:12px;">
            ✦ <b>6</b> = six<br>
            ✦ <b>8</b> = huit<br>
            ✦ <b>0</b> = zéro<br>
            ✦ <b>10</b> = dix
        </div>

        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">2) Compte de 1 en 1 de 87 à 107 :</p>
        <div style="background:#F0F9FF; border:2px dashed #0284C7; border-radius:10px; padding:10px; font-size:13px; font-weight:bold; color:#0369A1; line-height:2; text-align:center; margin-bottom:12px;">
            87 - 88 - 89 - 90 - 91 - 92 - 93 - 94 - 95 - 96 - 97 - 98 - 99 - 100 - 101 - 102 - 103 - 104 - 105 - 106 - 107.
        </div>

        <p style="font-weight:bold; color:#0D47A1; margin-bottom:6px;">3) Décompose :</p>
        <div style="background:#fff; border:2px solid #80DEEA; border-radius:10px; padding:10px; font-size:15px; font-weight:bold; line-height:2.2;">
            ✦ 85 = <b style="color:#D81B60;">8 d 5 u</b><br>
            ✦ 92 = <b style="color:#D81B60;">9 d 2 u</b><br>
            ✦ 5 &nbsp;= <b style="color:#D81B60;">5 u</b><br>
            ✦ 113 = <b style="color:#D81B60;">1 c 1 d 3 u</b><br>
            ✦ 7 &nbsp;= <b style="color:#D81B60;">7 u</b><br>
            ✦ 119 = <b style="color:#D81B60;">1 c 1 d 9 u</b>
        </div>
        <div style="text-align:center;">
            <a href="/mathematiques/exercices/arithmetique" class="btn-retour">← Revenir aux exercices d'Arithmétique</a>
        </div>
    """
    return afficher(html)

@app.route("/mathematiques/exercices/arithmetique/on-pose-effectue")
def page_ex_arith_on_pose_effectue():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Lundi 09 Novembre 2026</span>
            <div class="titre-lecon">✏️ Arithmétiques — Pose et éffectue</div>
        </div>

        <div class="cahier-seyes">
            <table class="table-calc">
                <tr>
                    <td>
                        <span style="color:#0D47A1;">9 - 3 = 6</span><br><br>
                        &nbsp;&nbsp;9<br>
                        - 3<br>
                        -----<br>
                        &nbsp;&nbsp;<span style="color:#16A34A;">6</span>
                    </td>
                    <td>
                        <span style="color:#0D47A1;">86 - 42 = 44</span><br><br>
                        &nbsp;&nbsp;8 6<br>
                        - 4 2<br>
                        -------<br>
                        &nbsp;&nbsp;<span style="color:#16A34A;">4 4</span>
                    </td>
                </tr>
                <tr>
                    <td>
                        <span style="color:#0D47A1;">117 - 15 = 102</span><br><br>
                        &nbsp;&nbsp;1 1 7<br>
                        - &nbsp;&nbsp;1 5<br>
                        ---------<br>
                        &nbsp;&nbsp;<span style="color:#16A34A;">1 0 2</span>
                    </td>
                    <td>
                        <span style="color:#0D47A1;">112 - 11 = 101</span><br><br>
                        &nbsp;&nbsp;1 1 2<br>
                        - &nbsp;&nbsp;1 1<br>
                        ---------<br>
                        &nbsp;&nbsp;<span style="color:#16A34A;">1 0 1</span>
                    </td>
                </tr>
                <tr>
                    <td>
                        <span style="color:#0D47A1;">76 - 4 = 72</span><br><br>
                        &nbsp;&nbsp;7 6<br>
                        - &nbsp;&nbsp;4<br>
                        -------<br>
                        &nbsp;&nbsp;<span style="color:#16A34A;">7 2</span>
                    </td>
                    <td>
                        <span style="color:#0D47A1;">98 - 67 = 31</span><br><br>
                        &nbsp;&nbsp;9 8<br>
                        - 6 7<br>
                        -------<br>
                        &nbsp;&nbsp;<span style="color:#16A34A;">3 1</span>
                    </td>
                </tr>
                <tr>
                    <td>
                        <span style="color:#0D47A1;">83 - 51 = 32</span><br><br>
                        &nbsp;&nbsp;8 3<br>
                        - 5 1<br>
                        -------<br>
                        &nbsp;&nbsp;<span style="color:#16A34A;">3 2</span>
                    </td>
                    <td>
                        <span style="color:#0D47A1;">45 - 2 = 43</span><br><br>
                        &nbsp;&nbsp;4 5<br>
                        - &nbsp;&nbsp;2<br>
                        -------<br>
                        &nbsp;&nbsp;<span style="color:#16A34A;">4 3</span>
                    </td>
                </tr>
            </table>
        </div>

        <div style="text-align:center;">
            <a href="/mathematiques/exercices/arithmetique" class="btn-retour">← Revenir aux exercices d'Arithmétique</a>
        </div>
    """
    return afficher(html)

@app.route("/mathematiques/exercices/arithmetique/lettres")
def page_ex_arith_lettres():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Lundi 16 Novembre 2026</span>
            <div class="titre-lecon">✏️ Arithmétique — 1-Lettres</div>
        </div>

        <div class="cahier-seyes">
            <div class="cahier-ligne-texte" style="color:#0D47A1;">1) Écris en lettres :</div>
            <div style="background:#FFFFFF; border:2px dashed #4CAF50; border-radius:10px; padding:10px 14px; font-size:15px; font-weight:bold; color:#1B5E20; margin-bottom:16px;">
                ✦ <b>48</b> = quarante-huit
            </div>

            <div class="cahier-ligne-texte" style="color:#0D47A1;">2) Pose et effectue :</div>
            <table class="table-calc">
                <tr>
                    <td>
                        <span style="color:#0D47A1;">54 - 18 = 36</span><br><br>
                        &nbsp;&nbsp;5 <span style="color:#DC2626; font-size:12px; vertical-align:super;">1</span>4<br>
                        - 1<sub><span style="color:#DC2626;">1</span></sub> 8<br>
                        -------<br>
                        &nbsp;&nbsp;<span style="color:#16A34A;">3 6</span>
                    </td>
                    <td>
                        <span style="color:#0D47A1;">92 - 46 = 46</span><br><br>
                        &nbsp;&nbsp;9 <span style="color:#DC2626; font-size:12px; vertical-align:super;">1</span>2<br>
                        - 4<sub><span style="color:#DC2626;">1</span></sub> 6<br>
                        -------<br>
                        &nbsp;&nbsp;<span style="color:#16A34A;">4 6</span>
                    </td>
                    <td>
                        <span style="color:#0D47A1;">35 - 27 = 08</span><br><br>
                        &nbsp;&nbsp;3 <span style="color:#DC2626; font-size:12px; vertical-align:super;">1</span>5<br>
                        - 2<sub><span style="color:#DC2626;">1</span></sub> 7<br>
                        -------<br>
                        &nbsp;&nbsp;<span style="color:#16A34A;">0 8</span>
                    </td>
                </tr>
            </table>
        </div>

        <div style="text-align:center;">
            <a href="/mathematiques/exercices/arithmetique" class="btn-retour">← Revenir aux exercices d'Arithmétique</a>
        </div>
    """
    return afficher(html)

@app.route("/mathematiques/exercices/arithmetique/arithmetiques")
def page_ex_arith_arithmetiques():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Lundi 23 Novembre 2026</span>
            <div class="titre-lecon">✏️ Arithmétique — 1-Arithmétiques</div>
        </div>

        <div class="cahier-seyes">
            <div class="cahier-ligne-texte" style="color:#0D47A1;">1) Écris en lettres :</div>
            <div style="background:#FFFFFF; border:2px dashed #4CAF50; border-radius:10px; padding:10px 14px; font-size:15px; font-weight:bold; color:#1B5E20; line-height:2.1; margin-bottom:16px;">
                ✦ <b>13</b> = treize<br>
                ✦ <b>11</b> = onze<br>
                ✦ <b>15</b> = quinze<br>
                ✦ <b>10</b> = dix
            </div>

            <div class="cahier-ligne-texte" style="color:#0D47A1;">2) Pose et effectue :</div>
            <table class="table-calc">
                <tr>
                    <td>
                        <span style="color:#0D47A1;">42 - 19 = 23</span><br><br>
                        &nbsp;&nbsp;4 <span style="color:#DC2626; font-size:12px; vertical-align:super;">1</span>2<br>
                        - 1<sub><span style="color:#DC2626;">1</span></sub> 9<br>
                        -------<br>
                        &nbsp;&nbsp;<span style="color:#16A34A;">2 3</span>
                    </td>
                    <td>
                        <span style="color:#0D47A1;">65 - 27 = 38</span><br><br>
                        &nbsp;&nbsp;6 <span style="color:#DC2626; font-size:12px; vertical-align:super;">1</span>5<br>
                        - 2<sub><span style="color:#DC2626;">1</span></sub> 7<br>
                        -------<br>
                        &nbsp;&nbsp;<span style="color:#16A34A;">3 8</span>
                    </td>
                </tr>
                <tr>
                    <td>
                        <span style="color:#0D47A1;">71 - 55 = 16</span><br><br>
                        &nbsp;&nbsp;7 <span style="color:#DC2626; font-size:12px; vertical-align:super;">1</span>1<br>
                        - 5<sub><span style="color:#DC2626;">1</span></sub> 5<br>
                        -------<br>
                        &nbsp;&nbsp;<span style="color:#16A34A;">1 6</span>
                    </td>
                    <td>
                        <span style="color:#0D47A1;">83 - 44 = 39</span><br><br>
                        &nbsp;&nbsp;8 <span style="color:#DC2626; font-size:12px; vertical-align:super;">1</span>3<br>
                        - 4<sub><span style="color:#DC2626;">1</span></sub> 4<br>
                        -------<br>
                        &nbsp;&nbsp;<span style="color:#16A34A;">3 9</span>
                    </td>
                </tr>
            </table>
        </div>

        <div style="text-align:center;">
            <a href="/mathematiques/exercices/arithmetique" class="btn-retour">← Revenir aux exercices d'Arithmétique</a>
        </div>
    """
    return afficher(html)

@app.route("/mathematiques/exercices/geometrie")
def page_exercices_geometrie():
    html = """
        <div class="cadre-menu">
            <h1 class="titre-principal" id="titre-ex-geo">
                Exercices de Géométrie<br>
                <span class="sous-titre-selection" id="sous-titre-ex-geo">Choisissez un exercice</span>
            </h1>

            <button type="button" class="btn-rose btn-option" data-url="/mathematiques/exercices/geometrie/ligne-6cm" data-titre="1-Trace une ligne droite horizontale de 6cm.">1-Trace une ligne droite horizontale de 6cm.</button>
            <button type="button" class="btn-rose btn-option" data-url="/mathematiques/exercices/geometrie/souligne" data-titre="1-Souligne la bonne réponse.">1-Souligne la bonne réponse.</button>
            <button type="button" class="btn-rose btn-option" data-url="/mathematiques/exercices/geometrie/tracage" data-titre="1-Tracage">1-Tracage</button>

            <button type="button" id="btn-valider" class="btn-choose">➜ Choose</button>
            <a href="/mathematiques/exercices" class="btn-retour">← Revenir</a>
        </div>

        <script>
            let urlChoisie = "/mathematiques/exercices/geometrie/ligne-6cm";
            const boutons = document.querySelectorAll('.btn-option');
            const sousTitre = document.getElementById('sous-titre-ex-geo');
            const btnValider = document.getElementById('btn-valider');

            boutons[0].classList.add('selected');
            sousTitre.textContent = boutons[0].getAttribute('data-titre');

            boutons.forEach(b => {
                b.addEventListener('click', () => {
                    boutons.forEach(x => x.classList.remove('selected'));
                    b.classList.add('selected');
                    urlChoisie = b.getAttribute('data-url');
                    sousTitre.textContent = b.getAttribute('data-titre');
                });
            });

            btnValider.addEventListener('click', () => {
                window.location.href = urlChoisie;
            });
        </script>
    """
    return afficher(html)

@app.route("/mathematiques/exercices/geometrie/ligne-6cm")
def page_ex_geo_ligne_6cm():
    html = """
        <div class="titre-lecon">✏️ Géométrie — Lignes de 6 cm et 4 cm</div>

        <div class="cahier-seyes">
            <div class="cahier-ligne-texte">1) Trace une ligne droite horizontale de 6 cm :</div>
            <svg width="260" height="50">
                <line x1="20" y1="20" x2="188" y2="20" stroke="#1E3A8A" stroke-width="3"/>
                <text x="90" y="14" font-size="12" font-weight="bold" fill="#047857">6 cm</text>
            </svg>

            <div class="cahier-ligne-texte" style="margin-top:16px;">2) Trace une ligne droite verticale de 4 cm :</div>
            <svg width="200" height="140">
                <line x1="50" y1="10" x2="50" y2="122" stroke="#1E3A8A" stroke-width="3"/>
                <text x="60" y="70" font-size="12" font-weight="bold" fill="#047857">4 cm</text>
            </svg>
        </div>

        <div style="text-align:center;">
            <a href="/mathematiques/exercices/geometrie" class="btn-retour">← Revenir aux exercices de Géométrie</a>
        </div>
    """
    return afficher(html)

@app.route("/mathematiques/exercices/geometrie/souligne")
def page_ex_geo_souligne():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Mercredi 14 Octobre 2026</span>
            <div class="titre-lecon">✏️ Géométrie — Souligne la bonne réponse & Tracés</div>
        </div>

        <div class="cahier-seyes">
            <div class="cahier-ligne-texte">1) Souligne la bonne réponse :</div>
            <div style="font-size:15px; line-height:2.2; margin-bottom:15px;">
                - 2 sortes de lignes<br>
                - 6 sortes de lignes<br>
                - <b style="color:#16A34A; text-decoration:underline;">5 sortes de lignes</b> ✓ (Bonne réponse)
            </div>

            <div class="cahier-ligne-texte">2) Trace une ligne droite horizontale :</div>
            <svg width="260" height="40"><line x1="20" y1="20" x2="188" y2="20" stroke="#0284C7" stroke-width="3"/><text x="60" y="14" font-size="12" font-weight="bold" fill="#047857">Ligne horizontale</text></svg>

            <div class="cahier-ligne-texte" style="margin-top:12px;">3) Trace une ligne droite oblique :</div>
            <svg width="260" height="60"><line x1="20" y1="50" x2="160" y2="15" stroke="#0284C7" stroke-width="3"/><text x="60" y="25" font-size="12" font-weight="bold" fill="#047857">Ligne oblique</text></svg>

            <div class="cahier-ligne-texte" style="margin-top:12px;">4) Trace une ligne verticale :</div>
            <svg width="200" height="130"><line x1="50" y1="10" x2="50" y2="122" stroke="#0284C7" stroke-width="3"/><text x="60" y="65" font-size="12" font-weight="bold" fill="#047857">Ligne verticale</text></svg>
        </div>

        <div style="text-align:center;">
            <a href="/mathematiques/exercices/geometrie" class="btn-retour">← Revenir aux exercices de Géométrie</a>
        </div>
    """
    return afficher(html)

@app.route("/mathematiques/exercices/geometrie/tracage")
def page_ex_geo_tracage():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Mardi 24 Novembre 2026</span>
            <div class="titre-lecon">✏️ Géométrie — 1-Tracage</div>
        </div>

        <div class="cahier-seyes">
            <div class="cahier-ligne-texte">1) Trace un [PC] = 6 cm en ligne horizontale :</div>
            <svg width="260" height="58" style="display:block; margin-bottom:14px;">
                <circle cx="20" cy="34" r="4" fill="#1E3A8A"/>
                <circle cx="188" cy="34" r="4" fill="#1E3A8A"/>
                <line x1="20" y1="34" x2="188" y2="34" stroke="#1E3A8A" stroke-width="3"/>
                <text x="16" y="20" font-size="13" font-weight="bold" fill="#1E3A8A">P</text>
                <text x="92" y="22" font-size="13" font-weight="bold" fill="#047857">6 cm</text>
                <text x="184" y="20" font-size="13" font-weight="bold" fill="#1E3A8A">C</text>
            </svg>

            <div class="cahier-ligne-texte">2) Trace une ligne brisée :</div>
            <svg width="250" height="75" style="display:block; margin-bottom:14px;">
                <polyline points="15,58 45,18 75,58 105,18 135,58 165,18 195,58" fill="none" stroke="#1E3A8A" stroke-width="3" stroke-linejoin="round"/>
            </svg>

            <div class="cahier-ligne-texte">3) Trace une demi-droite AP = 4 cm en ligne oblique :</div>
            <svg width="220" height="125" style="display:block;">
                <circle cx="30" cy="24" r="4" fill="#1E3A8A"/>
                <line x1="30" y1="24" x2="145" y2="105" stroke="#1E3A8A" stroke-width="3"/>
                <text x="26" y="15" font-size="13" font-weight="bold" fill="#1E3A8A">A</text>
                <text x="94" y="55" font-size="13" font-weight="bold" fill="#047857">4 cm</text>
                <text x="152" y="108" font-size="13" font-weight="bold" fill="#1E3A8A">P</text>
            </svg>
        </div>

        <div style="text-align:center;">
            <a href="/mathematiques/exercices/geometrie" class="btn-retour">← Revenir aux exercices de Géométrie</a>
        </div>
    """
    return afficher(html)

@app.route("/mathematiques/exercices/metrique")
def page_exercices_metrique():
    html = """
        <div class="cadre-menu">
            <h1 class="titre-principal" id="titre-ex-met">
                Exercices Système Métrique<br>
                <span class="sous-titre-selection" id="sous-titre-ex-met">Choisissez un exercice</span>
            </h1>

            <button type="button" class="btn-rose btn-option" data-url="/mathematiques/exercices/metrique/ligne-horiz" data-titre="1-Trace une ligne horizontale.">1-Trace une ligne horizontale.</button>
            <button type="button" class="btn-rose btn-option" data-url="/mathematiques/exercices/metrique/ligne-7cm" data-titre="1-Trace une ligne horizontale de 7cm.">1-Trace une ligne horizontale de 7cm.</button>
            <button type="button" class="btn-rose btn-option" data-url="/mathematiques/exercices/metrique/segment-ab" data-titre="1-Trace le segment [AB].">1-Trace le segment [AB].</button>
            <button type="button" class="btn-rose btn-option" data-url="/mathematiques/exercices/metrique/demi-droite" data-titre="1-Trace un demi droite.">1-Trace un demi droite.</button>
            <button type="button" class="btn-rose btn-option" data-url="/mathematiques/exercices/metrique/ij-4cm" data-titre="1-Trace [IJ] = 4cm.">1-Trace [IJ] = 4cm.</button>
            <button type="button" class="btn-rose btn-option" data-url="/mathematiques/exercices/metrique/segment-ab-6cm" data-titre="1-Trace un segment [AB] de 6 cm.">1-Trace un segment [AB] de 6 cm.</button>
            <button type="button" class="btn-rose btn-option" data-url="/mathematiques/exercices/metrique/complete" data-titre="1-Complete">1-Complete</button>
            <button type="button" class="btn-rose btn-option" data-url="/mathematiques/exercices/metrique/relie-metres" data-titre="1-Relie les mètres">1-Relie les mètres</button>
            <button type="button" class="btn-rose btn-option" data-url="/mathematiques/exercices/metrique/5-metres" data-titre="1-Il y a 5 metres">1-Il y a 5 metres</button>

            <button type="button" id="btn-valider" class="btn-choose">➜ Choose</button>
            <a href="/mathematiques/exercices" class="btn-retour">← Revenir</a>
        </div>

        <script>
            let urlChoisie = "/mathematiques/exercices/metrique/ligne-horiz";
            const boutons = document.querySelectorAll('.btn-option');
            const sousTitre = document.getElementById('sous-titre-ex-met');
            const btnValider = document.getElementById('btn-valider');

            boutons[0].classList.add('selected');
            sousTitre.textContent = boutons[0].getAttribute('data-titre');

            boutons.forEach(b => {
                b.addEventListener('click', () => {
                    boutons.forEach(x => x.classList.remove('selected'));
                    b.classList.add('selected');
                    urlChoisie = b.getAttribute('data-url');
                    sousTitre.textContent = b.getAttribute('data-titre');
                });
            });

            btnValider.addEventListener('click', () => {
                window.location.href = urlChoisie;
            });
        </script>
    """
    return afficher(html)

@app.route("/mathematiques/exercices/metrique/ligne-horiz")
def page_ex_met_ligne_horiz():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Mardi 22 Septembre 2026</span>
            <div class="titre-lecon">✏️ Système Métrique — Lignes 5 cm, 8 cm, 3 cm</div>
        </div>

        <div class="cahier-seyes">
            <div class="cahier-ligne-texte">1) Ligne horizontale de 5 cm :</div>
            <svg width="220" height="40"><line x1="20" y1="20" x2="160" y2="20" stroke="#1E3A8A" stroke-width="3"/><text x="75" y="14" font-size="12" font-weight="bold" fill="#047857">5 cm</text></svg>

            <div class="cahier-ligne-texte" style="margin-top:16px;">2) Ligne verticale de 8 cm :</div>
            <svg width="180" height="240"><line x1="50" y1="10" x2="50" y2="234" stroke="#1E3A8A" stroke-width="3"/><text x="60" y="120" font-size="12" font-weight="bold" fill="#047857">8 cm</text></svg>

            <div class="cahier-ligne-texte" style="margin-top:16px;">3) Ligne oblique de 3 cm :</div>
            <svg width="200" height="60"><line x1="20" y1="45" x2="104" y2="15" stroke="#1E3A8A" stroke-width="3"/><text x="45" y="25" font-size="12" font-weight="bold" fill="#047857">3 cm</text></svg>
        </div>

        <div style="text-align:center;">
            <a href="/mathematiques/exercices/metrique" class="btn-retour">← Revenir aux exercices de Système Métrique</a>
        </div>
    """
    return afficher(html)

@app.route("/mathematiques/exercices/metrique/ligne-7cm")
def page_ex_met_ligne_7cm():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Lundi 29 Septembre 2026</span>
            <div class="titre-lecon">✏️ Système Métrique — Ligne horizontale 7 cm, verticale 4 cm, oblique 5 cm</div>
        </div>

        <div class="cahier-seyes">
            <div class="cahier-ligne-texte">1) Ligne horizontale de 7 cm :</div>
            <svg width="260" height="40"><line x1="20" y1="20" x2="216" y2="20" stroke="#0F172A" stroke-width="3"/><text x="100" y="14" font-size="12" font-weight="bold" fill="#047857">7 cm</text></svg>

            <div class="cahier-ligne-texte" style="margin-top:16px;">2) Ligne verticale de 4 cm :</div>
            <svg width="180" height="140"><line x1="50" y1="10" x2="50" y2="122" stroke="#0F172A" stroke-width="3"/><text x="60" y="70" font-size="12" font-weight="bold" fill="#047857">4 cm</text></svg>

            <div class="cahier-ligne-texte" style="margin-top:16px;">3) Ligne oblique de 5 cm :</div>
            <svg width="220" height="80"><line x1="20" y1="65" x2="160" y2="15" stroke="#0F172A" stroke-width="3"/><text x="75" y="32" font-size="12" font-weight="bold" fill="#047857">5 cm</text></svg>
        </div>

        <div style="text-align:center;">
            <a href="/mathematiques/exercices/metrique" class="btn-retour">← Revenir aux exercices de Système Métrique</a>
        </div>
    """
    return afficher(html)

@app.route("/mathematiques/exercices/metrique/segment-ab")
def page_ex_met_segment_ab():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Jeudi 08 Octobre 2026</span>
            <div class="titre-lecon">✏️ Système Métrique — Trace les segments [AB], [DE], [AC], [FH]</div>
        </div>

        <div class="cahier-seyes">
            <div class="cahier-ligne-texte">1) Trace les segments en ligne horizontale :</div>

            <svg width="300" height="45">
                <line x1="30" y1="20" x2="170" y2="20" stroke="#1E3A8A" stroke-width="3"/>
                <line x1="30" y1="10" x2="30" y2="30" stroke="#1E3A8A" stroke-width="3"/>
                <line x1="170" y1="10" x2="170" y2="30" stroke="#1E3A8A" stroke-width="3"/>
                <text x="12" y="25" font-size="14" font-weight="bold" fill="#DC2626">A</text>
                <text x="180" y="25" font-size="14" font-weight="bold" fill="#DC2626">B</text>
                <text x="65" y="12" font-size="12" font-weight="bold" fill="#047857">[AB] = 5 cm</text>
            </svg>

            <svg width="300" height="45" style="margin-top:10px;">
                <line x1="30" y1="20" x2="226" y2="20" stroke="#1E3A8A" stroke-width="3"/>
                <line x1="30" y1="10" x2="30" y2="30" stroke="#1E3A8A" stroke-width="3"/>
                <line x1="226" y1="10" x2="226" y2="30" stroke="#1E3A8A" stroke-width="3"/>
                <text x="12" y="25" font-size="14" font-weight="bold" fill="#DC2626">D</text>
                <text x="236" y="25" font-size="14" font-weight="bold" fill="#DC2626">E</text>
                <text x="90" y="12" font-size="12" font-weight="bold" fill="#047857">[DE] = 7 cm</text>
            </svg>

            <svg width="300" height="45" style="margin-top:10px;">
                <line x1="30" y1="20" x2="114" y2="20" stroke="#1E3A8A" stroke-width="3"/>
                <line x1="30" y1="10" x2="30" y2="30" stroke="#1E3A8A" stroke-width="3"/>
                <line x1="114" y1="10" x2="114" y2="30" stroke="#1E3A8A" stroke-width="3"/>
                <text x="12" y="25" font-size="14" font-weight="bold" fill="#DC2626">A</text>
                <text x="124" y="25" font-size="14" font-weight="bold" fill="#DC2626">C</text>
                <text x="45" y="12" font-size="12" font-weight="bold" fill="#047857">[AC] = 3 cm</text>
            </svg>

            <svg width="300" height="45" style="margin-top:10px;">
                <line x1="30" y1="20" x2="254" y2="20" stroke="#1E3A8A" stroke-width="3"/>
                <line x1="30" y1="10" x2="30" y2="30" stroke="#1E3A8A" stroke-width="3"/>
                <line x1="254" y1="10" x2="254" y2="30" stroke="#1E3A8A" stroke-width="3"/>
                <text x="12" y="25" font-size="14" font-weight="bold" fill="#DC2626">F</text>
                <text x="264" y="25" font-size="14" font-weight="bold" fill="#DC2626">H</text>
                <text x="110" y="12" font-size="12" font-weight="bold" fill="#047857">[FH] = 8 cm</text>
            </svg>
        </div>

        <div style="text-align:center;">
            <a href="/mathematiques/exercices/metrique" class="btn-retour">← Revenir aux exercices de Système Métrique</a>
        </div>
    """
    return afficher(html)

@app.route("/mathematiques/exercices/metrique/demi-droite")
def page_ex_met_demi_droite():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Mardi 13 Octobre 2026</span>
            <div class="titre-lecon">✏️ Système Métrique — Tracé de Segments et Demi-droites</div>
        </div>

        <div class="cahier-seyes">
            <div class="cahier-ligne-texte">1) Trace la demi-droite [CD[ = 3 cm en ligne horizontale :</div>
            <svg width="220" height="40">
                <line x1="30" y1="20" x2="114" y2="20" stroke="#1E3A8A" stroke-width="3"/>
                <line x1="30" y1="10" x2="30" y2="30" stroke="#1E3A8A" stroke-width="3"/>
                <polyline points="106,15 114,20 106,25" fill="none" stroke="#1E3A8A" stroke-width="3"/>
                <text x="12" y="25" font-size="14" font-weight="bold" fill="#DC2626">C</text>
                <text x="122" y="25" font-size="14" font-weight="bold" fill="#DC2626">D</text>
                <text x="50" y="12" font-size="12" font-weight="bold" fill="#047857">3 cm</text>
            </svg>

            <div class="cahier-ligne-texte" style="margin-top:16px;">2) Trace [HD] = 6 cm en ligne verticale :</div>
            <svg width="180" height="190">
                <line x1="50" y1="15" x2="50" y2="183" stroke="#1E3A8A" stroke-width="3"/>
                <line x1="42" y1="15" x2="58" y2="15" stroke="#1E3A8A" stroke-width="3"/>
                <line x1="42" y1="183" x2="58" y2="183" stroke="#1E3A8A" stroke-width="3"/>
                <text x="45" y="10" font-size="14" font-weight="bold" fill="#DC2626">H</text>
                <text x="45" y="198" font-size="14" font-weight="bold" fill="#DC2626">D</text>
                <text x="60" y="100" font-size="12" font-weight="bold" fill="#047857">6 cm</text>
            </svg>

            <div class="cahier-ligne-texte" style="margin-top:16px;">3) Trace [EF] en ligne oblique de 4 cm :</div>
            <svg width="220" height="70">
                <line x1="30" y1="55" x2="142" y2="15" stroke="#1E3A8A" stroke-width="3"/>
                <line x1="24" y1="50" x2="36" y2="60" stroke="#1E3A8A" stroke-width="3"/>
                <line x1="136" y1="10" x2="148" y2="20" stroke="#1E3A8A" stroke-width="3"/>
                <text x="12" y="65" font-size="14" font-weight="bold" fill="#DC2626">E</text>
                <text x="150" y="15" font-size="14" font-weight="bold" fill="#DC2626">F</text>
                <text x="70" y="28" font-size="12" font-weight="bold" fill="#047857">4 cm</text>
            </svg>
        </div>

        <div style="text-align:center;">
            <a href="/mathematiques/exercices/metrique" class="btn-retour">← Revenir aux exercices de Système Métrique</a>
        </div>
    """
    return afficher(html)

@app.route("/mathematiques/exercices/metrique/ij-4cm")
def page_ex_met_ij_4cm():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Vendredi 16 Octobre 2026</span>
            <div class="titre-lecon">✏️ Système Métrique — Segments [IJ] = 4cm, [AC] = 7cm, [EP] = 5cm</div>
        </div>

        <div class="cahier-seyes">
            <div class="cahier-ligne-texte">1) Trace [IJ] = 4 cm en ligne verticale :</div>
            <svg width="180" height="140">
                <line x1="50" y1="15" x2="50" y2="127" stroke="#1E3A8A" stroke-width="3"/>
                <line x1="42" y1="15" x2="58" y2="15" stroke="#1E3A8A" stroke-width="3"/>
                <line x1="42" y1="127" x2="58" y2="127" stroke="#1E3A8A" stroke-width="3"/>
                <text x="47" y="10" font-size="14" font-weight="bold" fill="#DC2626">I</text>
                <text x="47" y="142" font-size="14" font-weight="bold" fill="#DC2626">J</text>
                <text x="60" y="70" font-size="12" font-weight="bold" fill="#047857">4 cm</text>
            </svg>

            <div class="cahier-ligne-texte" style="margin-top:16px;">2) Trace [AC] = 7 cm en ligne oblique :</div>
            <svg width="260" height="100">
                <line x1="30" y1="85" x2="226" y2="15" stroke="#1E3A8A" stroke-width="3"/>
                <line x1="24" y1="80" x2="36" y2="90" stroke="#1E3A8A" stroke-width="3"/>
                <line x1="220" y1="10" x2="232" y2="20" stroke="#1E3A8A" stroke-width="3"/>
                <text x="12" y="95" font-size="14" font-weight="bold" fill="#DC2626">A</text>
                <text x="234" y="15" font-size="14" font-weight="bold" fill="#DC2626">C</text>
                <text x="115" y="42" font-size="12" font-weight="bold" fill="#047857">7 cm</text>
            </svg>

            <div class="cahier-ligne-texte" style="margin-top:16px;">3) Trace [EP] = 5 cm en ligne horizontale :</div>
            <svg width="220" height="45">
                <line x1="30" y1="20" x2="170" y2="20" stroke="#1E3A8A" stroke-width="3"/>
                <line x1="30" y1="10" x2="30" y2="30" stroke="#1E3A8A" stroke-width="3"/>
                <line x1="170" y1="10" x2="170" y2="30" stroke="#1E3A8A" stroke-width="3"/>
                <text x="12" y="25" font-size="14" font-weight="bold" fill="#DC2626">E</text>
                <text x="180" y="25" font-size="14" font-weight="bold" fill="#DC2626">P</text>
                <text x="75" y="12" font-size="12" font-weight="bold" fill="#047857">5 cm</text>
            </svg>
        </div>

        <div style="text-align:center;">
            <a href="/mathematiques/exercices/metrique" class="btn-retour">← Revenir aux exercices de Système Métrique</a>
        </div>
    """
    return afficher(html)

@app.route("/mathematiques/exercices/metrique/segment-ab-6cm")
def page_ex_met_segment_ab_6cm():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Jeudi 29 Octobre 2026</span>
            <div class="titre-lecon">✏️ Système Métrique — Segments et demi-droite ([AB]=6cm, [BC)=4cm, [CD]=7cm)</div>
        </div>

        <div class="cahier-seyes">
            <div class="cahier-ligne-texte">1) Trace un segment [AB] = 6 cm en ligne oblique :</div>
            <svg width="240" height="90">
                <line x1="30" y1="75" x2="198" y2="15" stroke="#1E3A8A" stroke-width="3"/>
                <line x1="24" y1="70" x2="36" y2="80" stroke="#1E3A8A" stroke-width="3"/>
                <line x1="192" y1="10" x2="204" y2="20" stroke="#1E3A8A" stroke-width="3"/>
                <text x="12" y="85" font-size="14" font-weight="bold" fill="#DC2626">B</text>
                <text x="206" y="15" font-size="14" font-weight="bold" fill="#DC2626">A</text>
                <text x="100" y="38" font-size="12" font-weight="bold" fill="#047857">6 cm</text>
            </svg>

            <div class="cahier-ligne-texte" style="margin-top:16px;">2) Traces une demi-droite [BC) = 4 cm en ligne verticale :</div>
            <svg width="180" height="140">
                <line x1="50" y1="15" x2="50" y2="127" stroke="#1E3A8A" stroke-width="3"/>
                <line x1="42" y1="15" x2="58" y2="15" stroke="#1E3A8A" stroke-width="3"/>
                <polyline points="45,120 50,127 55,120" fill="none" stroke="#1E3A8A" stroke-width="3"/>
                <text x="47" y="10" font-size="14" font-weight="bold" fill="#DC2626">B</text>
                <text x="47" y="142" font-size="14" font-weight="bold" fill="#DC2626">C</text>
                <text x="60" y="70" font-size="12" font-weight="bold" fill="#047857">4 cm</text>
            </svg>

            <div class="cahier-ligne-texte" style="margin-top:16px;">3) Traces un segment [CD] = 7 cm en ligne horizontale :</div>
            <svg width="280" height="45">
                <line x1="30" y1="20" x2="226" y2="20" stroke="#1E3A8A" stroke-width="3"/>
                <line x1="30" y1="10" x2="30" y2="30" stroke="#1E3A8A" stroke-width="3"/>
                <line x1="226" y1="10" x2="226" y2="30" stroke="#1E3A8A" stroke-width="3"/>
                <text x="12" y="25" font-size="14" font-weight="bold" fill="#DC2626">C</text>
                <text x="236" y="25" font-size="14" font-weight="bold" fill="#DC2626">D</text>
                <text x="110" y="12" font-size="12" font-weight="bold" fill="#047857">7 cm</text>
            </svg>
        </div>

        <div style="text-align:center;">
            <a href="/mathematiques/exercices/metrique" class="btn-retour">← Revenir aux exercices de Système Métrique</a>
        </div>
    """
    return afficher(html)

@app.route("/mathematiques/exercices/metrique/complete")
def page_ex_met_complete():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Vendredi 13 Novembre 2026</span>
            <div class="titre-lecon">✏️ Système métrique — Complète</div>
        </div>

        <div class="cahier-seyes">
            <div class="cahier-ligne-texte">1) Complète par la longueur, le mètre :</div>
            <div style="font-size:15px; line-height:2.1; margin-bottom:16px;">
                • L'unité principale de la longueur est <b style="color:#16A34A; text-decoration:underline;">mètre</b>.<br>
                • On emploie <b style="color:#16A34A; text-decoration:underline;">le mètre</b> pour mesurer <b style="color:#16A34A; text-decoration:underline;">la longueur</b>.
            </div>

            <div class="cahier-ligne-texte">2- Vrai ou faux :</div>
            <div style="font-size:15px; line-height:2.1; margin-bottom:16px;">
                • Le mètre pliant est employé par le menuisier. ➔ <b style="color:#16A34A;">Vrai</b><br>
                • Le mètre rigide est employé par le maçon. ➔ <b style="color:#DC2626;">Faux</b>
            </div>

            <div class="cahier-ligne-texte">3) Souligne la bonne réponse :</div>
            <div style="font-size:15px; line-height:2.1;">
                Le marchand d'étoffe emploie :<br>
                - le mètre pliant<br>
                - le mètre ruban<br>
                - <b style="color:#16A34A; text-decoration:underline;">le mètre rigide</b> ✓
            </div>
        </div>

        <div style="text-align:center;">
            <a href="/mathematiques/exercices/metrique" class="btn-retour">← Revenir aux exercices de Système Métrique</a>
        </div>
    """
    return afficher(html)

@app.route("/mathematiques/exercices/metrique/relie-metres")
def page_ex_met_relie_metres():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Système métrique</span>
            <div class="titre-lecon">✏️ Système métrique — 1-Relie les mètres</div>
        </div>

        <div class="cahier-seyes">
            <div class="cahier-ligne-texte">1) Relie par des flèches :</div>
            <div style="background:#FFFFFF; border:2px solid #80DEEA; border-radius:12px; padding:12px; margin-bottom:16px; text-align:center; overflow-x:auto;">
                <svg viewBox="0 0 380 145" style="width:100%; max-width:380px; margin:auto; display:block;">
                    <defs>
                        <marker id="arrow-met" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto">
                            <path d="M0,0 L0,6 L7,3 z" fill="#0284C7"/>
                        </marker>
                    </defs>
                    <text x="10" y="30" font-size="14" font-weight="bold" fill="#1E3A8A">le mètre ruban</text>
                    <circle cx="135" cy="25" r="4" fill="#D90429"/>
                    <text x="10" y="75" font-size="14" font-weight="bold" fill="#1E3A8A">le mètre pliant</text>
                    <circle cx="135" cy="70" r="4" fill="#D90429"/>
                    <text x="10" y="120" font-size="14" font-weight="bold" fill="#1E3A8A">le mètre rigide</text>
                    <circle cx="135" cy="115" r="4" fill="#D90429"/>

                    <circle cx="235" cy="25" r="4" fill="#16A34A"/>
                    <text x="247" y="30" font-size="14" font-weight="bold" fill="#15803D">menuisier</text>
                    <circle cx="235" cy="70" r="4" fill="#16A34A"/>
                    <text x="247" y="75" font-size="14" font-weight="bold" fill="#15803D">couturière</text>
                    <circle cx="235" cy="115" r="4" fill="#16A34A"/>
                    <text x="247" y="120" font-size="14" font-weight="bold" fill="#15803D">marchand d'étoffe</text>

                    <line x1="139" y1="27" x2="229" y2="68" stroke="#0284C7" stroke-width="2.5" marker-end="url(#arrow-met)"/>
                    <line x1="139" y1="68" x2="229" y2="27" stroke="#0284C7" stroke-width="2.5" marker-end="url(#arrow-met)"/>
                    <line x1="139" y1="115" x2="229" y2="115" stroke="#0284C7" stroke-width="2.5" marker-end="url(#arrow-met)"/>
                </svg>
            </div>

            <div class="cahier-ligne-texte">2) Complète par un mètre, longueur :</div>
            <div style="font-size:15px; line-height:2.1; margin-bottom:14px;">
                • On emploie <b style="color:#16A34A; text-decoration:underline;">le mètre</b> pour mesurer la <b style="color:#16A34A; text-decoration:underline;">longueur</b>.
            </div>

            <div style="background:#FEFCE8; border-left:4px solid #CA8A04; padding:10px 12px; border-radius:6px; font-size:15px; line-height:1.8;">
                <b>Quand on mesure la longueur d'une chose, on se sert d'un mètre.</b>
            </div>
        </div>

        <div style="text-align:center;">
            <a href="/mathematiques/exercices/metrique" class="btn-retour">← Revenir aux exercices de Système Métrique</a>
        </div>
    """
    return afficher(html)

@app.route("/mathematiques/exercices/metrique/5-metres")
def page_ex_met_5_metres():
    html = """
        <div style="text-align:center;">
            <span class="badge-date">📅 Mardi 24 Novembre 2026</span>
            <div class="titre-lecon">✏️ Système métrique — 1-Il y a 5 metres</div>
        </div>

        <div class="cahier-seyes">
            <div class="cahier-ligne-texte">1) Il y a combien de mètre ?</div>
            <div style="font-size:15px; font-weight:bold; color:#16A34A; margin-bottom:14px;">
                ✦ Il y a 5 mètres.
            </div>

            <div class="cahier-ligne-texte">2) Quel est l'unité principale de mesure de longueur ?</div>
            <div style="font-size:15px; font-weight:bold; color:#16A34A; margin-bottom:14px;">
                ✦ L'unité principale de mesure de longueur est le mètre.
            </div>

            <div class="cahier-ligne-texte">3) Donne 3 exemples de mètre :</div>
            <div style="font-size:15px; font-weight:bold; color:#16A34A;">
                ✦ Roulant - rigide - pliant.
            </div>
        </div>

        <div style="text-align:center;">
            <a href="/mathematiques/exercices/metrique" class="btn-retour">← Revenir aux exercices de Système Métrique</a>
        </div>
    """
    return afficher(html)

# =============================================================================
# POINT D'ENTRÉE DU SERVEUR FLASK
# =============================================================================
if __name__ == "__main__":
    # La voix est diffusée par le navigateur sur le haut-parleur de l’appareil client.
    # Ne pas démarrer un second daemon audio sur le serveur (risque de doublon).
    app.run(host="0.0.0.0", port=5000, debug=False)
