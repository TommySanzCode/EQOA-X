"""Offline. Even camera is terrain alone, odd camera adds ground cover."""
import sys
import scene_disc as scene
import package
package.DIST=scene.DIST=scene.HERE.parent/'dist/playtests/Build-05'
points=[]
for eye in ([9900,59.35,14900],[25500,56.15,15460]):
    for on in (0,1):
        points.append(dict(file=f'{eye[0]}-{on}',world=0,eye=eye,direction=[1,-.28,.1]))
scene.compare(sys.argv[1],[],False,inspection=points,ground=package.DIST.parent/'Build-14b/EQOA/data')
