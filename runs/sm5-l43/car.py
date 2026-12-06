"""Photo-referenced SM5 L43 exterior. CAD units are millimetres."""
import math
import build123d as bd
from cad import model

PAINT = "#242833"
GLASS = "#242c38"
RUBBER = "#1a1b1e"
BLACK = "#191c21"
CHROME = "#b8c0c9"
SILVER = "#b8bec6"
LENS = "#8b99a9"


def part(shape, name, color):
    shape.label, shape.color = name, color
    return shape


def body_ring(s):
    y,w,b,shoulder,top = s
    side = [(0,top),(.47,top-4),(.76,top-16),(.91,shoulder+20),
            (.986,shoulder), (1,shoulder-61),(.99,shoulder-175),
            (.97,b+120),(.925,b+44),(.84,b+8),(.66,b)]
    points = [(x*w,y,z) for x,z in side]
    points += [(-x*w,y,z) for x,z in reversed(side[1:])]
    return bd.Wire.make_polygon(points)


def cabin_ring(s):
    y,w,z,x0,z0=s
    side=[(0,z),(.50*w,z-2),(.86*w,z-16),(w,z-32),
          (.55*w+.45*x0,.62*z+.38*z0-12),(x0,z0)]
    points=[(x,y,h) for x,h in side]
    points += [(-x,y,h) for x,h in reversed(side[1:])]
    return bd.Wire.make_polygon(points)


def loft(stations, ring):
    return bd.loft([bd.Face(ring(s)) for s in stations])


def cylinder_at(radius, length, center, along):
    plane = bd.Plane(origin=center, z_dir=along)
    return plane.location * bd.Cylinder(radius, length)


def panel_projector(shape):
    from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
    from OCP.gp import gp_Pnt, gp_Dir, gp_Lin
    tool = IntCurvesFace_ShapeIntersector()
    tool.Load(shape.wrapped, .001)

    def project(view, p, lift=3):
        a,b = p
        if view == 'front':
            start, direction = (a,-3100,b), (0,1,0)
        elif view == 'rear':
            start, direction = (a,3100,b), (0,-1,0)
        elif view == 'top':
            start, direction = (a,b,2200), (0,0,-1)
        else:
            sign = 1 if view == 'left' else -1
            start, direction = (sign*1330,a,b), (-sign,0,0)
        tool.Perform(gp_Lin(gp_Pnt(*start),gp_Dir(*direction)),0,2350)
        if not tool.NbPnt():
            if view != 'top' and b > 260:
                return project(view,(a,b-3),lift)
            raise ValueError(f"No {view} surface at {p}")
        distance = min(tool.WParameter(n) for n in range(1,tool.NbPnt()+1))-lift
        result=tuple(i+j*distance for i,j in zip(start,direction))
        if view == 'front' and abs(a)>530 and b>700:
            return (result[0],result[1],result[2]+.39*lift)
        return result
    return project


def mix(a,b,t):
    return tuple(x*(1-t)+y*t for x,y in zip(a,b))


def matrix_panels(project, view, upper, lower, name, color, lift=3):
    # A ruled grid follows the local curvature of the body under each piece of trim.
    faces=[]
    rows=[]
    stations=[]
    for a,b,c,d in zip(upper,upper[1:],lower,lower[1:]):
        count=max(1,math.ceil(max(math.dist(a,b),math.dist(c,d))/37))
        stations.extend((mix(a,b,k/count),mix(c,d,k/count)) for k in range(count))
    stations.append((upper[-1],lower[-1]))
    divisions=max(3,math.ceil(max(math.dist(a,b) for a,b in stations)/40))
    for a,b in stations:
        rows.append([project(view,mix(a,b,i/divisions),lift) for i in range(divisions+1)])
    for a,b in zip(rows,rows[1:]):
        for j in range(divisions):
            for p in [(a[j],b[j],a[j+1]),(a[j+1],b[j],b[j+1])]:
                faces.append(bd.Face(bd.Wire.make_polygon(p)))
    return part(bd.Compound(faces),name,color)


def band(project,view,upper,lower,name,color,lift=3):
    return matrix_panels(project,view,upper,lower,name,color,lift)


def line(project,view,points,name,color,width=4,lift=4):
    from math import hypot
    faces=[]
    sampled=[]
    for a,b in zip(points,points[1:]):
        count=max(1,math.ceil(math.dist(a,b)/29))
        sampled.extend(mix(a,b,i/count) for i in range(count))
    sampled.append(points[-1])
    for a,b in zip(sampled,sampled[1:]):
        dx,dy=b[0]-a[0],b[1]-a[1]
        n=hypot(dx,dy)
        offset=(-dy*width/n/2,dx*width/n/2)
        p=[project(view,(q[0]+s*offset[0],q[1]+s*offset[1]),lift) for q,s in [(a,1),(a,-1),(b,1),(b,-1)]]
        faces.extend(bd.Face(bd.Wire.make_polygon((p[i],p[j],p[k]))) for i,j,k in ((0,1,2),(2,1,3)))
    return part(bd.Compound(faces),name,color)


