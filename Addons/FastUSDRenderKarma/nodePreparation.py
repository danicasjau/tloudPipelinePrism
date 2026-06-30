import os
import math
import hou
import argparse


class FastAssetView():
    # Houdini's default horizontal aperture in mm (matches the "camera" LOP default).
    # Used for every FOV / fit-distance calculation.
    APERTURE_MM = 41.4214

    def __init__(self, asset_path: str, output_dir: str, system: str,
                 size: int, cam_distance: float = None, focal_length: float = None):
        self.asset_path   = asset_path
        self.asset_name   = (
            os.path.basename(os.path.dirname(os.path.dirname(asset_path)))
            or "asset"
        )
        self.output_dir   = output_dir
        os.makedirs(self.output_dir, exist_ok=True)

        self.stage        = hou.node("/stage")
        self.cam_distance = cam_distance  if cam_distance  else 10.0
        self.focal_length = focal_length  if focal_length  else 50.0
        self.system       = system
        self.size         = size

        # name → hou.Node, populated by create_cameras()
        self.cameras: dict = {}

    # ------------------------------------------------------------------
    # 1. Asset import
    # ------------------------------------------------------------------
    def import_asset(self) -> hou.Node:
        sublayer = self.stage.createNode("sublayer", "asset_sublayer")
        sublayer.parm("filepath1").set(self.asset_path)
        sublayer.moveToGoodPosition()
        return sublayer

    # ------------------------------------------------------------------
    # 2. Lighting
    # ------------------------------------------------------------------
    def set_lights(self, input_node: hou.Node) -> hou.Node:
        skydome = self.stage.createNode("karmaskydomelight", "cielo_fisico")
        skydome.setInput(0, input_node)
        skydome.moveToGoodPosition()
        return skydome

    # ------------------------------------------------------------------
    # 3. Bounding-box helper
    # ------------------------------------------------------------------
    def get_asset_bounds(self, sublayer_node: hou.Node):
        """
        Return (centroid, size) as plain (x,y,z) tuples by computing the
        world-space axis-aligned bounding box of every UsdGeom.Boundable
        prim in the loaded stage.

        Falls back to a sphere of radius cam_distance/2 at the origin
        if USD traversal fails for any reason.
        """
        try:
            from pxr import Usd, UsdGeom, Gf

            usd_stage = sublayer_node.stage()
            if usd_stage is None:
                raise RuntimeError("sublayer_node.stage() returned None")

            # Include default, proxy and render purposes so nothing is missed.
            bbox_cache = UsdGeom.BBoxCache(
                Usd.TimeCode.Default(),
                ["default", "proxy", "render"],
            )

            combined = Gf.Range3d()
            for prim in usd_stage.Traverse():
                if UsdGeom.Boundable(prim):
                    world_bbox = bbox_cache.ComputeWorldBound(prim)
                    aligned    = world_bbox.ComputeAlignedRange()
                    if not aligned.IsEmpty():
                        combined.UnionWith(aligned)

            if combined.IsEmpty():
                raise RuntimeError("No boundable prims found – bounding box is empty.")

            mn, mx   = combined.GetMin(), combined.GetMax()
            centroid = tuple((mn[i] + mx[i]) * 0.5  for i in range(3))
            size     = tuple( mx[i] - mn[i]          for i in range(3))

            print(f"[BBox] Centroid : {centroid}")
            print(f"[BBox] Size     : {size}")
            return centroid, size

        except Exception as exc:
            fb = self.cam_distance * 0.5
            print(f"[BBox] WARNING – falling back to defaults ({fb:.2f} m cube): {exc}")
            return (0.0, 0.0, 0.0), (fb, fb, fb)

    # ------------------------------------------------------------------
    # 4. Camera-fit distance
    # ------------------------------------------------------------------
    def compute_fit_distance(self,
                             visible_w: float,
                             visible_h: float,
                             depth_half: float,
                             padding: float = 1.15) -> float:
        """
        Stand-off distance so that a rectangle of (visible_w × visible_h)
        fills the frame as tightly as possible (minus `padding` headroom).

            d = (half_side * padding) / tan(fov / 2)   for both axes,
            result = max(d_w, d_h) + depth_half

        Uses self.focal_length and APERTURE_MM.
        For a square render (self.size × self.size) the horizontal and
        vertical FOVs are identical; extend the formula if you add non-square
        support by separating aperture_h and aperture_v.
        """
        fov      = 2.0 * math.atan(self.APERTURE_MM / (2.0 * self.focal_length))
        tan_half = math.tan(fov * 0.5)

        d_w = (visible_w * 0.5 * padding) / tan_half
        d_h = (visible_h * 0.5 * padding) / tan_half

        return max(d_w, d_h) + depth_half

    # ------------------------------------------------------------------
    # 5. Camera creation
    # ------------------------------------------------------------------
    def create_cameras(self,
                       input_node: hou.Node,
                       centroid: tuple,
                       bbox_size: tuple) -> hou.Node:
        """
        Create six orthographic-view cameras, each:
          • placed at centroid ± auto-fitted distance along its axis
          • rotated to look directly at the centroid
          • guaranteed to frame the full bounding box
        """
        cx, cy, cz = centroid
        sx, sy, sz = bbox_size   # width (X), height (Y), depth (Z)

        # Each camera "sees" two bbox dimensions, and must clear half the third.
        #
        #  View      Camera axis   Visible face   Depth half
        #  top/bot      ±Y            X × Z          sy/2
        #  front/back   ±Z            X × Y          sz/2
        #  right/left   ±X            Z × Y          sx/2
        d_y = self.compute_fit_distance(sx, sz, sy * 0.5)   # top & bottom
        d_z = self.compute_fit_distance(sx, sy, sz * 0.5)   # front & back
        d_x = self.compute_fit_distance(sz, sy, sx * 0.5)   # right & left

        print(f"[Cam] fit distances  →  d_x={d_x:.3f}  d_y={d_y:.3f}  d_z={d_z:.3f}")

        # translation, euler rotation (rx, ry, rz) in degrees
        # Houdini camera default orientation: looks along its own –Z axis.
        cam_configs = {
            #  name            translation              rotation
            "cam_top":    ([cx,       cy + d_y,  cz      ], [-90,   0, 0]),
            "cam_bottom": ([cx,       cy - d_y,  cz      ], [ 90,   0, 0]),
            "cam_front":  ([cx,       cy,        cz + d_z], [  0,   0, 0]),
            "cam_back":   ([cx,       cy,        cz - d_z], [  0, 180, 0]),
            "cam_right":  ([cx + d_x, cy,        cz      ], [  0,  90, 0]),
            "cam_left":   ([cx - d_x, cy,        cz      ], [  0, -90, 0]),
        }

        previous_node = input_node
        for name, (t, r) in cam_configs.items():
            cam = self.stage.createNode("camera", name)
            cam.setInput(0, previous_node)

            cam.parm("tx").set(t[0]);  cam.parm("rx").set(r[0])
            cam.parm("ty").set(t[1]);  cam.parm("ry").set(r[1])
            cam.parm("tz").set(t[2]);  cam.parm("rz").set(r[2])

            cam.parm("focalLength").set(self.focal_length)
            cam.moveToGoodPosition()

            self.cameras[name] = cam
            previous_node = cam

        previous_node.setDisplayFlag(True)
        return previous_node

    # ------------------------------------------------------------------
    # 6. Main build + render loop
    # ------------------------------------------------------------------
    def build_setup(self):
        # Clear any previous nodes in /stage
        for node in self.stage.children():
            node.destroy()

        # ── Import ──────────────────────────────────────────────────────
        asset_node = self.import_asset()

        # Force a cook so the USD stage is ready for bounding-box queries
        asset_node.cook(force=True)

        # ── Bounding box → centroid + size ──────────────────────────────
        centroid, bbox_size = self.get_asset_bounds(asset_node)

        # ── Lights ──────────────────────────────────────────────────────
        lights_node = self.set_lights(asset_node)

        # ── Cameras (fitted to bbox) ────────────────────────────────────
        last_cam_node = self.create_cameras(lights_node, centroid, bbox_size)

        # ── Render settings ─────────────────────────────────────────────
        rs = self.stage.createNode("karmarendersettings", "karma_fast_props")
        rs.setInput(0, last_cam_node)

        # Unlock before writing (Karma sometimes locks these)
        for parm_name in ("resolutionx", "resolutiony"):
            p = rs.parm(parm_name)
            p.lock(False)

        rs.parm("resolutionx").set(self.size)
        rs.parm("resolutiony").setExpression("")
        rs.parm("resolutiony").deleteAllKeyframes()
        rs.parm("resolutiony").set(self.size)

        rs.parm("engine").set(self.system)   # "xpu" or "cpu"
        rs.parm("denoiser").set("optix")
        rs.moveToGoodPosition()

        # ── USD Render ROP ───────────────────────────────────────────────
        usd_render = self.stage.createNode("usdrender_rop", "ejecutar_render")
        usd_render.setInput(0, rs)
        usd_render.parm("rendersettings").set(
            f"{rs.path()}/Render/rendersettings"
        )
        usd_render.moveToGoodPosition()

        # ── Render loop ──────────────────────────────────────────────────
        print(f"\n[Karma] Output dir : {self.output_dir}")
        print(f"[Karma] Resolution : {self.size} × {self.size}")
        print(f"[Karma] Engine     : {self.system}\n")

        for cam_name, cam_node in self.cameras.items():
            cam_scene_path = f"/cameras/{cam_node.name()}"
            usd_render.parm("override_camera").set(cam_scene_path)

            out_png = os.path.join(
                self.output_dir, f"{self.asset_name}_{cam_name}.png"
            )
            rs.parm("picture").set(out_png)

            print(f" → {cam_name:<14}  camera: {cam_scene_path}")
            usd_render.parm("execute").pressButton()

        print("\n[Karma] Batch complete.\n")


# ──────────────────────────────────────────────────────────────────────────────
# CLI entry point
# ──────────────────────────────────────────────────────────────────────────────
def parse_arguments():
    p = argparse.ArgumentParser(description="Background Houdini Render Worker")
    p.add_argument("--system",       type=str,   default="xpu")
    p.add_argument("--size",         type=int,   default=1024)
    p.add_argument("--cam_distance", type=float, default=10.0,
                   help="Fallback distance if USD bbox query fails.")
    p.add_argument("--focal_length", type=float, default=50.0,
                   help="Camera focal length in mm (affects FOV and fit distance).")
    p.add_argument("--asset_url",    type=str,   required=True)
    p.add_argument("--output_root",  type=str,   required=True)
    return p.parse_args()


def main():
    args = parse_arguments()

    system = args.system.lower()
    if system not in ("xpu", "cpu"):
        print(f"[Warning] Unknown system '{system}', defaulting to 'xpu'.")
        system = "xpu"

    viewer = FastAssetView(
        asset_path   = args.asset_url,
        output_dir   = args.output_root,
        system       = system,
        size         = args.size,
        cam_distance = args.cam_distance,
        focal_length = args.focal_length,
    )
    viewer.build_setup()


if __name__ == "__main__":
    main()