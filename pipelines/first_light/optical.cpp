// SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0

// FIRST LIGHT. Optical printer for an EEVEE exposure and a live Cycles return.
// Film units are mm at a 1280 x 720 camera gate, independent of output size.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <vector>
using namespace std;
namespace {
using u8=unsigned char;
constexpr float pi=3.141592654f;
struct color{
    float r,g,b;
    color operator+(color o) const {return {r+o.r,g+o.g,b+o.b};}
    color operator-(color o) const {return {r-o.r,g-o.g,b-o.b};}
    color operator*(color o) const {return {r*o.r,g*o.g,b*o.b};}
    color operator*(float o) const {return {r*o,g*o,b*o};}
    void operator+=(color o){*this=*this+o;}
    float lum() const {return r*.26f+g*.63f+b*.11f;}
};
float sat(float v){return min(1.f,max(0.f,v));}
float sq(float v){return v*v;}
float s(float a,float b,float v){float u=sat((v-a)/(b-a));return (3.f-2.f*u)*u*u;}
float bell(float d){return expf(-min(80.f,d*d));}
float len(float x,float y){return sqrtf(x*x+y*y+.000001f);}
float lerp(float a,float b,float w){return a+(b-a)*w;}
color mix(color a,color b,float w){return a+(b-a)*w;}
constexpr color white{1,1,1};
uint32_t hash32(uint32_t h){
    h^=h>>16; h*=0x7feb352dU; h^=h>>15;h*=0x846ca68bU; h^=h>>16;return h;
}
float random01(unsigned n){return (hash32(n)&65535)*(1.f/65536.f);}
float grain(unsigned id){return (random01(id)+random01(id+2873)+random01(id+19549)-1.5f)*1.87f;}
float shoulder(float v){
    v=max(0.f,v);
    if(v<.835f)return sqrtf(v);
    return sqrtf(1.f-.165f*expf(-(v-.835f)/.165f));
}
struct blade{
    float co,si,range,halfWidth,density,curve;
    color tint;
    blade(float a,float length,float width,float energy,float bow,color c):co(cosf(a)),si(sinf(a)),range(length),halfWidth(width),density(energy),curve(bow),tint(c){}
    inline void add(color &acc,float dx,float dy) const{
        float along=dx*co+dy*si;
        if(along<0 || along>range)return;
        float t=along/range;
        float side=(-dx*si+dy*co)+t*(1-t)*curve;
        float w=halfWidth*(1-t)*(1-t*.53f)+.27f;
        if(fabsf(side)>w*5.f+.5f)return;
        float f=fabsf(side)/w;
        float h=sq(1.f-t);
        float body=h*(.53f*s(.98f,.54f,f)+.82f/(1.f+3.f*f*f)+.15f/(1.f+.31f*f*f));
        acc+=tint*(density*body);
    }
};
}
extern "C" void develop(int w,int h,const float* vars,const u8* base,const float* ray,
                         const float* bleed,const float* fog,u8* film,int workers){
    // (u,v) is the distant disc's permanent centre, to the right of the gate.
    // The visor is a receiver only. The light front is held out by the Cycles matte.
    const float f=vars[0],u=vars[1],v=vars[2],R=vars[3],L=vars[5],stop=vars[6],burn=vars[7];
    const color key{vars[8],vars[9],vars[10]};
    const float mm=1280.f/w;
    const float first=s(1,32,f), arc=s(19,68,f), span=s(48,95,f), crest=s(77,105,f);
    const float glare=s(87,111,f),front=s(94,112,f);
    const float gain=1.f-(1.f-stop)*.918f;
    const float powder=.25f+.75f*first;
    const float reach=436.f+373*first+440*arc+425*span+800*glare;
    const float taper=1.f-.45f*crest;
    // Diffraction from an offscreen stop. All axes pass through the external source.
    vector<blade> quills;
    const float edge=.027f*first+.093f*s(18,36,f)+.142f*span+.59f*glare;
    quills.emplace_back(pi-.020f,reach,.48f+.62f*first+1.34f*arc+2.4f*span+8.f*glare,edge*taper,.02f,key);
    quills.emplace_back(pi-.019f,reach*.94f,4.f+2.f*arc+7.f*span+25.f*glare,edge*.097f,.06f,key);
    quills.emplace_back(pi-.034f,reach*.77f,.27f+1.28f*arc,.124f*edge,.06f,key);
    quills.emplace_back(pi+.24f,reach*.68f,1.5f+2.54f*arc,edge*.073f,.1f,key);
    quills.emplace_back(pi-.372f,reach*.748f,2.4f+3.48f*arc,edge*.11f,.1f,key);
    quills.emplace_back(pi-.37f,reach*.62f,.53f+1.4f*arc,edge*.143f,.06f,key);
    // Structured corona. Broad strokes alternate with narrow streaks.
    constexpr int N=4096;
    float rough[N+1],spokes[N+1],flare[N+1];
    const float time=f/24.f;
    for(int k=0;k<=N;k++){
        float a=k*(pi*.99f/N)-pi*.47f;
        // Break up equal spacing in the radial shaft pattern with stable angular variation.
        a+=.008f*sinf(53.f*a+.13f*time)+.0024f*sinf(101.f*a)+.001f*sinf(177.f*a);
        float c=.11f*cosf(a*17.f+.39f*time)+.137f*sinf(a*8.f-.047f*time)+.086f*sinf(a*32.f-.24f*time);
        float d=.075f*sinf(27.f*a+.95f)+.093f*cosf(a*123.f-time*.36f)+.092f*cosf(256*a)+.051f*sinf(169*a+.22f);
        float e=.04f*sinf(557*a-time)+.071f*sinf(764*a+.3f)+.029f*cosf(1320*a+.06f*time);
        float hot=.85f+1.28f*c+1.07f*d+e;
        float fine=.5f+.21f*cosf(101*a)+.19f*cosf(192*a)+.105f*sinf(425*a+.24f*time)+.1f*sinf(79*a)+.08f*cosf(478*a);
        rough[k]=.69f*c+d*.41f+e*.29f;
        spokes[k]=.27f+.78f*sq(max(.02f,hot));
        flare[k]=sq(sq(sat(fine)));
    }
    const float fringe=5.f+.029f*R+7.4f*arc+17.f*crest;
    const float halow=25.f+R*.157f+71.f*span;
    const float beam=23.f+R*.286f;
    const float flareWidth=17.f+35.f*arc+142.f*glare;
    const float intensity=.57f+.48f*first+.51f*span+.56f*glare;
    #pragma omp parallel for schedule(static,6) num_threads(workers)
    for(int j=0;j<h;j++){
        float y=(j+.5f)*mm,dy=y-v;
        for(int i=0;i<w;i++){
            int ix=i+j*w,o=ix*3,p=ix*4;
            if(f>=115.f){film[o]=film[o+1]=film[o+2]=255;continue;}
            float x=(i+.5f)*mm,dx=x-u;
            float r=len(dx,dy);
            float d=r-R;
            const color pigment{base[o]/255.f,base[o+1]/255.f,base[o+2]/255.f};
            float m=ray[p],spec=ray[p+1],q=ray[p+2],obj=sat(ray[p+3]),sun=bleed[p+3],fogged=fog[p+3];
            float den=pigment.lum();
            float ib=s(.016f,.32f,den);
            float a=(atan2f(dy,-dx)+pi*.47f)*(N/(pi*.99f));
            int ip=min(N-1,max(0,int(a)));
            float k=a-ip;
            float fan=lerp(spokes[ip],spokes[ip+1],k);
            float line=lerp(flare[ip],flare[ip+1],k);
            float noise=lerp(rough[ip],rough[ip+1],k);
            float height=1.f-s(.61f,.99f,fabsf(dy)/r)*.49f;
            float border=d-noise*(.106f*R+26.f)*.48f;
            float outside=max(0.f,border);
            float envelope=1.f/(1.f+sq(outside/halow));
            float thin=bell(outside/fringe);
            float cone=1.f/(1.f+sq(outside/beam));
            // Visibility of the disc in the sky and partial shadows cast by the suit and rail.
            float gap=1.f-obj;
            float early=gap+.021f*obj;
            float cloud=.044f*sq(cone)*powder+.089f*envelope*envelope;
            float grainy=cone*cone*(.043f+.031f*span)*powder*fan;
            grainy+=.016f*powder*cone*fan*s(180.f,0.f,outside);
            grainy+=cone*line*(.011f+.033f*arc+.13f*crest)*powder;
            float glow=powder*height*intensity*(.77f*thin+.208f*envelope*envelope+.26f*sun+.27f*fogged);
            float limb=bell((border-.43f*fringe)/(.89f+.097f*fringe))*(.1f+.105f*noise);
            // Thin brush marks along the flaring edge, carried left by the expanding light.
            float tongue=bell((border-fringe*(.87f+.11f*line))/(1.1f+.039f*fringe));
            limb+=tongue*sat(noise+.46f*line)*.21f;
            float sky=early*(cloud+grainy+glow+limb)+sun*(1.44f+.57f*span)*gap;
            // Hold the contour against the incandescent background until the lens floods.
            float returning=1.f/(1.f+sq(max(0.f, d)/flareWidth));
            float occluded=s(42,365,-d)*crest;
            float lit=1.f-.28f*occluded;
            float pale=s(.65f,.938f,den);
            float deck=s(418.f,600.f,y);
            float nearRail=s(578.f,910.f,x)*deck;
            float side=s(-110.f,602.f,x)*.74f+.26f;
            float bounce=s(250.f,-34.f,d);
            color c=pigment*pigment*(gain*gain*lit);
            color local=pigment*pigment*.715f+pigment*.26f+white*.012f;
            c+=local*key*(L*m*(.32f+.88f*side));
            float patches= (.37f+.51f*deck)*(1.f-gain*gain)+.044f*arc+.24f*nearRail*bounce;
            float filmLight=pale*patches;
            float cheek=s(347.f,456.f,x)*s(487.f,300.f,y)*obj*s(.16f,.65f,den);
            filmLight+=cheek*(.043f*arc+.121f*span)*(.4f+.6f*ib);
            filmLight+=L*(spec*.762f*(.034f+.96f*ib)+bleed[p+1]*.114f+fog[p+1]*.014f);
            // Reflection on the curved glass is bounded by the glass normals.
            // Keep a sharp inner edge, a small secondary return and a fine eye catchlight.
            float reflectance=(.48f+.022f*arc+.07f*span);
            float edgeFalloff=s(.28f,1.17f,q);
            float stripe=s(.32f,.83f,q);
            float visorIncidence=1.f-s(82.f,126.f,y)*s(207.f,195.f,y)*s(458.f,499.f,x)*.64f;
            filmLight+=q*reflectance*visorIncidence+.195f*edgeFalloff+.039f*bleed[p+2];
            filmLight+=stripe*.038f*arc;
            if(vars[15]>0.f && (fabsf(y-vars[12])<12.f || fabsf(y-vars[14])<12.f)){
                float ex=len(x-vars[11],y-vars[12]);
                float ey=len(x-vars[13],y-vars[14]);
                filmLight+=max(bell(ex/(.34f+arc*.697f)),.83f*bell(ey/(.3f+arc*.51f)))*L*1.44f*vars[15];
            }
            // Sunlight travels along the top edge of the handrail first.
            float top=y-(608.f-.111f*(x-640.f));
            float grazing=bell((top-3.7f)/(6.f+9.f*arc))*s(640.f,703.f,x);
            filmLight+=grazing*bounce*(.061f+.47f*ib+.214f*arc);
            filmLight+=nearRail*bounce*(.006f+.094f*ib);
            c+=key*(filmLight+sky);
            // The real bright sky spills onto the boundaries of the silhouette.
            float scatter=sun*.298f+fogged*(.14f+.126f*crest);
            float wash=returning*(.006f+.022f*arc+.056f*span+.24f*glare)*(.56f+.44f*fan);
            wash+=cone*cone*(.01f+.023f*arc+.099f*glare)*(.59f+.29f*fan);
            float shell=s(168.f+112.f*front,-223.f,border);
            float lift=glare*glare*(.292f+.496f*shell);
            float loss=front*front*(.66f+1.04f*shell)+burn*burn*(.48f+.85f*shell);
            float streaks=(fan*.113f+line*.261f)*front*cone;
            c+=key*(scatter*obj+wash+shell*lift+shell*loss+streaks);
            for(auto &bl:quills)bl.add(c,dx,dy);
            float rnd=grain(ix+827321U*(unsigned)f);
            float dither=.00231f*rnd*(.36f+.64f*sat(2.f*c.lum()))*(1-s(1.1f,1.81f,c.lum()));
            c={shoulder(c.r),shoulder(c.g),shoulder(c.b)};
            film[o]=roundf(sat(c.r+dither)*255);
            film[o+1]=roundf(sat(c.g+dither)*255);
            film[o+2]=roundf(sat(c.b+dither)*255);
        }
    }
}