def grille(project):
    xs=[-542,-490,-400,-280,-145,0,145,280,400,490,542]
    ztop=[808,825,835,841,842,843,842,841,835,825,808]
    zbottom=[801,747,720,706,700,699,700,706,720,747,801]
    top=list(zip(xs,ztop))
    bottom=list(zip(xs,zbottom))
    items=[band(project,'front',top,bottom,'Upper grille | dark inset',BLACK,8)]
    for row,t,w in [(1,.09,24),(2,.48,13),(3,.86,10)]:
        lo=[mix(a,b,t+.02) for a,b in zip(top,bottom)]
        hi=[(x,z+min(w,(u-l)*.33)) for (x,z),u,l in zip(lo,ztop,zbottom)]
        items.append(band(project,'front',hi,lo,f'Upper grille | chrome rail {row}',CHROME,13))
    xs=[-570,-500,-390,-190,0,190,390,500,570]
    top=[(x,380+42*(1-(abs(x)/580)**2)) for x in xs]
    bottom=[(x,364-100*(1-(abs(x)/580)**2)) for x in xs]
    items.append(band(project,'front',top,bottom,'Lower grille | inlet',BLACK,7))
    for i,t in enumerate((.22,.48,.73)):
        a=[mix(x,y,t) for x,y in zip(top,bottom)]
        b=[(x,z-6) for x,z in a]
        items.append(band(project,'front',a,b,f'Lower intake louvre {i+1}',"#383b40",12))
    xs=[-235,-180,-80,0,80,180,235]
    items.append(band(project,'front',[(x,547) for x in xs],[(x,438) for x in xs],
                      'Front registration | blank inset',"#2a2d34",5))
    xs=[-790,-735,-620,-450,-255]
    for sign in (-1,1):
        items.append(line(project,'front',[(sign*x,505 if abs(x)<700 else 506+(abs(x)-700)*.15) for x in xs],
                          'Lower bumper highlight', '#363940',6,6))
    return items


def lights(project):
    items=[]
    for sign,suffix in [(1,'L'),(-1,'R')]:
        xs=[520,553,620,700,770,813,841]
        top=[806,834,848,864,869,866,850]
        low=[765,731,723,731,754,785,815]
        a=list(zip([sign*x for x in xs],top))
        b=list(zip([sign*x for x in xs],low))
        items.append(band(project,'front',a,b,'Headlamp glass '+suffix,LENS,15))
        items.append(line(project,'front',[mix(x,y,.86) for x,y in zip(a,b)],
                          'Headlamp lower reflector '+suffix,CHROME,8,21))
        for x,z,rx,rz,name in [(611,780,37,33,"Main projector"),(703,790,43,31,"High beam")]:
            items.extend(round_lamp(project,'front',sign*x,z,rx,rz,name+' '+suffix,23))
        items.extend(round_lamp(project,'front',sign*704,335,59,46,'Fog lamp '+suffix,15))
        a=[(sign*x,z) for x,z in [(383,822),(450,846),(595,862),(740,876),(852,861)]]
        b=[(sign*x,z) for x,z in [(383,814),(450,793),(595,781),(740,800),(852,839)]]
        items.append(band(project,'rear',a,b,'Rear lamp '+suffix,"#971f24",10))
        items.append(band(project,'rear',[mix(x,y,.45) for x,y in zip(a,b)],
                          [mix(x,y,.66) for x,y in zip(a,b)],'Rear lamp clear band '+suffix,"#b88680",15))
    return items


def round_lamp(project,view,x,z,rx,rz,name,lift):
    a,b,c=project(view,(x,z),lift)
    origin=(a,b,c)
    # Stack thin, front-facing elliptical bezels, with a recessed dark optical centre.
    def oval(factor,dy,label,color):
        plane=bd.Plane(origin=(a,b+dy,c),x_dir=(1,0,0),z_dir=(0,-1,0))
        return part(bd.extrude(plane*bd.Ellipse(rx*factor,rz*factor),amount=2),label,color)
    return [oval(1,0,name+' | bezel',CHROME),oval(.82,-2.2,name+' | lens',"#3f4a5a"),
            oval(.52,-4.4,name+' | optic',"#8996a6")]


def side_glass(project):
    items=[]
    a=[(-1080,1000),(-930,1150),(-660,1320),(-375,1412),(-50,1435),
       (290,1418),(588,1361),(855,1260),(1065,1125),(1190,997)]
    b=[(-1080,993),(-930,1015),(-660,1019),(-375,1022),(-50,1024),
       (290,1027),(588,1030),(855,1031),(1065,1030),(1190,992)]
    for view in ('left','right'):
        # Upper glass follows the moulding between the A- and C-pillars.
        items.append(band(project,view,a,b,'Side glass '+view,GLASS,6))
        items.append(line(project,view,b,'Chrome belt '+view,CHROME,11,13))
        items.append(line(project,view,a,'Upper glass surround '+view,"#555c66",9,12))
        for n,y in enumerate((97,905)):
            top=1420 if n==0 else 1222
            items.append(line(project,view,[(y,1007),(y-30,top)],'Black pillar '+view+str(n),BLACK,36 if n==0 else 19,16))
        for i,points in enumerate([
            [(-1030,971),(-1038,873),(-1044,725),(-1025,555),(-980,343),(-900,272)],
            [(101,981),(117,812),(145,619),(145,404),(127,270)],
            [(1185,984),(1145,880),(1100,789),(1022,735),(993,597),(928,435),(850,278)],
            [(-900,272),(-450,261),(127,270),(487,267),(850,278)],
        ]):
            items.append(line(project,view,points,'Shutline '+view+str(i),"#101219",3.5,1.5))
        for y in (-170,765):
            items.append(line(project,view,[(y-70,902),(y+54,908)],'Body-colored handle '+view,"#575d67",20,8))
    return items


