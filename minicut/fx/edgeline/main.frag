//#use blend
uniform sampler2D u_edges; uniform float u_thr, u_op; uniform vec3 u_col;
void main() {
  vec4 c = texture(u_in, v_uv);
  float e = smoothstep(u_thr, u_thr + 0.15, texture(u_edges, v_uv).r);
  o = blend_fx(c, u_col, e * c.a, 0, u_op);
}
