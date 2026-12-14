"""V5. Check the deeper printed jaws on both sides and the unchanged blade, mm."""
from pathlib import Path
import numpy as np
from shapely.geometry import LineString
from shapely.ops import polygonize
from verify_geometry import read_stl,topology
from hashlib import sha256
def section(t,z):
    lines=[]
    for tri in t[(t[:,:,2].min(1)<z)&(t[:,:,2].max(1)>z)]:
        p=[]
        for a,b in zip(tri,np.roll(tri,1,axis=0)):
            if (a[2]<z)!=(b[2]<z):
                p.append(tuple(np.round((a+(b-a)*(z-a[2])/(b[2]-a[2]))[:2],5)))
        if len(set(p))==2:lines.append(LineString(p))
    polys=list(polygonize(lines))
    assert len(polys)==1 and polys[0].is_valid
    return polys[0]
from verify_geometry import project_floor
def ledge(poly,outer):
    values=[]
    for sx in [1,-1]:
        for sy in [1,-1]:
            xy=np.array(poly.exterior.coords)*[sx,sy]
            def at(y):
                return xy[(abs(xy[:,1]-y)<.00002)&(xy[:,0]>0),0]
            top=at(outer)
            # Extract the full height of the straight segment at X = 11.1.
            vertical=xy[(abs(xy[:,0]-11.1)<.00002)&(xy[:,1]>0),1]
            y0,y1=vertical.min(),vertical.max()
            np.testing.assert_allclose([top.min(),top.max(),y0,y1],[11.4,13.5,9.8,outer-.3],atol=.0001)
            def width(y):
                s=poly.intersection(LineString([(0,y*sy),(20*sx,y*sy)]))
                return max(abs(t) for t in s.bounds[::2])-11.1
            values.append([np.ptp(top),y1-y0,width(y1),width(y0)])
    assert np.max(np.ptp(values,axis=0))<.002
    return np.mean(values,axis=0)
if __name__=='__main__':
    source=Path('out/rg2_scraper_v5.stl')
    old=read_stl(Path('../rg2_scraper_v4_1/out/rg2_scraper_v4_1.stl'))
    new=read_stl(source)
    print('Compare V4.1 and V5, both pockets. All measurements use the exported STLs, millimeters.')
    for sign in [-1,1]:
        floor_diff=project_floor(old,9.8*sign).hausdorff_distance(project_floor(new,9.8*sign))
        print('Pocket floor difference at y=',9.8*sign,'mm:',floor_diff)
        np.testing.assert_allclose(floor_diff,.40,atol=.003)
    for z in [.03,1.39,6.999,8.01,13.01,19.99,21.5,24.1,26.0,27.5,30.99]:
        difference=section(old,z).hausdorff_distance(section(new,z))
        print('z=',z,'section deviation mm',difference)
        assert difference<.001
    for z in [45.13,46.01,50.28,54.01,58.4,62.01,62.77]:
        for i,(m,y) in enumerate([(new,11.8)]):
            vals=ledge(section(m,z),y)
            print('V5 z %.2f flat/straight/width at ledge start & root'%z,np.round(vals,4))
            np.testing.assert_allclose(vals,[2.1,1.7,3.3,3.9],atol=.002)
    print('Rotate CAD X to build Z, Y to -X, Z to -Y. Match prior print orientation without scaling.')
    R=np.array([[0,-1,0],[0,0,-1],[1,0,0]])
    assert np.linalg.det(R)==1
    raw=bytearray(source.read_bytes())
    dtype=np.dtype([('n','<f4',3),('v','<f4',(3,3)),('a','<u2')])
    m=np.frombuffer(raw,offset=84,dtype=dtype)
    m['n']=m['n']@R.T
    m['v']=new@R.T+[0,34.5,15]
    path=Path('print/rg2_scraper_v5.stl')
    path.write_bytes(raw)
    result=read_stl(path)
    np.testing.assert_allclose((result-[0,34.5,15])@R,new,atol=1e-5)
    np.testing.assert_allclose([result.min((0,1)),result.max((0,1))],[[-37.5,-34.5,0],[37.5,34.5,30]],atol=.001)
    print(topology(result))
    print(sha256(raw).hexdigest(),path)
    print('PASS checked geometry, dimensions, pose and all triangle coordinates. No strength simulation.')
