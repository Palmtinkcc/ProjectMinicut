uniform int u_gw, u_gh; uniform float u_rw, u_rh; uniform uint u_bits[128];
void main() {
  vec4 c = texture(u_in, v_uv);
  vec2 xy = floor(gl_FragCoord.xy);
  int ix = min(u_gw - 1, int(floor(xy.x * float(u_gw) / u_rw)));
  int iy = min(u_gh - 1, int(floor(xy.y * float(u_gh) / u_rh)));
  int idx = iy * u_gw + ix;
  float m = ((u_bits[idx >> 5] >> uint(idx & 31)) & 1u) != 0u ? 1.0 : 0.0;
  o = vec4(c.rgb, c.a * m);
}
