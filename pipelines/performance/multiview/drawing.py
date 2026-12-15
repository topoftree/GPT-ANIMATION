# SPDX-License-Identifier: GPL-3.0-or-later

"""Parameterized ink geometry in the coordinates of each original drawing.

All returned faces are solid polygons. The iris, teeth and tongue are clipped
by the actual opening of the lids or lips. No source pixel is displaced.
"""
from math import cos, hypot, pi, sin, sqrt


def clamp(x, a=0., b=1.):
    return min(b, max(a, x))


def ramp(n=40):
    return (i / n for i in range(n + 1))


def point(c, t):
    u = 1 - t
    return tuple(u**3*a + 3*u*u*t*b + 3*u*t*t*d + t**3*e for a,b,d,e in zip(c[:2],c[2:4],c[4:6],c[6:8]))


class Art:
    def __init__(self, view):
        self.v = view
        self.pieces = []
        self.colors = dict(zip(("shade","skin","ivory","deep"), view["tones"]))
        self.colors.update(ink="030702", brown="341e10", shadow="44290f", crease="311b0a",
                           root="100c05", shine="ded0b5", gold="926846", glint="e8dcc6",
                           void="180e08", lip="4d2b15", red="88462f", tongue="ad6544",
                           enamel="d9ccb1", gum="a58969", paper="c9c6b7")

    def polygon(self, color, points):
        if len(points) >= 3:
            self.pieces.append((self.colors.get(color,color), points))

    def band(self, color, top, bottom):
        # A continuous strip avoids tessellation across a changing concave outline.
        self.polygon(color, top + bottom[::-1])

    def stroke(self, color, points, width, ends=(.06,.07), power=.55):
        left, right = [], []
        n = len(points)-1
        for i,(x,y) in enumerate(points):
            t = i/n
            vx,vy = points[max(i-1,0)]
            wx,wy = points[min(i+1,n)]
            dx,dy = wx-vx,wy-vy
            size = width(t) if callable(width) else width
            p = ends[0]*(1-t) + ends[1]*t
            scale = .5*size*(p+(1-p)*sin(pi*t)**power) / max(.001,hypot(dx,dy))
            left.append((x-dy*scale,y+dx*scale))
            right.append((x+dy*scale,y-dx*scale))
        self.band(color,left,right)

    def brush(self, color, coords, width, end=(.04,.04)):
        self.stroke(color, [point(coords,t) for t in ramp(26)], width, end)

    def dot(self, color, x,y,rx,ry):
        self.polygon(color, [(x+rx*cos(t*2*pi),y+ry*sin(t*2*pi)) for t in ramp(24)])

    def plates(self):
        for i,(color,shape) in enumerate(self.v["plates"]):
            pigments=self.v["gradients"][i]
            if len(pigments)!=len(shape):
                raise ValueError(f"Missing colour anchors in {color} layer {i}")
            self.pieces.append((pigments,shape))

    def eye(self, eye, q):
        x0,y0,x1,y1 = eye["edge"]
        ix,iy,rx,ry = eye["iris"]
        up,dn = eye["aperture"]
        w=x1-x0
        a=eye["inner"]
        side=eye.get("profile")
        h=up+dn
        strain=q["strain"]
        focus=q["resolve"]
        surprise=max(0,-q["jaw"])*q["upper"]
        smile=q["smile"]
        shut=q["blink"]
        squint=q["squint"]
        strength=clamp(focus*.65+strain*.5)
        # The inner corner of the lid drops under effort, the outer corner lifts.
        def limits(t):
            inner=t if a>0 else 1-t
            arch=max(0,4*t*(1-t))**(.72+.13*strength)
            baseline=y0+(y1-y0)*t
            baseline+=h*(strength*(inner-.5)*.32-.14*smile)
            if side:
                baseline+=h*(.11-.19*t)
                arch*=1.14-.44*t
            crest=(up+h*(.26*q["upper"]+.12*surprise-.20*squint-.25*focus-.1*smile))
            floor=dn+h*(-.22*q["lower"]-.31*squint-.04*strength-.14*smile)
            hi=baseline-arch*(crest+.09*smile*h)
            lo=baseline+arch*(floor-.087*smile*h)
            # The eye may narrow into a wedge, never invert.
            gap=max(.10*h*arch,lo-hi)
            center=.5*(hi+lo)
            contact=baseline+arch*h*(.28-.60*smile)
            return ((center-.5*gap)*(1-shut)+contact*shut,
                    (center+.5*gap)*(1-shut)+contact*shut)
        def curve(k, values=None):
            return [(x0+t*w,limits(t)[k]) for t in (ramp(56) if values is None else values)]
        top,bot=curve(0),curve(1)
        ink=h*.129
        if shut<.995:
            self.band("ivory",top,bot)
            self.band("80705a",top,[(x,y+.16*(b-y)) for (x,y),(_,b) in zip(top,bot)])
            ix+=w*(.09*q["gaze_x"]+.026*a*strength-(.05*surprise if side else 0))
            if self.v["index"]==1:
                ix+=w*.027*a
            iy+=h*(.126*q["gaze_y"]-.035*q["upper"]+.075*focus)
            rx*=1-.12*surprise-.14*strain+.015*smile
            ry*=1-.12*surprise-.04*strain
            # Sample in projected eye coordinates so all pigment vanishes on contact.
            def disc(color,cx,cy,r,s,lean=0.):
                upper,lower=[],[]
                for t in ramp(50):
                    u=2*t-1
                    x=cx+r*u
                    if not x0 < x < x1:
                        continue
                    m=cy+lean*u
                    half=s*sqrt(max(0,1-u*u))
                    high,low=limits((x-x0)/w)
                    ya=max(high,m-half)
                    yb=min(low,m+half)
                    if ya<yb:
                        upper.append((x,ya))
                        lower.append((x,yb))
                if len(upper)>1:
                    self.band(color,upper,lower)
            tilt=(y1-y0)*.17
            disc("ink",ix,iy,rx,ry,tilt)
            disc("5d422b",ix,iy+.10*ry,rx*.79,ry*.78,tilt)
            disc("987352",ix+.05*rx,iy+.27*ry,.64*rx,.48*ry,tilt)
            disc("root",ix,iy-.16*ry,.83*rx,.79*ry,tilt)
            pupil=1-q["pupil"]*.28
            disc("ink",ix,iy-.065*ry,.60*rx*pupil,.64*ry*pupil,tilt)
            disc("glint",ix-.16*rx,iy-.215*ry,.15*rx,.145*ry,tilt*.1)
            disc("gold",ix+.44*rx,iy+.365*ry,.057*rx,.07*ry)
            self.stroke("ink",bot,ink*.50,(.08,.13))
        self.stroke("ink",top,ink*(1.04+.18*strength+.25*shut),(.46,.27),.42)
        # Tapered outer lash and a second dry mark at the fold.
        (xo,yo)=top[0 if a==1 else -1]
        (xi,yi)=top[6 if a==1 else -7]
        self.brush("ink",[xo-a*.073*w,yo-.017*h,xo-a*.04*w,yo+.01*h,
                         xo,yo-.023*h,xi,yi],ink*.72,(.04,.61))
        self.brush("ink",[xo-a*.028*w,yo+.026*h,xo,yo+.066*h,xo,yo+.038*h,xi,yi],
                   ink*.27)
        hi=curve(0,[.13+.72*t for t in ramp(24)])
        self.stroke("crease",[(x,y-.135*h) for x,y in hi],ink*.27)
        if not (side and shut>.8):
            low=curve(1,[.14+.75*t for t in ramp(26)])
            self.stroke("shadow",[(x,y+h*(.28-.09*smile)) for x,y in low],ink*.48)
            self.stroke("crease",[(x,y+h*(.215-.06*smile)) for x,y in low[3:-2]],ink*.28)
        if strain>.2 or smile>.5:
            c=clamp(strain+smile)
            if not eye.get("far"):
                for j in range(4 if strain>.4 else 3):
                    x=xo+a*w*(.09+j*.085)
                    y=yo+h*(.77+abs(j-1)*.055)
                    run=w*(.10+.06*strain+.03*(j%2))
                    self.brush("crease",[x,y,x-.28*run,y+.05*h,x-.85*run,y+.22*h,
                                       x-run,y+.30*h],ink*.43*c)
        if strength>.3 or surprise>.4:
            x,y=top[-1 if a==1 else 0]
            self.brush("crease",[x-a*.16*w,y+.055*h,x-a*.08*w,y+.02*h,
                              x+a*.025*w,y+.09*h,x+a*.049*w,y+.18*h],ink*.47)

    def brow(self, eye, q):
        p=eye["brow"]
        a=eye["inner"]
        thick=eye["thick"]
        h=sum(eye["aperture"])
        hood=eye.get("hood",False)
        lift=q["inside"]
        pull=q["knit"]
        pinch=.55*q["resolve"]+.45*q["strain"]
        cap=eye.get("cap",.52*h)
        arch=.36*q["smile"]+.28*q["upper"]+.1*q["blink"]
        def sample(t):
            x,y=point(p,t)
            x+=a*h*(.40*pull*t**1.8-.04*lift*t)
            shift=h*(.13*pull*t-.65*lift*t**3.5+pinch*(.73*t-.1)
                     -.40*arch*sin(pi*t)+a*.165*q["uneven"]*t)
            if eye.get("profile") or eye.get("far"):
                x-=a*h*.22*pull*t
                shift*=.74
            if hood:
                shift*=.32
            y+=max(-cap,shift)
            return x,y
        arcs=[sample(t) for t in ramp(40)]
        self.stroke("ink",arcs,lambda t: thick*(.68+.64*t+.12*pinch),(.024,.24),.48)
        x,y=arcs[-1]
        # A short continuation makes the inner end look hand inked.
        self.brush("ink",[x-.41*a*h,y+thick*.12,x-.22*a*h,y+thick*.62,x+.12*a*h,
                            y+thick*.29,x+a*.050*h,y-.42*thick],.61*thick)
        if not hood:
            self.brush("crease",[x-.21*a*h,y+.68*thick,x+.05*a*h,y+.78*thick,
                               x+.15*a*h,y+.47*thick,x+.17*a*h,y-.3*thick],
                       thick*(.19+.07*pull))
        if pinch>.12 and not eye.get("far"):
            for idx in range(2):
                sx=x+a*h*(.10+idx*.096)
                self.brush("crease",[sx,y+.32*thick,sx+a*.17*h,y-thick*.62,
                                sx-a*.052*h,y-h*.41,sx+a*.02*h,y-h*(.54+.16*idx)],
                           thick*.31*pinch)
        if lift>.4 and not hood:
            self.brush("crease",[x-a*h*.51,y-.32*thick,x-a*.26*h,y-.71*thick,
                                 x+.05*a*h,y-.86*thick,x+.09*a*h,y-.58*thick],
                       .16*thick*lift)

    def profile_lip(self,q):
        # In silhouette the mouth interrupts the facial outline. Rebuild both lips.
        gape=(1-q["clench"])*q["part"]
        bite=q["clench"]
        smile=q["smile"]
        left=110-4*gape+2*bite
        right=176-17*gape+6*smile
        top=303-9*gape-9*bite
        bottom=top+28*gape+20*bite
        corner=306-12*smile+2*bite+2*q["tremor"]
        self.polygon('cdcbbf',[(92,265),(112,265),(130,303),(127,312),
                              (108,312),(98,315),(89,310)])
        upper=[point([111,258,117,271,left-8,top-6,left,top],t) for t in ramp(21)]
        lip=[point([left+3,bottom,119,bottom+7,132,310+15*gape,132,324+6*gape],t)
             for t in ramp(20)]
        chin=[point([132,324+6*gape,133,339,156,329,154,355],t) for t in ramp(23)]
        self.polygon('shade',upper+lip+chin+[(176,346),(193,321),(193,286),(148,270)])
        self.stroke("ink",upper,6,(.85,.80))
        self.stroke("ink",lip+chin[1:],6,(.94,.92))
        thick=5
        if bottom-top>2:
            body=[(left,top),(left+21,top-.25*gape),(right-9,corner-8),
                  (right,corner),(right-6,corner+3),(left+6,bottom)]
            self.polygon('void',body)
            self.stroke('ink',[*body[0:2],body[2],body[3]],thick,(.9,.17))
            self.stroke('ink',[(left+4,bottom),body[4],body[3]],thick*.84,(.9,.09))
            self.stroke('ink',[(left,top),(left+4,bottom)],thick*.7,(.9,.75))
            if bite>.2 or smile>.55:
                self.polygon('enamel',[(left+3,top+2),(left+23,top+3),(right-8,corner),
                                      (left+7,bottom-3)])
                self.brush("gum",[left+5,top+10,left+15,top+9,right-15,corner-1,
                                  right-7,corner],1.5)
            else:
                self.polygon("red",[(left+9,bottom-4),(left+16,bottom-10),
                                    (right-10,corner+2),(left+12,bottom-2)])
        else:
            self.polygon("shade",[(left,top-4),(right,corner-9),(right,corner+6),(left+6,bottom+6)])
            self.brush("ink",[left-1,top,left+7,top+5,right-7,corner+5,right,corner],
                       thick*1.18,(.65,.49))
        self.dot("ink",right-1,corner,2,2.3)

    def mouth(self,q):
        if self.v.get("profile"):
            return self.profile_lip(q)
        cx,cy,w,dy,arch=self.v["mouth"]
        bite=q["clench"]
        smile=q["smile"]
        open_lip=q["part"]*(1-bite)
        tremor=q["tremor"]
        surprise=q["upper"]*max(0,-q["jaw"])
        tight=q["press"]
        # One camera registration per view, including the change in slope across the lips.
        crease=arch*(1-.62*bite-.74*open_lip-.64*smile)
        crease+=w*(.126*smile-.037*bite+.009*tremor)
        scale=1-.35*open_lip+.36*open_lip*smile+.035*smile-.07*tight
        width=w*scale
        angle=dy/w
        height=w*(.289*open_lip+.219*bite+.019*abs(tremor))
        if self.v["index"] == 5:
            height*=.79
        if self.v["index"] == 6:
            height*=.94
        cy+=w*(.014*abs(tremor)-.131*smile-.054*bite-.038*open_lip)
        def anchor(t):
            dx=width*(t-.5)
            y=cy+angle*dx+crease*(4*t*(1-t))+.011*w*tremor*(2*t-1)
            y+=w*.007*sin(4*pi*t+1.1)*(1-smile)*(1-open_lip)
            return (cx+dx,y)
        def bounds(t):
            x,y=anchor(t)
            b=max(0,4*t*(1-t))
            u=height*b**(.67-.37*bite+.11*smile)
            d=height*b**(.54-.29*bite)
            return x,y-u*(.53-.17*smile),y+d*(.47+.17*smile)
        path=[bounds(t) for t in ramp(76)]
        top=[(x,a) for x,a,b in path]
        lower=[(x,b) for x,a,b in path]
        # A dry shadow immediately above the ink makes the upper lip read on the light plane.
        self.stroke("lip",[(x,y-.017*w) for x,y in top],.035*w,(.13,.10))
        if height>1:
            self.band("void",top,lower)
            if bite>.06 or smile>.35:
                # Enamel follows the opening and never extends beyond the corners.
                tooth=path[5:-5]
                white1=[(x,a+.065*(b-a)) for x,a,b in tooth]
                white2=[(x,a+(.91-.53*smile)*(b-a)) for x,a,b in tooth]
                self.band("gum",white1,white2)
                self.band("enamel",[(x,a+.15*(b-a)) for x,a,b in tooth[2:-2]],
                          [(x,a+(.88-.53*smile)*(b-a)) for x,a,b in tooth[2:-2]])
                if bite>.18:
                    join=[(x,a+(.49+.034*sin(i*.2))*(b-a)) for i,(x,a,b) in enumerate(tooth)]
                    self.stroke("604426",join[:26],.009*w,(.69,.06))
                    self.stroke("604426",join[38:],.011*w,(.09,.78))
                    for i in (9,17,27,40,49,57):
                        x,y=join[i]
                        self.brush("836c4f",[x-.01*w,y-.02*w,x-.006*w,y+.007*w,
                                 x+.004*w,y+.008*w,x+.008*w,y+.027*w],.005*w)
            if open_lip>.1:
                sub=path[9:-9]
                tongue=[(x,b-(b-a)*(.25+.14*smile)*sin(pi*j/(len(sub)-1))**.75)
                        for j,(x,a,b) in enumerate(sub)]
                self.band("red",tongue,[(x,b) for x,a,b in sub])
                self.stroke("tongue",tongue[12:-12],.01*w)
            self.stroke("ink",top,w*.036,(.4,.36))
            self.stroke("ink",lower,w*.029,(.48,.47))
        else:
            self.stroke("ink",top,w*.03,(.60,.54))
        for j,sign in [(0,-1),(-1,1)]:
            x,y=top[j]
            self.dot("ink",x,y,w*.014,w*.014)
            if smile>.02 or bite>.25:
                self.brush("brown",[x-sign*w*.014,y-w*.033,x+sign*w*.035,y,
                                   x+sign*w*.010,y+w*.017,x+sign*w*.022,y+w*.025],
                           w*.021,(.13,.14))
        if surprise or bite:
            line=lower[21:49]
            self.stroke("shadow",[(x,y+w*.027) for x,y in line],w*.009)

    def face(self, pose):
        for eye in self.v["eyes"]:
            self.eye(eye,pose)
            self.brow(eye,pose)
        self.mouth(pose)
        return self
