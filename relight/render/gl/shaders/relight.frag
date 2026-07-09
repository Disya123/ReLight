#version 330 core

// Relight fragment shader. Inputs are textures in normalized canvas space:
//   uAlbedo : RGB float, image color
//   uNormal : XYZ float, world space, +Z toward viewer, unit length
//   uDepth  : single channel float, larger = farther (already in [0,1])
// Lights are passed as uniform arrays (up to MAX_LIGHTS). The math mirrors the
// numpy reference renderer in relight/render/gl/numpy_reference.py so the two
// can be cross-checked in tests.

#define MAX_LIGHTS 16

in vec2 vUv;
out vec4 fragColor;

uniform sampler2D uAlbedo;
uniform sampler2D uNormal;
uniform sampler2D uDepth;

uniform int   uNumLights;
uniform vec4  uLights[MAX_LIGHTS]; // xyz = position/dir, w = type (0 point,1 dir,2 ambient)
uniform vec3  uLightColor[MAX_LIGHTS];
uniform float uLightIntensity[MAX_LIGHTS];
uniform float uLightRadius[MAX_LIGHTS];

uniform vec3  uAmbientColor;
uniform float uAmbientIntensity;
uniform float uSpecularStrength;
uniform float uViewZ;           // distance from surface plane to viewer (canvas units)
uniform int   uShadowSamples;   // 0 disables soft shadows

// Convert canvas-space position (x,y in [0,1], depth d) to a world-ish point.
// Image plane is at z=0; viewer is at z = uViewZ (positive).
vec3 surface_point(vec2 uv, float depth) {
    // depth slightly displaces the surface in z (parallax-free: keep on plane).
    return vec3(uv.x, uv.y, 0.0);
}

// Lambertian + Blinn-Phong for one light, plus cheap soft shadow from depth.
vec3 shade_one(vec3 albedo, vec3 N, vec3 P, vec2 uv, vec4 light,
               vec3 color, float intensity, float radius, out float shadow) {
    shadow = 1.0;
    vec3 L;
    float atten = 1.0;
    int t = int(light.w + 0.5);
    if (t == 2) { // ambient
        return color * intensity;
    }
    if (t == 1) { // directional: light.xyz is the direction *toward* the light
        L = normalize(light.xyz);
    } else { // point
        vec3 pos = vec3(light.x, light.y, max(light.z, 0.001));
        L = pos - P;
        float dist = length(L);
        L /= max(dist, 1e-5);
        atten = 1.0 / (1.0 + dist * dist * 0.5);
        if (radius > 0.0 && dist > radius) {
            atten *= max(0.0, 1.0 - (dist - radius) / radius);
        }
    }

    // Soft shadow: cheap raymarch along L in depth space. We sample the depth
    // texture along a 2D line toward the light's projection and dim if a
    // nearer (smaller depth) occluder lies above the ray.
    if (uShadowSamples > 0 && t != 2) {
        float occ = 0.0;
        for (int s = 1; s <= uShadowSamples; ++s) {
            float t01 = float(s) / float(uShadowSamples);
            vec2 sampleUv = mix(uv, light.xy, t01);
            float dSample = texture(uDepth, sampleUv).r;
            // If the occluder is in front of the ray (smaller depth = nearer),
            // accumulate occlusion. Distance scale is heuristic.
            if (dSample < t01) {
                occ += 1.0 / float(uShadowSamples);
            }
        }
        shadow = 1.0 - clamp(occ, 0.0, 1.0);
    }

    float diff = max(dot(N, L), 0.0);
    vec3 V = normalize(vec3(0.5, 0.5, 1.0) - P); // viewer direction
    vec3 H = normalize(L + V);
    float spec = pow(max(dot(N, H), 0.0), 32.0) * uSpecularStrength;
    return (albedo * diff + spec) * color * intensity * atten * shadow;
}

void main() {
    vec3 albedo = texture(uAlbedo, vUv).rgb;
    vec3 N = normalize(texture(uNormal, vUv).xyz * 2.0 - 1.0);
    float depth = texture(uDepth, vUv).r;

    vec3 P = surface_point(vUv, depth);
    vec3 lit = albedo * uAmbientColor * uAmbientIntensity;
    for (int i = 0; i < MAX_LIGHTS; ++i) {
        if (i >= uNumLights) break;
        float shadow;
        vec3 contrib = shade_one(albedo, N, P, vUv, uLights[i],
                                 uLightColor[i], uLightIntensity[i],
                                 uLightRadius[i], shadow);
        if (uLights[i].w > 1.5) {
            // ambient light already accounted separately above; skip double-add
            continue;
        }
        lit += contrib;
    }

    fragColor = vec4(clamp(lit, 0.0, 1.0), 1.0);
}
