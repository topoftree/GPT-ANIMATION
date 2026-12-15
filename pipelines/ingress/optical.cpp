// SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0

// INGRESS. Optical printer for an EEVEE exposure and a live Cycles return.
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
constexpr color white{1,1,1}, cyan{.18,.78,1.27}, ice{.51,.88,1.13};
constexpr color warm{1.23,.648,.28}, blue{.076,.325,.89}, green{.06,.56,.46};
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
struct flare{
    float x,y,r,opacity,radial;
    color tint;
    flare(float a,float b,float reach,float size,float intensity,float width,color c):
        x(a+reach*(640-a)),y(b+reach*(360-b)),r(size),opacity(intensity),radial(width),tint(c){}
    inline void add(color &acc,float px,float py) const{
        float a=(px-x)*.97f,b=py-y;
        if(fabsf(a)>1.57f*r || fabsf(b)>1.57f*r)return;
        float k=len(a,b)/r;
        float shape=.35f*s(1.03f,.925f,k)+.65f*bell((k-1.f)/radial);
        acc+=tint*(shape*opacity*sat(.64f-.17f*a/r-.42f*b/r));
    }
};
}
extern "C" void develop(int w,int h,const float* vars,const u8* base,const float* ray,
                         const float* bleed,const float* fog,u8* film,int workers){
    const float f=vars[0],u=vars[1],v=vars[2],d=vars[3],z=vars[4],L=vars[5],stop=vars[6],burn=vars[7];
    const float left=vars[8],top=vars[9],mm=1280.f/w,sec=(f-1.f)/24.f;
    const float wet=s(21,101,f),hit=s(95,110,f),burst=s(102.2f,111,f),prech=s(1,83,f);
    const float iris=(1-stop)*1.73f;
    const float R=21.9f*z/(d+.069f);
    const float power=powf(L,.785f);
    const float swell=1.f+.07f*sinf(f*.223f)+.045f*cosf(.396f*f);
    const float twist=-.658f+.0014f*f+.142f*hit;
    const color exposure=mix(white,{.365f,.479f,.647f},iris);
    const float shimmer=1.f+.052f*sinf(.171f*f)+.03f*cosf(.23f*f);
    vector<blade> quills;
    // Slightly asymmetric cut rays, kept in lens space. Different lengths break the plus sign.
    const float sl=R*3.83f+9.f+19*prech+67*wet+810*burst*burst;
    for(int k=0;k<4;k++){
        float r[4]={1.05f,.54f,.74f,.895f};
        float a=twist+pi*.5f*k;
        float g=(.47f+.35f*power+.79f*hit)*swell;
        float thickness=.78f+.067f*R+.89f*wet+15*burst;
        quills.emplace_back(a,sl*r[k]*shimmer,thickness,g,.52f+hit*4,mix(ice,white,.31f));
        quills.emplace_back(a+.013f,sl*r[k]*.655f,thickness*3.9f,g*.35f,-1.f,cyan);
        if(f>30)quills.emplace_back(a+.086f,sl*(.68f+.07f*(k%2)),.43f+.019f*R,.126f*power*s(30,78,f),-1.6f,ice);
    }
    const float streak=(48+414*prech+227*wet+570*hit)*shimmer;
    for(int k=0;k<2;k++){
        float a=pi*k-.021f+.000088f*f;
        float gain=.046f+.16f*prech+.292f*power+hit*1.33f;
        quills.emplace_back(a,streak*(k==1?.783f:1.f),.59f+.59f*prech+1.14f*hit+7*burst,gain,.193f,ice);
        quills.emplace_back(a,streak*.75f,2.f+3.2f*wet+18*burst,gain*.233f,.61f,blue);
    }
    vector<flare> ghosts;
    float gf=s(14,94,f)*(.48f+.48f*power)*(1.f-burst);
    ghosts.emplace_back(u,v,1.79f,8.5f+R*.78f,.018f*gf,.47f,green);
    ghosts.emplace_back(u,v,2.36f,4.5f+.61f*R,.032f*gf,.14f,warm);
    ghosts.emplace_back(u,v,2.58f,2.f+.144f*R,.066f*gf,.42f,ice);
    ghosts.emplace_back(u,v,3.12f,18.f+R*1.36f,.019f*gf,.22f,cyan);
    ghosts.emplace_back(u,v,3.55f,38.f+R*2.46f,.012f*gf,.29f,blue);
    // Angular light distribution of the iris, made of narrow and broad rays.
    // The orientation is coherent across frames. The source never strobes.
    constexpr int angular=4096;
    float fan[angular+1];
    for(int j=0;j<=angular;j++){
        float t=j*(2.f*pi/angular)+.082f*hit;
        float a=.8f+.115f*sinf(7*t)+.08f*sinf(13*t+.36f)+.066f*cosf(t*24.f);
        float n=.42f+.21f*sinf(41.f*t)+.17f*cosf(77.f*t)+.16f*sinf(t*143.f)+.08f*cosf(252.f*t);
        fan[j]=a+max(0.f,n)*max(0.f,n)*(.57f+.4f*hit)+.25f*sq(sq(sinf(19*t+.03f)));
    }
    // A return from the other side of the same coating, limited to the glass.
    const float star_angle=.015f*sec-.029f;
    const float front=32.f+1210.f*powf(burst,2.31f);
    const float veil=powf(max(.0001f,burn),1.1f);
    const float seal=s(109.f,111.f,f);
    #pragma omp parallel for schedule(static,6) num_threads(workers)
    for(int j=0;j<h;j++){
        float y=(j+.5f)*mm,dy=y-v;
        for(int i=0;i<w;i++){
            int ix=i+j*w,o=ix*3;
            if(f>=111.f){film[o]=film[o+1]=film[o+2]=255;continue;}
            float x=(i+.5f)*mm,dx=x-u;
            float xx=left+x/z,yy=top+y/z;
            float r=len(dx,dy);
            const color pigment{base[o]/255.f,base[o+1]/255.f,base[o+2]/255.f};
            const float m=ray[o],spec=ray[o+1],q=ray[o+2],den=pigment.lum();
            const float ib=s(.028f,.29f,den);
            color a=pigment*exposure;
            color c=a*a;
            // Cels retain local colour at the first stop. The thin, reflected
            // components are allowed to run much hotter than the background.
            color local=pigment*pigment*color{.439f,.609f,.771f}+pigment*color{.22,.35,.43};
            local+=color{.009,.039,.064}*(.32f+.68f*ib);
            c+=local*(L*m);
            c+=mix(ice,white,.42f)*(L*spec*.782f*(.075f+.925f*ib));
            c+=color{.85,1.01,1.19}*(L*bleed[o+1]*.165f);
            c+=color{.14,.446,.63}*(L*fog[o+1]*.062f);
            if(den>.43f)c+=warm*sq(sat(den-.43f))*(L*.32f);
            if(xx>388 && xx<458 && yy>152 && yy<192){
                // Two tiny iris returns stay under the eyelid.
                float ex=xx-409+.024f*f,ey=yy-164.9f+.47f*wet;
                float e2=xx-450.31f+.013f*f,e3=yy-176.46f+.28f*wet;
                float dot=max(bell(len(ex,ey)/(.51f+wet*.59f)),.85f*bell(len(e2,e3)/(.38f+wet*.48f)));
                c+=ice*(dot*2.9f*L);
            }
            // Cooling in the blacks and the narrow hot rim of the moving source.
            c+=color{.0011,.0041,.0098}*iris*(1.f-ib*.44f)*s(.020f,.090f,den);
            c+=cyan*(q*(.399f+.61f*L));
            c+=white*(s(.076f,1.04f,q)*(.94f+.39f*L));
            c+=ice*(bleed[o+2]*(.27f+.64f*power));
            c+=color{.051,.26,.52}*(fog[o+2]*(.46f+.49f*power));
            // Thin airy internal crescent on the coated glass.
            if(q>.001f){
                float rho=len(dx*1.19f+dy*.18f,dy*.872f);
                float band=bell((rho-(R*2.13f+3.8f))/(.6f+.067f*R));
                c+=ice*(band*sat(.39f+.019f*(dx+dy))*s(.001f,.036f,q)*.24f);
            }
            // Diffraction, veiling glare, prism shoulder.
            float rn=r/(R+.62f);
            float core=1.f/(1.f+sq(rn));
            float halow=8.6f+R*2.4f;
            float optical=1.f/(1.f+sq(r/halow));
            float scatter=1.f/(1.f+sq(r/(21+R*4.5f)));
            c+=color{.53,.89,1.08}*(core*1.01f*(.38f+power*.41f));
            c+=color{.129,.55,1.08}*(optical*optical*(.21f+power*.56f));
            c+=color{.066,.279,.72}*(scatter*scatter*(.071f+.109f*power));
            float line=fabsf(dy-dx*star_angle);
            if(line<66){
                float k=s(66.f,48.f,line)/(1.f+sq(dx/(streak*.45f)));
                float fring=bell((line-3.6f-.07f*R)/(.53f+.81f*hit));
                c+=blue*((.009f+.079f*power)*k*fring);
                c+=cyan*(k*k*(.003f+.039f*power)*bell(line/(4.2f+R*.34f)));
            }
            for(auto &bl:quills)bl.add(c,dx,dy);
            for(auto &g:ghosts)g.add(c,x,y);
            {
                float phase=atan2f(dy,dx)*(.5f*angular/pi)+angular*.5f;
                int ip=min(angular-1,max(0,int(phase)));
                float blade=lerp(fan[ip],fan[ip+1],phase-ip);
                float grad=1.f/(1.f+sq(r/(R*2.4f+6)));
                c+=ice*((.059f+.34f*power)*grad*grad*blade*blade);
                // A broad, almost invisible partial flare turns red at its edge.
                float ring=R*5.75f+25.f+4.f*wet;
                float arc=sat((dx*.31f+dy*.77f)/(r+.01f)-.05f);
                float prism=arc*s(28.f,91.f,f)*.087f;
                c+=warm*(prism*bell((r-ring)/(2.f+ring*.029f)));
                c+=cyan*(prism*bell((r-ring*.963f)/(1.6f+ring*.021f))*.94f);
                if(hit>0.f){
                    // The field saturates first at the actual specular point.
                    float le=front*(.79f+.22f*blade);
                    float flash=s(1.61f,.43f,r/le);
                    float spit=powf(max(0.f,blade-.82f),1.52f)*hit;
                    float poweredge=(.058f*hit+4.48f*burst)/(1.f+sq(r/(62+450*burst)));
                    float split=s(1.2f,.34f,r/(le*1.64f));
                    c+=mix(ice,white,.34f)*((.72f+spit)*poweredge);
                    c+=color{.94,1.06,1.16}*(flash*hit*4.2f+split*spit*1.23f);
                    c+=warm*(split*hit*.93f);
                    c+=color{1.07,1.105,1.16}*(veil*veil*1.21f);
                }
            }
            float pr=grain(ix+112557U*(unsigned)f);
            float dither=(.0022f+.0019f*wet)*pr*(1.f-burn)*( .37f+.63f*sat(3.f*c.lum()));
            c={shoulder(c.r),shoulder(c.g),shoulder(c.b)};
            c=mix(c,white,seal);
            film[o]=roundf(sat(c.r+dither)*255);
            film[o+1]=roundf(sat(c.g+dither)*255);
            film[o+2]=roundf(sat(c.b+dither)*255);
        }
    }
}
