"""Section at the axle axis, only for Blender."""
from build import OUT, block, combine, BRepAlgoAPI_Common, export
from verify import check_mesh, read, check_solid
for key in ('fork','clip'):
    part=combine(BRepAlgoAPI_Common,read(OUT/(key+'.step')),block(-40,-25,0,40,50,68))
    export(part,OUT/('cut'+key))
    check_mesh('cut'+key,check_solid(read(OUT/('cut'+key+'.step'))))
print('PASS centre cut for section view')
