"""White-studio MuJoCo rendering: arm on white with a soft floor shadow; paths drawn as crisp 2D lines with depth occlusion."""
import numpy as np, mujoco
from PIL import Image, ImageDraw, ImageFilter, ImageFont

BLUE, ORANGE, GREY, INK, TEAL = (36, 74, 196), (201, 84, 20), (150, 158, 172), (22, 24, 29), (0, 137, 123)

class Studio:
    def __init__(self, model, w, h, ss=2):
        self.m, self.w, self.h, self.ss = model, w, h, ss
        model.vis.global_.offwidth, model.vis.global_.offheight = w * ss, h * ss
        model.vis.quality.offsamples = 8
        model.vis.quality.shadowsize = 4096
        model.vis.map.znear = 0.01
        model.vis.headlight.ambient[:] = 0.34; model.vis.headlight.diffuse[:] = 0.28; model.vis.headlight.specular[:] = 0.05
        for i in range(model.nmat):
            n = model.material(i).name
            if "linkgray" in n: model.mat_rgba[i] = [0.90, 0.91, 0.93, 1]
            if "urblue" in n: model.mat_rgba[i] = [0.40, 0.62, 0.84, 1]
            if "jointgray" in n: model.mat_rgba[i] = [0.30, 0.32, 0.36, 1]
            if n.endswith("black"): model.mat_rgba[i] = [0.09, 0.10, 0.12, 1]
        self.d = mujoco.MjData(model)
        self.r = mujoco.Renderer(model, h * ss, w * ss, max_geom=2000)

    def _lights(self, scn):
        for pos, dr, dif, shadow in (((1.6, 2.2, 3.2), (-0.20, -0.30, -0.93), 0.62, True), ((-2.5, 1.0, 1.6), (0.8, -0.2, -0.5), 0.22, False)):
            L = scn.lights[scn.nlight]
            L.pos[:] = pos; L.dir[:] = np.array(dr) / np.linalg.norm(dr)
            L.ambient[:] = 0.0; L.diffuse[:] = dif; L.specular[:] = 0.25 * dif
            L.attenuation[:] = (1, 0, 0); L.cutoff = 60; L.exponent = 0
            L.headlight = 0; L.castshadow = int(shadow)
            if hasattr(L, "type"): L.type = mujoco.mjtLightType.mjLIGHT_DIRECTIONAL
            elif hasattr(L, "directional"): L.directional = 1
            if hasattr(L, "texid"): L.texid = -1
            scn.nlight += 1

    def _scene(self, cam, floor):
        s = self.r.scene
        self.r.update_scene(self.d, camera=cam)
        s.nlight = min(s.nlight, 1); self._lights(s)
        if floor:
            g = s.geoms[s.ngeom]
            mujoco.mjv_initGeom(g, mujoco.mjtGeom.mjGEOM_PLANE, np.array([14.0, 14.0, 0.01]), np.zeros(3), np.eye(3).ravel(), np.array([.9, .9, .9, 1], np.float32))
            g.specular = 0; g.reflectance = 0; s.ngeom += 1

    def project(self, P, cam):
        a, e = np.radians(cam.azimuth), np.radians(cam.elevation)
        fw = np.array([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)])
        rt = np.cross(fw, [0, 0, 1.0]); rt /= np.linalg.norm(rt); up = np.cross(rt, fw)
        pos = np.array(cam.lookat) - cam.distance * fw
        v = np.asarray(P, float) - pos
        z = v @ fw; H = self.h * self.ss; W = self.w * self.ss
        f = (H / 2) / np.tan(np.radians(self.m.vis.global_.fovy) / 2)
        return np.stack([W / 2 + f * (v @ rt) / z, H / 2 - f * (v @ up) / z, z], 1)

    def frame(self, q, cam, paths=(), dots=(), floor=True, shadow=0.30):
        """paths: (P (n,3), rgb, width px, alpha scalar or (n-1,) array, occlude bool)"""
        self.d.qpos[:] = q; mujoco.mj_forward(self.m, self.d)
        self._scene(cam, False); self.r.enable_depth_rendering(); dep = self.r.render().copy(); self.r.disable_depth_rendering()
        arm = dep < 8.0
        self._scene(cam, False); bare = self.r.render().astype(np.float32).copy()
        out = np.full_like(bare, 255.0)
        if floor:
            self._scene(cam, True); lit = self.r.render().astype(np.float32).mean(-1)
            flat = np.percentile(lit[~arm & (lit > 3)], 60)
            sky = np.asarray(Image.fromarray(((lit < 3) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(15))) > 0
            rows = np.arange(lit.shape[0])[:, None]; hz = np.max(np.where(sky & ~arm, rows, 0)) if (sky & ~arm).any() else 0
            f = np.where(arm | sky | (rows < hz + 12), 1.0, np.clip(lit / flat, 0, 1))
            dark = 1 - f
            dark = np.where(dark > 0.06, dark, 0)
            F = Image.fromarray((255 * (1 - shadow * np.clip(dark / 0.45, 0, 1))).astype(np.uint8)).filter(ImageFilter.GaussianBlur(5 * self.ss))
            k = 1 - np.asarray(F, np.float32) / 255
            out *= 1 - k[..., None] * np.array([1.0, 0.93, 0.80], np.float32)
        am = Image.fromarray((arm * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MinFilter(7))
        a = (np.asarray(am, np.float32) / 255)[..., None]
        out = out * (1 - a) + bare * a
        im = Image.fromarray(out.clip(0, 255).astype(np.uint8)).convert("RGBA")
        for P, rgb, w, al, occ in paths:
            if len(P) < 2: continue
            px = self.project(P, cam); lay = Image.new("RGBA", im.size, rgb + (0,)); dr = ImageDraw.Draw(lay)
            al = np.broadcast_to(np.asarray(al, float), (len(P) - 1,)); W = w * self.ss
            for k in range(len(P) - 1):
                if al[k] <= 0.004: continue
                x0, y0, z0 = px[k]; x1, y1, z1 = px[k + 1]
                if occ:
                    xi, yi = int(np.clip(x1, 0, dep.shape[1] - 1)), int(np.clip(y1, 0, dep.shape[0] - 1))
                    if dep[yi, xi] < z1 - 0.012: continue
                c = rgb + (int(255 * al[k]),)
                dr.line([(x0, y0), (x1, y1)], fill=c, width=int(round(W)))
                r = W / 2 - .5; dr.ellipse([x1 - r, y1 - r, x1 + r, y1 + r], fill=c)
            im = Image.alpha_composite(im, lay)
        for p, rgb, rad in dots:
            x, y, _ = self.project(np.asarray(p)[None], cam)[0]; lay = Image.new("RGBA", im.size, (0, 0, 0, 0)); dr = ImageDraw.Draw(lay)
            R = rad * self.ss; dr.ellipse([x - 1.5 * R, y - 1.5 * R, x + 1.5 * R, y + 1.5 * R], fill=(255, 255, 255, 235)); dr.ellipse([x - R, y - R, x + R, y + R], fill=rgb + (255,))
            im = Image.alpha_composite(im, lay)
        return im.convert("RGB").resize((self.w, self.h), Image.LANCZOS)

def camera(look, az, el, dist):
    c = mujoco.MjvCamera(); c.lookat[:] = look; c.azimuth, c.elevation, c.distance = az, el, dist
    return c
