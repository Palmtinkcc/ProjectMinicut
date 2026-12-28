//#use blend
uniform sampler2D u_cv, u_gl; uniform int u_mode; uniform float u_op;
void main() {
  vec4 base = texture(u_in, v_uv);
  vec3 lay = clamp(texture(u_cv, v_uv).rgb + texture(u_gl, v_uv).rgb * 1.6, 0.0, 1.5);
  o = blend_fx(base, lay, 1.0, u_mode, u_op);
}
