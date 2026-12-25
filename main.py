import io
from typing import List
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
import pyembroidery

app = FastAPI(title="Atelier Rosaria PES Generator")

# Abilita CORS per permettere le chiamate da GitHub Pages
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In produzione puoi mettere l'URL esatto di GitHub Pages
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class StitchPoint(BaseModel):
    x: float  # Coordinate in decimi di millimetro (1 mm = 10 unità pyembroidery)
    y: float
    color_index: int

class EmbroideryRequest(BaseModel):
    filename: str = "ricamo_rosaria"
    colors: List[str]  # Lista di codici esadecimali es. ["#FF0000", "#0000FF"]
    stitches: List[StitchPoint]

@app.get("/")
def health_check():
    return {"status": "online", "service": "Atelier Rosaria PES Engine"}

@app.post("/generate-pes")
def generate_pes(data: EmbroideryRequest):
    if not data.stitches:
        raise HTTPException(status_code=400, detail="Nessun punto ricevuto.")

    pattern = pyembroidery.EmbPattern()

    # 1. Aggiungi la palette colori
    for hex_color in data.colors:
        clean_hex = hex_color.lstrip("#")
        r = int(clean_hex[0:2], 16)
        g = int(clean_hex[2:4], 16)
        b = int(clean_hex[4:6], 16)
        thread = pyembroidery.EmbThread()
        thread.set_color(r, g, b)
        pattern.add_thread(thread)

    # 2. Aggiungi i punti e i cambi colore
    current_color = 0
    for i, pt in enumerate(data.stitches):
        if i == 0:
            pattern.add_stitch_absolute(pyembroidery.JUMP, pt.x, pt.y)
        elif pt.color_index != current_color:
            pattern.add_command(pyembroidery.COLOR_CHANGE)
            pattern.add_stitch_absolute(pyembroidery.JUMP, pt.x, pt.y)
            current_color = pt.color_index
        else:
            pattern.add_stitch_absolute(pyembroidery.STITCH, pt.x, pt.y)

    pattern.add_command(pyembroidery.END)

    # 3. Scrivi il file .PES in memoria
    pes_stream = io.BytesIO()
    pyembroidery.write_pes(pattern, pes_stream)
    pes_stream.seek(0)

    safe_name = "".join(c for c in data.filename if c.isalnum() or c in ("_", "-")) or "disegno"
    
    return StreamingResponse(
        pes_stream,
        media_type="application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}.pes"'}
    )
