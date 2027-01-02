// Scintilla's light buffer: 16-bit RGB (BGR order), additive, with fading trails. Built by engine.py.
#include <stdint.h>
#include <math.h>
#include <stdlib.h>
typedef uint16_t u16;
static inline void addp(u16*p,float a,const float*c){for(int k=0;k<3;k++){float v=p[k]+a*c[k]*256.f;p[k]=v>65535.f?65535:(u16)v;}}
void fade(u16*b,long n,int num){for(long i=0;i<n;i++)b[i]=(u16)(((uint32_t)b[i]*(uint32_t)num)>>8);}
void to8(const u16*b,uint8_t*o,long n){for(long i=0;i<n;i++)o[i]=(uint8_t)(b[i]>>8);}
// a soft-edged segment: full strength within w/2, then a 1 px falloff. c = colour 0..255 (BGR)
void seg(u16*b,int W,int H,float x0,float y0,float x1,float y1,float w,const float*c){
  float r=w*.5f+1.2f;int ax=(int)floorf(fminf(x0,x1)-r),bx=(int)ceilf(fmaxf(x0,x1)+r),ay=(int)floorf(fminf(y0,y1)-r),by=(int)ceilf(fmaxf(y0,y1)+r);
  if(ax<0)ax=0;if(ay<0)ay=0;if(bx>W-1)bx=W-1;if(by>H-1)by=H-1;
  float dx=x1-x0,dy=y1-y0,L=dx*dx+dy*dy;if(L<1e-6f)L=1e-6f;
  for(int y=ay;y<=by;y++)for(int x=ax;x<=bx;x++){float t=((x-x0)*dx+(y-y0)*dy)/L;t=t<0?0:t>1?1:t;
    float ex=x-x0-t*dx,ey=y-y0-t*dy,d=sqrtf(ex*ex+ey*ey);float a=w*.5f+.6f-d;if(a<=0)continue;if(a>1)a=1;addp(b+3*((long)y*W+x),a,c);}}
void glowdot(u16*b,int W,int H,float x0,float y0,float r,const float*c){
  int ax=(int)(x0-3*r),bx=(int)(x0+3*r),ay=(int)(y0-3*r),by=(int)(y0+3*r);if(ax<0)ax=0;if(ay<0)ay=0;if(bx>W-1)bx=W-1;if(by>H-1)by=H-1;
  for(int y=ay;y<=by;y++)for(int x=ax;x<=bx;x++){float d=((x-x0)*(x-x0)+(y-y0)*(y-y0))/(r*r);if(d>9)continue;addp(b+3*((long)y*W+x),expf(-d*1.4f),c);}}

// ---- neutrons: 3-D random walk in an endless slab, drawn as its side view ----
static uint64_t S[2]={88172645463325252ULL,521288629ULL};
void seed(uint64_t s){S[0]=s*2654435761ULL+1;S[1]=s^0x9E3779B97F4A7C15ULL;for(int i=0;i<20;i++){uint64_t a=S[0],c=S[1];S[0]=c;a^=a<<23;S[1]=a^c^(a>>17)^(c>>26);}}
static double U(void){uint64_t a=S[0],c=S[1];S[0]=c;a^=a<<23;S[1]=a^c^(a>>17)^(c>>26);return((S[1]+c)>>11)*(1.0/9007199254740992.0);}
// st: 0 waiting 1 beam 2 inside 3 through 4 back 5 gone ; p = x,z,u,w,free,age   (z downwards, px)
int neutrons(u16*b,int W,int H,int n,int*st,float*p,const float*born,float t,float dt,float X0,float XW,float Z0,float ZT,float ZB,
  float mfp,float pabs,float speed,const float*cin,const float*cout,const float*cabs_,int*ev,float*evx){
  int ne=0;
  for(int i=0;i<n;i++){float*q=p+6*i;float left=dt;
    if(st[i]==5)continue;
    if(st[i]==0){if(born[i]>t+dt)continue;st[i]=1;q[0]=X0+XW*(float)U();q[1]=Z0;q[2]=0;q[3]=1;q[5]=0;left=t+dt-born[i];if(left>dt+1.f)left=left;}
    float D=left*speed;int guard=0;
    while(D>1e-3f&&st[i]!=5&&guard++<400){
      float step=D,k=1;const float*c=cin;int what=0;
      if(st[i]==1){float d=ZT-q[1];if(d<=step){step=d;what=1;}k=.75f;}
      else if(st[i]==2){step=D;if(q[4]<step){step=q[4];what=2;}
        if(q[3]>0){float d=(ZB-q[1])/q[3];if(d<=step){step=d;what=3;}}else if(q[3]<0){float d=(ZT-q[1])/q[3];if(d<=step){step=d;what=4;}}}
      else {k=1-q[5]/(st[i]==3?330.f:230.f);if(k<=0){st[i]=5;break;}if(st[i]==3)c=cout;else k*=.55f;}
      float nx=q[0]+q[2]*step,nz=q[1]+q[3]*step;
      // endless slab: leaving at one side comes in at the other; fade near the sides so that it does not show
      float e=fminf(q[0]-X0,X0+XW-q[0]);e=e<0?0:e>34?1:e/34;float cc[3]={c[0]*k*e,c[1]*k*e,c[2]*k*e};
      seg(b,W,H,q[0],q[1],nx,nz,st[i]==3?4.2f:3.0f,cc);
      q[0]=nx;q[1]=nz;if(st[i]>=3)q[5]+=step;if(st[i]==2)q[4]-=step;
      if(q[0]<X0)q[0]+=XW;if(q[0]>X0+XW)q[0]-=XW;
      D-=step;
      if(what==1){st[i]=2;q[4]=-mfp*logf((float)(1-U()));}
      else if(what==2){if(U()<pabs){st[i]=5;glowdot(b,W,H,q[0],q[1],6,cabs_);ev[ne]=2;evx[ne++]=q[0];}
        else{float w=(float)(2*U()-1),f=(float)(6.283185307*U());q[3]=w;q[2]=sqrtf(1-w*w)*cosf(f);q[4]=-mfp*logf((float)(1-U()));}}
      else if(what==3){st[i]=3;q[5]=0;q[1]=ZB+.01f;glowdot(b,W,H,q[0],ZB,9,cout);ev[ne]=1;evx[ne++]=q[0];}
      else if(what==4){st[i]=4;q[5]=0;q[1]=ZT-.01f;ev[ne]=3;evx[ne++]=q[0];}
    }}
  return ne;}
