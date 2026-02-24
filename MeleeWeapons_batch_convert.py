import bpy
import os

source_dir = r"C:\Users\Windows10_new\Downloads\MeleeWeaponsPack (1)\MeleeWeaponsPack#1"
target_dir = r"C:\Users\Windows10_new\Downloads\MeleeWeaponsPack (1)_glb"

def get_texture_file(folder, type_keywords):
    for f in os.listdir(folder):
        f_lower = f.lower()
        if f_lower.endswith(('.png', '.jpg', '.jpeg', '.tga', '.tif')):
            if any(tk in f_lower for tk in type_keywords):
                return os.path.join(folder, f)
    return None

for root, dirs, files in os.walk(source_dir):
    for file in files:
        if file.lower().endswith('.fbx'):
            fbx_path = os.path.join(root, file)
            
            rel_path = os.path.relpath(root, source_dir)
            out_folder = os.path.join(target_dir, rel_path)
            os.makedirs(out_folder, exist_ok=True)
            
            glb_filename = os.path.splitext(file)[0] + ".glb"
            glb_path = os.path.join(out_folder, glb_filename)
            
            print(f"\n--- Processing: {file} ---")
            
            bpy.ops.wm.read_factory_settings(use_empty=True)
            bpy.ops.import_scene.fbx(filepath=fbx_path)

            def build_material_nodes(mat):
                mat.use_nodes = True
                nodes = mat.node_tree.nodes
                links = mat.node_tree.links
                nodes.clear()
                
                bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
                bsdf.location = (0, 0)
                output = nodes.new(type='ShaderNodeOutputMaterial')
                output.location = (300, 0)
                links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])
                
                def add_texture(filepath, color_space, loc, link_input):
                    if filepath and os.path.exists(filepath):
                        filename = os.path.basename(filepath)
                        if filename in bpy.data.images:
                            img = bpy.data.images[filename]
                        else:
                            img = bpy.data.images.load(filepath)
                            
                        img.colorspace_settings.name = color_space
                        node = nodes.new('ShaderNodeTexImage')
                        node.image = img
                        node.location = loc
                        
                        if link_input == 'Emission Color' and 'Emission Color' not in bsdf.inputs:
                            link_input = 'Emission'
                        if link_input in bsdf.inputs:
                            links.new(node.outputs['Color'], bsdf.inputs[link_input])
                        return node
                    return None

                t_base = get_texture_file(root, ['base_color', 'base_colo', 'albedo'])
                t_metal = get_texture_file(root, ['metallic', 'metal'])
                t_rough = get_texture_file(root, ['roughness', 'rough'])
                t_norm = get_texture_file(root, ['normal', 'norm'])
                t_opac = get_texture_file(root, ['opacity', 'alpha'])

                add_texture(t_base, 'sRGB', (-300, 200), 'Base Color')
                add_texture(t_rough, 'Non-Color', (-300, -300), 'Roughness')

                # --- THE FIX: METALLIC FALLBACK ---
                if t_metal and os.path.exists(t_metal):
                    add_texture(t_metal, 'Non-Color', (-300, -50), 'Metallic')
                else:
                    # Force it to 1.0 (Full Metal) if the texture is missing
                    if 'Metallic' in bsdf.inputs:
                        bsdf.inputs['Metallic'].default_value = 1.0

                if t_opac and os.path.exists(t_opac):
                    add_texture(t_opac, 'Non-Color', (-300, -450), 'Alpha')
                    mat.blend_method = 'BLEND' 

                # --- THE FIX: DIRECTX NORMAL CORRECTION ---
                if t_norm and os.path.exists(t_norm):
                    filename = os.path.basename(t_norm)
                    if filename in bpy.data.images:
                        img = bpy.data.images[filename]
                    else:
                        img = bpy.data.images.load(t_norm)
                    img.colorspace_settings.name = 'Non-Color'
                    
                    tex_node = nodes.new('ShaderNodeTexImage')
                    tex_node.image = img
                    tex_node.location = (-800, -600)

                    # Separate the RGB channels
                    sep_rgb = nodes.new('ShaderNodeSeparateColor')
                    sep_rgb.location = (-500, -550)
                    links.new(tex_node.outputs['Color'], sep_rgb.inputs['Color'])

                    # Invert the Green channel (Y-axis) to convert DirectX to OpenGL
                    invert = nodes.new('ShaderNodeMath')
                    invert.operation = 'SUBTRACT'
                    invert.inputs[0].default_value = 1.0
                    invert.location = (-300, -600)
                    links.new(sep_rgb.outputs['Green'], invert.inputs[1])

                    # Combine RGB back together
                    comb_rgb = nodes.new('ShaderNodeCombineColor')
                    comb_rgb.location = (-100, -550)
                    links.new(sep_rgb.outputs['Red'], comb_rgb.inputs['Red'])
                    links.new(invert.outputs['Value'], comb_rgb.inputs['Green'])
                    links.new(sep_rgb.outputs['Blue'], comb_rgb.inputs['Blue'])
                    
                    norm_node = nodes.new('ShaderNodeNormalMap')
                    norm_node.location = (100, -600)
                    
                    links.new(comb_rgb.outputs['Color'], norm_node.inputs['Color'])
                    links.new(norm_node.outputs['Normal'], bsdf.inputs['Normal'])

            weapon_name = os.path.splitext(file)[0]
            master_mat = bpy.data.materials.new(name=f"{weapon_name}_Material")
            build_material_nodes(master_mat)
            
            for obj in bpy.context.scene.objects:
                if obj.type == 'MESH':
                    obj.data.materials.clear() 
                    obj.data.materials.append(master_mat) 

            bpy.ops.export_scene.gltf(filepath=glb_path, export_format='GLB')
            print(f"Successfully exported to: {glb_path}")

print("\nBATCH CONVERSION V5 COMPLETE!")