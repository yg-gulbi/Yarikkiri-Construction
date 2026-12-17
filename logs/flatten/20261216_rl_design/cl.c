// 닿음 신호로 모래 가정의 비중을 고치며 다시 계획하는 시험. ls.c 의 모델·탐색과 같고, 가정 K개(값·비중)와 지금 지도 K장을 받는다
#include "ls.c"
static float sim_ct(float*g,int x0,int x1,float cut,float cap,float eff,float top,uint8_t*ct){int d=x1<x0?-1:1;float carry=0,ft=cut<0?cut:0;float h[N];memcpy(h,g,sizeof h);
  if(ct)for(int x=x0;x!=x1+d;x+=d){int i=x-355;if(h[i]>cut){carry+=h[i]-cut;h[i]=cut;if(carry>cap)carry=cap;}else if(h[i]<ft&&carry>0){float f=ft-h[i];if(carry<f)f=carry;f*=eff;h[i]+=f;carry-=f;}ct[i]=carry>2.f;}
  return sim1(g,x0,x1,cut,cap,eff,top);}
// 쓸기 하나를 K장 지도에 적용. loss K, ct K×305 (안 지나간 칸 0)
void apply_k(float*G,int K,const float*pd,const float*pe,const float*pt,float top,int x0,int x1,float c,float*loss,uint8_t*ct){memset(ct,0,(size_t)K*N);for(int k=0;k<K;k++){float cut=c-pd[k];loss[k]=sim_ct(G+k*N,x0,x1,cut,capf(cut,top,pt[k]),pe[k],top,ct+k*N);}}
static float runk(float*S,float*l,float*t,const A*p,int from,int n,int K,const float*w,const float*pd,const float*pe,const float*pt,float top){size_t z=(size_t)K*N;
  for(int k=from;k<n;k++){float q=0;memcpy(S+(k+1)*z,S+k*z,z*4);for(int m=0;m<K;m++){float cut=p[k].c-pd[m];q+=w[m]*sim1(S+(k+1)*z+m*N,p[k].x0,p[k].x1,cut,capf(cut,top,pt[m]),pe[m],top);}l[k+1]=l[k]+q;t[k+1]=t[k]+tm(p[k]);}
  float s=0;for(int m=0;m<K;m++)s+=w[m]*sd(S+n*z+m*N);return s+.02f*l[n]+.0005f*t[n];}
// 반환 J (지금부터). *n=0 이면 더 안 쓰는 것이 최선
float replan(const float*G0,int K0,const float*w0,const float*pd0,const float*pe0,const float*pt0,float top,int maxn,double tmax,float T0,float T1,unsigned long long seed,A*p,int*n){
  int K=0;float w[64],pd[64],pe[64],pt[64],sw=0;float*S=malloc(sizeof(float)*(MAXS+1)*64*N/4),*Q=malloc(sizeof(float)*(MAXS+1)*64*N/4);static __thread float l[MAXS+1],t[MAXS+1],ql[MAXS+1],qt[MAXS+1];
  for(int m=0;m<K0;m++)if(w0[m]>.01f){w[K]=w0[m];pd[K]=pd0[m];pe[K]=pe0[m];pt[K]=pt0[m];memcpy(S+K*N,G0+m*N,N*4);sw+=w0[m];K++;}for(int m=0;m<K;m++)w[m]/=sw;size_t z=(size_t)K*N;memcpy(Q,S,z*4);l[0]=t[0]=ql[0]=qt[0]=0;
  Rn R={88172645463325252ULL^((seed+1)*0x9E3779B97F4A7C15ULL)};for(int i=0;i<20;i++)rd(&R);float J0=runk(S,l,t,p,0,0,K,w,pd,pe,pt,top),J=runk(S,l,t,p,0,*n,K,w,pd,pe,pt,top),bJ=J;A b[MAXS],q[MAXS];int bn=*n;memcpy(b,p,sizeof(A)*bn);double c0=cpu();float Tp=T0;
  static const int dx[6]={-20,-10,-5,5,10,20};
  for(long it=0;;it++){if((it&63)==0){double f=(cpu()-c0)/tmax;if(f>=1)break;Tp=T0*powf(T1/T0,f);}
    int m=*n,i;double o=rd(&R);memcpy(q,p,sizeof(A)*m);
    if(o<.5&&m){i=ri(&R,m);int*k=rd(&R)<.5?&q[i].x0:&q[i].x1;*k+=dx[ri(&R,6)];if(*k<362)*k=362;if(*k>652)*k=652;if(abs(q[i].x1-q[i].x0)<20)continue;}
    else if(o<.65&&m){i=ri(&R,m);q[i].c=CUT[ri(&R,5)];}
    else if(o<.8&&m>0){i=ri(&R,m);memmove(q+i,q+i+1,sizeof(A)*(m-i-1));m--;}
    else if(m<maxn){int a=ri(&R,59),c=ri(&R,59);if(abs(a-c)*5<20)continue;i=ri(&R,m+1);memmove(q+i+1,q+i,sizeof(A)*(m-i));q[i]=(A){362+5*a,362+5*c,CUT[ri(&R,5)]};m++;}
    else continue;
    memcpy(Q+i*z,S+i*z,z*4);ql[i]=l[i];qt[i]=t[i];float j=runk(Q,ql,qt,q,i,m,K,w,pd,pe,pt,top);
    if(j<J||rd(&R)<exp((J-j)/Tp)){J=j;*n=m;memcpy(p,q,sizeof(A)*m);memcpy(S+i*z,Q+i*z,z*4*(m-i+1));memcpy(l+i,ql+i,4*(m-i+1));memcpy(t+i,qt+i,4*(m-i+1));if(J<bJ){bJ=J;bn=m;memcpy(b,p,sizeof(A)*m);}}}
  memcpy(p,b,sizeof(A)*bn);*n=bn;if(J0<=bJ){*n=0;bJ=J0;}free(S);free(Q);return bJ;}
