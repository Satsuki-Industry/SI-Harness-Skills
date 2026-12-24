"""Build a *new*, shared opaque dielectric shader and per-material print controls.

No discovery, slot assignment, image loading, saving, or startup on import. Only the
two new_* functions require Blender. Distances use scene units, colors scene-linear.
"""
import math


FAMILY_ID = 'si-dielectric-print-1'


def _unit(value, key):
    if type(value) not in (int, float) or not 0 <= value <= 1:
        raise ValueError(f'{key}: expected a number in [0,1]')
    return float(value)


def _check_name(collection, name):
    if (not isinstance(name, str) or not name or name.strip() != name or not name.isprintable()
            or len(name.encode('utf-8')) > 63 or collection.get(name) is not None):
        raise ValueError('choose a new, printable name of up to 63 UTF-8 bytes')


def parameters(*, mesh, uv, image, base_color, roughness=.45, grain_scale=1., grain_depth=0.,
               grain_strength=0., ink_roughness=.45, enabled=True, opacity=1., ink_height=0.):
    """Validate before allocating a material; no guessing active UV or image colorspace."""
    if (not isinstance(uv, str) or not uv.strip() or mesh is None
            or mesh.uv_layers.get(uv) is None):
        raise ValueError('specify an existing UV layer on the supplied mesh')
    if (image is None or image.source != 'FILE' or image.depth not in (32, 64, 128)
            or image.alpha_mode not in ('STRAIGHT', 'PREMUL') or min(image.size) <= 0
            or image.colorspace_settings.is_data):
        raise ValueError('expected a resolved RGBA color still with meaningful Alpha')
    if not isinstance(base_color, (list, tuple)) or len(base_color) != 3:
        raise ValueError('base_color must be three linear channels')
    if type(enabled) is not bool:
        raise ValueError('enabled must be a boolean')
    for k, value in [('grain_depth', grain_depth), ('grain_scale', grain_scale), ('ink_height', ink_height)]:
        if type(value) not in (int, float) or not 0 <= value <= 1e8 or not math.isfinite(value):
            raise ValueError(f'{k}: invalid dimension or frequency')
    if not grain_scale:
        raise ValueError('grain_scale must be positive')
    return {'Base Color': (*(_unit(c, 'base_color') for c in base_color), 1.),
            'Base Roughness': _unit(roughness, 'roughness'), 'Grain Scale': grain_scale,
            'Grain Depth': grain_depth, 'Grain Strength': _unit(grain_strength, 'grain_strength'),
            'Print On': float(enabled), 'Ink Opacity': _unit(opacity, 'opacity'),
            'Ink Roughness': _unit(ink_roughness, 'ink_roughness'), 'Ink Height': ink_height}


def _node(tree, kind, label, x, y, width=185):
    n = tree.nodes.new(kind)
    n.name = n.label = label
    n.location = (x, y)
    n.width = width
    return n


