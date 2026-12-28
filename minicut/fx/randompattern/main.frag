//#use sampling
uniform int u_gw, u_gh, u_k, u_sh; uniform float u_rw, u_rh; uniform uint u_bits[128];
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy);
  ivec2 sz = ivec2(u_in_sz);
  vec4 c = texelFetch(u_in, p, 0);
  int ix = min(u_gw - 1, int(floor(float(p.x) * float(u_gw) / u_rw)));
  int iy = min(u_gh - 1, int(floor(float(p.y) * float(u_gh) / u_rh)));
  int idx = iy * u_gw + ix;
  if (((u_bits[idx >> 5] >> uint(idx & 31)) & 1u) != 0u) {
    if (u_k == 0) o = vec4(1.0 - c.rgb, c.a);
    else if (u_k == 1) o = vec4(c.brg, c.a);
    else o = texelFetch(u_in, ivec2(pmod(p.x - u_sh, sz.x), p.y), 0);
  } else {
    o = c;
  }
}
