"""Engineering diagram and illustrative thermal display, independent of observer scoring."""
import base64
from io import BytesIO
from math import cos, sin, radians, expm1
import numpy as np
from PIL import Image
import plotly.graph_objects as go
from .model import Motion
from .noise import noise_offsets

CYAN = "#42e4de"
PANEL = "#0d1929"
APERTURE_RGB=np.array([18.,40.,61.])
TARGET_RGB=np.array([237.,244.,250.])


def target_opacity(c,delta_k):
    """Exact TOD warm-target curve, mirrored in magnitude for cold MRTD targets."""
    background=c["background_temp_c"]
    temperature=background+abs(delta_k)
    reference=c["display_reference_temp_c"]
    reference_opacity=c["display_reference_opacity_pct"]/100
    if temperature<=reference:
        fraction=max(0.,temperature-background)/(reference-background)
        middle=min(max(fraction-1/3,0.),1/3)
        return reference_opacity*(1.2*fraction-.6*middle)
    return reference_opacity+(1-reference_opacity)*-expm1(-(temperature-reference)/c["display_contrast_scale_c"])


def target_rectangles(c, plate):
    w = plate["width_in"]*25.4
    kind = plate["target_type"]
    if kind == "Four-bar":
        return [(-3.5*w+2*b*w,-3.5*w,-2.5*w+2*b*w,3.5*w) for b in range(4)]
    if kind == "Window":
        return [(-w/2,-w/2,w/2,w/2)]
    if kind == "Crosshair":
        length=c["crosshair_length_in"]*25.4
        return [(-w/2,-length/2,w/2,length/2),(-length/2,-w/2,length/2,w/2)]
    return []


def schematic(c, angle=0., selected=1, illuminated=False, outside=25):
    # Pitch radius is an explicitly schematic assumption, never derived by scaling SBIR drawings.
    orbit, radius = 175., 38.1
    fig = go.Figure()
    fig.add_shape(type="circle", x0=-225, x1=225, y0=-225, y1=225, fillcolor="#14243a", line_color="#38516a")
    fig.add_shape(type="circle", x0=-175, x1=175, y0=-175, y1=175, line=dict(color="#334967", dash="dot"))
    for plate in c["slots"]:
        theta = radians(180-(angle+(plate["slot"]-1)*30))
        x, y = orbit*cos(theta), orbit*sin(theta)
        active = plate["slot"] == selected
        color = CYAN if active else "#6585a4"
        fig.add_shape(type="circle", x0=x-radius, x1=x+radius, y0=y-radius, y1=y+radius,
                      fillcolor="#12283d", line=dict(color=color, width=2 if active else 1))
        # Patterns are clocked at installation to be H/V when indexed into the aperture.
        if plate["target_type"] == "Open aperture":
            fig.add_shape(type="circle",x0=x-radius,x1=x+radius,y0=y-radius,y1=y+radius,fillcolor="#a8b8c8",line_width=0)
        elif plate["target_type"] != "Blank":
            rot = radians(-(angle+(plate["slot"]-1)*30) + (90 if plate["orientation"] == "Horizontal" else 0))
            for x0,y0,x1,y1 in target_rectangles(c,plate):
                pts = [(x0,y0),(x1,y0),(x1,y1),(x0,y1),(x0,y0)]
                fig.add_trace(go.Scatter(x=[x+u*cos(rot)-v*sin(rot) for u,v in pts],
                    y=[y+u*sin(rot)+v*cos(rot) for u,v in pts], fill="toself", mode="lines",
                    line=dict(color="#d9e3ed", width=0), fillcolor="#d9e3ed", hoverinfo="skip"))
        fig.add_annotation(x=x, y=y-radius-10, text=str(plate["slot"]), showarrow=False, font=dict(color=color, size=13))
    # Simple mask outside a fixed square surrounding the circular clear aperture.
    for x0,x1,y0,y1 in [(-245,-215,-245,245),(-135,245,-245,245),(-215,-135,40,245),(-215,-135,-245,-40)]:
        fig.add_shape(type="rect", x0=x0,x1=x1,y0=y0,y1=y1,line_width=0,fillcolor=PANEL,opacity=1-outside/100)
    fig.add_shape(type="circle",x0=-213.1,x1=-136.9,y0=-38.1,y1=38.1,
                  line=dict(color=CYAN if illuminated else "#f6ad63",width=3))
    fig.add_annotation(x=0,y=0,text="316" if c["model"] == "316" else "316i",showarrow=False,font=dict(color=CYAN,size=22))
    fig.update_layout(height=450,margin=dict(l=0,r=0,t=0,b=0),showlegend=False,paper_bgcolor=PANEL,plot_bgcolor=PANEL,
                      xaxis=dict(range=[-245,245],visible=False),yaxis=dict(range=[-245,245],visible=False,scaleanchor="x"))
    return fig


