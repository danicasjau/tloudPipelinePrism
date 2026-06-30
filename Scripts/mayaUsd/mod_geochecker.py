import maya.cmds as cmds
import maya.mel as mel
import re

class ModelingChecker2LOUD:
    def __init__(self):
        self.window_name = "ModelingChecker2LOUDWin"
        
        # --- Color definition ---
        self.brand_color = [0.1, 0.5, 0.4] # Verde (Todo OK) 
        self.fail_red = [0.7, 0.2, 0.2]    # Rojo (Error) 
        self.warn_yellow = [0.8, 0.6, 0.1] # Amarillo 
        self.def_gray = [0.35, 0.35, 0.35] # Gris Neutro 

        if cmds.window(self.window_name, exists=True):
            cmds.deleteUI(self.window_name)
            
        self.window = cmds.window(self.window_name, title="2LOUD Modeling Checker", widthHeight=(450, 750), sizeable=True)
        self.main_layout = cmds.columnLayout(adjustableColumn=True, rowSpacing=5, columnOffset=['both', 10])
        
        # --- HEADER ---
        cmds.separator(height=5, style='none')
        cmds.text(label="2LOUD STUDIO | Modeling Checker", height=30, font="boldLabelFont")
        
        cmds.button(label="Execute CHECKER", command=self.run_diagnostic, height=45)
        cmds.separator(height=10, style='in')
        
        # --- Asset Checks ---
        cmds.text(label="ASSET ERRORS:", align='left', font="smallBoldLabelFont")
        self.btn_name = cmds.button(label="Naming: -", command=self.select_wrong_naming, bgc=self.def_gray)
        self.btn_freeze = cmds.button(label="transforms (T,R,S): -", command=self.select_wrong_freeze, bgc=self.def_gray)
        self.btn_pivot = cmds.button(label="Pivot Point (0,0,0): -", command=self.select_wrong_pivot, bgc=self.def_gray) # Nueva Detección
        self.btn_ngons = cmds.button(label="N-Gons Detected: -", command=self.select_ngons, bgc=self.def_gray)
        
        cmds.separator(height=10, style='in')

        # --- Scene Health ---
        cmds.text(label="SCENE HEALTH:", align='left', font="smallBoldLabelFont")
        self.btn_udims = cmds.button(label="Multi-UDIM: -", command="", bgc=self.def_gray)
        self.btn_multi_mat = cmds.button(label="Multi-Material: -", command=self.select_multi_material, bgc=self.def_gray)
        self.btn_history = cmds.button(label="with Historial: -", command=self.select_history, bgc=self.def_gray)
        self.btn_anim = cmds.button(label="with Animation: -", command=self.select_animated, bgc=self.def_gray)
        self.btn_mats = cmds.button(label="Extra Materials: -", command=self.list_extra_materials, bgc=self.def_gray)

        cmds.separator(height=15, style='double')
        
        # --- Log ---
        cmds.text(label="CHECKER LOG:", align='left', font="tinyBoldLabelFont")
        self.scroll_layout = cmds.scrollLayout(height=280, childResizable=True)
        self.results_column = cmds.columnLayout(adjustableColumn=True, rowSpacing=2)
        cmds.setParent(self.main_layout)
        
        cmds.text(label="Modeling Workflow | 2LOUD", align='center', font="smallPlainLabelFont", height=20)
        cmds.showWindow(self.window)

    def check_freeze(self, obj):
        t = cmds.getAttr(obj + ".translate")[0]
        r = cmds.getAttr(obj + ".rotate")[0]
        s = cmds.getAttr(obj + ".scale")[0]
        return any(abs(v) > 0.001 for v in t) or any(abs(v) > 0.001 for v in r) or any(abs(1.0 - v) > 0.001 for v in s)

    def check_pivot(self, obj):
        """Verifica si el Rotate Pivot está en 0,0,0."""
        piv = cmds.xform(obj, q=True, rp=True, ws=True)
        return any(abs(v) > 0.001 for v in piv)

    def check_udim_usage(self, obj):
        shapes = cmds.listRelatives(obj, s=True, type='mesh')
        if not shapes: return False
        u_coords = cmds.polyEditUV(shapes[0]+".map[*]", q=True, uValue=True)
        v_coords = cmds.polyEditUV(shapes[0]+".map[*]", q=True, vValue=True)
        if not u_coords: return False
        udims = set([1001 + int(u_coords[i]) + (int(v_coords[i]) * 10) for i in range(len(u_coords)) if u_coords[i] >= 0 and v_coords[i] >= 0])
        return len(udims) > 1

    def check_multi_material(self, obj):
        shapes = cmds.listRelatives(obj, s=True, type='mesh')
        if not shapes: return False
        se = cmds.listConnections(shapes[0], type='shadingEngine') or []
        return len(list(set(se))) > 1

    def run_diagnostic(self, *args):
        sel = cmds.ls(sl=True, l=True, type='transform')
        children = cmds.columnLayout(self.results_column, q=True, ca=True) or []
        for child in children: cmds.deleteUI(child)
        if not sel: return

        counts = {"name": 0, "freeze": 0, "pivot": 0, "ngons": 0, "history": 0, "anim": 0, "udims": 0, "multi_mat": 0}

        for obj in sel:
            short_name = obj.split('|')[-1].split(':')[-1]
            errs, warns = [], []
            
            if not re.match(r'^[a-z][a-zA-Z0-9]*_[A-Z](High|Low)?_MSH$', short_name): 
                errs.append("Name"); counts["name"] += 1
            
            if self.check_freeze(obj):
                errs.append("Xform"); counts["freeze"] += 1

            if self.check_pivot(obj):
                errs.append("Piv"); counts["pivot"] += 1

            if self.check_udim_usage(obj): warns.append("UDIM"); counts["udims"] += 1
            if self.check_multi_material(obj): warns.append("MultiMat"); counts["multi_mat"] += 1
            
            cmds.select(obj)
            ng = mel.eval('polyCleanupArgList 4 { "0","2","1","0","1","0","0","0","0","1e-05","0","1e-05","0","1e-05","0","1","0","0" };')
            if ng: errs.append("NGon"); counts["ngons"] += 1

            if len(cmds.listHistory(obj, interestLevel=2) or []) > 1: errs.append("Hist"); counts["history"] += 1
            if cmds.keyframe(obj, q=True, keyframeCount=True) > 0: errs.append("Anim"); counts["anim"] += 1

            row_bg = self.fail_red if errs else (self.warn_yellow if warns else self.brand_color)
            msg = ("FAIL: " + ", ".join(errs) if errs else "") + ((" | " if errs else "") + "WARN: " + ", ".join(warns) if warns else ("OK" if not errs else ""))
            
            cmds.rowLayout(numberOfColumns=2, columnWidth2=[200, 230], p=self.results_column, bgc=row_bg)
            cmds.text(label=" " + short_name, align='left', font="boldLabelFont")
            cmds.text(label=msg, align='right')
            cmds.setParent(self.results_column)

        # Update Buttons
        self.update_btn(self.btn_name, "Naming Errors", counts['name'])
        self.update_btn(self.btn_freeze, "Freeze Errors (T,R,S)", counts['freeze'])
        self.update_btn(self.btn_pivot, "Pivot Point (0,0,0)", counts['pivot'])
        self.update_btn(self.btn_ngons, "Assets con N-Gons", counts['ngons'])
        self.update_btn(self.btn_history, "History Assets", counts['history'])
        self.update_btn(self.btn_anim, "Anim Assets", counts['anim'])
        cmds.button(self.btn_udims, edit=True, label="Multi-UDIM: {}".format(counts['udims']), bgc=self.warn_yellow if counts['udims'] > 0 else self.brand_color)
        cmds.button(self.btn_multi_mat, edit=True, label="Multi-Material: {}".format(counts['multi_mat']), bgc=self.warn_yellow if counts['multi_mat'] > 0 else self.brand_color)
        
        extra_m = [m for m in cmds.ls(mat=True) if m not in ['lambert1', 'particleCloud1', 'shaderGlow1', 'standardSurface1', 'openPBR_shader1']]
        self.update_btn(self.btn_mats, "Extra Materials", len(extra_m))
        cmds.select(sel)

    def update_btn(self, btn, label, count):
        cmds.button(btn, edit=True, label="{}: {}".format(label, count), bgc=self.fail_red if count > 0 else self.brand_color)

    def select_wrong_freeze(self, *args):
        sel = [o for o in cmds.ls(sl=True) if self.check_freeze(o)]
        if sel: cmds.select(sel)

    def select_wrong_pivot(self, *args):
        sel = [o for o in cmds.ls(sl=True) if self.check_pivot(o)]
        if sel: cmds.select(sel)

    def select_history(self, *args):
        sel = [o for o in cmds.ls(sl=True) if len(cmds.listHistory(o, interestLevel=2) or []) > 1]
        if sel: cmds.select(sel)

    def select_animated(self, *args):
        sel = [o for o in cmds.ls(sl=True) if cmds.keyframe(o, q=True, keyframeCount=True) > 0]
        if sel: cmds.select(sel)

    def select_multi_material(self, *args):
        sel = [o for o in cmds.ls(sl=True) if self.check_multi_material(o)]
        if sel: cmds.select(sel)

    def list_extra_materials(self, *args):
        extra = [m for m in cmds.ls(mat=True) if m not in ['lambert1', 'particleCloud1', 'shaderGlow1', 'standardSurface1', 'openPBR_shader1']]
        if extra: cmds.confirmDialog(title='Extra Materials', message="\n".join(extra))

    def select_wrong_naming(self, *args):
        cmds.select([o for o in cmds.ls(sl=True) if not re.match(r'^[a-z][a-zA-Z0-9]*_[A-Z](High|Low)?_MSH$', o.split('|')[-1])])

    def select_ngons(self, *args):
        mel.eval('polyCleanupArgList 4 { "0","2","1","0","1","0","0","0","0","1e-05","0","1e-05","0","1e-05","0","1","0","0" };')

def run():
    mod = ModelingChecker2LOUD()