def screen_glass(project):
    items=[]
    for name, top, low in [
      ('Windscreen', [(-630,-595),(-550,-655),(-330,-685),(0,-692),(330,-685),(550,-655),(630,-595)],
       [(-723,-992),(-595,-1112),(-330,-1175),(0,-1190),(330,-1175),(595,-1112),(723,-992)]),
      ('Rear glass',[(-604,691),(-510,741),(-280,792),(0,807),(280,792),(510,741),(604,691)],
       [(-714,1126),(-587,1295),(-315,1380),(0,1410),(315,1380),(587,1295),(714,1126)]),
    ]:
        items.append(band(project,'top',top,low,name,GLASS,10))
    return items


def wheel(y,side):
    x=side*782
    y_axis=(side,0,0)
    center=(x,y,320)
    tire=cylinder_at(320,214,center,y_axis) - cylinder_at(205,225,center,y_axis)
    tire=tire.fillet(25,[edge for edge in tire.edges() if edge.length>1900])
    items=[part(tire,'Tyre',RUBBER)]
    outer=x+side*96
    def disk(radius,depth,shift,name,color):
        return part(cylinder_at(radius,depth,(outer+side*shift,y,320),y_axis),name,color)
    items.append(disk(204,34,-4,'Alloy barrel',SILVER)-cylinder_at(174,45,(outer,y,320),y_axis))
    items[-1]=part(items[-1],'Alloy rim',SILVER)
    items.append(disk(173,14,-20,'Brake disc',"#40444c"))
    items.append(disk(54,26,5,'Hub',SILVER))
    wheel_plane=bd.Plane(origin=(outer+side*1,y,320),x_dir=(0,1,0),z_dir=y_axis)
    for i in range(5):
        a=math.radians(i*72+14)
        profile=[(43,-20),(78,-22),(177,-28),(189,-11),(185,21),(163,30),(86,22),(43,18)]
        coords=[(r*math.cos(a)-t*math.sin(a),r*math.sin(a)+t*math.cos(a)) for r,t in profile]
        face=bd.Face(bd.Wire.make_polygon([(u,v,0) for u,v in coords]))
        spoke=bd.extrude(wheel_plane.location*face,amount=18,dir=y_axis)
        items.append(part(spoke,'Alloy spoke',SILVER))
    return bd.Compound(children=items,label=f'Wheel {y} {side}')


@model
def sm5():
    shell=loft([
        (-2447,561,259,704,821),(-2427,681,220,753,851),(-2340,790,209,802,892),
        (-2190,880,217,826,925),(-1900,908,223,854,948),(-1510,915,206,866,978),
        (-1110,910,209,895,1005),(-630,899,199,907,1015),(0,897,196,919,1018),
        (630,904,202,933,1026),(1125,915,217,937,1023),(1530,912,225,936,1004),
        (1890,892,237,936,982),(2240,828,251,910,966),(2395,738,276,870,944),
        (2448,590,318,819,902),
    ],body_ring)
    cabin=loft([
        (-1210,651,1019,700,964),(-1004,654,1135,736,977),(-720,633,1334,770,977),
      (-380,642,1463,775,978),(-90,647,1490,779,981),(250,648,1480,780,983),
      (580,647,1435,786,989),(895,644,1343,789,993),(1135,644,1207,785,994),
      (1370,635,1090,765,990),(1510,589,1024,718,969),
    ],cabin_ring)
    combined=shell+cabin
    for y in (-1490,1270):
        for side in (-1,1):
            combined=combined-cylinder_at(349,450,(side*843,y,320),(1,0,0))
    body=part(combined,'Body | obsidian paint',PAINT)
    project=panel_projector(body)
    items=[body]
    items+=grille(project)+lights(project)+side_glass(project)+screen_glass(project)
    for side in (-1,1):
        support=cylinder_at(22,164,(side*836,-921,1032),(side,0,.27))
        mirror=bd.Pos(side*958,-897,1076)*bd.Sphere(1).transform_geometry(bd.Matrix([[118,0,0,0],[0,83,0,0],[0,0,56,0]]))
        items += [part(support,'Mirror mount',BLACK),part(mirror,'Painted side mirror',PAINT)]
        for y in (-1490,1270):
            items.append(wheel(y,side))
    return bd.Compound(children=items,label='2010 SM5 L43 | Exterior')


if __name__ == '__main__':
    sm5()
