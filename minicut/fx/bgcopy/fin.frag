//#use blend
uniform sampler2D u_bg; uniform float u_dim;
void main() {
  vec4 base = texture(u_in, v_uv);
  vec4 bg = texture(u_bg, v_uv);
  o = blend_fx(base, bg.rgb * u_dim, bg.a, 1, 1.0);
}
