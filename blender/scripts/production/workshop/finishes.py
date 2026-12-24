"""Opaque substrate → colored print → metallic coverage → spot clearcoat, one Surface output."""
from pathlib import Path
import runpy


# Reuse the neighboring module without changing sys.path, global defaults or existing groups.
_ink = runpy.run_path(str(Path(__file__).with_name('ink.py')))
_node, _unit = _ink['_node'], _ink['_unit']
FAMILY_ID = 'si-opaque-finishes-1'


def parameters(*, metal_mask, coat_mask, metal_color=(.83, .48, .13), metal_roughness=.25,
               coat_weight=1., coat_roughness=.12, metal_enabled=True, coat_enabled=True, **kwargs):
    """Validate artwork and UV with the plain ink contract; masks use Alpha only."""
    values = _ink['parameters'](**kwargs)
    for name, image in [('metal_mask', metal_mask), ('coat_mask', coat_mask)]:
        if (image is None or image.source != 'FILE' or image.depth not in (32, 64, 128)
                or image.alpha_mode not in ('STRAIGHT', 'PREMUL') or min(image.size) <= 0):
            raise ValueError(f'{name}: expected a resolved RGBA file with coverage in Alpha')
    if not isinstance(metal_color, (list, tuple)) or len(metal_color) != 3:
        raise ValueError('metal_color must be three scene-linear channels')
    if type(metal_enabled) is not bool or type(coat_enabled) is not bool:
        raise ValueError('metal_enabled and coat_enabled must be booleans')
    return {**values, 'Metal On': float(metal_enabled),
            'Metal Color': (*(_unit(v, 'metal_color') for v in metal_color), 1.),
            'Metal Roughness': _unit(metal_roughness, 'metal_roughness'),
            'Coat On': float(coat_enabled), 'Coat Weight': _unit(coat_weight, 'coat_weight'),
            'Coat Roughness': _unit(coat_roughness, 'coat_roughness')}


def _layer(tree):
    # The baseline graph was created privately in new_family, never mutate a live ink family.
    for name, value in [('Metal On', 1.), ('Metal Alpha', 0.), ('Metal Color', (.83, .48, .13, 1.)),
                        ('Metal Roughness', .25), ('Coat On', 1.), ('Coat Alpha', 0.),
                        ('Coat Weight', 1.), ('Coat Roughness', .12)]:
        kind = 'NodeSocketColor' if isinstance(value, tuple) else 'NodeSocketFloat'
        sock = tree.interface.new_socket(name=name, in_out='INPUT', socket_type=kind)
        sock.default_value = value
        if kind == 'NodeSocketFloat':
            sock.min_value, sock.max_value = 0., 1.
        for group in tree.nodes:
            if group.type == 'GROUP_INPUT':
                group.outputs[name].hide = True

    def controls(label, x, y, *names):
        node = _node(tree, 'NodeGroupInput', label, x, y)
        for output in node.outputs:
            if output.name not in names:
                output.hide = True
        return node.outputs

    link = tree.links.new

    def product(name, x, y, a, b):
        node = _node(tree, 'ShaderNodeMath', name, x, y)
        node.operation = 'MULTIPLY'
        node.use_clamp = True
        link(a, node.inputs[0])
        link(b, node.inputs[1])
        return node.outputs[0]

    shader = tree.nodes['Opaque dielectric']
    shader.name = shader.label = 'Opaque multilayer'
    shader.location = (1040, 630)
    tree.nodes['Surface'].location = (1390, 630)
    metal = controls('Metal coverage', 195, 990, 'Metal On', 'Metal Alpha')
    mask = product('Foil coverage', 440, 990, metal['Metal On'], metal['Metal Alpha'])
    link(mask, shader.inputs['Metallic'])
    finish = controls('Foil response', 210, 515, 'Metal Color', 'Metal Roughness')
    for socket, setting, kind, y, a, b, out in (
            ('Base Color', 'Metal Color', 'RGBA', 690, 6, 7, 2),
            ('Roughness', 'Metal Roughness', 'FLOAT', 330, 2, 3, 0)):
        target = shader.inputs[socket]
        lower = target.links[0].from_socket
        mix = _node(tree, 'ShaderNodeMix', setting + ' over ink', 685, y)
        mix.data_type = kind
        link(mask, mix.inputs[0])
        link(lower, mix.inputs[a])
        link(finish[setting], mix.inputs[b])
        link(mix.outputs[out], target)
    clear = controls('Spot varnish', 180, -155, 'Coat On', 'Coat Alpha', 'Coat Weight', 'Coat Roughness')
    coverage = product('Varnish coverage', 425, -110, clear['Coat On'], clear['Coat Alpha'])
    weight = product('Varnish weight', 685, -110, coverage, clear['Coat Weight'])
    link(weight, shader.inputs['Coat Weight'])
    link(clear['Coat Roughness'], shader.inputs['Coat Roughness'])
    link(shader.inputs['Normal'].links[0].from_socket, shader.inputs['Coat Normal'])


def new_family(name):
    """Create once per finish recipe, passing the returned reference to each variant."""
    import bpy
    group = _ink['new_family'](name)
    try:
        _layer(group)
        group['si_family'] = FAMILY_ID
        return group
    except Exception:
        bpy.data.node_groups.remove(group)
        raise


def new_material(name, family, **kwargs):
    """Make an unassigned material with independent images and instance controls. No scene or file IO."""
    import bpy
    materials = bpy.data.materials
    _ink['_check_name'](materials, name)
    if family is None or family.get('si_family') != FAMILY_ID or family.bl_idname != 'ShaderNodeTree':
        raise ValueError('expected a finishes family')
    values = parameters(**kwargs)
    mat = materials.new(name)
    try:
        if not mat.use_nodes:
            mat.use_nodes = True
        tree = mat.node_tree
        tree.nodes.clear()  # the new material only
        uv = _node(tree, 'ShaderNodeUVMap', '01 | Registration', -825, 70)
        uv.uv_map = kwargs['uv']
        shader = _node(tree, 'ShaderNodeGroup', '05 | Finishes', -95, 425, 285)
        shader.node_tree = family
        for key, value in values.items():
            shader.inputs[key].default_value = value
        mat.diffuse_color = values['Base Color']
        link = tree.links.new
        for label, field, channel, y in [('02 | Artwork', 'image', 'Ink Alpha', 540),
                                          ('03 | Metal mask', 'metal_mask', 'Metal Alpha', 100),
                                          ('04 | Coat mask', 'coat_mask', 'Coat Alpha', -340)]:
            node = _node(tree, 'ShaderNodeTexImage', label, -510, y, 255)
            node.image = kwargs[field]
            node.extension = 'CLIP'
            link(uv.outputs['UV'], node.inputs['Vector'])
            link(node.outputs['Alpha'], shader.inputs[channel])
            if field == 'image':
                link(node.outputs['Color'], shader.inputs['Ink RGB'])
        out = _node(tree, 'ShaderNodeOutputMaterial', '06 | Surface', 315, 425)
        link(shader.outputs['Surface'], out.inputs['Surface'])
        return mat
    except Exception:
        materials.remove(mat)
        raise
