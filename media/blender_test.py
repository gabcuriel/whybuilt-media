"""One-frame Cycles test: the same scene as the browser renderer, to compare quality and time."""
import bpy,gzip,json,math,time,os
from mathutils import Matrix,Vector
D=json.load(gzip.open("media/scene.json.gz","rt"));S=D["s"];C=Matrix(((1,0,0,0),(0,0,-1,0),(0,1,0,0),(0,0,0,1)))
for o in list(bpy.data.objects):bpy.data.objects.remove(o)
sc=bpy.context.scene;K={1:(.88,.35),2:(.95,1.5),3:(.95,.6),6:(.5,.8),8:(.6,2.),9:(.5,1.2),10:(.35,.25),11:(.06,0),12:(.9,1.5),13:(.85,4.),14:(.95,.05)};mats={};cache={}
def mat(k,c,a):
    key=(k,tuple(round(x,2) for x in c),round(a,1))
    if key in mats:return mats[key]
    m=bpy.data.materials.new("m");m.use_nodes=True;n=m.node_tree;b=n.nodes["Principled BSDF"];b.inputs["Base Color"].default_value=(*c,1);mats[key]=m
    if k==5:b.inputs["Emission Color"].default_value=(*c,1);b.inputs["Emission Strength"].default_value=3;return m
    if k==4:
        b.inputs["Base Color"].default_value=(.012,.035,.035,1);b.inputs["Roughness"].default_value=.04;t=n.nodes.new("ShaderNodeTexNoise");t.inputs["Scale"].default_value=.7;t.inputs["Detail"].default_value=5;g=n.nodes.new("ShaderNodeTexCoord");u=n.nodes.new("ShaderNodeBump");u.inputs["Strength"].default_value=.35;u.inputs["Distance"].default_value=.25
        n.links.new(g.outputs["Object"],t.inputs["Vector"]);n.links.new(t.outputs[0],u.inputs["Height"]);n.links.new(u.outputs[0],b.inputs["Normal"]);return m
    r,s=K.get(k,(.6,1.));b.inputs["Roughness"].default_value=r
    if s:
        g=n.nodes.new("ShaderNodeNewGeometry");t=n.nodes.new("ShaderNodeTexNoise");t.inputs["Scale"].default_value=s;t.inputs["Detail"].default_value=8;x=n.nodes.new("ShaderNodeMix");x.data_type="RGBA";x.blend_type="MULTIPLY";x.inputs[0].default_value=.75;x.inputs[6].default_value=(*c,1);q=n.nodes.new("ShaderNodeValToRGB");q.color_ramp.elements[0].position=.3;q.color_ramp.elements[0].color=(.35,.33,.3,1);q.color_ramp.elements[1].position=.62;q.color_ramp.elements[1].color=(1.15,1.12,1.08,1)
        n.links.new(g.outputs["Position"],t.inputs["Vector"]);n.links.new(t.outputs[0],q.inputs[0]);n.links.new(q.outputs[0],x.inputs[7]);n.links.new(x.outputs[2],b.inputs["Base Color"])
        u=n.nodes.new("ShaderNodeBump");u.inputs["Strength"].default_value=.25;u.inputs["Distance"].default_value=.04;n.links.new(t.outputs[0],u.inputs["Height"]);n.links.new(u.outputs[0],b.inputs["Normal"])
    if k==6:
        w=n.nodes.new("ShaderNodeTexWave");w.inputs["Scale"].default_value=3.2;w.bands_direction="X";g2=n.nodes.new("ShaderNodeTexCoord");mp=n.nodes.new("ShaderNodeMapping");mp.inputs["Scale"].default_value=(12.2,1,1);n.links.new(g2.outputs["Object"],mp.inputs[0]);n.links.new(mp.outputs[0],w.inputs[0]);u.inputs["Strength"].default_value=.7;n.links.new(w.outputs[1],u.inputs["Height"])
    return m
def mesh(name,m):
    if (name,m.name) in cache:return cache[name,m.name]
    P=D["geo"][name];v=[P[i:i+3] for i in range(0,len(P),3)];e=bpy.data.meshes.new(name);e.from_pydata(v,[],[(i,i+1,i+2) for i in range(0,len(v),3)]);e.materials.append(m)
    if name not in("box","leaf","leafL"):
        import bmesh;b=bmesh.new();b.from_mesh(e);bmesh.ops.remove_doubles(b,verts=b.verts,dist=1e-4);bmesh.ops.recalc_face_normals(b,faces=b.faces);b.to_mesh(e);b.free();e.shade_smooth()
    cache[name,m.name]=e;return e
for G in("B","A"):
    for name,F in D[G].items():
        for i in range(0,len(F),24):
            f=F[i:i+24];M=Matrix([[f[c*4+r] for c in range(4)] for r in range(4)]);m=mat(int(f[20]+.5),f[16:19],f[19]);o=bpy.data.objects.new("o",mesh(name,m));o.matrix_world=C@M;sc.collection.objects.link(o)
w=bpy.data.worlds.new("w");sc.world=w;w.use_nodes=True;n=w.node_tree;k=n.nodes.new("ShaderNodeTexSky");sun=(C.to_3x3()@Vector(S["sun"])).normalized();k.sky_type="NISHITA";k.sun_elevation=math.asin(sun.z);k.sun_rotation=math.atan2(sun.x,sun.y);k.sun_intensity=.35;k.dust_density=1.6;n.links.new(k.outputs[0],n.nodes["Background"].inputs[0]);n.nodes["Background"].inputs[1].default_value=.16
c=bpy.data.cameras.new("c");co=bpy.data.objects.new("c",c);sc.collection.objects.link(co);sc.camera=co;e=C.to_3x3()@Vector(S["eye"]);t=C.to_3x3()@Vector(S["tgt"]);co.location=e;co.rotation_euler=(t-e).to_track_quat("-Z","Y").to_euler();c.sensor_fit="VERTICAL";c.angle=math.radians(S["fov"]);c.clip_end=9000;c.clip_start=.2
sc.render.engine="CYCLES";sc.cycles.device="CPU";sc.cycles.samples=48;sc.cycles.use_denoising=True;sc.cycles.max_bounces=5;sc.render.resolution_x=1080;sc.render.resolution_y=1920;sc.render.resolution_percentage=100;sc.view_settings.view_transform="AgX";sc.view_settings.look="AgX - Medium High Contrast"
sc.render.image_settings.file_format="JPEG";sc.render.image_settings.quality=93;sc.render.filepath=os.path.abspath("out/blender_test.jpg");z=time.time();bpy.ops.render.render(write_still=True);print("BLENDER_SECONDS",round(time.time()-z,1),"objects",len(bpy.data.objects),"cpus",os.cpu_count())
