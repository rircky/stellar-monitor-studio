"""Sensor-driven gauge geometry, independent of the editor and saved state."""
import math
from conditional import numeric

DEFAULTS = {'gauge_enabled':False, 'gauge_metric':'CPU uso', 'gauge_min':'0',
            'gauge_max':'100', 'gauge_direction':'Normal', 'gauge_track':True}
BAR_DIRECTIONS = ['Normal','Invertido','De baixo para cima','De cima para baixo']
ARC_DIRECTIONS = ['Normal','Invertido']


def fraction(obj, metrics):
    """Return normalized fraction or None if the sensor/scale is invalid."""
    cfg = DEFAULTS | obj
    value = numeric(metrics.get(cfg['gauge_metric']))
    try:
        lo, hi = float(cfg['gauge_min']), float(cfg['gauge_max'])
        span = hi-lo
        if value is None or not all(map(math.isfinite,(lo,hi,span))) or span <= 0:
            return None
        return (max(lo,min(hi,value))-lo)/span
    except (ValueError, TypeError, OverflowError):
        return None


def draw_gauge(track_draw, fill_draw, obj, box, metrics):
    """Draw fixed track and active segment separately, so only active part glows."""
    cfg = DEFAULTS | obj
    f = fraction(cfg, metrics)
    direction = cfg['gauge_direction']
    track = cfg.get('track','#444444')
    if obj['type']=='arc':
        start = obj.get('start',0)
        sweep = (obj.get('end',359)-start)%360
        end = start+sweep
        width = obj.get('width',3)
        if sweep and cfg['gauge_track']:
            track_draw.arc(box,start,end,fill=track,width=width)
        if f is not None and f>0 and sweep:
            a,b = (end-sweep*f,end) if direction=='Invertido' else (start,start+sweep*f)
            if b-a >= 0.5:
                fill_draw.arc(box,a,b,fill=obj['color'],width=width)
        return
    x0,y0,x1,y1=box
    # Box bounds use exclusive right/bottom for the dynamic bar.
    x1-=1; y1-=1
    if cfg['gauge_track']:
        track_draw.rectangle((x0,y0,x1,y1),fill=track)
    if f is None or f<=0:return
    vertical=direction in ('De baixo para cima','De cima para baixo')
    extent=round(((y1-y0+1) if vertical else (x1-x0+1))*f)
    if extent<=0:return
    if direction=='Invertido': b=(x1-extent+1,y0,x1,y1)
    elif direction=='De baixo para cima': b=(x0,y1-extent+1,x1,y1)
    elif direction=='De cima para baixo': b=(x0,y0,x1,y0+extent-1)
    else:b=(x0,y0,x0+extent-1,y1)
    fill_draw.rectangle(b,fill=obj['color'])
