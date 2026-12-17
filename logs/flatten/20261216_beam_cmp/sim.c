// sweep_model.simulate + plan_sweep.robust_score 를 그대로 옮긴 것 + 탐색 2가지 (beam, 지금의 무작위 고치기)
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <time.h>
#define N 305
#define M 12
#define MAXS 24
typedef struct{double x0,x1,z;}S;
typedef struct{double lost_w,time_w,wtop,marg,xn,xf,zlo,zhi,Tw;int maxn;}C;
static const double ED[M]={.5,.5,.5,.5,1,1,1,1,1.5,1.5,1.5,1.5},EE[M]={1,1,.5,.5,1,1,.5,.5,1,1,.5,.5},ET[M]={.2,.35,.2,.35,.2,.35,.2,.35,.2,.35,.2,.35};
static double capf(double cut,const C*c,double tn){double H=c->wtop-c->marg-cut;if(H<0)H=0;double v=H*H/(2*tn);return v<1?1:v;}
double sim1(double*g,double x0f,double x1f,double cut,double cap,double T,double eff,double wtop){
  int x0=(int)rint(x0f),x1=(int)rint(x1f),d=x1<x0?-1:1;double lost=0,carry=0,ft=T<cut?T:cut;
  for(int x=x0;x!=x1+d;x+=d){int i=x-355;if(i<0||i>=N)continue;
    if(g[i]>cut){carry+=g[i]-cut;g[i]=cut;if(carry>cap){lost+=carry-cap;carry=cap;}}
    else if(g[i]<ft&&carry>0){double f=ft-g[i];if(carry<f)f=carry;f*=eff;g[i]+=f;carry-=f;}}
  double h=4;
  while(carry>.01){int n=0;while(carry>.01){int i=x1+d*(n+1)-355;if(i<0||i>=N){lost+=carry;carry=0;break;}
      double lim=cut+h-.4*n;if(g[i]>=lim)break;double f=lim-g[i];if(carry<f)f=carry;
      double b=g[i]>wtop?g[i]:wtop,o=g[i]+f-b;if(o>0)lost+=o;g[i]+=f;carry-=f;n++;}
    h+=.5;}
  return lost;}
static double sd(const double*g){double m=0,q=0;for(int i=10;i<=295;i++)m+=g[i];m/=286;for(int i=10;i<=295;i++)q+=(g[i]-m)*(g[i]-m);return sqrt(q/286);}
static double tm(const S*s){return fabs(s->x1-s->x0)/10+20;}
double score(const double*g0,const S*p,int n,const C*c){double t=0,J=0;for(int k=0;k<n;k++)t+=tm(p+k);
  for(int m=0;m<M;m++){double g[N],l=0;memcpy(g,g0,sizeof g);
    for(int k=0;k<n;k++){double cut=p[k].z-ED[m];l+=sim1(g,p[k].x0,p[k].x1,cut,capf(cut,c,ET[m]),c->Tw,EE[m],c->wtop);}
    J+=sd(g)+c->lost_w*l;}
  return J/M+c->time_w*t;}
