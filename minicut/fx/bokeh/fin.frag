//#use blend
uniform sampler2D u_bl; uniform int u_mode; uniform float u_op;
void main() {
  vec4 base = texture(u_in, v_uv);
  vec3 lay = clamp(texture(u_bl, v_uv).rgb, 0.0, 1.5);
  o = blend_fx(base, lay, 1.0, u_mode, u_op);
}
