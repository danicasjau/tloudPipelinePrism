import os
import hou
import argparse


class FastAssetView():
    def __init__(self, asset_path: str, output_dir: str, system, size, cam_distance=None, focal_length=None):
        self.asset_path = asset_path
        # Extraemos el nombre del asset del path para nombrar la carpeta de salida
        self.asset_name = os.path.basename(os.path.dirname(os.path.dirname(asset_path))) or "asset"
        self.output_dir = os.path.join(output_dir)
        
        # Crear la carpeta de salida si no existe
        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir)

        # El contexto nativo de Solaris en Houdini es /stage
        self.stage = hou.node("/stage") 
        self.cam_distance = cam_distance if cam_distance else 10.0
        self.focal_length = focal_length if focal_length else 10.0

        self.system = system
        self.size = size
        
        # Diccionario interno para guardar las referencias de las cámaras creadas
        self.cameras = {}

    def import_asset(self) -> hou.Node:
        sublayer = self.stage.createNode("sublayer", "asset_sublayer")
        sublayer.parm("filepath1").set(self.asset_path)
        sublayer.moveToGoodPosition()
        return sublayer

    def set_lights(self, input_node: hou.Node) -> hou.Node:
        skydome = self.stage.createNode("karmaskydomelight", "cielo_fisico")
        skydome.setInput(0, input_node)
        # skydome.parm("light_exposure").set(2.0)  # Ajuste de brillo base
        skydome.moveToGoodPosition()
        return skydome

    def create_cameras(self, input_node: hou.Node) -> hou.Node:
        d = self.cam_distance
        cam_configs = {
            "cam_top":     ([0,  d,  0], [-90,   0,   0]), # Top down
            "cam_bottom":  ([0, -d,  0], [ 90,   0,   0]), # Bottom up
            "cam_front":   ([0,  0,  d], [  0,   0,   0]), # Front (Mira hacia -Z)
            "cam_back":    ([0,  0, -d], [  0, 180,   0]), # Back (Mira hacia +Z)
            "cam_right":   ([d,  0,  0], [  0,  90,   0]), # Right (Mira hacia -X)
            "cam_left":    ([-d, 0,  0], [  0, -90,   0])  # Left (Mira hacia +X)
        }

        previous_node = input_node

        for name, (translation, rotation) in cam_configs.items():
            cam_node = self.stage.createNode("camera", name)
            cam_node.setInput(0, previous_node)
            
            # Configurar posición y orientación en el espacio 3D
            cam_node.parm("tx").set(translation[0])
            cam_node.parm("ty").set(translation[1])
            cam_node.parm("tz").set(translation[2])
            
            cam_node.parm("rx").set(rotation[0])
            cam_node.parm("ry").set(rotation[1])
            cam_node.parm("rz").set(rotation[2])
            
            cam_node.parm("focalLength").set(self.focal_length)
            cam_node.moveToGoodPosition()
            
            # Guardamos la referencia del nodo de la cámara
            self.cameras[name] = cam_node
            previous_node = cam_node

        previous_node.setDisplayFlag(True)
        return previous_node

    def build_setup(self):
        # 1. Limpiar nodos previos en /stage para evitar acumulaciones si se ejecuta dos veces
        for node in self.stage.children():
            node.destroy()

        # 2. Importar Asset (Sublayer)
        asset_node = self.import_asset()

        # 3. Crear Iluminación
        lights_node = self.set_lights(asset_node)

        # 4. Crear Cámaras en cadena
        last_cam_node = self.create_cameras(lights_node)

        # 5. Crear Karma Render Settings
        render_settings = self.stage.createNode("karmarendersettings", "karma_fast_props")
        render_settings.setInput(0, last_cam_node)
        
        # --- CONFIGURACIÓN PARA RENDER ULTRA RÁPIDO ---
        # 1. ALWAYS unlock the parameters first
        render_settings.parm("resolutionx").lock(False)
        render_settings.parm("resolutiony").lock(False)

        # 2. Modify resolutionx
        render_settings.parm("resolutionx").set(512)

        # 3. Clean and modify resolutiony
        render_settings.parm("resolutiony").setExpression("") 
        render_settings.parm("resolutiony").deleteAllKeyframes()
        render_settings.parm("resolutiony").set(512)

        # render_settings.parm("primarysamples").set(16)    
        # render_settings.parm("maxsecondarysamples").set(4)

        render_settings.parm("engine").set("xpu")
        render_settings.parm("denoiser").set("optix")
        render_settings.moveToGoodPosition()

        # 6. Crear el Nodo de Renderizador (USD Render ROP)
        usd_render = self.stage.createNode("usdrender_rop", "ejecutar_render")
        usd_render.setInput(0, render_settings)
        usd_render.parm("rendersettings").set(f"{render_settings.path()}/Render/rendersettings")
        usd_render.moveToGoodPosition()

        # 7. BUCLE DE AUTO-RENDER (Iterar por las 6 cámaras)
        print(f"[Karma] Iniciando lote de renders en: {self.output_dir}")
        
        for cam_name, cam_node in self.cameras.items():
            print(cam_node.name())
            camera_scene_path = f"/cameras/{cam_node.name()}"
            usd_render.parm("override_camera").set(camera_scene_path)
            
            # Definir la ruta de salida específica para esta vista
            output_png = os.path.join(self.output_dir, f"{self.asset_name}_{cam_name}.png")
            render_settings.parm("picture").set(output_png)
            
            print(f" -> Renderizando vista: {cam_name}...")

            usd_render.parm("execute").pressButton()
            
        print("[Karma] ¡Lote de renders completado con éxito!")


def parse_arguments():
    parser = argparse.ArgumentParser(
        description="Background Houdini Render Worker"
    )

    # Define arguments with types
    parser.add_argument("--system", type=str, default="xpu")
    parser.add_argument("--size", type=int, default=1024)
    parser.add_argument("--cam_distance", type=float, default=10.0)
    parser.add_argument("--focal_length", type=float, default=50.0)
    parser.add_argument("--asset_url", type=str, required=True)
    parser.add_argument("--output_root", type=str, required=True)

    return parser.parse_args()


def main():
    args = parse_arguments()

    # --- System Validation Logic ---
    allowed_systems = ["xpu", "cpu"]
    system = args.system.lower()

    if system not in allowed_systems:
        system = "xpu"

    # --- Unpack variables for your Houdini tasks ---
    size = args.size
    cam_distance = args.cam_distance
    focal_length = args.focal_length
    asset_url = args.asset_url
    output_root = args.output_root

    # asset_url = r"P:\VFX_Project_30\2LOUD\Spotlight\03_Production\Assets\ASSETS\INT\ASSETS\chair\Export\asset\master\chair_asset_master.usda"
    # output_root = r"C:\Users\daniel.casadevall\Desktop\autoHouRenderer\renderer"

    viewer = FastAssetView(str(asset_url), output_root, system.lower(), size, cam_distance, focal_length)
    viewer.build_setup()

if __name__ == "__main__":
    main()