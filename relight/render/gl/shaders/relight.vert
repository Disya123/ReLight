#version 330 core

// Full-screen triangle: a single (0,0,0) vertex covers the whole viewport
// when expanded with the formulas below. No VBO/VArray needed.

out vec2 vUv;

void main() {
    float x = float((gl_VertexID == 2)) * 2.0;
    float y = float((gl_VertexID == 1)) * 2.0;
    gl_Position = vec4(x * 2.0 - 1.0, y * 2.0 - 1.0, 0.0, 1.0);
    vUv = vec2(x, y);
}
