//#use blend
uniform sampler2D u_l, u_n, u_gln, u_gll; uniform vec3 u_c1, u_c2; uniform int u_mode; uniform float u_op;
void main() {
  vec4 base = texture(u_in, v_uv);
  float v = clamp(texture(u_l, v_uv).r + texture(u_n, v_uv).r + texture(u_gln, v_uv).r * 3.0 + texture(u_gll, v_uv).r, 0.0, 1.0);
  vec3 pat = mix(u_c1, u_c2, v);
  o = blend_fx(base, pat, 1.0, u_mode, u_op);
}