def _wire(tree):
    for name, kind, default in (
            ('Base Color', 'Color', (.6, .6, .6, 1)), ('Base Roughness', 'Float', .45),
            ('Grain Scale', 'Float', 1.), ('Grain Strength', 'Float', 0.), ('Grain Depth', 'Float', 0.),
            ('Print On', 'Float', 1.), ('Ink Opacity', 'Float', 1.), ('Ink RGB', 'Color', (1, 1, 1, 1)),
            ('Ink Alpha', 'Float', 0.), ('Ink Roughness', 'Float', .45), ('Ink Height', 'Float', 0.)):
        sock = tree.interface.new_socket(name=name, in_out='INPUT', socket_type='NodeSocket' + kind)
        sock.default_value = default
        if kind == 'Float':
            sock.min_value = 0.
            sock.max_value = 1e8 if name in ('Grain Scale', 'Grain Depth', 'Ink Height') else 1.
    tree.interface.new_socket(name='Surface', in_out='OUTPUT', socket_type='NodeSocketShader')
    link = tree.links.new

    def inputs(label, x, y, *names):
        n = _node(tree, 'NodeGroupInput', label, x, y)
        for sock in n.outputs:
            if sock.name not in names:
                sock.hide = True
        return n.outputs

    controls = inputs('Print controls', -1160, 500, 'Print On', 'Ink Opacity', 'Ink Alpha')
    gain = _node(tree, 'ShaderNodeMath', 'Layer gain', -910, 560)
    coverage = _node(tree, 'ShaderNodeMath', 'Ink coverage', -650, 500)
    gain.operation = coverage.operation = 'MULTIPLY'
    coverage.use_clamp = True
    link(controls['Print On'], gain.inputs[0])
    link(controls['Ink Opacity'], gain.inputs[1])
    link(gain.outputs[0], coverage.inputs[0])
    link(controls['Ink Alpha'], coverage.inputs[1])

    pigments = inputs('Pigments', -345, 680, 'Base Color', 'Ink RGB')
    color = _node(tree, 'ShaderNodeMix', 'Color over plastic', -65, 730)
    color.data_type = 'RGBA'
    link(coverage.outputs[0], color.inputs[0])
    link(pigments['Base Color'], color.inputs[6])
    link(pigments['Ink RGB'], color.inputs[7])
    finish = inputs('Finishes', -345, 275, 'Base Roughness', 'Ink Roughness')
    rough = _node(tree, 'ShaderNodeMix', 'Surface roughness', -65, 320)
    rough.data_type = 'FLOAT'
    link(coverage.outputs[0], rough.inputs[0])
    link(finish['Base Roughness'], rough.inputs[2])
    link(finish['Ink Roughness'], rough.inputs[3])

    space = _node(tree, 'ShaderNodeTexCoord', 'Local scale', -1160, -130)
    freq = inputs('Grain frequency', -1160, -470, 'Grain Scale')
    noise = _node(tree, 'ShaderNodeTexNoise', 'Substrate grain', -900, -130)
    link(space.outputs['Object'], noise.inputs['Vector'])
    link(freq['Grain Scale'], noise.inputs['Scale'])
    relief = inputs('Substrate relief', -650, -90, 'Grain Strength', 'Grain Depth')
    base = _node(tree, 'ShaderNodeBump', 'Base normal', -360, -125)
    link(relief['Grain Strength'], base.inputs['Strength'])
    link(relief['Grain Depth'], base.inputs['Distance'])
    link(noise.outputs['Fac'], base.inputs['Height'])
    height = inputs('Ink relief', -360, 30, 'Ink Height')
    ink = _node(tree, 'ShaderNodeBump', 'Optional relief', -65, -60)
    link(height['Ink Height'], ink.inputs['Distance'])
    link(coverage.outputs[0], ink.inputs['Height'])
    link(base.outputs['Normal'], ink.inputs['Normal'])
    bs = _node(tree, 'ShaderNodeBsdfPrincipled', 'Opaque dielectric', 240, 470, 240)
    bs.inputs['Alpha'].default_value = 1.
    link(color.outputs[2], bs.inputs['Base Color'])
    link(rough.outputs[0], bs.inputs['Roughness'])
    link(ink.outputs['Normal'], bs.inputs['Normal'])
    out = _node(tree, 'NodeGroupOutput', 'Surface', 590, 470)
    link(bs.outputs[0], out.inputs[0])


def new_family(name):
    """Once per approved substrate recipe. Pass the returned reference to new_material."""
    import bpy
    groups = bpy.data.node_groups
    _check_name(groups, name)
    group = groups.new(name, 'ShaderNodeTree')
    try:
        _wire(group)
        group['si_family'] = FAMILY_ID
        return group
    except Exception:
        groups.remove(group)
        raise


def new_material(name, family, **kwargs):
    """Create only a new, unassigned variant. Caller owns authorized assignment and retention."""
    import bpy
    materials = bpy.data.materials
    _check_name(materials, name)
    if family is None or family.get('si_family') != FAMILY_ID or family.bl_idname != 'ShaderNodeTree':
        raise ValueError('expected a previously created opaque print family')
    values = parameters(**kwargs)
    mat = materials.new(name)
    try:
        if not mat.use_nodes:
            mat.use_nodes = True
        tree = mat.node_tree
        tree.nodes.clear()  # only on the freshly allocated material
        uv = _node(tree, 'ShaderNodeUVMap', '01 | Registration', -760, 40)
        uv.uv_map = kwargs['uv']
        image = _node(tree, 'ShaderNodeTexImage', '02 | Artwork', -500, 125, 260)
        image.image = kwargs['image']
        image.extension = 'CLIP'
        shader = _node(tree, 'ShaderNodeGroup', '03 | Plastic + print', -120, 275, 285)
        shader.node_tree = family
        for key, value in values.items():
            shader.inputs[key].default_value = value
        mat.diffuse_color = values['Base Color']
        out = _node(tree, 'ShaderNodeOutputMaterial', '04 | Surface', 270, 275)
        link = tree.links.new
        link(uv.outputs['UV'], image.inputs['Vector'])
        link(image.outputs['Color'], shader.inputs['Ink RGB'])
        link(image.outputs['Alpha'], shader.inputs['Ink Alpha'])
        link(shader.outputs['Surface'], out.inputs['Surface'])
        return mat
    except Exception:
        materials.remove(mat)
        raise
