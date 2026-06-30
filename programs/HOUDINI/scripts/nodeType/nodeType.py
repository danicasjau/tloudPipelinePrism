import hou

def run(nodes=None):
    if nodes is None:
        nodes = hou.selectedNodes()

    if not nodes:
        hou.ui.displayMessage("No nodes selected")
        return

    for node in nodes:
        node_type = node.type().name()
        node_name = node.name()
        print(f"Node Name: {node_name}  Node Type: {node_type}")