def thermal_image(c, plate, delta_k, visible=True, seed=316, noise_frame=0):
    n = 384
    yy, xx = np.mgrid[:n,:n]
    xmm = (xx-n/2)*76.2/n
    ymm = (yy-n/2)*76.2/n
    if plate["orientation"] == "Horizontal":
        xmm, ymm = ymm, xmm
    image = np.broadcast_to(APERTURE_RGB,(n,n,3)).copy()
    aperture = (xx-n/2)**2+(yy-n/2)**2 < (n/2-2)**2
    if visible:
        mask = np.ones((n,n),dtype=bool) if plate["target_type"] == "Open aperture" else np.zeros((n,n),dtype=bool)
        for x0,y0,x1,y1 in target_rectangles(c,plate):
            mask |= (xmm>=x0)&(xmm<x1)&(ymm>=y0)&(ymm<y1)
        target=TARGET_RGB if delta_k>=0 else np.zeros(3)
        opacity=target_opacity(c,delta_k)
        image[mask]=image[mask]*(1-opacity)+target*opacity
        offsets=noise_offsets(seed,noise_frame,c["display_noise_pct"],n)
        alpha=np.minimum(1.,np.abs(offsets)/np.where(offsets>=0,.84,.16))[...,None]
        noise_color=np.where(offsets[...,None]>=0,255.,0.)
        image=image*(1-alpha)+noise_color*alpha
    else:
        image[:] = [13.,25.,41.]
    image[~aperture] = [13.,25.,41.]
    return Image.fromarray(np.rint(np.clip(image,0,255)).astype("uint8"))


def shutter_panel_html(c, plate, delta_k, *, state="ready", seed=316, noise_frame=0):
    """Only the currently exposed image reaches the observer DOM; no wheel payload."""
    status={"preparing":"Wheel turning", "open":"Shutter open", "closed":"Shutter closed",
            "ready":"Shutter closed · ready", "complete":"Session complete"}[state]
    color=CYAN if state=="open" else "#f6ad63"
    if state=="open":
        buffer=BytesIO()
        thermal_image(c,plate,delta_k,True,seed,noise_frame).save(buffer,format="PNG")
        content='<img alt="Exposed thermal target" src="data:image/png;base64,'+base64.b64encode(buffer.getvalue()).decode('ascii')+'" style="width:100%;display:block">'
    else:
        # Closed means fully opaque, including zero-contrast/noise backgrounds and all target shapes.
        content='<div aria-label="Opaque shutter" style="aspect-ratio:1;background:#0d1929;display:grid;place-items:center"><span style="color:#c3d0df;font-size:1.3rem;letter-spacing:.12em">SHUTTER CLOSED</span></div>'
    return '<div role="region" aria-label="Observer aperture" style="width:100%;max-width:min(480px,calc(100dvh - 300px));margin:0 auto;border:2px solid '+color+';border-radius:14px;overflow:hidden;background:#0d1929"><div role="status" style="text-align:center;color:'+color+';font-size:1.15rem;padding:12px">'+status+'</div>'+content+'</div>'


def animation_html(c, record):
    """Standalone playback; record clock is fixed by the server model, not browser timing."""
    import json
    # Canvas playback includes index, thermal stabilization, exposure, then closing.
    payload = json.dumps(dict(record=record, config=c)).replace("</", "<\\/")
    return ("<canvas id='rig' width='600' height='500' style='width:100%;background:#0d1929;border-radius:12px'></canvas>"
            "<script>const DATA="+payload+";" + ( __import__("pathlib").Path(__file__).with_name("animation.js").read_text()) + "</script>")
