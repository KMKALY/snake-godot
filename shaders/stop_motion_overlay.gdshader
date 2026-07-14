shader_type canvas_item;

uniform sampler2D screen_texture : hint_screen_texture, filter_linear_mipmap;
uniform sampler2D paper_texture : filter_linear_mipmap, repeat_enable;
uniform float paper_opacity : hint_range(0.0, 1.0) = 0.15;
uniform float vignette_intensity : hint_range(0.0, 2.0) = 0.5;
uniform float vignette_opacity : hint_range(0.0, 1.0) = 0.35;
uniform float stop_motion_fps = 8.0;

// Random functions for texture offset/rotation
float hash(float n) {
    return fract(sin(n) * 43758.5453123);
}

void fragment() {
    // Get the base game image
    vec4 base_color = texture(screen_texture, SCREEN_UV);
    
    // Step time for stop-motion effect
    float stepped_time = floor(TIME * stop_motion_fps) / stop_motion_fps;
    
    // Generate random offset and rotation for the paper grain
    vec2 offset = vec2(hash(stepped_time * 1.5), hash(stepped_time * 2.7));
    float angle = hash(stepped_time * 3.9) * 2.0 * 3.14159;
    
    // Rotate texture coordinates
    vec2 uv = SCREEN_UV - vec2(0.5);
    mat2 rot = mat2(vec2(cos(angle), -sin(angle)), vec2(sin(angle), cos(angle)));
    uv = rot * uv;
    uv += vec2(0.5) + offset;
    
    // Read the paper texture
    vec4 paper = texture(paper_texture, uv * 1.5); // Scale texture a bit
    
    // Convert paper texture to greyscale/luminance to blend
    float paper_lum = dot(paper.rgb, vec3(0.299, 0.587, 0.114));
    
    // Blend paper grain using Overlay formula
    vec3 blended;
    for(int i = 0; i < 3; i++) {
        float base_val = base_color.rgb[i];
        float blend_val = paper_lum;
        if (base_val < 0.5) {
            blended[i] = 2.0 * base_val * blend_val;
        } else {
            blended[i] = 1.0 - 2.0 * (1.0 - base_val) * (1.0 - blend_val);
        }
    }
    
    // Mix with base color according to opacity
    vec3 final_color = mix(base_color.rgb, blended, paper_opacity);
    
    // Apply vignette
    float dist = distance(SCREEN_UV, vec2(0.5));
    float vignette = smoothstep(0.8 - vignette_intensity * 0.4, 0.8 + vignette_intensity * 0.4, dist);
    final_color = mix(final_color, final_color * (1.0 - vignette_opacity), vignette);
    
    // Add tiny amount of color jitter to simulate lighting changes frame-by-frame
    float color_jitter = (hash(stepped_time * 5.3) - 0.5) * 0.012;
    final_color += vec3(color_jitter);
    
    COLOR = vec4(final_color, 1.0);
}
