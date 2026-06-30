import hou

sel = hou.selectedNodes()

if not sel:
    hou.ui.displayMessage("Please select a node.")
    raise hou.Error("No node selected")

node = sel[0]

print(f"\nParameters for node: {node.path()}\n" + "-" * 40)

for parm in node.parms():
    name = parm.name()
    label = parm.description()
    value = parm.eval()
    parm_type = parm.parmTemplate().type()

    print(f"{name} | {label} | {parm_type} | {value}")
