// 강화학습 설계 확인용. sweep_model.simulate 를 float 로 옮긴 것 (높이는 T 를 뺀 값) + 빠른 국소 탐색 (앞부분 재사용, 담금질 선택)
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <time.h>
#include <stdint.h>
#define N 305
#define M 12
#define MAXS 64
typedef struct{int x0,x1;float c;}A;   // c: 깎는 높이 - T (0,1,2,3,4.5)
static const float ED[M]={.5,.5,.5,.5,1,1,1,1,1.5,1.5,1.5,1.5},EE[M]={1,1,.5,.5,1,1,.5,.5,1,1,.5,.5},ET[M]={.2,.35,.2,.35,.2,.35,.2,.35,.2,.35,.2,.35};
static const float CUT[5]={0,1,2,3,4.5};
static inline float capf(float cut,float top,float tn){float H=top-1-cut;if(H<0)H=0;float v=H*H/(2*tn);return v<1?1:v;}
static float sim1(float*g,int x0,int x1,float cut,float cap,float eff,float top){
  int d=x1<x0?-1:1;float lost=0,carry=0,ft=cut<0?cut:0;
  for(int x=x0;x!=x1+d;x+=d){int i=x-355;
    if(g[i]>cut){carry+=g[i]-cut;g[i]=cut;if(carry>cap){lost+=carry-cap;carry=cap;}}
    else if(g[i]<ft&&carry>0){float f=ft-g[i];if(carry<f)f=carry;f*=eff;g[i]+=f;carry-=f;}}
  float h=4;
  while(carry>.01f){int n=0;while(carry>.01f){int i=x1+d*(n+1)-355;if(i<0||i>=N){lost+=carry;carry=0;break;}
      float lim=cut+h-.4f*n;if(g[i]>=lim)break;float f=lim-g[i];if(carry<f)f=carry;
      float b=g[i]>top?g[i]:top,o=g[i]+f-b;if(o>0)lost+=o;g[i]+=f;carry-=f;n++;}
    h+=.5f;}
  return lost;}
static float sd(const float*g){float m=0,q=0;for(int i=10;i<=295;i++)m+=g[i];m/=286;for(int i=10;i<=295;i++)q+=(g[i]-m)*(g[i]-m);return sqrtf(q/286);}
static inline float tm(A a){return abs(a.x1-a.x0)/10.f+20;}
// 묶음 환경: G B×12×305, act[b]=0 이면 건너뜀. loss: 12가지 평균 잃은 양, s: 평균 σ
void env_step(float*G,const float*top,const int*x0,const int*x1,const float*c,const uint8_t*act,int B,float*loss,float*s){
  #pragma omp parallel for schedule(dynamic,16)
  for(int b=0;b<B;b++){if(!act[b]){loss[b]=0;continue;}float l=0,q=0;for(int m=0;m<M;m++){float*g=G+((size_t)b*M+m)*N;float cut=c[b]-ED[m];
      l+=sim1(g,x0[b],x1[b],cut,capf(cut,top[b],ET[m]),EE[m],top[b]);q+=sd(g);}loss[b]=l/M;s[b]=q/M;}}
// 관측: 평균·퍼진 정도 B×2×305
void env_obs(const float*G,int B,float*o){
  #pragma omp parallel for
  for(int b=0;b<B;b++){const float*g=G+(size_t)b*M*N;float*u=o+(size_t)b*2*N,*v=u+N;
    for(int i=0;i<N;i++){float a=0,q=0;for(int m=0;m<M;m++)a+=g[m*N+i];a/=M;for(int m=0;m<M;m++){float e=g[m*N+i]-a;q+=e*e;}u[i]=a;v[i]=sqrtf(q/M);}}}
static double cpu(){struct timespec t;clock_gettime(CLOCK_THREAD_CPUTIME_ID,&t);return t.tv_sec+t.tv_nsec*1e-9;}
typedef struct{unsigned long long r;}Rn;static inline double rd(Rn*R){R->r^=R->r<<13;R->r^=R->r>>7;R->r^=R->r<<17;return(R->r>>11)*(1./9007199254740992.);}static inline int ri(Rn*R,int n){return(int)(rd(R)*n);}
// 하나씩 출발 계획 (가운데 가정 하나, plan_sweep.one_by_one 과 같은 규칙). 격자 362+gs*k
static int seed_one(const float*g0,float top,int gs,int maxn,A*p){int np=290/gs+1,n=0;float g[N],now=sd(g0);memcpy(g,g0,sizeof g);
  while(n<maxn){float best=1e9,bh[N];A ba={0,0,0};
    for(int a=0;a<np;a++)for(int b=0;b<np;b++){int x0=362+gs*a,x1=362+gs*b;if(abs(x0-x1)<20)continue;for(int k=0;k<5;k++){float h[N];memcpy(h,g,sizeof h);float cut=CUT[k]-1;
        float l=sim1(h,x0,x1,cut,capf(cut,top,.2f),1,top);A q={x0,x1,CUT[k]};float j=sd(h)+.02f*l+.0005f*tm(q);if(j<best){best=j;ba=q;memcpy(bh,h,sizeof h);}}}
    if(best>=now-1e-6f)break;p[n++]=ba;memcpy(g,bh,sizeof g);now=sd(g);}
  if(!n)p[n++]=(A){362,382,4.5};return n;}
