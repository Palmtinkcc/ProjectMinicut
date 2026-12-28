//#use sampling
uniform ivec2 u_off; uniform int u_wrap;
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy);
  ivec2 n = ivec2(u_in_sz);
  if (u_wrap == 1) {
    o = texelFetch(u_in, ivec2(pmod(p.x - u_off.x, n.x), pmod(p.y - u_off.y, n.y)), 0);
  } else {
    o = fetch_clear(p - u_off);
  }
}