static double cpu(){struct timespec t;clock_gettime(CLOCK_PROCESS_CPUTIME_ID,&t);return t.tv_sec+t.tv_nsec*1e-9;}
static const double CUT[5]={0,1,2,3,4.5};
static double zc(double v,const C*c){v=rint(v*1000)/1000;return v<c->zlo?c->zlo:v>c->zhi?c->zhi:v;}
static int grid_pos(double*p,const C*c){int n=0;p[n++]=c->xn;for(int x=360;x<659;x+=10)if(x>c->xn&&x<c->xf)p[n++]=x;p[n++]=c->xf;return n;}
// ---- beam: 매 단계 모든 쓸기를 해 보고 J 가 낮은 W 개 상태만 남긴다. 어느 단계에서든 '끝내기' = 그때의 J
typedef struct{double g[M][N],l,t,J;S p[MAXS];int n;}St;
typedef struct{double J;int s,a;}H;
static int hc(const void*a,const void*b){double x=((H*)a)->J,y=((H*)b)->J;return x<y?-1:x>y;}
double beam(const double*g0,const C*c,int W,int per,S*out,int*on,double*curve){
  double pos[64];int np=grid_pos(pos,c),na=0;S*A=malloc(sizeof(S)*np*np*5);
  for(int a=0;a<np;a++)for(int b=0;b<np;b++)if(fabs(pos[a]-pos[b])>=20)for(int k=0;k<5;k++)A[na++]=(S){pos[a],pos[b],zc(c->Tw+CUT[k],c)};
  St*B=malloc(sizeof(St)*W),*Q=malloc(sizeof(St)*W);H*h=malloc(sizeof(H)*na),*all=malloc(sizeof(H)*W*(size_t)per);
  for(int m=0;m<M;m++)memcpy(B[0].g[m],g0,sizeof(double)*N);B[0].l=B[0].t=0;B[0].n=0;int nb=1;
  double best=sd(g0);*on=0;curve[0]=best;
  for(int step=1;step<=c->maxn;step++){int nall=0;
    for(int s=0;s<nb;s++){
      for(int a=0;a<na;a++){double J=0,l=0;for(int m=0;m<M;m++){double g[N];memcpy(g,B[s].g[m],sizeof g);double cut=A[a].z-ED[m];
          l+=sim1(g,A[a].x0,A[a].x1,cut,capf(cut,c,ET[m]),c->Tw,EE[m],c->wtop);J+=sd(g);}
        h[a]=(H){(J+c->lost_w*(B[s].l+l))/M+c->time_w*(B[s].t+tm(A+a)),s,a};}
      qsort(h,na,sizeof(H),hc);for(int a=0;a<per&&a<na;a++)all[nall++]=h[a];}
    qsort(all,nall,sizeof(H),hc);int q=0;double last=-1;
    for(int i=0;i<nall&&q<W;i++){if(all[i].J-last<1e-9)continue;last=all[i].J;   // 순서만 다른 같은 상태는 하나만
      Q[q]=B[all[i].s];St*z=Q+q;S s=A[all[i].a];for(int m=0;m<M;m++){double cut=s.z-ED[m];z->l+=sim1(z->g[m],s.x0,s.x1,cut,capf(cut,c,ET[m]),c->Tw,EE[m],c->wtop);}
      z->t+=tm(&s);z->p[z->n++]=s;z->J=all[i].J;q++;}
    St*t=B;B=Q;Q=t;nb=q;curve[step]=B[0].J;
    if(B[0].J<best){best=B[0].J;*on=B[0].n;memcpy(out,B[0].p,sizeof(S)*B[0].n);}}
  free(A);free(B);free(Q);free(h);free(all);return best;}
// ---- 지금 방식: plan_robust 의 search 와 같은 바꾸기 (무작위 수만 다름). 시간 한도까지
static unsigned long long R;static double rd(){R^=R<<13;R^=R>>7;R^=R<<17;return (R>>11)*(1./9007199254740992.);}static int ri(int n){return(int)(rd()*n);}
static long step_n(const double*g0,const C*c,S*p,int*n,double*J,long iters,double tend){double pos[64];int np=grid_pos(pos,c);long it=0;
  static const double dx[6]={-20,-10,-5,5,10,20};
  for(;it<iters;it++){if((it&63)==0&&cpu()>tend)break;S q[MAXS];int m=*n;memcpy(q,p,sizeof(S)*m);double o=rd();
    if(o<.5&&m){S*s=q+ri(m);double*k=rd()<.5?&s->x0:&s->x1;*k+=dx[ri(6)];if(*k<c->xn)*k=c->xn;if(*k>c->xf)*k=c->xf;if(fabs(s->x1-s->x0)<20)continue;}
    else if(o<.65&&m)q[ri(m)].z=zc(c->Tw+CUT[ri(5)],c);
    else if(o<.8&&m>1){int i=ri(m);memmove(q+i,q+i+1,sizeof(S)*(m-i-1));m--;}
    else if(m<c->maxn){int a=ri(np),b=ri(np);if(fabs(pos[a]-pos[b])<20)continue;int i=ri(m+1);memmove(q+i+1,q+i,sizeof(S)*(m-i));q[i]=(S){pos[a],pos[b],zc(c->Tw+CUT[ri(5)],c)};m++;}
    else continue;
    double j=score(g0,q,m,c);if(j<*J){*J=j;*n=m;memcpy(p,q,sizeof(S)*m);}}
  return it;}
// nr 번 따로 출발(각 i1 번) → 가장 좋은 것 i2 번 더
double local(const double*g0,const C*c,const S*s0,int n0,int nr,long i1,long i2,double tmax,int seed,S*out,int*on){
  double t0=cpu(),bj=1e9;R=88172645463325252ULL^((unsigned long long)(seed+1)*0x9E3779B97F4A7C15ULL);for(int i=0;i<20;i++)rd();
  for(int r=0;r<nr&&(r==0||cpu()-t0<tmax);r++){S p[MAXS];int n=n0;memcpy(p,s0,sizeof(S)*n);double J=score(g0,p,n,c);step_n(g0,c,p,&n,&J,i1,t0+tmax);if(J<bj){bj=J;*on=n;memcpy(out,p,sizeof(S)*n);}}
  step_n(g0,c,out,on,&bj,i2,t0+tmax);return bj;}
