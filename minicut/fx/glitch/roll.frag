//#use sampling
uniform int u_n; uniform int u_y0[16], u_y1[16], u_sh[16];
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy);
  ivec2 sz = ivec2(u_in_sz);
  int x = p.x;
  for (int k = u_n - 1; k >= 0; k--) {
    if (p.y >= u_y0[k] && p.y < u_y1[k]) x = pmod(x - u_sh[k], sz.x);
  }
  o = texelFetch(u_in, ivec2(x, p.y), 0);
}