static int M0=0,M1=M;void set_only(int m){if(m<0){M0=0;M1=M;}else{M0=m;M1=m+1;}}
typedef struct{float g[MAXS+1][M][N];float l[MAXS+1],t[MAXS+1];}Pre;
static float run(Pre*P,const A*p,int from,int n,float top,float stopJ){  // from 번째부터 다시. 반환 J
  for(int k=from;k<n;k++){float l=0;memcpy(P->g[k+1],P->g[k],sizeof P->g[0]);for(int m=M0;m<M1;m++){float cut=p[k].c-ED[m];l+=sim1(P->g[k+1][m],p[k].x0,p[k].x1,cut,capf(cut,top,ET[m]),EE[m],top);}
    P->l[k+1]=P->l[k]+l/(M1-M0);P->t[k+1]=P->t[k]+tm(p[k]);}
  float s=0;for(int m=M0;m<M1;m++)s+=sd(P->g[n][m]);return s/(M1-M0)+.02f*P->l[n]+.0005f*P->t[n];}
float plan_J(const float*g0,float top,const A*p,int n){Pre*P=malloc(sizeof(Pre));for(int m=0;m<M;m++)memcpy(P->g[0][m],g0,sizeof(float)*N);P->l[0]=P->t[0]=0;float j=run(P,p,0,n,top,0);free(P);return j;}
// 국소 탐색. p,*n: 출발 계획(있으면)/결과. n0=0 이면 하나씩으로 출발. T0>0 이면 담금질(T0→T1). 반환 J. evals: 계획 평가 수
float lsearch(const float*g0,float top,int gs,int maxn,double tmax,float T0,float T1,unsigned long long seed,A*p,int*n,long*evals){
  Rn R={88172645463325252ULL^((seed+1)*0x9E3779B97F4A7C15ULL)};for(int i=0;i<20;i++)rd(&R);
  if(!*n)*n=seed_one(g0,top,gs<10?10:gs,maxn,p);
  Pre*P=malloc(sizeof(Pre)),*Q=malloc(sizeof(Pre));for(int m=0;m<M;m++)memcpy(P->g[0][m],g0,sizeof(float)*N);P->l[0]=P->t[0]=0;memcpy(Q->g[0],P->g[0],sizeof P->g[0]);Q->l[0]=Q->t[0]=0;
  float J=run(P,p,0,*n,top,0),bJ=J;A b[MAXS],q[MAXS];int bn=*n,np=290/gs+1;memcpy(b,p,sizeof(A)*bn);double t0=cpu();float Tp=T0;long it=0;
  static const int dx5[6]={-20,-10,-5,5,10,20},dx10[6]={-20,-10,-10,10,10,20};static const int dx2[6]={-10,-4,-2,2,4,10},dx1[6]={-10,-3,-1,1,3,10};const int*dx=gs==1?dx1:gs==2?dx2:gs==5?dx5:dx10;
  for(;;it++){if((it&63)==0){double f=(cpu()-t0)/tmax;if(f>=1)break;if(T0>0)Tp=T0*powf(T1/T0,f);}
    int m=*n,i;double o=rd(&R);memcpy(q,p,sizeof(A)*m);
    if(o<.5&&m){i=ri(&R,m);int*k=rd(&R)<.5?&q[i].x0:&q[i].x1;*k+=dx[ri(&R,6)];if(*k<362)*k=362;if(*k>652)*k=652;if(abs(q[i].x1-q[i].x0)<20)continue;}
    else if(o<.65&&m){i=ri(&R,m);q[i].c=CUT[ri(&R,5)];}
    else if(o<.8&&m>1){i=ri(&R,m);memmove(q+i,q+i+1,sizeof(A)*(m-i-1));m--;}
    else if(m<maxn){int a=ri(&R,np),c=ri(&R,np);if(abs(a-c)*gs<20)continue;i=ri(&R,m+1);memmove(q+i+1,q+i,sizeof(A)*(m-i));q[i]=(A){362+gs*a,362+gs*c,CUT[ri(&R,5)]};m++;}
    else continue;
    memcpy(Q->g[i],P->g[i],sizeof P->g[0]);Q->l[i]=P->l[i];Q->t[i]=P->t[i];float j=run(Q,q,i,m,top,0);
    if(j<J||(T0>0&&rd(&R)<exp((J-j)/Tp))){J=j;*n=m;memcpy(p,q,sizeof(A)*m);
      for(int k=i;k<=m;k++){memcpy(P->g[k],Q->g[k],sizeof P->g[0]);P->l[k]=Q->l[k];P->t[k]=Q->t[k];}
      if(J<bJ){bJ=J;bn=m;memcpy(b,p,sizeof(A)*m);}}}
  memcpy(p,b,sizeof(A)*bn);*n=bn;if(evals)*evals=it;free(P);free(Q);return bJ;}
