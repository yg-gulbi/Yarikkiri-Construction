"""Validate a nominal upright stand, and export the seated assembly if available."""
from OCP.BRepBndLib import BRepBndLib
from OCP.Bnd import Bnd_Box
from OCP.TopAbs import TopAbs_FACE, TopAbs_SOLID
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.BRep import BRep_Builder
from OCP.TopoDS import TopoDS_Compound
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Writer
from OCP.IFSelect import IFSelect_RetDone
from build import (OUT, shift, BRepPrimAPI_MakeBox, gp_Pnt, combine,
                   BRepAlgoAPI_Common, TopExp_Explorer)
from stand import mount, loft
from verify import read, check_mesh, intersection, distance, volume, check_solid


def bounds(shape):
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape,box,False,False)
    return box.CornerMin().Coord()+box.CornerMax().Coord()


def horizontal_faces(shape,z):
    faces = TopExp_Explorer(shape,TopAbs_FACE)
    while faces.More():
        face = faces.Current()
        _,_,z0,_,_,z1 = bounds(face)
        if abs(z0-z)<1e-5 and abs(z1-z)<1e-5:
            yield face
        faces.Next()


def support(stand,part):
    sides = [0.,0.]
    bottom = list(horizontal_faces(part,33.5))
    for seat in horizontal_faces(stand,33.5):
        for face in bottom:
            contact = combine(BRepAlgoAPI_Common,seat,face)
            props = GProp_GProps()
            BRepGProp.SurfaceProperties_s(contact,props)
            if props.Mass()>1e-7:
                sides[int(props.CentreOfMass().Y()>0)] += props.Mass()
    print(f'Shoe support on Y-/Y+ at Z=33.5: {sides[0]:.6f} and {sides[1]:.6f} mm²')
    expected=11.4*(18.8-.65-13.5)
    assert max(abs(a-expected) for a in sides)<0.001


def static_check(name,bodies,half_x,half_y):
    """Uniform solid density, horizontal table and gravity only."""
    props = GProp_GProps()
    for part in bodies:
        one = GProp_GProps()
        BRepGProp.VolumeProperties_s(part,one,1e-9)
        props.Add(one)
    x,y,z = props.CentreOfMass().Coord()
    # A disk centred on the symmetry axis lies in the convex support hull.
    # This lower bound is conservative even away from either centreline.
    margin = min(half_x,half_y)-(x*x+y*y)**.5
    print(f"{name}: uniform solid COM mm ({x:.5f}, {y:.5f}, {z:.5f}), "
          f"projected support hull margin >= {margin:.4f} mm")
    assert margin>0
    if len(bodies)==4:
        # Rigid, friction-sufficient, no restraining action from the guides.
        # This is a geometric comparison only, not an allowable side force.
        print('Horizontal force at finger tip Z83, incipient rocking F/weight for pushes along X and Y respectively',
              (half_x-abs(x))/(83-33.5), (half_y-abs(y))/(83-33.5))


def dock(parts):
    compound = TopoDS_Compound()
    builder = BRep_Builder()
    builder.MakeCompound(compound)
    for part in parts:
        builder.Add(compound,part)
    writer = STEPControl_Writer()
    if writer.Transfer(compound,STEPControl_AsIs)!=IFSelect_RetDone or writer.Write(str(OUT/'docked.step'))!=IFSelect_RetDone:
        raise ValueError("failed exporting docked assembly")
    assembled = read(OUT/'docked.step')
    it = TopExp_Explorer(assembled,TopAbs_SOLID)
    count=0
    while it.More():
        check_solid(it.Current())
        count+=1
        it.Next()
    total=volume(assembled)
    delta=total-sum(map(volume,parts))
    print(f'docked.step: {count} valid solids; adaptive integration eps=1e-9 volume {total:.6f} mm³; delta {delta:.9f} mm³')
    assert count==5 and abs(delta)<0.01


def main():
    print('V6 D64x24 mm. One tool, table Z0, shoe seat Z33.5, centre at X0 Y0; CAD tool raised 8 mm.')
    stand=read(OUT/'stand.step')
    check_mesh("stand",check_solid(stand))
    static_check('Empty stand',[stand],36.5,27.5)
    print("Precise envelope:",bounds(stand))
    assert max(abs(a-b) for a,b in zip(bounds(stand),(-37,-28,0,37,28,42)))<1e-5
    for x in (-31,31):
        for y in (-22,22):
            assert intersection(stand,mount(x,y,2.25,-1,7))<1e-6
            assert intersection(stand,mount(x,y,4.2,3.7,3))<1e-6
    centre=BRepPrimAPI_MakeBox(gp_Pnt(-33.5,-13.5,5.01),67,27,110).Shape()
    assert intersection(stand,centre)<1e-6
    print('D4.5 through holes at (±31,±22), D8.4 counterbores depth 1.3 mm; 67 x 27 mm swept wheel prism unobstructed above Z=5.01')
    gauge=loft([(36.75,17.9,37.6,.65,0),(42,17.9,37.6,.65,0)])
    for dx,dy in ((1,0),(0,1)):
        for amount in (.39,.41):
            overlap=intersection(stand,shift(gauge,x=dx*amount,y=dy*amount))
            print(f'Nominal cheek gauge: offset {amount*dx},{amount*dy} -> overlap {overlap:.5f} mm³')
            assert (overlap<1e-6)==(amount<.4)
    for amount in (.28,.29):
        overlap=intersection(stand,shift(gauge,x=amount,y=amount))
        print(f'Nominal cheek gauge: XY diagonal offset {amount} each -> overlap {overlap:.7f} mm³')
        assert (overlap<1e-6)==(amount<.29)
    print('PASS stand and independent cheek gauge. Tool checks follow only when all four STEP files are present.')
    names=['fork','roller63','pin','clip']
    if not all((OUT/(key+'.step')).is_file() for key in names):
        print("Tool files pending, skipped assembly")
        return
    tool = [shift(read(OUT/(key+'.step')),z=8) for key in names]
    fork_box, wheel_box = bounds(tool[0]),bounds(tool[1])
    print('Seated D64 fork and roller bounding boxes:',fork_box,wheel_box)
    assert abs(fork_box[4]-fork_box[1]-37.6)<.001
    assert abs(wheel_box[4]-wheel_box[1]-24)<.001
    assert abs(wheel_box[3]-wheel_box[0]-64)<.001
    assert abs(fork_box[2]-33.5)<.001
    support(stand,tool[0])
    static_check('Tool on twin seats',tool,5.7,18.15)
    static_check('Docked stand on table',[stand]+tool,36.5,27.5)
    print('Wheel-to-base vertical gap',bounds(tool[1])[2]-5, 'mm, nominal pad tip Z83 minus stand Z42 = 41 mm')
    assert abs(bounds(tool[1])[2]-8)<1e-5
    gaps=[distance(stand,body) for body in tool]
    print('Seated stand distances fork/roller63/pin/key', [round(g,5) for g in gaps])
    assert gaps[0]<1e-6 and min(gaps[1:])>0
    for dz in (0,0.2,0.5,1,1.5,2,2.5,3,4,5,7,10,15,20,25,30,40):
        overlaps=[intersection(stand,shift(body,z=dz)) for body in tool]
        print(f'Lift {dz:5.1f} mm. Overlap mm³ fork/roller63/pin/key', [round(v,7) for v in overlaps])
        assert max(map(abs,overlaps))<1e-6
    dock([stand]+tool)
    print('PASS upright, centred, nominal contact + 17 sampled vertical positions. Physical seating, off-axis capture and robot motion untested.')


if __name__=='__main__':
    main()
