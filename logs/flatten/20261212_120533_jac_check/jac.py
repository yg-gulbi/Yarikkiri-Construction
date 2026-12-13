import numpy as np,csv,statistics as st,sys
def rpy(r,p,y):
    cr,sr,cp,sp,cy,sy=np.cos(r),np.sin(r),np.cos(p),np.sin(p),np.cos(y),np.sin(y)
    return np.array([[cy,-sy,0],[sy,cy,0],[0,0,1]])@np.array([[cp,0,sp],[0,1,0],[-sp,0,cp]])@np.array([[1,0,0],[0,cr,-sr],[0,sr,cr]])
J=[((0,0,0.1345),(0,0,0)),((0,0.0062,0),(0,-1.571,-1.571)),((0.411,0,0),(0,0,1.571)),((0,-0.368,0),(1.571,0,0)),((0,0,0),(-1.571,0,0)),((0,-0.121,0),(1.571,0,0))]
def wrench(q,tau,tcp=0.4535):
    T=np.eye(4);ax=[];og=[]
    for (xyz,r),qi in zip(J,np.radians(q)):
        A=np.eye(4);A[:3,:3]=rpy(*r);A[:3,3]=xyz;T=T@A
        og.append(T[:3,3].copy());ax.append(T[:3,2].copy())
        R=np.eye(4);R[:3,:3]=rpy(0,0,qi);T=T@R
    p=T[:3,:3]@np.array([0,0,tcp])+T[:3,3]
    Jm=np.zeros((6,6))
    for i in range(6): Jm[:3,i]=np.cross(ax[i],p-og[i]); Jm[3:,i]=ax[i]
    return np.linalg.solve(Jm.T,np.array(tau))
def load(d,pre):
    rows=[x for x in csv.DictReader(open(d+'/samples.csv')) if x.get(pre+'1' if pre=='q' else 'tcp_x')]
    return rows
