"""Create a two-component colour STEP. Check solid positions and vertical extraction."""
import argparse
import logging
import math
from pathlib import Path

from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.IFSelect import IFSelect_RetDone
from OCP.Quantity import Quantity_Color, Quantity_TOC_RGB
from OCP.STEPCAFControl import STEPCAFControl_Writer
from OCP.STEPControl import STEPControl_Reader, STEPControl_AsIs
from OCP.TCollection import TCollection_ExtendedString as Name
from OCP.TDataStd import TDataStd_Name
from OCP.TDocStd import TDocStd_Document
from OCP.TopAbs import TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.XCAFDoc import XCAFDoc_DocumentTool, XCAFDoc_ColorGen
from build_stand import CAD, SOURCE, TIP, HEIGHT, location


def check(valid, msg):
    if not valid:
        raise ValueError(msg)


def read(path, count):
    reader = STEPControl_Reader()
    check(reader.ReadFile(str(path)) == IFSelect_RetDone and reader.TransferRoots(), str(path))
    shape = reader.OneShape()
    check(BRepCheck_Analyzer(shape).IsValid(), 'Invalid STEP geometry')
    solids = []
    exp = TopExp_Explorer(shape, TopAbs_SOLID)
    while exp.More():
        solids.append(exp.Current())
        exp.Next()
    check(len(solids) == count, f'Unexpected number of solids in {path}')
    logging.info('%s: %d valid solids', path, len(solids))
    return solids


def properties(s):
    g = GProp_GProps()
    BRepGProp.VolumeProperties_s(s, g)
    return g.Mass(), g.CentreOfMass().Coord()


def components(dock, scraper, path):
    doc = TDocStd_Document(Name("MDTV-XCAF"))
    shapes = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    colors = XCAFDoc_DocumentTool.ColorTool_s(doc.Main())
    root = shapes.NewShape()
    TDataStd_Name.Set_s(root, Name("RG2 scraper dock v1"))
    for name, shape, z, rgb in [('Stand v1', dock, 0, (.88,.218,.021)),
                                ('RG2 scraper v1', scraper, TIP, (.034,.135,.182))]:
        label = shapes.AddShape(shape, False)
        TDataStd_Name.Set_s(label, Name(name))
        colors.SetColor(label, Quantity_Color(*rgb, Quantity_TOC_RGB), XCAFDoc_ColorGen)
        instance = shapes.AddComponent(root, label, location(z=z))
        TDataStd_Name.Set_s(instance, Name(name))
    shapes.UpdateAssemblies()
    writer = STEPCAFControl_Writer()
    check(writer.Transfer(doc, STEPControl_AsIs), 'Transfer failed')
    check(writer.Write(str(path)) == IFSelect_RetDone, 'Export failed')


def validate(opt):
    dock, = read(opt.out/'rg2_scraper_stand_v1.step', 1)
    scraper, = read(opt.source/'out/rg2_scraper_v1.step', 1)
    path = opt.out/'rg2_scraper_seated_v1.step'
    components(dock, scraper, path)
    parts = sorted(read(path, 2), key=lambda s: -properties(s)[0])
    for original, saved in zip([dock, scraper.Moved(location(z=TIP))], parts):
        v0, c0 = properties(original)
        v1, c1 = properties(saved)
        logging.info('volume=%.5f mm3 centroid=%s mm', v1, tuple(round(x,5) for x in c1))
        check(math.isclose(v0, v1, rel_tol=1e-6) and math.dist(c0,c1)<1e-5, 'STEP placement changed')
        check(math.hypot(*c1[:2]) < .001, 'Off-centre mass')
    dock, seated = parts
    def common(y, dz):
        op = BRepAlgoAPI_Common(dock, seated.Moved(location(y, dz)))
        check(op.IsDone(), 'Intersection failed')
        volume = abs(properties(op.Shape())[0])
        logging.info('dy=%+.3f lift=%+.3f overlap=%.8f mm3', y, dz, volume)
        return volume
    for dz in (0, .05, .25, .5, 1, 2, 4, 8, 12, 18, 24, HEIGHT-TIP, 30):
        check(common(0, dz)<1e-5, 'Nominal overlap')
    for sign in (-1, 1):
        check(common(sign*.59, 0)<1e-5, 'End clearance')
        check(common(sign*.7, 0)>.001, 'Expected end stop')
    check(common(0, -.2)>.001, 'Expected shoulder contact')
    logging.info('PASS nominal and offset checks; no dynamic or physical testing')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=SOURCE)
    parser.add_argument('--out', type=Path, default=CAD)
    opt = parser.parse_args()
    log = opt.out.parent / 'logs/assembly.log'
    log.parent.mkdir(exist_ok=True)
    logging.basicConfig(filename=log, level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
    logging.info('START %s tip %.2f mm', opt, TIP)
    try:
        validate(opt)
    except Exception:
        logging.exception('FAIL')
        raise
    finally:
        logging.info('END')
